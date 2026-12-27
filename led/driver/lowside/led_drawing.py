"""Draws the LED matrix: one block per dual MOSFET, a gate bus per column of blocks, joined on top.

In a block, transistor A sits in the corner between the drain and the gate of transistor B.
"""
from dataclasses import dataclass
from typing import Any, cast

from kicad_blocks import LEFT, Part, Resistor, Sheet, Text, gigalib_symbol, library_pins
from kicad_blocks.sheet import RIGHT, name_width

TOP, ROW = 38.1, 54.61          # first rail symbol, block pitch downwards


@dataclass(frozen=True)
class Led:
    """One transistor of a dual and what hangs on it. `led` is None for the unused half."""
    led: str | None             # symbol "Wurth_LED:..."
    led_fields: dict[str, str]
    ref_d: int
    r: Resistor | None
    ref_r: int
    ref_q: int
    unit: int                   # which transistor of the dual: 1 or 2
    net: str                    # gate signal
    pulldown: Resistor | None
    ref_pd: int
    series: Resistor
    ref_rg: int


@dataclass(frozen=True)
class Geometry:
    """Horizontal positions, which follow from the length of the signal names."""
    label: float                # longest signal name
    extra: float = 0            # more room for two-digit designators

    @property
    def x0(self) -> float:
        """The first bus. Its label stands to the left."""
        return max(40.64, 1.27 * round((self.label + 25.4) / 1.27))

    @property
    def pulldown(self) -> tuple[float, float]:
        """From the bus to the pull-downs of A and B."""
        first = 2.54 + self.label
        return first, first + 6.35 + self.extra

    @property
    def gate(self) -> float:
        """From the bus to the middle of the gate resistors."""
        return self.pulldown[1] + 6.35 + self.extra

    @property
    def fet(self) -> float:
        """From the bus to transistor B."""
        return self.gate + 24.13

    @property
    def width(self) -> float:
        return self.fet + 17.78


def geometry(name: str, last_pulldown: int) -> Geometry:
    return Geometry(name_width(name), 1.27 * (len(str(last_pulldown)) - 1))


def half(s: Sheet, c: Led, g: Geometry, fet: Part, rail: str, bus: float, top: float) -> None:
    """Rail, resistor, LED, transistor, and the gate with its resistor and pull-down."""
    a = c.unit == 1
    ya, yb, gnd = top + 27.94, top + 34.29, top + 41.91
    xm, ym = (bus + g.fet - 8.89, ya) if a else (bus + g.fet, yb)
    x, name = xm + 2.54, f"Q{c.ref_q}{'A' if a else 'B'}"
    mosfet = fet.symbol
    s.parts.add(mosfet)
    pins = [p.number for p in library_pins(cast(list[Any], gigalib_symbol(mosfet))) if p.unit == c.unit]
    texts = {"Reference": Text(xm + 5.08, ym - 1.27, 1.27, LEFT)}
    if not a:
        texts["Value"] = Text(xm + 5.08, ym + 1.27, 0.635, LEFT)
    s.symbol(mosfet, xm, ym, f"Q{c.ref_q}", pins, {"Value": fet.mpn, **fet.fields}, texts, unit=c.unit)
    if c.led is None or c.r is None:            # spare transistor: gate and source to GND
        s.no_connect(x, ym - 5.08)
        low = ym + 5.08
        s.wire((xm - 5.08, ym), (xm - 7.62, ym), (xm - 7.62, low), (x, low), (x, gnd))
        s.junction(x, low)
        s.rail("GND", x, gnd)
        return
    s.rail(rail, x, top)
    s.resistor(c.r, c.ref_r, x, top, top + 5.08, top + 12.7, text_left=a)
    s.upright(f"D{c.ref_d}_A", x, top + 12.7)
    dx, side = (-3.81, LEFT) if a else (2.54, RIGHT)     # turning the LED by 90 swaps the two
    s.parts.add(c.led)
    s.symbol(c.led, x, top + 15.24, f"D{c.ref_d}", "12", c.led_fields,
             {"Reference": Text(x + dx, top + 13.97, 1.27, side),
              "Colour": Text(x + dx, top + 16.51, 0.635, side)}, rot=90)
    s.wire((x, top + 17.78), (x, ym - 5.08))
    s.upright(f"D{c.ref_d}_K", x, ya - 5.08)        # level on A and B
    s.wire((x, ym + 5.08), (x, gnd))
    s.rail("GND", x, gnd)
    start, xr = bus + 2.54, bus + g.gate
    s.label(c.net, start, ym)
    s.bus_entry(start, ym, -2.54, -2.54)
    if c.pulldown:
        xp = bus + g.pulldown[0 if a else 1]
        s.wire((start, ym), (xp, ym), (xr - 2.54, ym))
        s.junction(xp, ym)
        s.resistor(c.pulldown, c.ref_pd, xp, ym, yb + 3.81, gnd)
        s.rail("GND", xp, gnd)
    else:
        s.wire((start, ym), (xr - 2.54, ym))
    s.resistor_flat(c.series, c.ref_rg, xr, ym)
    s.wire((xr + 2.54, ym), (xm - 5.08, ym))
    s.small_net(f"{name}_G", xr + 2.794, ym)


def buses(s: Sheet, g: Geometry, lowest: dict[int, int], label: str, kind: str) -> None:
    """A vertical bus left of each column, down to its lowest signal, all joined on top."""
    top, bend = TOP - 10.16, 2.54
    xs = [g.x0 + g.width * col for col in sorted(lowest)]
    for x, col in zip(xs, sorted(lowest)):      # up, then 45 degrees towards the label
        s.bus_wire((x, TOP + ROW * lowest[col] + 34.29 - 2.54), (x, top + bend), (x - bend, top))
    stops = [g.x0 - 5.08, *(x - bend for x in xs)]
    for a, b in zip(stops, stops[1:]):
        s.bus_wire((a, top), (b, top))
    for x in stops[1:-1]:
        s.junction(x, top)
    if kind == "local":
        s.label(label, stops[0] + 1.27, top, end=True)      # ends before the first junction
    else:
        s.port(label, kind, stops[0], top, shape="input")
