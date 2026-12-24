"""The layout of a filter: one wire from the input to the output, everything to GND hangs below it."""
import math
from itertools import pairwise
from typing import TYPE_CHECKING

from .parts import Bead, Choke, Stage

from kicad_blocks import Cap, Part, Resistor, Sheet, Text
from kicad_blocks.banks import CAP_PITCH
from kicad_blocks.sheet import LEFT as FROM_LEFT
from kicad_blocks.sheet import value_only

if TYPE_CHECKING:
    from filter_gen import RailFilter

LEFT, ROW = 27.94, 50.8                 # input column, the wire
HEIGHTS, BANK = (3.81, 7.62), 12.7      # capacitors and GND wire, below the wire
RD, NODE, CD, DEEP = 5.08, 8.89, 12.7, 17.78    # the same with a damping branch
OWN_GND = 5                             # more capacitors side by side share one GND symbol
FLAT = 10.16                            # length of a resistor in the wire


def grid(mm: float) -> float:
    return 1.27 * math.ceil(mm / 1.27 - 1e-6)


def small(name: str) -> float:
    """Length of a wire that holds a 25 mil net name."""
    return grid(0.62 * len(name) + 1.27)


def width(c: Cap) -> float:
    """Of a capacitor's column. Polarized ones show their part number."""
    return CAP_PITCH if c.esr is None else max(CAP_PITCH, grid(0.62 * len(c.mpn) + 1.9))


class Pen:
    """The next free designators."""

    def __init__(self, d: "RailFilter") -> None:
        self.c, self.r, self.coil, self.bead = d.ref_c, d.ref_r, d.ref_l, d.ref_fb

    def resistor(self) -> int:
        self.r += 1
        return self.r - 1

    def caps(self, n: int) -> int:
        self.c += n
        return self.c - n


def draw(d: "RailFilter", s: Sheet) -> None:
    pen, x = Pen(d), LEFT
    s.gnd = ROW + (DEEP if any(stage.rd for stage in d.chain) else BANK)        # one line for all
    s.wire((x, ROW - 2.54), (x, ROW))
    s.rail(d.in_rail, x, ROW - 2.54)
    if d.cin:
        x, free = shunt(s, pen, tuple(d.cin), None, (), "", x, d.gnd_in_net if d.choke else "GND")
        first = d.chain[0]
        wires_below = d.choke or not first.r and (first.rp or first.cn)
        start = free if d.cin[-1].esr is not None or wires_below else x + 2.54      # clear of the capacitor's text
        s.wire((x, ROW), (start, ROW))
        x = start
    if d.choke:
        x = choke(d, s, d.choke, x)
    for i, stage in enumerate(d.chain, 1):
        end = i == len(d.chain)
        x = series(d, s, pen, stage, i, x)
        x, free = shunt(s, pen, stage.caps, stage.rd, stage.cd, d.inner_net(f"D{i}"), x)
        if end:
            apart = LEFT + grid(0.6 * (len(d.in_rail) + len(d.out_rail)) + 1.27)    # room for both names
            if x < apart:
                s.wire((x, ROW), (apart, ROW))
                x = apart
            free = max(free, x + 2.54)
            s.wire((x, ROW), (x, ROW - 2.54))
            s.rail(d.out_rail, x, ROW - 2.54)
            s.note("\n".join(d.notes), free, ROW + 2.54 + 1.05 * len(d.notes))
            s.xs.append(free + 40)
        else:
            name = d.inner_net(f"M{i}")
            s.small_net(name, x + 0.635, ROW)
            start = max(x + small(name), free - 2.54)
            s.wire((x, ROW), (start, ROW))
            x = start
    s.ys.append(ROW + DEEP + 10)


