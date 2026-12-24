"""Which pins and labels a schematic connects. A small reader of wires, pins, labels and power
symbols, enough for the blocks made here."""
import math
from typing import Any

from kicad_blocks.sexpr import parse
from kicad_blocks.symbols import library_pins

Point = tuple[float, float]
LABELS = ("label", "global_label", "hierarchical_label")


def point(at: Any) -> Point:
    return round(float(at[1]), 3), round(float(at[2]), 3)


def nets(text: str) -> dict[str, set[str]]:
    """Net name -> pins as "R17.1". Power symbols and labels give the names."""
    items: Any = parse(text)
    library = {str(s[1]): library_pins(s) for s in next(i for i in items if i[0] == "lib_symbols")[1:]}
    parent: dict[Point, Point] = {}

    def root(p: Point) -> Point:
        while parent.setdefault(p, p) != p:
            p = parent[p]
        return p

    def join(a: Point, b: Point) -> None:
        parent[root(a)] = root(b)

    names: list[tuple[str, Point]] = []
    pins: list[tuple[str, Point]] = []
    wires: list[tuple[Point, Point]] = []
    for item in items:
        if item[0] == "wire":
            a, b = (point(p) for p in item[1][1:])
            join(a, b)
            wires.append((a, b))
        elif item[0] in LABELS:
            where = next(c for c in item if isinstance(c, list) and c[0] == "at")
            names.append((str(item[1]), point(where)))
        elif item[0] == "symbol":
            (x, y), turn = point(item[2]), math.radians(float(item[2][3]))
            ref = next(str(c[2]) for c in item if c[0] == "property" and str(c[1]) == "Reference")
            unit = next((int(c[1]) for c in item if isinstance(c, list) and c[0] == "unit"), 1)
            for pin in (p for p in library[str(item[1][1])] if p.unit in (0, unit)):
                at = (round(x + pin.x * math.cos(turn) - pin.y * math.sin(turn), 3),
                      round(y - pin.x * math.sin(turn) - pin.y * math.cos(turn), 3))
                if ref.startswith("#"):
                    names.append((str(item[1][1]).split(":")[1], at))
                else:
                    pins.append((f"{ref}.{pin.number}", at))
    for _, (x, y) in names:                 # a label may sit in the middle of a wire
        for (ax, ay), (bx, by) in wires:
            if ax == bx == x and min(ay, by) <= y <= max(ay, by) or ay == by == y and min(ax, bx) <= x <= max(ax, bx):
                join((x, y), (ax, ay))
    by_name: dict[str, Point] = {}
    for name, at in names:                  # the same name joins what is apart
        join(at, by_name.setdefault(name, at))
    found: dict[str, set[str]] = {}
    named = {root(at): name for name, at in names}
    for pin_name, at in pins:
        if root(at) in named:
            found.setdefault(named[root(at)], set()).add(pin_name)
    return found
