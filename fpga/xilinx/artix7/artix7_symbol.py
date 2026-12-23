"""Rearranges KiCad's FPGA symbol: every bank gets a unit of its own, and so do the supply pins.

In order: the I/O banks, the transceiver quads, configuration (bank 0), and the supply unit last.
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
    banks: dict[int, int]           # bank or quad -> unit


def head(node: Node) -> str:
    return str(node[0]) if isinstance(node, list) else ""


def bank_of(name: str) -> int | None:
    """The bank or transceiver quad of a pin, 0 for configuration, None for a supply pin."""
    m = re.fullmatch(r"(?!VCC|GND|MGTAV).+_(\d+)", name)
    return int(m[1]) if m else None


def site(p: LibraryPin) -> tuple[str, int, str]:
    """Sorts the pins of a bank: IO_0, L1P, L1N, ... L24N, IO_25. P comes before N."""
    m = re.match(r"(IO_L?|MGT[A-Z]*?|[A-Z_]+?)(\d*)([PN]?)(\d*)_", p.name)
    if not m or not m[1].startswith(("IO", "MGT")):
        return p.name, 0, ""
    return m[1].rstrip("L"), int(m[2] or m[4] or 0), {"P": "0", "N": "1"}.get(m[3], "")


def split(stock: list[Node], name: str, is_supply: Callable[[str], bool], rows: dict[str, float],
          layouts: Mapping[int, Places] | None = None) -> Split:
    """`rows` gives the y of every supply pin name on the supply unit, measured down from the first.
    `layouts` places the pins of a bank; the others are in order of their names."""
    pins = library_pins(stock)
    old, new = (n.split(":")[1] + "_" for n in (str(stock[1]), name))
    of_bank: dict[int, list[LibraryPin]] = {}
    for p in pins:
        if not is_supply(p.name):
            bank = bank_of(p.name)
            assert bank is not None, p
            of_bank.setdefault(bank, []).append(p)
    order = sorted(of_bank, key=lambda b: (b == 0, not of_bank[b][0].name.startswith("IO_"), b))
    banks = {b: i for i, b in enumerate(order, 1)}
    out: list[Node] = ["symbol", Q(name)]
    for item in stock[2:]:
        if isinstance(item, list) and head(item) == "symbol":
            if str(item[1]).startswith(old + "0_"):         # shapes shared by all units
                out.append(["symbol", Q(new + str(item[1])[len(old):]), *item[2:]])
        elif head(item) != "embedded_fonts":
            out.append(item)
    for bank, unit in banks.items():
        own = sorted(of_bank[bank], key=site)
        out.append(bank_unit(f"{new}{unit}_1", own, (layouts or {}).get(bank) or in_order(own)))
    last = len(banks) + 1
    out += [supply_unit(f"{new}{last}_1", [p for p in pins if is_supply(p.name)], rows), ["embedded_fonts", "no"]]
    return Split(out, library_pins(out), list(range(1, last + 1)), banks)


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
        kind = "bidirectional" if p.name.startswith("IO_") and "VREF" not in p.name else "passive"
        out.append(pin_node(Pin(kind, at, length, p.name, p.number)))
    return out


def supply_unit(name: str, pins: list[LibraryPin], rows: dict[str, float]) -> Node:
    out: list[Node] = ["symbol", Q(name), ["rectangle", ["start", -HALF, 5.08],
                                           ["end", HALF, -max(rows.values()) - 5.08],
                                           *style(0.254, "background")]]
    for label, y in rows.items():
        for i, p in enumerate(q for q in pins if q.name == label):
            out.append(pin_node(Pin("passive" if i else "power_in", (HALF + PIN, -y, 180), PIN,
                                    label, p.number, hidden=i > 0)))
    return out
