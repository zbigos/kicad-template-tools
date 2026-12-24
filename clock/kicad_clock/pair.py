"""A differential pair drawn from left to right, with its terminations.

P is the upper line and N the lower one, close together. Only a resistor from P to N lies between them.
The others stand above or below the pair, and the wire to the far line crosses the near one."""
import math
from collections.abc import Sequence

from kicad_blocks import Cap, Resistor, Sheet, Text, fmt_ohms
from kicad_blocks.sheet import LEFT, RIGHT, value_only
from kicad_blocks.signals import box, netclass

from .labels import draw_label, width

GAP, WIDE = 3.81, 5.08      # between the lines, and with a resistor between them
REACH, RAIL = 3.81, 8.89    # from a line to the centre of a resistor, and to its power symbol
COLUMN = 8.89               # between two columns with their text on the right


def part_flat(s: Sheet, part: Resistor | Cap, ref: int, x: float, y: float) -> None:
    """In a line, centred on x. The designator is above the wire, on the left of a capacitor, and the
    values are on the right below it, so that two parts fit closely under each other."""
    if isinstance(part, Cap):
        texts = {"Reference": Text(x - 0.95, y - 1.016, 1, RIGHT)}
        for i, key in enumerate(("Capacitance", "Voltage", "Dielectric")):
            texts[key] = Text(x + 0.95, y + 0.762 + 1.016 * i, justify=LEFT)
        s.part(part, f"C{ref}", x, y, 0, texts)
    else:
        s.part(value_only(part), f"R{ref}", x, y, 180, {"Reference": Text(x, y - 1.9, 1.27),
                                                        "Spec": Text(x + 2.1, y + 0.762, justify=RIGHT)})   # turned by 180


def half(rail: str) -> float:
    """Half the room for the name of a rail, on the grid."""
    return math.ceil(width(rail) / 2.54) * 1.27


def between(refs: Sequence[int]) -> str:
    """R3, R3 and R4, R3 to R6"""
    return f"R{refs[0]}" if len(refs) == 1 else f"R{refs[0]}{' and ' if len(refs) == 2 else ' to '}R{refs[-1]}"


