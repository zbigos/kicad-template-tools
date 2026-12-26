"""KiCad's generic connectors, Connector_Generic*:Conn_..., written out as its library has them.

KiCad is not needed to generate a schematic. tests/test_conn_symbols.py compares every symbol made
here with the library of an installed KiCad 10.
"""
from typing import NamedTuple

from kicad_blocks import Node, Q, effects
from kicad_blocks.sexpr import HIDE

SHELLS = ("none", "shield", "mp")
NUMBERINGS = ("odd_even", "counter_clockwise", "top_bottom")
MAX_PER_ROW = 40
_LIBRARY = {"none": "Connector_Generic", "shield": "Connector_Generic_Shielded",
            "mp": "Connector_Generic_MountingPin"}
_SUFFIX = {"none": "", "shield": "_Shielded", "mp": "_MountingPin"}
_KIND = {"none": "Generic connector", "shield": "Generic shielded connector",
         "mp": "Generic connectable mounting pin connector"}
_SCHEMES = {
    "odd_even": ("Odd_Even", "odd/even pin numbering scheme (row 1 odd numbers, row 2 even numbers)"),
    "counter_clockwise": ("Counter_Clockwise",
                          "counter clockwise pin numbering scheme (similar to DIP package numbering)"),
    "top_bottom": ("Top_Bottom",
                   "top/bottom pin numbering scheme (row 1: 1...pins_per_row, row2: pins_per_row+1 ... num_pins)"),
}
_ANY_SCHEME = "this symbol is compatible with counter-clockwise, top-bottom and odd-even numbering schemes."


class Position(NamedTuple):
    """Where one pin of the connector is, seen in the symbol (y up)."""
    number: int
    right: bool             # in the second row
    row: int                # from the top


def positions(rows: int, per_row: int, numbering: str) -> list[Position]:
    """Every pin, in the order of its number."""
    if rows == 1:
        return [Position(i + 1, False, i) for i in range(per_row)]
    out = []
    for i in range(per_row):
        if numbering == "odd_even":
            out += [Position(2 * i + 1, False, i), Position(2 * i + 2, True, i)]
        else:
            other = per_row - 1 - i if numbering == "counter_clockwise" else i
            out += [Position(i + 1, False, i), Position(per_row + 1 + i, True, other)]
    return sorted(out)


