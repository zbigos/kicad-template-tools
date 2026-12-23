"""Decoupling capacitors in a row above their chip."""
from collections.abc import Sequence
from itertools import pairwise

from .parts import Cap
from .sheet import Sheet

CAP_PITCH, STAGGER = 5.08, 5.08


def decoupling_row(s: Sheet, rail: str, caps: Sequence[Cap], ref: int, x: float, gnd: float) -> None:
    """Centred on x, with the GND wire at y = gnd. The rail is on the last capacitor, GND on the first."""
    span = CAP_PITCH * (len(caps) - 1)
    left = x - round(span / 2 / 1.27) * 1.27
    xs = [left + CAP_PITCH * i for i in range(len(caps))]
    bus = gnd - 8.89 - STAGGER
    ladder(s, caps, ref, xs, bus, [bus + 3.81, bus + 3.81 + STAGGER], gnd)
    if len(xs) > 1:
        s.junction(xs[-1], bus)
        s.junction(xs[0], gnd)
    s.wire((xs[-1], bus), (xs[-1], bus - 2.54))
    s.rail(rail, xs[-1], bus - 2.54)
    s.wire((xs[0], gnd), (xs[0], gnd + 2.54))
    s.rail("GND", xs[0], gnd + 2.54)
    s.xs.append(xs[-1] + 7.62)


def ladder(s: Sheet, caps: Sequence[Cap], ref: int, xs: Sequence[float], top: float, heights: Sequence[float],
           gnd: float) -> None:
    """Capacitors between a supply wire and a GND wire. The caller does the junctions at both ends."""
    for (a, b), y in ((pair, y) for y in (top, gnd) for pair in pairwise(xs)):
        s.wire((a, y), (b, y))
    for i, (c, x) in enumerate(zip(caps, xs)):
        middle = heights[i % len(heights)]
        s.wire((x, top), (x, middle - 2.54))
        s.cap(c, ref + i, x, middle, tight=True)
        s.wire((x, middle + 2.54), (x, gnd))
        if 0 < i < len(xs) - 1:
            s.junction(x, top)
            s.junction(x, gnd)
