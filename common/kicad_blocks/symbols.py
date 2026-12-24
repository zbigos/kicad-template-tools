"""Library symbols as KiCad embeds them in a schematic."""
import functools
import re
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
               units: Sequence[Sequence[Node]], pins: Sequence[Pin], *, power: str = "",
               name_offset: float = 0) -> Node:
    """A symbol "Library:Name". `units` are the shapes of its sub-symbols; pins join the last."""
    short = name.split(":")[1]
    blank = [Field(k, "", hidden=True) for k in FIELD_ORDER[:3] if k not in {f.key for f in others}]
    fields = [reference, value, *sorted([*others, *blank], key=lambda f: FIELD_ORDER.index(f.key))]
    bodies: list[Node] = [["symbol", Q(f"{short}_{i}_1"), *shapes, *(pin_node(p, bool(power)) for p in own)]
                          for i, shapes, own in ((i, shapes, pins if i == 1 else ())
                                                 for i, shapes in enumerate(units, 2 - len(units)))]
    kind: list[Node] = [["power", power]] if power else []
    return ["symbol", Q(name), *kind, ["pin_names", ["offset", name_offset]],
            ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"],
            ["in_pos_files", "yes"], ["duplicate_pin_numbers_are_jumpers", "no"],
            *(_field(f) for f in fields), *bodies, ["embedded_fonts", "no"]]


def _field(f: Field) -> Node:
    hide = [HIDE] if f.hidden else []
    return ["property", Q(f.key), Q(f.value), ["at", *f.at], ["show_name", "no"],
            ["do_not_autoplace", "no"], *hide, effects()]


def pin_node(p: Pin, power: bool = False) -> Node:
    hide = [HIDE] if power or p.hidden else []
    return ["pin", p.type, "line", ["at", *p.at], ["length", p.length], *hide,
            ["name", Q(p.name), effects()], ["number", Q(p.number), effects()]]


def style(width: float = 0, fill: str = "none") -> list[Node]:
    return [["stroke", ["width", width], ["type", "default"]], ["fill", ["type", fill]]]


def _line(*points: Point) -> Node:
    return ["polyline", ["pts", *(["xy", *p] for p in points)], *style()]


def is_ground(net: str) -> bool:
    """GND, and others such as GND_IN: their symbols point down."""
    return net == "GND" or net.startswith("GND_")


def power_symbol(net: str, local: bool = False) -> Node:
    """Joins the net on every sheet, or with `local` only on its own, in each copy of that sheet."""
    gnd = is_ground(net)
    shapes = ([_line((0, 0), (0, -1.27), (1.27, -1.27), (0, -2.54), (-1.27, -1.27), (0, -1.27))]
              if gnd else [_line((-0.762, 1.27), (0, 2.54)), _line((0, 2.54), (0.762, 1.27)),
                           _line((0, 0), (0, 2.54))])
    return lib_symbol(f"a7_board:{net}",
                      Field("Reference", "#PWR", (0, -6.35 if gnd else -3.81, 0), hidden=True),
                      Field("Value", net, (0, -3.81 if gnd else 3.556, 0)),
                      [Field("ki_keywords", "local power" if local else "global power", hidden=True)],
                      [shapes, []], [Pin("power_in", (0, 0, 270 if gnd else 90), 0, net, "1")],
                      power="local" if local else "global")


# ---------------------------------------------------------------- from library files
class LibraryPin(NamedTuple):
    number: str
    name: str
    unit: int
    x: float                # where a wire connects; y points up, as in the symbol
    y: float
    angle: int              # the way the pin points towards the body: 0 right, 90 up, ...


def _block(text: str, name: str) -> list[Node]:
    """The symbol `name` out of a library file, without parsing the rest of it."""
    start = text.find(f'(symbol "{name}"')
    if start < 0:
        raise KeyError(name)
    depth = 0
    for m in re.compile(r'"(?:\\.|[^"\\])*"|[()]').finditer(text, start):
        depth += {"(": 1, ")": -1}.get(m[0], 0)
        if depth == 0:
            return parse(text[start:m.end()])
    raise ValueError(f"symbol {name} is not closed")


def _head(node: Node) -> str:
    """The keyword of a list, or '' for an atom."""
    return str(node[0]) if isinstance(node, list) else ""


def _modern(node: Node, name: str, base: str) -> Node:
    """KiCad 7 or 8 library syntax -> KiCad 10, renaming the units from base to name."""
    if not isinstance(node, list):
        return node
    out = [_modern(c, name, base) for c in node if c != "hide"]
    if _head(node) == "symbol":
        out[1] = Q(name + str(node[1])[len(base):])
    elif _head(node) == "property":
        hidden = any("hide" in c for c in node if isinstance(c, list) and _head(c) == "effects")
        extra: list[Node] = [["show_name", "no"], ["do_not_autoplace", "no"], *([HIDE] if hidden else [])]
        out[4:4] = [e for e in extra if not any(_head(e) == _head(c) for c in out)]
    elif "hide" in node and _head(node) != "effects":
        out.insert(next((i + 1 for i, c in enumerate(out) if _head(c) == "length"), len(out)), HIDE)
    return out


def library_symbol(text: str, symbol: str) -> list[Node]:
    """"Library:Name" from the text of its library file, as KiCad 10 embeds it in a schematic,
    with `extends` resolved."""
    name = symbol.split(":")[1]
    child = _block(text, name)
    base_name = next((str(c[1]) for c in child if isinstance(c, list) and _head(c) == "extends"), name)
    base = _block(text, base_name)
    fields: dict[str, list[Node]] = {}
    for c in [*base, *child]:
        if isinstance(c, list) and _head(c) == "property":
            key = {"ki_description": "Description"}.get(str(c[1]), str(c[1]))   # renamed in KiCad 8
            fields[key] = [c[0], Q(key), *c[2:]]
    flags = [c for c in base[2:] if _head(c) not in ("property", "symbol", "embedded_fonts")]
    units = [c for c in base[2:] if _head(c) == "symbol"]
    added: list[Node] = [["exclude_from_sim", "no"], ["in_pos_files", "yes"],
                         ["duplicate_pin_numbers_are_jumpers", "no"]]
    return ["symbol", Q(symbol), *(_modern(c, name, base_name) for c in flags),
            *(a for a in added if not any(_head(a) == _head(c) for c in flags)),
            *(_modern(c, name, base_name) for c in fields.values()),
            *(_modern(c, name, base_name) for c in units), ["embedded_fonts", "no"]]


def library_pins(symbol: list[Node]) -> list[LibraryPin]:
    """Every pin of a symbol made by library_symbol()."""
    pins = []
    for unit in (c for c in symbol if isinstance(c, list) and _head(c) == "symbol"):
        number = int(str(unit[1]).rsplit("_", 2)[1])
        for pin in (c for c in unit if isinstance(c, list) and _head(c) == "pin"):
            part = {_head(c): c for c in pin if isinstance(c, list)}
            _, x, y, angle = (float(str(v)) if i else 0.0 for i, v in enumerate(part["at"]))
            pins.append(LibraryPin(str(part["number"][1]), str(part["name"][1]), number, x, y, int(angle)))
    return pins


@functools.lru_cache(None)
def gigalib_symbol(symbol: str) -> Node:
    """A gigalib part's "Library:MPN" symbol."""
    path = next(gigalib().root.glob(f"parts/*/*/symbols/{symbol.split(':')[0]}.kicad_sym"))
    return library_symbol(path.read_text(encoding="utf-8"), symbol)
