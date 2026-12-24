"""Finds text, parts, flags and boxes that touch each other in a drawing.

    python tests/overlap.py                         every template, with random options
    python tests/overlap.py --only DiffClock        one of them (-n variants each, --seed)
    python tests/overlap.py <file.kicad_sch> ...    these schematics

It prints what touches, with options that show it, and exits with 1 if there is anything. The options it
tries are in fuzz.py. Text is measured with the widths of KiCad's
own font. Not seen: text inside a symbol, such as pin names, and wires that lie on top of each other."""
import argparse
import re
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any, NamedTuple

import helpers
from kicad_blocks.sexpr import parse
from kicad_blocks.symbols import library_pins

from fuzz import CHOICES, variants

# Width of " " to "~" in KiCad's stroke font, in 1/21 of the text size
WIDTHS = (16, 10, 16, 21, 20, 24, 26, 10, 14, 14, 16, 26, 10, 26, 10, 22, 20, 20, 20, 20, 20, 20, 20, 20, 20, 20, 10, 10,
          26, 26, 26, 18, 27, 18, 21, 21, 21, 19, 18, 21, 22, 10, 16, 21, 17, 24, 22, 22, 21, 22, 21, 20, 16, 22, 18,
          24, 20, 18, 20, 14, 14, 14, 12, 16, 8, 19, 19, 18, 19, 18, 12, 19, 19, 10, 10, 17, 11, 28, 19, 19, 19, 19,
          13, 17, 12, 19, 16, 22, 17, 16, 17, 14, 20, 14, 15)
LINE_PITCH = 1.62       # of a text with several lines
GAP = 0.05              # mm, less than this between two things counts as touching


class Box(NamedTuple):
    left: float
    top: float
    right: float
    bottom: float

    def touches(self, other: "Box", gap: float = GAP) -> bool:
        return (self.left - gap < other.right and other.left - gap < self.right
                and self.top - gap < other.bottom and other.top - gap < self.bottom)


class Item(NamedTuple):
    kind: str           # text, wire, junction, part, pin, flag, frame or title
    name: str
    box: Box


def around(points: list[tuple[float, float]]) -> Box:
    xs, ys = [x for x, _ in points], [y for _, y in points]
    return Box(min(xs), min(ys), max(xs), max(ys))


def child(node: Any, key: str) -> Any:
    return next((c for c in node if isinstance(c, list) and c[0] == key), None)


def xy(node: Any) -> tuple[float, float]:
    return float(node[1]), float(node[2])


def text_box(text: str, node: Any, lift: float = 0, turn: float = 0) -> Box:
    """The room a text takes. `lift` is what KiCad leaves between a label and its wire, `turn` the
    rotation of the symbol that a field belongs to."""
    (x, y), effects = xy(child(node, "at")), child(node, "effects")
    size = float(child(child(effects, "font"), "size")[1])
    justify = [str(j) for j in (child(effects, "justify") or [])[1:]]
    if turn in (90, 180):                           # KiCad turns the side with the symbol
        justify = [{"left": "right", "right": "left"}.get(j, j) for j in justify]
    lines = text.split("\n")
    w = max(sum(WIDTHS[ord(c) - 32] if " " <= c <= "~" else 21 for c in line) for line in lines) / 21 * size
    h = size * (1 + LINE_PITCH * (len(lines) - 1))
    left = 0 if "left" in justify else -w if "right" in justify else -w / 2
    top = -h - lift if "bottom" in justify else 0 if "top" in justify else -h / 2
    if (float(child(node, "at")[3]) + turn) % 180 == 90:                       # upright
        return Box(x + top, y - left - w, x + top + h, y - left)
    return Box(x + left, y + top, x + left + w, y + top + h)


def outline(node: Any) -> Iterator[tuple[float, float]]:
    """The points of a symbol's graphics."""
    if not isinstance(node, list) or node[0] in ("property", "pin", "text"):
        return
    if node[0] == "circle":
        (x, y), r = xy(child(node, "center")), float(child(node, "radius")[1])
        yield from ((x - r, y - r), (x + r, y + r))
    elif node[0] in ("xy", "start", "mid", "end"):
        yield xy(node)
    else:
        for c in node[1:]:
            yield from outline(c)


