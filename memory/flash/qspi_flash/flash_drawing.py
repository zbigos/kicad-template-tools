"""The flash's symbol and its surroundings: bus on the left, supply on the right."""
from typing import TYPE_CHECKING

from kicad_blocks import Field, Node, Pin, Sheet, Text, lib_symbol, style
from kicad_blocks.banks import CAP_PITCH
from kicad_blocks.signals import box, bus_label, collect, netclass, width

if TYPE_CHECKING:
    from qspi_flash_gen import QspiFlash

ROW, HALF, PIN = 2.54, 8.89, 2.54
# In the order of the signals: CS, CLK, IO0 to IO3. The 8-pin packages of all makers have the same pinout
SIGNALS = (("~{CS}", "1", "input"), ("CLK", "6", "input"), ("DI/IO0", "5", "bidirectional"),
           ("DO/IO1", "2", "bidirectional"), ("~{WP}/IO2", "3", "bidirectional"), ("~{HOLD}/IO3", "7", "bidirectional"))
VCC, PAD, GND = 0, 4, 5             # rows on the right
TOP, LABEL = 45.72, -7.62           # first pins, bus label above them
LEFT = 25.4


def symbol_name(pad: bool) -> str:
    return "a7_board:QSPI_Flash_8" + ("_EP" if pad else "")


def symbol(pad: bool) -> Node:
    pins = [Pin(kind, (-HALF - PIN, -ROW * i, 0), PIN, name, number) for i, (name, number, kind) in enumerate(SIGNALS)]
    pins += [Pin("power_in", (HALF + PIN, -ROW * VCC, 180), PIN, "VCC", "8"),
             Pin("power_in", (HALF + PIN, -ROW * GND, 180), PIN, "GND", "4")]
    if pad:
        pins.append(Pin("passive", (HALF + PIN, -ROW * PAD, 180), PIN, "EP", "9"))
    body: Node = ["rectangle", ["start", -HALF, ROW], ["end", HALF, -ROW * 6], *style(0.254, "background")]
    name = symbol_name(pad)
    return lib_symbol(name, Field("Reference", "U"), Field("Value", name.split(":")[1], (0, -2.54, 0)), [], [[body]], pins,
                      name_offset=1.016)


def draw(d: "QspiFlash", s: Sheet) -> None:
    pad = d.flash.package.pad
    pull = 8.89 if d.r_pullup else 0
    room = width(max(d.nets, key=len)) + 5.08
    lx = LEFT + max(width(d.bus_label()), 12.7) + room + pull + 7.62
    x = round(lx / 1.27) * 1.27 + HALF + PIN
    lx, rx = x - HALF - PIN, x + HALF + PIN
    s.symbol(symbol_name(pad), x, TOP, f"U{d.ref_u}", "12345678" + ("9" if pad else ""),
             {"Value": d.flash.mpn, "Footprint": d.footprint or d.flash.package.footprint, "Datasheet": "", "Description": "",
              "Spec": f"{d.flash.mbit}Mbit QSPI"},
             {"Reference": Text(x, TOP - 7.24, 1.27), "Value": Text(x, TOP - 4.94, 1.27)})
    start = lx - pull
    if pull:
        for i in range(len(SIGNALS)):
            s.wire((lx, TOP + ROW * i), (start, TOP + ROW * i))
        draw_pullup(d, s, lx - 2.54)
    end = collect(s, {TOP + ROW * i: net for i, net in enumerate(d.nets)}, start, -room, TOP + LABEL, -1)
    bus_label(s, d.bus_label(), d.label, *end, "bidirectional", -1)
    if not d.no_netclasses:
        for i in range(len(SIGNALS)):
            netclass(s, d.bus, start - 1.27, TOP + ROW * i)
    box(s, start - 0.4, TOP - 3.4, round(start - room - 3.5, 2), TOP + ROW * 5 + 0.9, d.bus)
    draw_supply(d, s, rx, pad)


def draw_pullup(d: "QspiFlash", s: Sheet, x: float) -> None:
    assert d.r_pullup
    s.junction(x, TOP)
    s.resistor(d.r_pullup, d.ref_r, x, TOP - 10.16, TOP - 5.08, TOP, text_left=True)
    s.rail(d.vdd_net, x, TOP - 10.16)


def draw_supply(d: "QspiFlash", s: Sheet, rx: float, pad: bool) -> None:
    """The capacitors hang on the wire from VCC, with the supply's symbol above the last one."""
    gnd, join = TOP + ROW * GND + 5.08, rx + 2.54
    left = rx
    for i, c in enumerate(d.c_vcc):
        x = rx + 7.62 + CAP_PITCH * i
        s.wire((left, TOP), (x, TOP))
        s.junction(x, TOP)
        s.wire((x, TOP), (x, TOP + 3.81))
        s.cap(c, d.ref_c + i, x, TOP + 6.35, tight=True)
        s.wire((x, TOP + 8.89), (x, gnd))
        s.rail("GND", x, gnd)
        left = x
    s.wire((left, TOP), (left, TOP - 5.08))
    s.rail(d.vdd_net, left, TOP - 5.08)
    ground = TOP + ROW * GND
    s.wire((rx, ground), (join, ground), (join, gnd))
    if pad:
        s.wire((rx, TOP + ROW * PAD), (join, TOP + ROW * PAD), (join, ground))
        s.junction(join, ground)
    s.rail("GND", join, gnd)
    s.xs.append(left + 7.62)
    s.ys.append(gnd + 7.62)
