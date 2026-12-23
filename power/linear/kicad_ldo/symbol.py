"""The IC's symbol. gigalib has the pin list; its own symbols are too small for their pin names."""
import math

from kicad_blocks import Field, Node, Part, Pin, lib_symbol, style

GRID = 2.54
INPUTS = ("IN", "EN", "NR")                         # on the left; unused pins go below them
OUTPUTS = ("OUT", "SNS", "SENSE/FB", "FB", "ADJ")   # on the right; voltage pins and grounds below
UNUSED = ("NC", "DNC")
GROUNDS = ("GND", "EP")
TYPES = {"IN": "power_in", "OUT": "power_out", "GND": "power_in", "EP": "passive", "NR": "passive",
         "NC": "no_connect", "DNC": "no_connect"}


def pin_list(part: Part) -> list[tuple[str, str]]:
    """(number, name) of every pin."""
    return [(number, name) for number, name in (pin.split(":") for pin in part.fields["Pinout"].split())]


def pin_length(part: Part) -> float:
    """Longer for two characters, so that a no-connect cross stays clear of them."""
    return 3.81 if any(len(number) > 1 for number, _ in pin_list(part)) else 2.54


def places(part: Part) -> tuple[float, list[tuple[str, str, float, float, bool]]]:
    """Half the width of the body, and each pin's number, name, x, y (down, from the first row) and
    whether it is stacked on one with the same name. Unused pins are not stacked."""
    pins = pin_list(part)
    names = list(dict.fromkeys(name for _, name in pins))
    voltages = [n for n in names if n not in (*INPUTS, *OUTPUTS, *UNUSED, *GROUNDS)]
    rows: dict[str, int] = {}
    for i, name in enumerate(n for n in INPUTS if n in names):
        rows[name] = i + (name == "NR")
    lowest_left = max(rows.values()) + 2
    for i, name in enumerate([*(n for n in OUTPUTS if n in names), *voltages]):
        rows[name] = i
    lowest_right = max(rows[n] for n in names if n in OUTPUTS or n in voltages) + 2
    for i, name in enumerate(n for n in GROUNDS if n in names):
        rows[name] = lowest_right + i

    def longest(side: tuple[str, ...]) -> int:
        return max((len(n) for n in names if n in side), default=0)
    room = longest((*INPUTS, *UNUSED)) + longest((*OUTPUTS, *voltages, *GROUNDS))
    half = max(2, math.ceil((1.15 * room + 4) / 2 / GRID)) * GRID
    out, seen, unused = [], set(), 0
    for number, name in pins:
        row = rows.get(name, 0)
        if name in UNUSED:
            row, unused = lowest_left + unused, unused + 1
        side = -1 if name in INPUTS or name in UNUSED else 1
        out.append((number, name, side * (half + pin_length(part)), row * GRID, name in seen and name not in UNUSED))
        seen.add(name)
    return half, out


def lib_id(part: Part) -> str:
    return "a7_board:" + part.mpn.replace("/", "_")


def library_symbol(part: Part) -> Node:
    half, pins = places(part)
    bottom = max(y for _, _, _, y, _ in pins) + GRID
    body: Node = ["rectangle", ["start", -half, GRID], ["end", half, -bottom], *style(0.254, "background")]
    nodes = [Pin("passive" if stacked else TYPES.get(name, "input"), (x, -y, 180 if x > 0 else 0), pin_length(part),
                 name, number, stacked) for number, name, x, y, stacked in pins]
    return lib_symbol(lib_id(part), Field("Reference", "U", (0, 6.8, 0)),
                      Field("Value", part.mpn, (0, 4.5, 0)),
                      [Field(k, part.fields[k], hidden=True) for k in ("Footprint", "Datasheet", "Description")],
                      [[body]], nodes, name_offset=1.016)