def symbol_items(node: Any, library: dict[str, Any]) -> Iterator[Item]:
    symbol = library[str(node[1][1])]
    turn, unit = float(child(node, "at")[3]), int(child(node, "unit")[1])
    ref = next(str(c[2]) for c in node if c[0] == "property" and c[1] == "Reference")
    units = [s for s in symbol if isinstance(s, list) and s[0] == "symbol" and int(str(s[1]).split("_")[-2]) in (0, unit)]
    points = [helpers.placed(node, *p) for s in units for p in outline(s)]
    if points:
        body = around(points)
        yield Item("part", ref, body)
        for pin in library_pins(symbol):
            if pin.unit in (0, unit) and not ref.startswith("#"):
                end = helpers.placed(node, pin.x, pin.y)
                yield Item("pin", ref, around([end, (min(max(end[0], body.left), body.right),
                                                     min(max(end[1], body.top), body.bottom))]))
    for field in (c for c in node if c[0] == "property" and c[2]):
        hidden = child(field, "hide") or child(child(field, "effects"), "hide")
        if not hidden or hidden[1] != "yes":
            box = text_box(str(field[2]), field, turn=turn)
            if (child(symbol, "power") or [""])[-1] == "local":            # KiCad's marker in front of the name
                box = box._replace(left=box.left - 1.9)
            yield Item("text", f"{ref} {field[1]} {field[2]}", box)


def read(schematic: str) -> list[Item]:
    """Everything visible on a sheet."""
    nodes: Any = parse(schematic)
    library = {str(s[1]): s for s in child(nodes, "lib_symbols")[1:]}
    items: list[Item] = []
    for node in nodes:
        kind = node[0] if isinstance(node, list) else ""
        if kind in ("wire", "bus"):
            (x1, y1), (x2, y2) = (xy(p) for p in node[1][1:])
            steps = 1 if x1 == x2 or y1 == y2 else 10                           # a slanted one in short pieces
            points = [(x1 + (x2 - x1) * i / steps, y1 + (y2 - y1) * i / steps) for i in range(steps + 1)]
            items += [Item("wire", "", around(points[i:i + 2])) for i in range(steps)]
        elif kind == "symbol":
            items += symbol_items(node, library)
        elif kind == "label":
            items.append(Item("text", str(node[1]), text_box(str(node[1]), node, lift=0.2)))
        elif kind == "text":
            items.append(Item("text", str(node[1]).split("\n")[0], text_box(str(node[1]), node)))
        elif kind in ("global_label", "hierarchical_label"):
            b, right = text_box(str(node[1]), node), float(child(node, "at")[3]) == 0
            items.append(Item("text", str(node[1]), Box(b.left + 0.1 if right else b.left - 2, b.top - 0.25,
                                                       b.right + 2 if right else b.right - 0.1, b.bottom + 0.25)))
        elif kind == "rectangle":
            b = around([xy(child(node, "start")), xy(child(node, "end"))])
            items += [Item("frame", "", edge) for edge in (b._replace(bottom=b.top), b._replace(top=b.bottom),
                                                           b._replace(right=b.left), b._replace(left=b.right))]
        elif kind == "sheet":
            (x, y), (w, h) = xy(child(node, "at")), xy(child(node, "size"))
            items += [Item("frame", "", Box(*edge)) for edge in ((x, y, x + w, y), (x, y + h, x + w, y + h), (x, y, x, y + h), (x + w, y, x + w, y + h))]
            for c in (c for c in node if c[0] in ("property", "pin")):
                b, name = text_box(str(c[2] if c[0] == "property" else c[1]), c), str(c[1])
                into = 0 if c[0] == "property" else 2 if "left" in child(child(c, "effects"), "justify") else -2
                items.append(Item("text", f"sheet {name}", b._replace(left=b.left + into, right=b.right + into)))
        elif kind == "text_box":
            (x, y), (w, h) = xy(child(node, "at")), xy(child(node, "size"))
            items.append(Item("title", str(node[1]), Box(x, y, x + w, y + h)))
        elif kind == "netclass_flag":
            x, y = xy(child(node, "at"))
            items.append(Item("flag", "", Box(x - 0.55, y - 1.85, x + 0.55, y)))
        elif kind == "junction":
            x, y = xy(child(node, "at"))
            items.append(Item("junction", "", Box(x - 0.45, y - 0.45, x + 0.45, y + 0.45)))
    return items