class Pair:
    """`x` is where the next part can go."""

    def __init__(self, s: Sheet, x: float, up: float, down: float, ref_r: int, ref_c: int, net_class: str,
                 names: Sequence[str]) -> None:
        self.s, self.x, self.up, self.down = s, x, up, down
        self.stops: dict[float, list[float]] = {up: [x], down: [x]}
        self.r, self.c = ref_r, ref_c           # next designators
        self.net_class = net_class
        self.names = list(names)                # nets before the first, second... part in series; "" has a label
        self.rail_end = x                       # what the names of the rails so far take up
        self.skip = 0.0                         # to the next net class directive, for the same text
        self.room = 0.0                         # for the text of the last column, above and below the lines

    def refs(self, count: int) -> list[int]:
        self.r += count
        return list(range(self.r - count, self.r))

    def tap(self, x: float, y: float) -> None:
        self.stops[y].append(x)
        self.s.junction(x, y)

    def flush(self, end: float) -> None:
        """Draw the lines up to `end`."""
        for y, xs in self.stops.items():
            self.s.wire(*((x, y) for x in (*xs, end)))

    def mark(self, x: float) -> None:
        """Net class directives on both lines."""
        if self.net_class != "none":
            for line in (self.up, self.down):
                netclass(self.s, self.net_class, x, line)

    # -- in the lines
    def in_series(self, part: Resistor | Cap) -> list[int]:
        """The same part in both lines. The lines before it get their inner names."""
        name = self.names.pop(0)
        self.x += self.skip                     # directives clear of the text before them
        self.mark(self.x + 1.27)
        x = self.x + (5.08 if isinstance(part, Cap) and not name else 3.81)
        if name:
            for line, sign in ((self.up, "P"), (self.down, "N")):
                self.s.small_net(f"{name}_{sign}", x, line)
            x += width(name + "_P", 0.635) + (2.54 if isinstance(part, Cap) else 0)
        self.flush(x)
        first = self.c if isinstance(part, Cap) else self.r
        for i, line in enumerate((self.up, self.down)):
            part_flat(self.s, part, first + i, x + 2.54, line)
        if isinstance(part, Cap):
            self.c += 2
        else:
            self.r += 2
        self.stops = {self.up: [x + 5.08], self.down: [x + 5.08]}
        long = isinstance(part, Resistor) and len(fmt_ohms(part.ohms)) > 4      # 49.9R goes on past the pin
        self.x, self.room, self.skip = x + (6.35 if long else 5.08), 0, 0
        return [first, first + 1]

    # -- beside the lines
    def across(self, r: Resistor) -> list[int]:
        """Lying between the lines, which are WIDE apart, with its text on the right."""
        refs, a = self.refs(1), self.x + max(self.room, 2.54)
        b, y = a + 7.62, (self.up + self.down) / 2
        self.s.part(value_only(r), f"R{refs[0]}", a + 3.81, y, 0, {
            "Reference": Text(b + 0.95, y - 0.762, 1.27, LEFT), "Spec": Text(b + 0.95, y + 1.016, justify=LEFT)})
        self.s.wire((a, self.up), (a, y), (a + 1.27, y))
        self.s.wire((b, self.down), (b, y), (b - 1.27, y))
        self.tap(a, self.up)
        self.tap(b, self.down)
        self.x, self.room, self.skip = b, 6.35, 3.81
        return refs

    def outward(self, r: Resistor) -> list[int]:
        """To GND, both in one column: from P up, from N down."""
        refs, x = self.refs(2), self.x + 2.54
        self._stand(r, refs[0], x, self.up, -1, "GND")
        self._stand(r, refs[1], x, self.down, 1, "GND")
        self.tap(x, self.up)
        self.tap(x, self.down)
        self.x, self.room, self.skip = x, COLUMN, 1.27
        return refs

    def below(self, r: Resistor) -> list[int]:
        """To GND, side by side below the lines, with their text on the outside."""
        refs, a = self.refs(2), self.x + 2.54
        b = a + 5.08
        self._stand(r, refs[0], a, self.up, 1, "GND", on_left=True)
        self._stand(r, refs[1], b, self.down, 1, "GND")
        self.tap(a, self.up)
        self.tap(b, self.down)
        self.x, self.room, self.skip = b, COLUMN, 1.27
        return refs

    def columns(self, top: Resistor, rail: str, bottom: Resistor | None = None) -> list[int]:
        """From each line up to a rail, and down to GND if there is a `bottom`."""
        refs = self.refs(4 if bottom else 2)
        a = max(self.x + 2.54, self.rail_end + half(rail))
        b = a + max(COLUMN, width(rail))
        self.rail_end = b + half(rail)
        for i, (x, line) in enumerate(((a, self.up), (b, self.down))):
            self._stand(top, refs[2 * i if bottom else i], x, line, -1, rail)
            if bottom:
                self._stand(bottom, refs[2 * i + 1], x, line, 1, "GND")
            self.tap(x, line)
        self.x, self.room, self.skip = b, COLUMN, 1.27
        return refs

    def _stand(self, r: Resistor, ref: int, x: float, line: float, way: int, net: str, on_left: bool = False) -> None:
        """One resistor above (way -1) or below (way 1) the pair, wired to `line` and a power symbol."""
        near = self.down if way > 0 else self.up
        y, end = near + way * REACH, near + way * RAIL
        side, justify = (-1.27, RIGHT) if on_left else (2.0, LEFT)
        self.s.part(value_only(r), f"R{ref}", x, y, 270, {"Reference": Text(x + side, y - 1.27, 1.27, justify),
                                                         "Spec": Text(x + side, y + 1.27, justify=justify)})
        self.s.wire((x, line), (x, y - way * 2.54))
        self.s.wire((x, y + way * 2.54), (x, end))
        self.s.rail(net, x, end, 180 if net == "GND" and way < 0 else 0)

    # -- the end
    def finish(self, name: str, kind: str, notes: Sequence[str]) -> None:
        """The labels of both lines with the net class and its box, and the notes below."""
        s = self.s
        marked = self.net_class != "none"
        start = self.x + max(self.room, 2.54)           # the left side of the box
        first = start + (2.54 if marked else 0)
        self.flush(first)
        ends = [draw_label(s, f"{name}_{sign}", kind, first, line)
                for line, sign in ((self.up, "P"), (self.down, "N"))]
        if marked:
            self.mark(start + 1.27)
            text = 0 if kind == "local" else width(name + "_P") + 2.54
            box(s, start, self.up - 3.81, ends[0] + text + 1.27, self.down + 2.54, self.net_class)
        if notes:
            s.note("\n".join(notes), start, self.down + 3.81 + 1.05 * len(notes))


__all__ = ["GAP", "RAIL", "REACH", "WIDE", "Pair", "between", "part_flat"]
