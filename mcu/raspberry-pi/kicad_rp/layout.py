"""Layout: supplies, crystal, USB and SWD on the left of the chip, flash bus and GPIOs on the right.
The core supply differs from chip to chip: each template draws its own."""
from collections.abc import Sequence
from typing import TYPE_CHECKING

from kicad_blocks import Sheet, Text
from kicad_blocks.banks import decoupling_row
from kicad_blocks.sheet import LEFT as START, value_only
from kicad_blocks.signals import box, bus_label, collect, netclass, width

from . import crystal
from .chip import HALF, PIN, ROW, SWD, SWD_GND, SWD_HALF, Chip, swd_symbol
from .gpio import Use

if TYPE_CHECKING:
    from .base import Microcontroller

TOP = 55.88                         # first pins
BANK, RAIL = -22.86, -5.08          # above the first pins: GND wire of the capacitors, the supply's symbol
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
    chip, x = d.chip, d.chip.middle
    lx, rx = x - HALF - PIN, x + HALF + PIN
    y = {name: TOP + ROW * row for name, row in {**chip.left, **chip.qspi, **d.rows}.items()}
    s.symbol(chip.symbol, x, TOP, f"U{d.ref_u}", [str(n) for numbers in chip.numbers.values() for n in numbers],
             {"Value": chip.name, "Footprint": d.footprint or chip.footprint, "Datasheet": chip.datasheet, "Description": ""},
             {"Reference": Text(x, TOP - 7.24, 1.27), "Value": Text(x, TOP - 4.94, 1.27)})
    decoupling_row(s, d.vdd_net, [*d.c_vdd, d.c_vreg_in], d.ref_c, x, TOP + BANK)
    draw_supply(d, s, lx, y)
    d.draw_core(s, lx, y)
    draw_run(d, s, lx, y["RUN"])
    draw_crystal(d, s, lx, y["XIN"], y["XOUT"])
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
    join = lx - OUT
    previous = TOP + RAIL
    for name in d.chip.supplies:
        s.wire((lx, y[name]), (join, y[name]))
        s.wire((join, previous), (join, y[name]))
        if name != d.chip.supplies[-1]:
            s.junction(join, y[name])
        previous = y[name]
    s.rail(d.vdd_net, join, TOP + RAIL)


def draw_ground(s: Sheet, lx: float, first: float, gnd: float) -> None:
    join = lx - OUT
    s.wire((lx, first), (join, first), (join, gnd))
    s.wire((lx, gnd), (join, gnd), (join, gnd + OUT))
    s.junction(join, gnd)
    s.rail("GND", join, gnd + OUT)


# ---------------------------------------------------------------- reset, crystal
def draw_run(d: "Microcontroller", s: Sheet, lx: float, y: float) -> None:
    """With its pull-up, or straight to the supply."""
    x = lx - 30.48
    top = y - 10.16
    s.wire((lx, y), (x, y))
    if d.run_tied:
        s.wire((x, y), (x, top))
    else:
        s.junction(x, y)
        s.resistor(d.r_run_pullup, d.ref_r, x, top, y - 5.08, y, text_left=True)
        end = x - (width(d.net("RUN")) if d.label == "local" else OUT)
        s.wire((x, y), (end, y))
        s.port(d.net("RUN"), d.label, end, y)
    s.rail(d.vdd_net, x, top)


def draw_crystal(d: "Microcontroller", s: Sheet, lx: float, xin: float, xout: float) -> None:
    """XOUT goes through its resistor to the crystal. Each side has a load capacitor."""
    x, middle, r = lx - 20.32, (xin + xout) / 2, lx - 10.16
    near, far = x - 11.43, x - 16.51                    # the capacitors of XOUT and XIN
    cap, gnd = xout + 5.08, xout + 10.16
    first = d.first_core_cap + len(d.c_core)
    s.symbols.append(crystal.symbol())
    s.symbol(crystal.SYMBOL, x, middle, f"Y{d.ref_y}", ["1", "2", "3", "4"],
             {"Value": d.xtal.mpn, "Footprint": d.xtal.footprint, "Datasheet": "", "Description": "",
              "Spec": f"{d.xtal.hertz / 1e6:g}MHz {d.xtal.load * 1e12:g}pF"},
             {"Reference": Text(x + 3.81, middle - 1.6, 1.27, START), "Value": Text(x + 3.81, middle, justify=START),
              "Spec": Text(x + 3.81, middle + 1.05, justify=START)})
    s.wire((lx, xin), (x, xin))
    s.wire((x, xin), (x, middle - 3.81))
    s.junction(x, xin)
    s.wire((x, xin), (far, xin), (far, cap - 2.54))
    s.small_net(d.inner("XIN"), lx - 7.62, xin)
    s.wire((lx, xout), (r + 2.54, xout))
    s.small_net(d.inner("XOUT"), lx - 7.0, xout)
    s.resistor_flat(d.r_xtal_part, d.ref_r + (0 if d.run_tied else 1), r, xout)
    s.wire((r - 2.54, xout), (x, xout))
    s.small_net(d.inner("XTAL"), x + 0.635, xout)
    s.wire((x, xout), (x, middle + 3.81))
    s.junction(x, xout)
    s.wire((x, xout), (near, xout), (near, cap - 2.54))
    for i, at in enumerate((far, near)):
        s.cap(d.c_xtal[i], first + i, at, cap, tight=True)
        s.wire((at, cap + 2.54), (at, gnd))
        s.rail("GND", at, gnd)
    s.wire((x - 5.08, middle), (x - 6.35, middle), (x - 6.35, gnd))     # crosses the wire of XOUT
    s.rail("GND", x - 6.35, gnd)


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
