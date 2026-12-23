"""Layout: supplies, clock, USB and SWD on the left of the chip, flash bus and GPIOs on the right.
The core supply differs from chip to chip: each template draws its own."""
from collections.abc import Sequence
from typing import TYPE_CHECKING

from kicad_blocks import Sheet, Text
from kicad_blocks.banks import CAP_PITCH, STAGGER, ladder
from kicad_blocks.sheet import LEFT as START, value_only
from kicad_blocks.signals import box, bus_label, collect, netclass, width

from . import clock
from .chip import HALF, PIN, ROW, SWD, SWD_GND, SWD_HALF, Chip, swd_symbol
from .gpio import Use

if TYPE_CHECKING:
    from .base import Microcontroller

TOP = 55.88                         # first pins
BANK, BANK_GND, RAIL = -6.35, 7.62, -8.89      # from the first pins: wires of the capacitors, the supply's symbol
MARGIN = 27.94                      # left of the first capacitor
LABEL, BEND = -7.62, -5.08          # above the first pin of a bus: the label of the flash's, of the GPIOs'
OUT = 2.54                          # straight bit of wire at a pin


def gpio_rows(chip: Chip, uses: Sequence[Use]) -> dict[str, int]:
    """In order of the number. A bus gets two empty rows above it and one below it."""
    first = {u.first for u in uses if u.bus}
    last = {u.last for u in uses if u.bus}
    rows, row = {}, len(chip.qspi) + 1
    for i, name in enumerate(chip.gpios):
        row += 2 if i in first else 0
        rows[name] = row
        row += 2 if i in last and i + 1 not in first else 1
    return rows


def draw(d: "Microcontroller", s: Sheet) -> None:
    chip = d.chip
    x = max(chip.middle, MARGIN + CAP_PITCH * (len(d.c_vdd) + 1) + OUT + PIN + HALF)
    lx, rx = x - HALF - PIN, x + HALF + PIN
    y = {name: TOP + ROW * row for name, row in {**chip.left, **chip.qspi, **d.rows}.items()}
    s.symbol(chip.symbol, x, TOP, f"U{d.ref_u}", [str(n) for numbers in chip.numbers.values() for n in numbers],
             {"Value": chip.name, "Footprint": d.footprint or chip.footprint, "Datasheet": chip.datasheet, "Description": ""},
             {"Reference": Text(x, TOP - 7.24, 1.27), "Value": Text(x, TOP - 4.94, 1.27)})
    draw_supply(d, s, lx, y)
    clear = draw_run(d, s, min(lx - 17.78, d.draw_core(s, lx, y) - CAP_PITCH), lx, y["RUN"])
    clock.draw(d, s, lx, y["XIN"], y["XOUT"], clear)
    draw_usb(d, s, lx, y["USB_DP"], y["USB_DM"])
    draw_swd(d, s, lx, y["SWCLK"], y["SWCLK"] + ROW, y["GND"] + OUT)
    draw_ground(s, lx, *(y[name] for name in chip.grounds))
    draw_flash(d, s, rx)
    for use in d.uses:
        draw_use(s, use, rx, y[chip.gpios[use.first]])
    used = {i for u in d.uses for i in range(u.first, u.last + 1)}
    for i, name in enumerate(chip.gpios):
        if i not in used:
            s.no_connect(rx, y[name])
    s.ys.append(TOP + ROW * max(*chip.left.values(), *d.rows.values()) + 10.16)


# ---------------------------------------------------------------- supplies
def draw_supply(d: "Microcontroller", s: Sheet, lx: float, y: dict[str, float]) -> None:
    """One symbol for the pins and their capacitors, which stand to the left."""
    join, bus, gnd = lx - OUT, TOP + BANK, TOP + BANK_GND
    caps = [*d.c_vdd, d.c_vreg_in]
    xs = [join - CAP_PITCH * (len(caps) - i) for i in range(len(caps))]
    ladder(s, caps, d.ref_c, xs, bus, [bus + 3.81, bus + 3.81 + STAGGER], gnd)
    s.junction(xs[-1], bus)
    s.junction(xs[0], gnd)
    s.wire((xs[0], gnd), (xs[0], gnd + 2.54))
    s.rail("GND", xs[0], gnd + 2.54)
    s.wire((xs[-1], bus), (join, bus), (join, TOP + RAIL))
    s.junction(join, bus)
    s.rail(d.vdd_net, join, TOP + RAIL)
    previous = bus
    for name in d.supplied:
        s.wire((lx, y[name]), (join, y[name]))
        s.wire((join, previous), (join, y[name]))
        if name != d.supplied[-1]:
            s.junction(join, y[name])
        previous = y[name]


def draw_external_core(d: "Microcontroller", s: Sheet, lx: float, y: float) -> float:
    """DVDD on a supply of its own, with its capacitors. Returns the x of the last one."""
    assert d.core_net
    x = left = lx
    for i, c in enumerate(d.c_core):
        x = lx - 7.62 - CAP_PITCH * i
        s.wire((left, y), (x, y))
        s.junction(x, y)
        s.wire((x, y), (x, y + 1.27))
        s.cap(c, d.first_core_cap + i, x, y + 3.81, tight=True)
        s.wire((x, y + 6.35), (x, y + 8.89))
        s.rail("GND", x, y + 8.89)
        left = x
    s.wire((x, y), (x, y - 2.54))
    s.rail(d.core_net, x, y - 2.54, beside=True)
    return x


