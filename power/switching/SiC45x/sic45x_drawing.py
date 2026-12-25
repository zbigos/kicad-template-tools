"""The layout of the SiC45x schematic."""
from typing import TYPE_CHECKING

from kicad_blocks import Sheet
from kicad_blocks.signals import bus_label, collect, group, width
from kicad_buck.microbuck_drawing import (CAPS, GND, LX, RX, STAGGER, SW, X, Y, draw_boot, draw_power_good, pg_end,
                                          place, room)

if TYPE_CHECKING:
    from sic45x_gen import Buck

EN, SCL, SDA, SALRT, ADDR, VSET, RT, VDD, PVCC = (Y + 2.54 * row for row in (3, 5, 6, 7, 8, 9, 10, 12, 13))
SENSE_P, SENSE_N, PG = (Y + 2.54 * row for row in (5, 6, 8))
NO_CONNECT = {"GH": Y + 25.4, "GL": Y + 27.94, "NC": Y + 33.02}
BOTTOM = Y + 43.18                  # ends of the symbols' ground pins
PART_Y, GND_Y = Y + 40.64, Y + 55.88
PITCH = 7.62


def draw(d: "Buck", s: Sheet) -> None:
    s.gnd = GND
    place(d, s, 34 if d.model != "454" else 29)
    for x in (X - 5.08, X + 5.08):
        s.wire((x, BOTTOM), (x, BOTTOM + 2.54))
        s.rail("GND", x, BOTTOM + 2.54)
    for y in NO_CONNECT.values():
        s.no_connect(RX, y)

    left = draw_columns(d, s)
    left = min(left, draw_bus(d, s))
    at = left - 12.7
    draw_vin(d, s, at)
    left = draw_enable(d, s, at)
    s.bus = Y
    s.input_bank(d.in_rail, list(enumerate(d.cin, d.ref_c + 3 + len(d.cout))), left - 10.16, LX, Y - 5.08,
                 CAPS, STAGGER)
    draw_boot(d, s)
    draw_output(d, s)
    draw_power_good(d, s, iter(range(d.ref_r + 6, 10000)), PG)
    s.note(f"U{d.ref_u}: {d.vout:g} V, {d.fsw} kHz, PMBus 0x{d.address:02X}", X - 17.78, GND_Y + 11.43)


def draw_vin(d: "Buck", s: Sheet, x: float) -> None:
    """VIN to PVIN, with the pin's own capacitor in the column at x."""
    y, join = Y + 2.54, LX - 5.08
    s.wire((LX, y), (join, y), (x, y))
    s.wire((join, y), (join, Y))
    s.junction(join, y)
    s.junction(join, Y)
    centre = PART_Y
    s.cap(d.vin_pin, d.ref_c + 3 + len(d.cout) + len(d.cin), x, centre)
    s.wire((x, y), (x, centre - 2.54))
    s.wire((x, centre + 2.54), (x, GND_Y))
    s.rail("GND", x, GND_Y)


def draw_columns(d: "Buck", s: Sheet) -> float:
    """PVCC, VDD and the three setting resistors. Returns the leftmost one."""
    x = LX
    parts = (("PVCC", PVCC, d.pvcc, d.ref_c + 2), ("VDD", VDD, d.vdd, d.ref_c + 1))
    resistors = (("RT", RT, d.r_rt, d.ref_r + 1), ("VSET", VSET, d.r_vset, d.ref_r), ("ADDR", ADDR, d.r_addr, d.ref_r + 2))
    for i, (pin, y, part, ref) in enumerate((*parts, *resistors)):
        name = d.inner_net(pin)
        x = min(x - PITCH, LX - room(name) - 1.27)
        centre = PART_Y + 7.62 * (i % 2)
        s.wire((x, y), (LX, y))
        s.small_net(name, LX - room(name), y)
        if i < len(parts):
            s.cap(part, ref, x, centre)                 # type: ignore[arg-type]
            s.wire((x, y), (x, centre - 2.54))
            s.wire((x, centre + 2.54), (x, GND_Y))
        else:
            s.resistor(part, ref, x, y, centre, GND_Y, text_left=True)     # type: ignore[arg-type]
        s.rail("GND", x, GND_Y)
    return x


def draw_bus(d: "Buck", s: Sheet) -> float:
    """SCL, SDA and SALRT into a bus that turns left above them."""
    rows = {y: f"{d.bus}.{name}" for y, name in ((SCL, "SCL"), (SDA, "SDA"), (SALRT, "SALRT"))}
    length = width(max(rows.values(), key=len)) + 1.27
    out = collect(s, rows, LX, -length, SCL - 2.54, turn=-1)
    members = ["SCL", "SDA", "SALRT"]
    if d.bus_alias:
        s.aliases[d.bus_alias] = members
    name = group(d.bus, d.bus_alias, members)
    bus_label(s, name, d.bus_type, *out, "bidirectional", turn=-1)
    return out[0] - width(name) - 2.54


def draw_enable(d: "Buck", s: Sheet, left: float) -> float:
    """EN from a label, or from a divider left of everything else under the VIN bus."""
    if d.en_signal:
        x = LX - (room(d.en_signal, 1.1) if d.en_signal_type == "local" else 2.54)
        s.wire((x, EN), (LX, EN))
        s.port(d.en_signal, d.en_signal_type, x, EN)
        return min(left, LX - room(d.en_signal, 1.1) - 2.54)
    x = left - max(10.16, room(d.inner_net("EN")) + 2.54)    # room for the references and the net name
    s.resistor(d.r_top, d.ref_r + 3, x, Y, Y + 3.81, EN)
    s.junction(x, Y)
    s.wire((x, EN), (LX, EN))
    s.junction(x, EN)
    s.resistor(d.r_bot, d.ref_r + 5, x, EN, EN + 5.08, EN + 10.16)
    s.rail("GND", x, EN + 10.16)
    s.small_net(d.inner_net("EN"), x + 1.27, EN)
    return x


def draw_output(d: "Buck", s: Sheet) -> None:
    """Inductor, remote sense and the output bank."""
    sw = d.inner_net("SW")
    coil = RX + max(12.7, room(sw) + 5.08)
    s.wire((RX, SW), (coil - 2.54, SW))
    s.small_net(sw, RX + 1.27, SW)
    s.coil(d.coil, d.ref_l, coil, SW)
    sense = coil + 7.62
    s.wire((coil + 2.54, SW), (sense, SW))
    s.wire((RX, SENSE_P), (sense, SENSE_P), (sense, SW))
    s.junction(sense, SW)
    ground = max(sense + 7.62, pg_end(d))               # VSEN- to the output's ground
    s.wire((RX, SENSE_N), (ground, SENSE_N), (ground, GND))
    s.rail("GND", ground, GND)
    s.bus = SW
    s.output_bank(d.out_rail, list(enumerate(d.cout, d.ref_c + 3)), sense, ground + 7.62, SW - 5.08, CAPS, STAGGER)
