"""The layout of the octal buffer. The signals run straight through; the pull-downs hang below their lines."""
import math
from itertools import pairwise
from typing import TYPE_CHECKING

from kicad_blocks import Sheet, Text
from kicad_blocks.banks import supply_bank
from kicad_blocks.sheet import LEFT, value_only
from kicad_blocks.signals import bus_label, collect, fan_in, width

if TYPE_CHECKING:
    from lvc244_gen import OctalBuffer

GRID = 2.54
HALF = 12.7                                 # from the middle of the symbol to the ends of its side pins
ROWS = (2, 3, 4, 5, 9, 10, 11, 12)          # 1A1 to 1A4, 2A1 to 2A4 and their outputs, in 2.54 mm
OE = (0, 7)
BOTTOM = 16 * GRID                          # ends of the pins below
STEP = 5.08                                 # between two pull-downs
FIRST = HALF + 7.62                         # from the middle of the symbol to the last pull-down
Y = 40.64


def grid(x: float) -> float:
    return round(math.ceil(round(x / 1.27, 4)) * 1.27, 4)


def draw(d: "OctalBuffer", s: Sheet) -> None:
    label = 1.27 * len(d.bus(d.in_bus)) + 12.7 if d.in_type != "local" else width(d.bus(d.in_bus)) + 5.08
    names = [f"{d.in_bus}.{n}" for n in d.nets if n]
    room = max(map(width, names))
    reach = FIRST + len(columns(d)) * STEP                  # from the middle to where the names of the inputs end
    if d.oe_signal:                                         # the bus passes the label of the enables
        beyond = 0.0 if d.oe_signal_type == "local" else 1.27 * len(d.oe_signal) + 5.08
        reach = max(reach, HALF + 2.54 + enable_wire(d) + beyond - room)
    x = grid(12.7 + label + room + 5.08 + reach)
    chip(d, s, x, Y)
    starts = inputs(d, s, x, Y)
    end = fan_in(s, starts, min(x - grid(reach), min(at for at, _ in starts.values()) - 2.54), Y - 2.54)
    bus_label(s, d.bus(d.in_bus), d.in_type, *end, "input", -1)
    rows = {Y + GRID * r: f"{d.out_bus}.{n}" for r, n in zip(ROWS, d.nets) if n}
    end = collect(s, rows, x + HALF, max(map(width, rows.values())) + 2.54, Y - 2.54)
    bus_label(s, d.bus(d.out_bus), d.out_type, *end, "output")
    s.note(f"{d.vin:g} V in, {d.vcc:g} V out.", x - FIRST, Y + BOTTOM + 17.78, 1.27)
    s.ys.append(Y + BOTTOM + 20.32)


def chip(d: "OctalBuffer", s: Sheet, x: float, y: float) -> None:
    """Everything but the signals."""
    s.symbol(d.chip.symbol, x, y, f"U{d.ref_u}", d.pins.values(), {"Value": d.part, **d.chip.fields},
             {"Reference": Text(x + 11.43, y - 6.35, 1.27, LEFT), "Value": Text(x + 11.43, y - 3.81, 1.27, LEFT)})
    vcc, bus = x + 5.08, y - 20.32
    supply_bank(s, d.rail, [(d.ref_c + k, c) for k, c in enumerate(d.c_vcc)], vcc - 7.62, vcc, bus)
    s.wire((vcc, bus), (vcc, y - 5.08))
    low = y + BOTTOM
    s.wire((x, low), (x, low + 2.54))
    if "PAD" in d.pins:
        s.wire((x + GRID, low), (x + GRID, low + 2.54), (x, low + 2.54))
        s.junction(x, low + 2.54)
    s.wire((x, low + 2.54), (x, low + 5.08))
    s.rail("GND", x, low + 5.08)
    enable(d, s, x - HALF, y)


def enable(d: "OctalBuffer", s: Sheet, x: float, y: float) -> None:
    """Both enables on one wire, left of the pins: down to GND, or on to a label."""
    at, (one, two) = x - 2.54, (y + GRID * r for r in OE)
    s.wire((x, one), (at, one), (at, two))
    s.wire((x, two), (at, two))
    if not d.oe_signal:
        s.junction(at, two)
        s.wire((at, two), (at, y + BOTTOM + 5.08))
        s.rail("GND", at, y + BOTTOM + 5.08)
        return
    s.junction(at, one)
    long = enable_wire(d)
    s.wire((at, one), (at - long, one))
    s.port(d.oe_signal, d.oe_signal_type, at - long, one)


def enable_wire(d: "OctalBuffer") -> float:
    """Length of the wire to the label of the enables."""
    return grid(max(7.62, width(d.oe_signal or "") + 1.27)) if d.oe_signal_type == "local" else 7.62


def columns(d: "OctalBuffer") -> list[int]:
    """The inputs with something below them, from right to left: a pull-down, or for a spare one a wire to GND."""
    return [k for k in range(8) if d.r_pull or not d.nets[k]]


def inputs(d: "OctalBuffer", s: Sheet, x: float, y: float) -> dict[float, tuple[float, str]]:
    """The lines with their pull-downs. Returns where each line starts, with its net."""
    gnd, below = y + BOTTOM + 5.08, columns(d)
    at = {k: x - FIRST - STEP * i for i, k in enumerate(below)}
    ref = d.ref_r
    starts: dict[float, tuple[float, str]] = {}
    for k in range(8):
        line, name = y + GRID * ROWS[k], d.nets[k]
        begin = at.get(k, x - HALF - 5.08)
        s.wire((begin, line), (x - HALF, line))
        if name:
            starts[line] = (begin, f"{d.in_bus}.{name}")
        if k not in at:
            continue
        if not name:
            s.wire((begin, line), (begin, gnd))
            continue
        assert d.r_pull
        s.junction(begin, line)
        s.wire((begin, line), (begin, gnd - 6.35))
        s.part(value_only(d.r_pull), f"R{ref}", begin, gnd - 3.81, 270,
               {"Reference": Text(begin + 0.6, gnd - 7.0, 1, LEFT), "Spec": Text(begin + 1.4, gnd - 3.81, justify=LEFT)})
        s.wire((begin, gnd - 1.27), (begin, gnd))
        ref += 1
    ground(s, sorted(at.values()), gnd)
    return starts


def ground(s: Sheet, xs: list[float], y: float) -> None:
    """Up to five have a GND symbol each, more share one."""
    if len(xs) <= 5:
        for x in xs:
            s.rail("GND", x, y)
        return
    for a, b in pairwise(xs):
        s.wire((a, y), (b, y))
    for x in xs[:-1]:
        s.junction(x, y)
    s.wire((xs[0], y), (xs[0], y + 2.54))
    s.rail("GND", xs[0], y + 2.54)
