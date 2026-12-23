"""Library symbols as KiCad embeds them in a schematic."""
import functools
from collections.abc import Sequence
from typing import NamedTuple

from .parts import gigalib
from .sexpr import HIDE, Node, Point, Q, effects, parse

FIELD_ORDER = ("Footprint", "Datasheet", "Description", "ki_keywords")
At = tuple[float, float, float]     # x, y (up), angle


class Field(NamedTuple):
    key: str
    value: str
    at: At = (0, 0, 0)
    hidden: bool = False


class Pin(NamedTuple):
    type: str
    at: At
    length: float
    name: str
    number: str
    hidden: bool = False


# ---------------------------------------------------------------- made here
def lib_symbol(name: str, reference: Field, value: Field, others: Sequence[Field],
               units: Sequence[Sequence[Node]], pins: Sequence[Pin], *, power: bool = False,
               name_offset: float = 0) -> Node:
    """A symbol "Library:Name". `units` are the shapes of its sub-symbols; pins join the last."""
    short = name.split(":")[1]
    blank = [Field(k, "", hidden=True) for k in FIELD_ORDER[:3] if k not in {f.key for f in others}]
    fields = [reference, value, *sorted([*others, *blank], key=lambda f: FIELD_ORDER.index(f.key))]
    bodies: list[Node] = [["symbol", Q(f"{short}_{i}_1"), *shapes, *(_pin(p, power) for p in own)]
                          for i, shapes, own in ((i, shapes, pins if i == 1 else ())
                                                 for i, shapes in enumerate(units, 2 - len(units)))]
    kind: list[Node] = [["power", "global"]] if power else []
    return ["symbol", Q(name), *kind, ["pin_names", ["offset", name_offset]],
            ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"],
            ["in_pos_files", "yes"], ["duplicate_pin_numbers_are_jumpers", "no"],
            *(_field(f) for f in fields), *bodies, ["embedded_fonts", "no"]]


def _field(f: Field) -> Node:
    hide = [HIDE] if f.hidden else []
    return ["property", Q(f.key), Q(f.value), ["at", *f.at], ["show_name", "no"],
            ["do_not_autoplace", "no"], *hide, effects()]


def _pin(p: Pin, power: bool) -> Node:
    hide = [HIDE] if power or p.hidden else []
    return ["pin", p.type, "line", ["at", *p.at], ["length", p.length], *hide,
            ["name", Q(p.name), effects()], ["number", Q(p.number), effects()]]


def style(width: float = 0, fill: str = "none") -> list[Node]:
    return [["stroke", ["width", width], ["type", "default"]], ["fill", ["type", fill]]]


def _line(*points: Point) -> Node:
    return ["polyline", ["pts", *(["xy", *p] for p in points)], *style()]


def power_symbol(net: str) -> Node:
    gnd = net == "GND"
    shapes = ([_line((0, 0), (0, -1.27), (1.27, -1.27), (0, -2.54), (-1.27, -1.27), (0, -1.27))]
              if gnd else [_line((-0.762, 1.27), (0, 2.54)), _line((0, 2.54), (0.762, 1.27)),
                           _line((0, 0), (0, 2.54))])
    return lib_symbol(f"a7_board:{net}",
                      Field("Reference", "#PWR", (0, -6.35 if gnd else -3.81, 0), hidden=True),
                      Field("Value", net, (0, -3.81 if gnd else 3.556, 0)),
                      [Field("ki_keywords", "global power", hidden=True)],
                      [shapes, []], [Pin("power_in", (0, 0, 270 if gnd else 90), 0, net, "1")],
                      power=True)


# ---------------------------------------------------------------- from gigalib
def _block(text: str, name: str) -> list[Node]:
    i = text.index(f'\t(symbol "{name}"\n')
    return parse(text[i:text.index("\n\t)\n", i) + 3])


def _head(node: Node) -> str:
    """The keyword of a list, or '' for an atom."""
    return str(node[0]) if isinstance(node, list) else ""


def _modern(node: Node, name: str, base: str) -> Node:
    """KiCad 8 library syntax -> KiCad 10, renaming the units from base to name."""
    if not isinstance(node, list):
        return node
    out = [_modern(c, name, base) for c in node if c != "hide"]
    if _head(node) == "symbol":
        out[1] = Q(name + str(node[1])[len(base):])
    elif _head(node) == "property":
        hidden = any("hide" in c for c in node if isinstance(c, list) and _head(c) == "effects")
        out[4:4] = [["show_name", "no"], ["do_not_autoplace", "no"], *([HIDE] if hidden else [])]
    elif "hide" in node and _head(node) != "effects":
        out.insert(next((i + 1 for i, c in enumerate(out) if _head(c) == "length"), len(out)), HIDE)
    return out


@functools.lru_cache(None)
def gigalib_symbol(symbol: str) -> Node:
    """A gigalib part's "Library:MPN" symbol with `extends` resolved."""
    library, name = symbol.split(":")
    path = next(gigalib().root.glob(f"parts/*/*/symbols/{library}.kicad_sym"))
    text = path.read_text(encoding="utf-8")
    child = _block(text, name)
    base_name = next(str(c[1]) for c in child if isinstance(c, list) and _head(c) == "extends")
    base = _block(text, base_name)
    fields = {str(c[1]): c for c in [*base, *child] if isinstance(c, list) and _head(c) == "property"}
    flags = [c for c in base[2:] if _head(c) not in ("property", "symbol")]
    units = [c for c in base[2:] if _head(c) == "symbol"]
    return ["symbol", Q(symbol), *(_modern(c, name, base_name) for c in flags),
            ["in_pos_files", "yes"], ["duplicate_pin_numbers_are_jumpers", "no"],
            *(_modern(c, name, base_name) for c in fields.values()),
            *(_modern(c, name, base_name) for c in units), ["embedded_fonts", "no"]]
