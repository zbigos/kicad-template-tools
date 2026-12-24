"""Sheet symbols: other schematics as boxes on this one."""
import math
from typing import Any, NamedTuple

from .sexpr import Node, Q, effects
from .sheet import Sheet

ROW = 5.08              # between two pins, and from the top to the first


class SheetPin(NamedTuple):
    name: str           # of the hierarchical label inside
    shape: str          # "input", "output", "bidirectional" or "passive"


def box_size(left: list[SheetPin], right: list[SheetPin]) -> tuple[float, float]:
    """Width and height of a box with these pins, their names inside."""
    text = max(len(p.name) for p in left) + max(len(p.name) for p in right)
    return 1.27 * math.ceil((1.1 * text + 7.62) / 1.27), ROW * (max(len(left), len(right)) + 1)


def subsheet(s: Sheet, title: str, file: str, x: float, y: float, left: list[SheetPin], right: list[SheetPin], page: int) -> str:
    """A box with its top left corner at x, y and pins on both sides, ROW apart. Returns the path of the sheet, which its
    Block.schematic() needs for the designators."""
    w, h = box_size(left, right)
    uid: Any = s.uid()
    pins: list[Node] = [
        ["pin", Q(pin.name), pin.shape, ["at", at, round(y + ROW * (i + 1), 4), turn], s.uid(), effects(1.27, side)]
        for at, turn, side, column in ((x, 180, "left", left), (round(x + w, 4), 0, "right", right)) for i, pin in enumerate(column)]
    s.items.append([
        "sheet", ["at", x, y], ["size", round(w, 4), h], ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"], ["dnp", "no"],
        ["stroke", ["width", 0.1524], ["type", "solid"]], ["fill", ["color", 0, 0, 0, 0]], uid,
        ["property", Q("Sheetname"), Q(title), ["at", x, round(y - 0.75, 4), 0], effects(1.27, "left", "bottom")],
        ["property", Q("Sheetfile"), Q(file), ["at", x, round(y + h + 0.6, 4), 0], effects(1.27, "left", "top")], *pins,
        ["instances", ["project", Q(s.project), ["path", Q(s.path), ["page", Q(str(page))]]]]])
    s.xs.append(x + w)
    s.ys.append(y + h + 2.54)
    return f"{s.path}/{str(uid[1])}"
