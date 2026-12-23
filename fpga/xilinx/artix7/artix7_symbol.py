"""Rearranges KiCad's FPGA symbol: every I/O bank gets a unit of its own, and so do the supply pins.

In order: the I/O banks, KiCad's transceiver and configuration units, and the supply unit last.
On the supply unit, balls with the same name are stacked into one pin: the first is shown, the
others are hidden under it.
"""
import math
import re
from collections.abc import Callable, Mapping
from typing import NamedTuple

from kicad_blocks import LibraryPin, Node, Pin, Q, library_pins, style
from kicad_blocks.symbols import pin_node

HALF = 12.7             # half the width of the supply unit
PIN = 5.08              # length of its pins
ROW = 2.54

Places = dict[str, tuple[int, int]]     # ball -> side (-1 left, 1 right), row down from the first


class Split(NamedTuple):
    symbol: list[Node]
    pins: list[LibraryPin]
    units: list[int]                # in order; the last one is the supply unit
    banks: dict[int, int]           # bank, quad or 0 for configuration -> unit


def head(node: Node) -> str:
    return str(node[0]) if isinstance(node, list) else ""


def bank_of(name: str) -> int | None:
    """The bank or transceiver quad of a pin, 0 for configuration, None for a supply pin."""
    m = re.fullmatch(r"(?!VCC|GND|MGTAV).+_(\d+)", name)
    return int(m[1]) if m else None


def site(p: LibraryPin) -> tuple[int, str]:
    """Sorts the pins of a bank: IO_0, L1P, L1N, ... L24N, IO_25. P comes before N."""
    m = re.match(r"IO_L?(\d+)([PN]?)", p.name)
    assert m
    return int(m[1]), {"P": "0", "N": "1"}.get(m[2], "")


def split(stock: list[Node], name: str, is_supply: Callable[[str], bool], rows: dict[str, float],
          layouts: Mapping[int, Places] | None = None) -> Split:
    """`rows` gives the y of every supply pin name on the supply unit, measured down from the first.
    `layouts` places the pins of a bank; the others are in order of their names."""
    pins = library_pins(stock)
    supply = [p for p in pins if is_supply(p.name)]
    banks = sorted({b for p in pins if p.name.startswith("IO_") and (b := bank_of(p.name)) is not None})
    rref = {p.number: p for p in pins if p.name.startswith("MGTRREF")}
    moved = {p.number for p in supply} | {p.number for p in pins if p.name.startswith("IO_")} | set(rref)
    old, new = (n.split(":")[1] + "_" for n in (str(stock[1]), name))
    out: list[Node] = ["symbol", Q(name)]
    units: list[Node] = []
    for i, b in enumerate(banks, 1):
        own = sorted((p for p in pins if bank_of(p.name) == b), key=site)
        units.append(bank_unit(f"{new}{i}_1", own, (layouts or {}).get(b) or in_order(own)))
    for item in stock[2:]:
        if not isinstance(item, list) or head(item) != "symbol":
            if head(item) != "embedded_fonts":
                out.append(item)
            continue
        number, style_no = map(int, str(item[1])[len(old):].split("_"))
        kept = [p for p in pins if p.unit == number and p.number not in moved]
        if number and not kept:
            continue                                        # all its pins are on other units now
        body = [c for c in item[2:] if head(c) != "pin" or number_of(c) not in moved]
        if number:
            body = [crop(c, max(p.y for p in kept) + 5.08) for c in body]
            body += [beside(p, kept) for p in rref.values() if quad(p, kept)]
        units.append(["symbol", Q(f"{new}{len(units) + 1 if number else 0}_{style_no}"), *body])
    last = len(units) + 1
    out += [*units, supply_unit(f"{new}{last}_1", supply, rows), ["embedded_fonts", "no"]]
    placed = library_pins(out)
    return Split(out, placed, list(range(1, last + 1)),
                 {b: p.unit for p in placed if p.unit < last and (b := bank_of(p.name)) is not None})


# ---------------------------------------------------------------- I/O banks
def in_order(pins: list[LibraryPin]) -> Places:
    """The first half on the left, the rest on the right."""
    half = (len(pins) + 3) // 4 * 2                         # keeps the pairs together
    return {p.number: (-1, i) if i < half else (1, i - half) for i, p in enumerate(pins)}


def bank_pin(pins: list[LibraryPin]) -> float:
    """Length of a bank's pins: longer if a ball number such as AA11 has to fit."""
    return 2.54 if max(len(p.number) for p in pins) < 3 else 5.08


def bank_half(pins: list[LibraryPin], places: Places) -> float:
    """Half the width of a bank's body, so that the names on both sides fit."""
    longest = [max((len(p.name) for p in pins if places[p.number][0] == side), default=0) for side in (-1, 1)]
    return math.ceil((1.2 * sum(longest) + 5) / 2 / 2.54) * 2.54


def bank_unit(name: str, pins: list[LibraryPin], places: Places) -> Node:
    half, length = bank_half(pins, places), bank_pin(pins)
    bottom = max(row for _, row in places.values()) + 1
    out: list[Node] = ["symbol", Q(name), ["rectangle", ["start", -half, ROW], ["end", half, -ROW * bottom],
                                           *style(0.254, "background")]]
    for p in pins:
        side, row = places[p.number]
        at = (side * (half + length), -ROW * row, 180 if side > 0 else 0)
        out.append(pin_node(Pin("passive" if "VREF" in p.name else "bidirectional", at, length, p.name, p.number)))
    return out


# ---------------------------------------------------------------- the rest
def quad(rref: LibraryPin, pins: list[LibraryPin]) -> list[LibraryPin]:
    """The pins of the same transceiver quad."""
    return [p for p in pins if p.name.startswith("MGT") and p.name.split("_")[-1] == rref.name.split("_")[-1]]


def beside(rref: LibraryPin, pins: list[LibraryPin]) -> Node:
    """MGTRREF, below its quad. In KiCad's symbol it is between the supply pins."""
    lowest = min(quad(rref, pins), key=lambda p: p.y)
    return pin_node(Pin("passive", (lowest.x, lowest.y - ROW, lowest.angle), 6.35, rref.name, rref.number))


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