def draw_ground(s: Sheet, lx: float, first: float, gnd: float) -> None:
    join = lx - OUT
    s.wire((lx, first), (join, first), (join, gnd))
    s.wire((lx, gnd), (join, gnd), (join, gnd + OUT))
    s.junction(join, gnd)
    s.rail("GND", join, gnd + OUT)


# ---------------------------------------------------------------- reset
def draw_run(d: "Microcontroller", s: Sheet, x: float, lx: float, y: float) -> float:
    """With its pull-up at x, or straight to the supply. Returns where it ends on the left."""
    top = y - 10.16
    s.wire((lx, y), (x, y))
    end = x
    if d.run_tied:
        s.wire((x, y), (x, top))
    else:
        s.junction(x, y)
        s.resistor(d.r_run_pullup, d.ref_r, x, top, y - 5.08, y, text_left=True)
        end = x - (width(d.net("RUN")) if d.label == "local" else OUT)
        s.wire((x, y), (end, y))
        s.port(d.net("RUN"), d.label, end, y)
        end -= 0 if d.label == "local" else width(d.net("RUN")) + 3.81
    s.rail(d.vdd_net, x, top)
    return end


# ---------------------------------------------------------------- USB, debug
def draw_usb(d: "Microcontroller", s: Sheet, lx: float, plus: float, minus: float) -> None:
    if d.no_usb:
        s.no_connect(lx, plus)
        s.no_connect(lx, minus)
        return
    r, first = lx - 13.97, d.first_usb_resistor
    end = r - 5.08 - (width(max(d.usb_nets, key=len)) if d.usb_type == "local" else 0)
    for i, (y, pin, up) in enumerate(((plus, "USB_DP", -1), (minus, "USB_DN", 1))):
        s.wire((lx, y), (r + 2.54, y))
        s.small_net(d.inner(pin), lx - 9.525, y)
        s.part(value_only(d.r_usb_part), f"R{first + i}", r, y, 180,
               {"Reference": Text(r, y + 3.2 * up, 1.27), "Spec": Text(r, y + 1.7 * up)})
        s.wire((r - 2.54, y), (end, y))
        s.port(d.usb_nets[i], d.usb_type, end, y, shape="bidirectional")
        if not d.no_netclasses:
            netclass(s, d.usb_class, lx - 1.27, y)
            netclass(s, d.usb_class, r - 3.81, y)
    out = end - (0.8 if d.usb_type == "local" else width(max(d.usb_nets, key=len)) + 3.81)
    box(s, lx - 0.4, plus - 4.6, round(out, 2), minus + 4.4, d.usb_class)


def draw_swd(d: "Microcontroller", s: Sheet, lx: float, clock: float, data: float, gnd: float) -> None:
    if not d.no_swd_header:
        x = lx - 15.24 - SWD_HALF - PIN
        for y, net in ((clock, "SWCLK"), (data, "SWDIO")):
            s.wire((lx, y), (lx - 15.24, y))
            s.small_net(d.inner(net), lx - 9.525, y)
        s.symbols.append(swd_symbol())
        s.symbol(SWD, x, clock, f"J{d.ref_j}", "123",
                 {"Value": "SWD", "Footprint": d.swd_footprint, "Datasheet": "", "Description": ""},
                 {"Reference": Text(x, clock - 5.84, 1.27), "Value": Text(x, clock - 3.6, 1.27)})
        s.wire((x + SWD_GND, clock + 7.62), (x + SWD_GND, gnd))
        s.rail("GND", x + SWD_GND, gnd)
        return
    for y, net, shape in ((clock, "SWCLK", "input"), (data, "SWDIO", "bidirectional")):
        end = lx - (width(d.net(net)) if d.label == "local" else 5.08)
        s.wire((lx, y), (end, y))
        s.port(d.net(net), d.label, end, y, shape=shape)


# ---------------------------------------------------------------- flash and GPIOs
def draw_flash(d: "Microcontroller", s: Sheet, rx: float) -> None:
    rows = {TOP + ROW * row: f"{d.flash_bus}.{name.removeprefix('QSPI_')}" for name, row in d.chip.qspi.items()}
    room = width(f"{d.flash_bus}.SCLK") + 5.08
    end = collect(s, rows, rx, room, TOP + LABEL)
    bus_label(s, d.flash(), d.qspi_type, *end, "bidirectional")
    if not d.no_netclasses:
        for y in rows:
            netclass(s, d.flash_bus, rx + 1.27, y)
    box(s, rx + 0.4, TOP - 3.4, round(rx + room + 3.5, 2), TOP + ROW * (len(rows) - 1) + 0.9, d.flash_bus)


def draw_use(s: Sheet, use: Use, rx: float, y: float) -> None:
    room = max(width(n) for n in use.nets)
    if use.bus:
        end = collect(s, {y + ROW * i: n for i, n in enumerate(use.nets)}, rx, room + 1.27, y + BEND)
        bus_label(s, use.bus, use.label, *end, "bidirectional")
        return
    end_x = rx + (room if use.label == "local" else OUT)
    s.wire((rx, y), (end_x, y))
    if use.label == "local":
        s.label(use.nets[0], end_x, y, end=True)
    else:
        s.port(use.nets[0], use.label, end_x, y, output=True, shape="bidirectional")
    s.xs.append(end_x + width(use.nets[0]) + 5.08)
