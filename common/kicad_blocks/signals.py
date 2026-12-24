"""Buses with their labels, and what marks a group of signals: net class directives and boxes."""
import math

from .sexpr import Node, Point, Q, effects
from .sheet import Sheet

BLUE, PALE, ORANGE = (0, 0, 194), (220, 230, 255), (200, 90, 0)


# Clock and control nets of a DDR3 channel, in the order they are drawn
CONTROL_NETS = ("CK_P", "CK_N", "CKE", "CS_N", "ODT", "RAS_N", "CAS_N", "WE_N", "RESET_N")


def width(name: str) -> float:
    """Room for a 50 mil label, on the grid."""
    return math.ceil((1.1 * len(name) + 1.27) / 1.27) * 1.27


def group(prefix: str, alias: str, members: list[str]) -> str:
    """The label of a KiCad group bus: CH0{DDR3}, or without an alias CH0{A[0..15] BA[0..2] ...}"""
    return f"{prefix}{{{alias or ' '.join(members)}}}"


def byte_signals(lane: int) -> list[str]:
    """The nets of a DDR3 byte, in the order they are drawn."""
    return [*(f"DQ{8 * lane + i}" for i in range(8)), f"DQS{lane}_P", f"DQS{lane}_N", f"DM{lane}"]


def byte_members(lane: int) -> list[str]:
    """The same as members of a bus."""
    return [f"DQ[{8 * lane}..{8 * lane + 7}]", f"DQS{lane}_P", f"DQS{lane}_N", f"DM{lane}"]


def address_members(bits: int = 16) -> list[str]:
    """Address, clock and control of a DDR3 channel as members of a bus."""
    return [f"A[0..{bits - 1}]", "BA[0..2]", *CONTROL_NETS]


def collect(s: Sheet, rows: dict[float, str], x: float, length: float, top: float, turn: int = 1,
            loose: tuple[str, ...] = ()) -> Point:
    """Named wires from pins at x into a bus, which goes up and at `top` turns right, or left if
    `turn` is -1. A negative length goes left. The names in `loose` come from no pin and get a short wire.
    Returns the bus's end."""
    end = x + length
    bus = end + math.copysign(2.54, length)
    for y, name in rows.items():
        start, at = (end - math.copysign(1.27, length),) * 2 if name in loose else (x, end)
        s.wire((start, y), (end, y))
        s.label(name, at, y, end=length > 0)
        s.bus_entry(end, y, bus - end, -2.54)
    out = bus + 2.54 * turn
    points = [*((bus, round(y - 2.54, 3)) for y in sorted(rows, reverse=True)), (bus, round(top + 2.54, 3)), (out, top)]
    s.bus_wire(*dict.fromkeys(points))                      # the top wire may enter where the bus turns
    return out, top


def fan_in(s: Sheet, starts: dict[float, tuple[float, str]], x: float, top: float) -> Point:
    """As collect() to the left, for lines of different lengths: height -> (where it starts, its net). The names end at x.
    Returns the bus's end."""
    end = x - max(width(name) for _, name in starts.values())
    bus = end - 2.54
    for line, (start, name) in starts.items():
        s.wire((start, line), (end, line))
        s.label(name, end, line)
        s.bus_entry(end, line, -2.54, -2.54)
    points = [*((bus, round(line - 2.54, 3)) for line in sorted(starts, reverse=True)), (bus, round(top + 2.54, 3)), (bus - 2.54, top)]
    s.bus_wire(*dict.fromkeys(points))
    return bus - 2.54, top


def bus_label(s: Sheet, name: str, kind: str, x: float, y: float, shape: str, turn: int = 1) -> None:
    """At the end of a bus, after a straight bit of it. A local label lies on the bus."""
    local = kind == "local"
    end = x + turn * (width(name) if local else 2.54)
    s.bus_wire((x, y), (end, y))
    s.port(name, kind, min(x, end) if local else end, y, output=turn > 0, shape=shape)
    s.xs.append(x + (width(name) + 7.62 if turn > 0 else 0))


# ---------------------------------------------------------------- net classes and boxes
def netclass(s: Sheet, name: str, x: float, y: float) -> None:
    """A net class directive on a horizontal wire. Its name is hidden, as the box around it has it."""
    s.items.append(["netclass_flag", Q(""), ["length", 1.27], ["shape", "round"], ["at", x, y, 0],
                    effects(1.27, "left", "bottom"), s.uid(),
                    ["property", Q("Netclass"), Q(name), ["at", x + 0.6, y - 0.45, 0], ["hide", "yes"],
                     ["show_name", "no"], ["do_not_autoplace", "no"],
                     ["effects", ["font", ["size", 0.9, 0.9], ["italic", "yes"]], ["justify", "left", "bottom"]]]])


def _line(size: float, kind: str, color: tuple[int, int, int]) -> Node:
    return ["stroke", ["width", size], ["type", kind], ["color", *color, 1]]


def _font(size: float, color: tuple[int, int, int], down: str) -> Node:
    return ["effects", ["font", ["size", size, size], ["color", *color, 1]], ["justify", "left", down]]


def box(s: Sheet, x1: float, y1: float, x2: float, y2: float, title: str) -> None:
    """A dashed frame with its title on top, at the x1 end."""
    s.items.append(["rectangle", ["start", min(x1, x2), y1], ["end", max(x1, x2), y2], _line(0.3, "dash", BLUE),
                    ["fill", ["type", "none"]], s.uid()])
    w = round(0.9 * len(title) + 1.8, 2)
    s.items.append(["text_box", Q(title), ["exclude_from_sim", "no"], ["at", x1 if x2 > x1 else round(x1 - w, 2), y1 - 2, 0],
                    ["size", w, 2], ["margins", 0.9, 0.5, 0.9, 0.5], _line(0.3, "solid", BLUE),
                    ["fill", ["type", "color"], ["color", *PALE, 1]], _font(1, BLUE, "top"), s.uid()])


def inner_box(s: Sheet, x1: float, y1: float, x2: float, y2: float, title: str, x: float, y: float) -> None:
    """A second frame inside a box, with its title at x, y."""
    s.items.append(["rectangle", ["start", min(x1, x2), y1], ["end", max(x1, x2), y2],
                    _line(0.2, "dash_dot", ORANGE), ["fill", ["type", "none"]], s.uid()])
    s.items.append(["text", Q(title), ["exclude_from_sim", "no"], ["at", x, y, 0],
                    _font(0.8, ORANGE, "bottom"), s.uid()])
