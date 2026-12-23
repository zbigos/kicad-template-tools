"""A differential pair drawn from left to right, with its terminations. P runs along the upper line and N
along the lower one, 10.16 mm apart; the parts of a termination hang on both, one column per line."""
from collections.abc import Sequence

from kicad_blocks import Cap, Resistor, Sheet
from kicad_blocks.signals import box, netclass

from .labels import draw_label, width

COLUMN = 7.62


class Pair:
    """The two lines, drawn from left to right. `x` is where the next part can go."""

    def __init__(self, s: Sheet, x: float, y: float, ref_r: int, ref_c: int, net_class: str,
                 names: Sequence[str]) -> None:
        self.s, self.x, self.y = s, x, y
        self.up, self.down = y - 5.08, y + 5.08
        self.rails = y - 15.24
        self.stops: dict[float, list[float]] = {self.up: [x], self.down: [x]}
        self.r, self.c = ref_r, ref_c           # next designators
        self.net_class = net_class
        self.names = list(names)                # nets before the first, second... part in series; "" has a label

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

    def in_series(self, part: Resistor | Cap) -> None:
        """The same part in both lines. The lines before it get their inner names."""
        name = self.names.pop(0)
        marked = self.net_class != "none"
        start = self.x + (3.81 if marked else 1.27)
        x = start + (width(name + "_P", 0.635) if name else 0)
        self.flush(x)
        for i, (y, sign) in enumerate(((self.up, "P"), (self.down, "N"))):
            if marked:
                netclass(self.s, self.net_class, self.x + 1.27, y)
            if name:
                self.s.small_net(f"{name}_{sign}", start, y)
            if isinstance(part, Cap):
                self.s.cap_flat(part, self.c + i, x + 2.54, y)
            else:
                self.s.resistor_flat(part, self.r + i, x + 2.54, y)
        if isinstance(part, Cap):
            self.c += 2
        else:
            self.r += 2
        self.x = x + 5.08
        self.stops = {self.up: [self.x], self.down: [self.x]}

    def across(self, r: Resistor) -> list[int]:
        refs = self.refs(1)
        x = self.x + 3.81
        self.s.resistor(r, refs[0], x, self.up, self.y, self.down)
        self.tap(x, self.up)
        self.tap(x, self.down)
        self.x = x + 7.62
        return refs

    def columns(self, top: Resistor | None, rail: str, bottom: Resistor | None) -> list[int]:
        """From each line a resistor up to a rail, one down to GND, or both."""
        s, a = self.s, self.x + 3.81
        b = a + (max(COLUMN, width(rail)) if top else COLUMN)
        refs = self.refs(2 * sum(r is not None for r in (top, bottom)))
        numbers = iter(refs)
        for x, line, above, below in ((a, self.up, self.up - 5.08, self.y), (b, self.down, self.y, self.down + 5.08)):
            if top:
                s.resistor(top, next(numbers), x, self.rails, above, line)
                s.rail(rail, x, self.rails)
            if bottom:
                s.resistor(bottom, next(numbers), x, line, below, s.gnd)
                s.rail("GND", x, s.gnd)
            self.tap(x, line)
        self.x = b + 7.62
        return refs

    def finish(self, name: str, kind: str, notes: Sequence[str]) -> None:
        """The labels of both lines with the net class and its box, and the notes below."""
        s, marks = self.s, 0.0 if self.net_class == "none" else 2.54
        self.flush(self.x + marks)
        ends = [draw_label(s, f"{name}_{sign}", kind, self.x + marks, line)
                for line, sign in ((self.up, "P"), (self.down, "N"))]
        if marks:
            for line in (self.up, self.down):
                netclass(s, self.net_class, self.x + 1.27, line)
            text = 0 if kind == "local" else width(name + "_P") + 2.54
            box(s, self.x, self.up - 3.81, ends[0] + text + 1.27, self.down + 2.54, self.net_class)
        if notes:
            s.note("\n".join(notes), self.x, self.down + 5.08 + 1.05 * len(notes))


def between(refs: list[int]) -> str:
    return f"R{refs[0]}" if len(refs) == 1 else f"R{refs[0]}{' and ' if len(refs) == 2 else ' to '}R{refs[-1]}"