def top_y(per_row: int) -> float:
    """Height of the first row above the symbol's origin."""
    return 2.54 * ((per_row - 1) // 2)


def shell_point(rows: int, per_row: int) -> tuple[float, float]:
    """The end of the shield or mounting pin."""
    return (0.0 if rows == 1 else 1.27), round(top_y(per_row) - 2.54 * (per_row - 1) - 5.08, 3)


def lib_id(rows: int, per_row: int, numbering: str, shell: str) -> str:
    scheme = f"_{_SCHEMES[numbering][0]}" if rows == 2 and per_row > 1 else ""
    return f"{_LIBRARY[shell]}:Conn_{rows:02d}x{per_row:02d}{scheme}{_SUFFIX[shell]}"


def _rect(x1: float, y1: float, x2: float, y2: float, width: float, fill: str = "none") -> Node:
    return ["rectangle", ["start", round(x1, 3), round(y1, 3)], ["end", round(x2, 3), round(y2, 3)],
            ["stroke", ["width", width], ["type", "default"]], ["fill", ["type", fill]]]


def _pin(x: float, y: float, angle: int, length: float, name: str, number: str) -> Node:
    return ["pin", "passive", "line", ["at", x, round(y, 3), angle], ["length", length],
            ["name", Q(name), effects()], ["number", Q(number), effects()]]


def _field(key: str, value: str, x: float = 0, y: float = 0, hidden: bool = False, left: bool = False) -> Node:
    return ["property", Q(key), Q(value), ["at", x, round(y, 3), 0], ["show_name", "no"],
            ["do_not_autoplace", "no"], *([HIDE] if hidden else []),
            effects(1.27, "left") if left else effects()]


def _body(rows: int, per_row: int, shell: str) -> tuple[list[Node], float]:
    """Rectangles and the mark of the mounting pin; also the y of the last row."""
    top = top_y(per_row)
    bottom = top - 2.54 * (per_row - 1)
    right = 1.27 if rows == 1 else 3.81
    shield = shell == "shield"
    inset = 0.254 if shield else 0.0
    shapes = [_rect(-1.27, top + 1.27, right, bottom - 1.27, 0.1524 if shield else 0.254,
                    "none" if shield else "background")]
    if shield:
        shapes.append(_rect(-1.016, top + 1.016, right - inset, bottom - 1.016, 0.254, "background"))
    sides = [(-1.27 + inset, 0 + inset)]
    if rows == 2:
        sides.append((right - inset, 2.54 - inset))
    for i, (x1, x2) in enumerate(sides):
        shapes += [_rect(x1, top - 2.54 * k + 0.127, x2, top - 2.54 * k - 0.127, 0.1524)
                   for k in range(per_row)]
        if i == 0 and shell == "mp":
            mid = 0.0 if rows == 1 else 1.27
            y = round(bottom - 2.032, 3)
            shapes.append(["polyline", ["pts", ["xy", round(mid - 1.016, 3), y], ["xy", round(mid + 1.016, 3), y]],
                           ["stroke", ["width", 0.1524], ["type", "default"]], ["fill", ["type", "none"]]])
    if shell == "mp":
        shapes.append(["text", Q("Mounting"), ["at", 0.0 if rows == 1 else 1.27, round(bottom - 1.651, 3), 0],
                       effects(0.381)])
    return shapes, bottom


def symbol(rows: int, per_row: int, numbering: str, shell: str) -> Node:
    """The library symbol, as KiCad embeds it in a schematic."""
    full = lib_id(rows, per_row, numbering, shell)
    name = full.split(":")[1]
    size = f"{rows:02d}x{per_row:02d}"
    shapes, bottom = _body(rows, per_row, shell)
    top, shield = top_y(per_row), shell == "shield"
    length = 4.064 if shield else 3.81
    pins = [_pin(7.62 if p.right else -5.08, top - 2.54 * p.row, 180 if p.right else 0, length,
                 f"Pin_{p.number}", str(p.number)) for p in positions(rows, per_row, numbering)]
    if shell != "none":
        x, y = shell_point(rows, per_row)
        pins.append(_pin(x, y, 90, 3.81 if shield else 3.048, "Shield" if shield else "MountPin",
                         "SH" if shield else "MP"))
    scheme = "" if rows == 1 else ", " + (_SCHEMES[numbering][1] if per_row > 1 else _ANY_SCHEME)
    description = (f"{_KIND[shell]}, {'single' if rows == 1 else 'double'} row, {size}{scheme}, "
                   "script generated (kicad-library-utils/schlib/autogen/connector/)")
    middle = 0.0 if rows == 1 else 1.27
    ref_x, value_x = middle, middle
    if shield:
        ref_x, value_x = middle + 0.254, middle + 1.016
    elif shell == "mp":
        value_x = middle + 1.27
    filters = f"Connector*:*_{rows}x??" + {"none": "_*", "shield": "-1SH*", "mp": "-1MP*"}[shell]
    drop = 2.286 if shield else 2.54
    return ["symbol", Q(full), ["pin_names", ["offset", 1.016], ["hide", "yes"]],
            ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"], ["in_pos_files", "yes"],
            ["duplicate_pin_numbers_are_jumpers", "no"],
            _field("Reference", "J", round(ref_x, 3), top + (2.286 if shield else 2.54)),
            _field("Value", name, round(value_x, 3), bottom - drop, left=shell != "none"),
            _field("Footprint", "", hidden=True), _field("Datasheet", "", hidden=True),
            _field("Description", description, hidden=True),
            _field("ki_keywords", "connector", hidden=True),
            _field("ki_fp_filters", filters, hidden=True),
            ["symbol", Q(f"{name}_1_1"), *shapes, *pins], ["embedded_fonts", "no"]]