# These meet by design
FINE = [{"wire"}, {"wire", "junction"}, {"wire", "pin"}, {"wire", "flag"}, {"wire", "frame"}, {"pin"},
        {"pin", "junction"}, {"frame"}, {"frame", "title"}, {"junction"}]


def near(items: list[Item]) -> Iterator[tuple[Item, Item]]:
    """The pairs that share some x. `items` are sorted by their left side."""
    for i, a in enumerate(items):
        for b in items[i + 1:]:
            if b.box.left > a.box.right + GAP:
                break
            yield a, b


def overlaps(schematic: str) -> list[str]:
    """Every pair that touches, in words."""
    found, items = [], sorted(read(schematic), key=lambda i: i.box.left)
    for a, b in near(items):
        kinds = {a.kind, b.kind}
        if kinds in FINE or kinds == {"part", "pin"} and a.name == b.name:
            continue
        # A wire ends where a power symbol starts, but may not run into a body
        if a.box.touches(b.box, -0.02 if kinds == {"wire", "part"} else GAP):
            found.append(" touches ".join(f"{i.kind} {i.name}".strip() for i in sorted((a, b)))
                         + f" near {max(a.box.left, b.box.left):.2f}, {max(a.box.top, b.box.top):.2f}")
    return sorted(set(found))


def fuzz(names: list[str], count: int, seed: int) -> bool:
    """Draw random variants of the templates and print each kind of overlap once, with the fewest options."""
    clean = True
    for template in (t for t in CHOICES if not names or t.__name__ in names or t.__module__ in names):
        shown: dict[str, tuple[str, dict[str, Any]]] = {}
        total = bad = 0
        for options, block in variants(template, count, seed):
            total += 1
            found = [pair for text in block.files("x", "x").values() for pair in overlaps(text)]
            bad += bool(found)
            for pair in found:
                # The same for every value and number: text C12 Voltage 16 V -> text C Voltage
                key = " touches ".join(" ".join(re.sub(r"\d+", "", side).split()[:3]) for side in pair.split(" touches "))
                if key not in shown or len(options) < len(shown[key][1]):
                    shown[key] = pair, options
        print(f"{template.__module__}.{template.__name__}: {total} variants, {bad or 'none'} with overlaps", flush=True)
        for pair, options in shown.values():
            print(f"  {pair}\n    {options}")
        clean = clean and not bad and total > 0
    return clean


def main() -> bool:
    cli = argparse.ArgumentParser(description="Find things that touch each other in a drawing.")
    cli.add_argument("files", nargs="*", help="schematics to check; default: random variants of every template")
    cli.add_argument("--only", action="append", default=[], help="class or script name of a template; can be repeated")
    cli.add_argument("-n", type=int, default=100, help="variants of each template, default 100")
    cli.add_argument("--seed", type=int, default=1, help="another seed gives other variants, default 1")
    args = cli.parse_args()
    known = {n for t in CHOICES for n in (t.__name__, t.__module__)}
    if wrong := [n for n in args.only if n not in known]:
        cli.error(f"no template {', '.join(wrong)}; there are {', '.join(sorted(known))}")
    if not args.files:
        return fuzz(args.only, args.n, args.seed)
    results = {f: overlaps(Path(f).read_text(encoding="utf-8")) for f in args.files}
    for file, pairs in results.items():
        print(f"{file}: {len(pairs) or 'no'} overlaps", *pairs, sep="\n  ")
    return not any(results.values())


if __name__ == "__main__":
    sys.exit(not main())
