"""The layout: the connector in the middle, and every pin wired straight out to its parts.

This module places the connector, its grounds and its shield or mounting pin. conn_side.py draws
what hangs on the pins of one side."""
import math
from collections.abc import Iterator
from itertools import count
from typing import TYPE_CHECKING

import conn_symbols as symbols
from conn_plan import snap
from conn_side import Side, hanging
from kicad_blocks import Sheet, Text

if TYPE_CHECKING:
    from conn_gen import Conn

MARGIN, TOP = 17.78, 50.8           # left edge of the drawing, first pin row


def side_of(d: "Conn", pin: int) -> int:
    """-1 if the pin leaves to the left, 1 to the right. A single row is mirrored to the right."""
    if d.rows == 1:
        return 1
    return 1 if symbols.positions(d.rows, d.per_row, d.numbering)[pin - 1].right else -1


def draw(d: "Conn", s: Sheet) -> None:
    value = d.value or d.symbol_name().split(":")[1]
    half = snap(len(value) * 0.6 + 2.54)                    # of the text above the connector
    mirror = d.rows == 1
    middle = 0.0 if mirror else 1.27                        # of the body, from the symbol's origin
    pin_x = {-1: -5.08, 1: 5.08 if mirror else 7.62}        # from the origin
    cy = TOP + symbols.top_y(d.per_row)
    bottom = TOP + 2.54 * (d.per_row - 1)                   # the last pin row
    places = symbols.positions(d.rows, d.per_row, d.numbering)
    sides = [Side(d, out, [(p.number, TOP + 2.54 * p.row) for p in sorted(places, key=lambda p: p.row)
                           if side_of(d, p.number) == out], bottom)
             for out in ((1,) if mirror else (-1, 1))]
    for side in sides:
        side.plan(pin_x[side.out], middle + side.out * half)
    cx = snap(MARGIN + max([side.extent() for side in sides if side.out < 0], default=25.4))
    s.symbol(d.symbol_name(), cx, cy, f"J{d.ref_j}", [*(str(p.number) for p in places),
             *([] if d.shell == "none" else ["SH" if d.shell == "shield" else "MP"])],
             {"Value": value, "Footprint": d.footprint, "Datasheet": "", "Description": ""},
             {"Reference": Text(cx + middle, TOP - 8.89, 1.27), "Value": Text(cx + middle, TOP - 6.35, 1.27)},
             mirror=mirror)
    hang = max([bottom, *(n.y for side in sides for n in side.lanes)]) + 5.08
    line = hang + max([8.89, *(p.array.depth for side in sides for p in side.packages)])
    refs: dict[str, Iterator[int]] = {"d": count(d.ref_d), "fb": count(d.ref_fb), "r": count(d.ref_r), "c": count(d.ref_c)}
    for side in sides:
        side.draw(s, cx, hang, line, refs)
    low = line + 5.08
    shell(d, s, cx + middle, bottom, line)
    if any({"esd", "tvs"} & n.parts.keys() for n in d.nets.values()):
        s.note(f"ESD and TVS parts go next to J{d.ref_j}.", MARGIN, low + 12.7)
    s.ys.append(low + 15.24)


def shell(d: "Conn", s: Sheet, x: float, bottom: float, line: float) -> None:
    """The shield or mounting pin, unless it goes through the RC, which the right side draws."""
    if d.shell == "none" or d.shell_pin:
        return
    y = bottom + 5.08
    if d.shell_net == "nc":
        s.no_connect(x, y)
        return
    # GND lines up with the other GND symbols. Another net hangs lower, clear of their names.
    end = line + (0.0 if d.shell_net == "GND" else 7.62)
    s.wire((x, y), (x, end))
    hanging(s, d.shell_net, x, end)
    s.ys.append(math.ceil(end + 5.08))
