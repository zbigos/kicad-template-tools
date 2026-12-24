"""The digital unit: SPI bus, shared START and clock, straps and GPIO, and the notes."""
import math
from typing import TYPE_CHECKING

from kicad_blocks import Sheet, Text
from kicad_blocks.banks import supply_bank
from kicad_blocks.signals import bus_label, collect, group, width

if TYPE_CHECKING:
    from ads1299_gen import Ads1299

Y = 109.22                                  # end of the DGND pins; d.x2 is the unit's centre
T = Y - 68.58
HALF = 34.29                                # from the centre to the pin ends
SIGNALS = ("CS_N", "SCLK", "DIN", "DOUT", "DRDY_N")
CONTROLS = ("START", "RESET_N", "PWDN_N")


def place(d: "Ads1299", s: Sheet) -> None:
    s.symbol(d.chip.symbol, d.x2, Y, f"U{d.ref_u}", map(str, range(1, 65)), {"Value": d.part, **d.chip.fields},
             {"Reference": Text(d.x2 + 17.78, T - 2.54, 1.27), "Value": Text(d.x2 + 17.78, T, 1.27)}, unit=2)


def spi(d: "Ads1299", s: Sheet) -> None:
    """Both sides of the unit join one group bus."""
    name = group(d.bus, "", list(SIGNALS))
    room = max(12.7, width(f"{d.bus}.DRDY_N") + 2.54)
    for x, rows, length, turn in (((d.x2 - HALF), {Y - 55.88: "CS_N", Y - 53.34: "SCLK", Y - 50.8: "DIN"}, -room, -1),
                                  ((d.x2 + HALF), {Y - 55.88: "DOUT", Y - 43.18: "DRDY_N"}, room, 1)):
        end = collect(s, {y: f"{d.bus}.{n}" for y, n in rows.items()}, x, length, Y - 63.5, turn)
        bus_label(s, name, d.bus_type, *end, "bidirectional", turn)


def control(d: "Ads1299", s: Sheet) -> None:
    """START, RESET and PWDN leave as one bus; the clock, if any, has a label of its own."""
    x = d.x2 - HALF
    rows = {Y - 40.64 + 2.54 * i: f"{d.control_bus}.{n}" for i, n in enumerate(CONTROLS)}
    end = collect(s, rows, x, -max(12.7, width(f"{d.control_bus}.RESET_N") + 2.54), Y - 45.72, -1)
    bus_label(s, group(d.control_bus, "", list(CONTROLS)), d.control_type, *end, "input", -1)
    if d.clock == "internal":
        s.no_connect(x, Y - 25.4)
        return
    wire = max(7.62, width(d.clk_net) + 1.27) if d.control_type == "local" else 7.62
    s.wire((x - wire, Y - 25.4), (x, Y - 25.4))
    s.port(d.clk_net, d.control_type, x - wire, Y - 25.4, shape="input" if d.clock == "external" else "output")


def straps(d: "Ads1299", s: Sheet, r: int) -> int:
    daisy, sel, resv = Y - 48.26, Y - 15.24, Y - 10.16
    s.wire(((d.x2 - HALF), daisy), ((d.x2 - HALF) - 2.54, daisy))
    s.rail("GND", (d.x2 - HALF) - 2.54, daisy, 270)
    s.wire(((d.x2 - HALF), resv), ((d.x2 - HALF) - 2.54, resv), ((d.x2 - HALF) - 2.54, resv + 2.54))
    s.rail("GND", (d.x2 - HALF) - 2.54, resv + 2.54)
    pin = d.x2 - HALF
    x = pin - 10.16                     # centre of the resistor, which lies flat
    s.wire((x + 2.54, sel), (pin, sel))
    s.small_net(f"U{d.ref_u}_CLKSEL", x + 3.175, sel)
    s.resistor_flat(d.r_pull, r, x, sel)
    s.wire((x - 3.81, sel), (x - 2.54, sel))
    if d.clock == "external":
        s.rail("GND", x - 3.81, sel, 270)
    else:
        s.rail(d.dvdd_net, x - 3.81, sel, 90)
    return r + 1


def gpio(d: "Ads1299", s: Sheet, r: int) -> None:
    """GPIO1..4 leave as a bus, or each gets a pull-down."""
    pin = d.x2 + HALF
    rows = {Y - 35.56 + 2.54 * i: i + 1 for i in range(4)}
    if d.gpio_bus:
        length = max(10.16, width(f"{d.gpio_bus}4") + 2.54)
        end = collect(s, {y: f"{d.gpio_bus}{n}" for y, n in rows.items()}, pin, length, Y - 40.64)
        bus_label(s, f"{d.gpio_bus}[1..4]", d.control_type, *end, "bidirectional")
        return
    pitch = 1.27 * (3 + len(f"R{r + 3}"))      # room for the designator beside each resistor
    for y, n in rows.items():
        x = pin + 7.62 + pitch * (4 - n)
        s.small_net(f"U{d.ref_u}_GPIO{n}", pin + 0.635, y)
        s.wire((pin, y), (x, y))
        s.resistor(d.r_pull, r + n - 1, x, y, Y - 22.86, Y - 19.05)
        s.rail("GND", x, Y - 19.05)


def supplies(d: "Ads1299", s: Sheet, c: int) -> None:
    for x in (d.x2 - 2.54, d.x2, d.x2 + 2.54):
        s.wire((x, Y), (x, Y + 2.54))
    s.wire((d.x2 - 2.54, Y + 2.54), (d.x2, Y + 2.54))
    s.wire((d.x2, Y + 2.54), (d.x2 + 2.54, Y + 2.54))
    s.junction(d.x2, Y + 2.54)
    s.wire((d.x2, Y + 2.54), (d.x2, Y + 5.08))
    s.rail("GND", d.x2, Y + 5.08)
    bus = T - 15.24
    supply_bank(s, d.dvdd_net, [(c + i, part) for i, part in enumerate(d.c_dvdd)], d.x2 - 10.16, d.x2 - 2.54, bus)
    split = T - 2.54                    # the second pin joins just above the chip
    s.wire((d.x2 - 2.54, bus), (d.x2 - 2.54, split))
    s.wire((d.x2 - 2.54, split), (d.x2 - 2.54, T))
    s.wire((d.x2 - 2.54, split), (d.x2, split), (d.x2, T))
    s.junction(d.x2 - 2.54, split)


def notes(d: "Ads1299", s: Sheet) -> None:
    lines = [f"Software: {t}" for t in d.settings()]
    lines.append("Layout: a 100 nF at every supply pin; star connect AVDD1 and AVSS1 (pins 54, 53).")
    lines.append(f"Chips that sample together share {d.control_bus}.START and one clock.")
    for i, line in enumerate(lines):
        s.note(line, d.x2 - 33.02, Y + 17.78 + 2.54 * i, 1.27)


def draw(d: "Ads1299", s: Sheet) -> None:
    r, c = d.next_refs
    buses = width(f"{d.control_bus}.RESET_N") + width(group(d.control_bus, "", list(CONTROLS))) + 12.7
    straps_room = max(27.94, width(d.clk_net) + 17.78, buses) + 12.7    # past whatever the analog unit reaches
    d.x2 = max(297.18, 1.27 * math.ceil((d.right + HALF + straps_room) / 1.27))
    place(d, s)
    spi(d, s)
    control(d, s)
    r = straps(d, s, r)
    gpio(d, s, r)
    supplies(d, s, c)
    notes(d, s)
    s.xs.append(d.x2 + HALF + 60.96)
    s.ys.append(Y + 45.72)