def choke(d: "RailFilter", s: Sheet, c: Choke, x: float) -> float:
    """The supply through one winding, its return through the other. Behind it the ground is GND."""
    middle, low = x + (10.16 if x == LEFT else 7.62), ROW + 5.08       # clear of the rail's arrow at the input
    s.wire((x, ROW), (middle - 5.08, ROW))
    # The text stays above the pin numbers.
    s.part(c, f"FL{d.ref_fl}", middle, ROW + 2.54, 0,
           {"Reference": Text(middle, ROW - 5.5, 1), "Spec": Text(middle, ROW - 4), "Value": Text(middle, ROW - 2.95)})
    for pin, side, net in ((middle - 5.08, x, d.gnd_in_net), (middle + 5.08, middle + 7.62, "GND")):
        s.wire((pin, low), (side, low), (side, s.gnd))
        s.rail(net, side, s.gnd)
    name, out = d.inner_net("CM"), middle + 5.08
    s.small_net(name, out + 0.635, ROW)
    end = max(out + small(name), middle + 12.7)
    s.wire((out, ROW), (end, ROW))
    return end


def series(d: "RailFilter", s: Sheet, pen: Pen, stage: Stage, number: int, x: float) -> float:
    """The parts in the wire. Returns the x of the first capacitor."""
    if stage.r:
        s.wire((x, ROW), (x + FLAT / 2 - 2.54, ROW))
        s.resistor_flat(stage.r, pen.resistor(), x + FLAT / 2, ROW)
        x += FLAT / 2 + 2.54
        end = x + (small(d.inner_net(f"S{number}")) if stage.coil else FLAT / 2 - 2.54)
        s.wire((x, ROW), (end, ROW))
        if stage.coil:
            s.small_net(d.inner_net(f"S{number}"), x + 0.635, ROW)
        x = end
    return across(d, s, pen, stage, number, x) if stage.coil else x


def across(d: "RailFilter", s: Sheet, pen: Pen, stage: Stage, number: int, x: float) -> float:
    """The coil in the wire, and below it what is in parallel with it."""
    assert stage.coil
    pair = stage.lp or stage.cn
    half = grid((small(d.inner_net(f"P{number}")) + 20.32) / 2 + (1.27 if stage.lp else 0)) if pair else 5.08       # from the middle to the junctions
    middle = x + half + (2.54 if x == LEFT else 0)      # clear of the rail's arrow at the input
    a, b = middle - half, middle + half
    s.wire((x, ROW), (a, ROW), (middle - 2.54, ROW))
    inductor(s, pen, stage.coil, middle, ROW)
    s.wire((middle + 2.54, ROW), (b, ROW), (b + 2.54, ROW))
    low = ROW
    if stage.rp:
        low += 7.62 if stage.lp else 5.08
        if stage.lp:
            half_row(s, pen, stage.rp, d.inner_net(f"P{number}"), a, b - 1.27, low)
            inductor(s, pen, stage.lp, b - 6.35, low)
        else:
            s.resistor_flat(stage.rp, pen.resistor(), middle, low)
        beside(s, a, b, low, middle - 2.54 if not stage.lp else a + 2.54, middle + 2.54 if not stage.lp else b - 3.81)
    if stage.cn and stage.rn:
        low += 6.35
        half_row(s, pen, stage.rn, d.inner_net(f"N{number}"), a, b, low)
        s.part(stage.cn, f"C{pen.caps(1)}", b - 5.08, low, 180,
               {"Reference": Text(b - 5.08, low - 2.6, 1), "Capacitance": Text(b - 5.08, low + 2.9), "Voltage": Text(b - 5.08, low + 3.95),
                "Dielectric": Text(b - 5.08, low + 5)})
        beside(s, a, b, low, a + 2.54, b - 2.54)
    return b + 2.54


def half_row(s: Sheet, pen: Pen, r: Resistor, node: str, a: float, b: float, y: float) -> None:
    """A resistor at the left of a row across the coil, and the net to the part at its right."""
    s.resistor_flat(r, pen.resistor(), a + 5.08, y)
    s.wire((a + 7.62, y), (b - 7.62, y))
    s.small_net(node, a + 8.255, y)


