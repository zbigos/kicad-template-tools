"""Rearranges KiCad's FPGA symbol: all supply pins move to a unit of their own.

The other units keep their layout and lose only their supply pins. On the new unit, balls with
the same name are stacked into one pin: the first is shown, the others are hidden under it.
"""
from collections.abc import Callable
from typing import NamedTuple

from kicad_blocks import LibraryPin, Node, Pin, Q, library_pins, style
from kicad_blocks.symbols import pin_node

HALF = 12.7             # half the width of the supply unit
PIN = 5.08              # length of its pins


class Split(NamedTuple):
    symbol: list[Node]
    pins: list[LibraryPin]
    units: list[int]                # in order; the last one is the supply unit


def head(node: Node) -> str:
    return str(node[0]) if isinstance(node, list) else ""


def split(stock: list[Node], name: str, net_of: Callable[[str], str | None],
          rows: dict[str, float]) -> Split:
    """`rows` gives the y of every supply pin name on the new unit, measured down from the first."""
    pins = library_pins(stock)
    supply = [p for p in pins if net_of(p.name)]
    moved = {p.number for p in supply}
    old, new = (n.split(":")[1] + "_" for n in (str(stock[1]), name))
    out: list[Node] = ["symbol", Q(name)]
    units: list[int] = []
    for item in stock[2:]:
        if not isinstance(item, list) or head(item) != "symbol":
            if head(item) != "embedded_fonts":
                out.append(item)
            continue
        number, style_no = map(int, str(item[1])[len(old):].split("_"))
        kept = [p for p in pins if p.unit == number and p.number not in moved]
        if number and not kept:
            continue                                        # it had nothing but supply pins
        if number and number not in units:
            units.append(number)
        body = [c for c in item[2:] if head(c) != "pin" or number_of(c) not in moved]
        if number:
            body = [crop(c, max(p.y for p in kept) + 5.08) for c in body]
        out.append(["symbol", Q(f"{new}{units.index(number) + 1 if number else 0}_{style_no}"), *body])
    last = len(units) + 1
    out += [supply_unit(f"{new}{last}_1", supply, rows), ["embedded_fonts", "no"]]
    return Split(out, library_pins(out), list(range(1, last + 1)))


def number_of(pin: Node) -> str:
    assert isinstance(pin, list)
    return next(str(c[1]) for c in pin if isinstance(c, list) and head(c) == "number")


def crop(shape: Node, top: float) -> Node:
    """Lowers the top edge of a body to where the VCCO pins no longer are."""
    if not isinstance(shape, list) or head(shape) != "rectangle":
        return shape
    return [[c[0], c[1], min(float(str(c[2])), top)] if isinstance(c, list) and head(c) in ("start", "end")
            else c for c in shape]


def supply_unit(name: str, pins: list[LibraryPin], rows: dict[str, float]) -> Node:
    out: list[Node] = ["symbol", Q(name), ["rectangle", ["start", -HALF, 5.08],
                                           ["end", HALF, -max(rows.values()) - 5.08],
                                           *style(0.254, "background")]]
    for label, y in rows.items():
        for i, p in enumerate(q for q in pins if q.name == label):
            out.append(pin_node(Pin("passive" if i else "power_in", (HALF + PIN, -y, 180), PIN,
                                    label, p.number, hidden=i > 0)))
    return out