def beside(s: Sheet, a: float, b: float, y: float, left: float, right: float) -> None:
    """From the wire at a and b down to a row of parts whose outer pins are at `left` and `right`."""
    for side, pin in ((a, left), (b, right)):
        s.junction(side, ROW)
        s.wire((side, ROW), (side, y), (pin, y))


def inductor(s: Sheet, pen: Pen, p: Part, x: float, y: float) -> None:
    if isinstance(p, Bead):
        ref, pen.bead = f"FB{pen.bead}", pen.bead + 1
    else:
        ref, pen.coil = f"L{pen.coil}", pen.coil + 1
    top = y - (2.6 if isinstance(p, Bead) else 1.9)
    s.part(p, ref, x, y, 0, {"Reference": Text(x, top - 2.6, 1), "Spec": Text(x, top - 1.1), "Value": Text(x, top)})


def shunt(s: Sheet, pen: Pen, caps: tuple[Cap, ...], rd: Resistor | None, cd: tuple[Cap, ...], node: str,
          x: float, net: str = "GND") -> tuple[float, float]:
    """Capacitors from the wire to GND, then the damping branch. Returns the x of the last column on the wire,
    and the first x to the right of everything."""
    gnd = s.gnd
    columns: list[float] = []
    free = x
    ref = pen.caps(len(caps))
    for i, c in enumerate(caps):
        if i:
            s.wire((columns[-1], ROW), (free, ROW))
        columns.append(free)
        free += width(c) if net == "GND" else max(grid(1.12 * len(net) + 0.9), width(c))     # room for its name
        middle = ROW + HEIGHTS[i % 2]
        s.junction(columns[-1], ROW)
        s.wire((columns[-1], ROW), (columns[-1], middle - 2.54))
        s.cap(c, ref + i, columns[-1], middle, tight=True)
        s.wire((columns[-1], middle + 2.54), (columns[-1], gnd))
    last = columns[-1]
    if rd:
        s.wire((last, ROW), (free, ROW))
        last = free
        free = damping_branch(s, pen, rd, cd, node, last, columns)
    ground(s, columns, gnd, net)
    return last, free


def damping_branch(s: Sheet, pen: Pen, rd: Resistor, cd: tuple[Cap, ...], node: str, x: float, columns: list[float]) -> float:
    """The resistor, then its capacitors side by side below it. Adds them to `columns`."""
    s.junction(x, ROW)
    s.wire((x, ROW), (x, ROW + RD - 2.54))
    s.part(value_only(rd), f"R{pen.resistor()}", x, ROW + RD, 270,
           {"Reference": Text(x + 1.4, ROW + RD - 0.7, 1, FROM_LEFT), "Spec": Text(x + 1.4, ROW + RD + 0.9, justify=FROM_LEFT)})
    s.wire((x, ROW + RD + 2.54), (x, ROW + NODE))
    ref, column = pen.caps(len(cd)), x
    for i, c in enumerate(cd):
        if i:
            s.wire((columns[-1], ROW + NODE), (column, ROW + NODE))
        s.junction(column, ROW + NODE)
        columns.append(column)
        s.wire((column, ROW + NODE), (column, ROW + CD - 2.54))
        s.cap(c, ref + i, column, ROW + CD, tight=True)
        s.wire((column, ROW + CD + 2.54), (column, ROW + DEEP))
        column += width(c)
    end = columns[-1] + 1.27
    s.wire((columns[-1], ROW + NODE), (end, ROW + NODE))        # holds the net name
    s.small_net(node, end, ROW + NODE)
    return max(column, end + small(node))


def ground(s: Sheet, columns: list[float], y: float, net: str) -> None:
    """A symbol for each capacitor, or one for all when there are more than OWN_GND."""
    if len(columns) <= OWN_GND:
        for x in columns:
            s.rail(net, x, y)
        return
    for a, b in pairwise(columns):
        s.wire((a, y), (b, y))
    for x in columns[:-1]:
        s.junction(x, y)
    s.wire((columns[0], y), (columns[0], y + 1.27))
    s.rail(net, columns[0], y + 1.27)
