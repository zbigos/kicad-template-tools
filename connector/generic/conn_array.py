"""Multi-channel ESD arrays out of gigalib: which pins are channels, where they are on KiCad's
symbol, and how one is drawn under the rows it protects."""
import math
from collections.abc import Sequence
from dataclasses import dataclass, replace

from kicad_blocks import Part, Sheet, Text
from kicad_blocks.sheet import LEFT
from kicad_blocks.symbols import gigalib_symbol, library_pins

GROUNDS = ("GND", "COM")


@dataclass(frozen=True)
class Tap:
    """A pin of a channel, from the symbol's origin, y down. The wire from the row comes down at
    `column`; for a pin on the side of the symbol it then turns into the pin."""
    column: float
    y: float
    pin: float                  # x of the pin


@dataclass(frozen=True)
class Array:
    part: Part
    numbers: tuple[str, ...]
    channels: tuple[tuple[Tap, ...], ...]
    ground: float               # y of the GND pin
    supply: float | None        # y of the VCC pin of a rail-to-rail array

    @property
    def half(self) -> float:
        """Room it needs on each side of its origin, texts or columns included."""
        widest = max(abs(t.column) for c in self.channels for t in c)
        upright = all(t.column == t.pin for c in self.channels for t in c)
        return widest + (5.08 if upright else 1.27)

    @property
    def drop(self) -> float:
        """Its origin, below the line the parts under the rows start on."""
        return 3.81 if self.supply is None else 2.54 - self.supply

    @property
    def depth(self) -> float:
        """The GND symbol's height under that line."""
        return self.drop + self.ground + 1.27


def clear_of(array: Array, half: float) -> Array:
    """The columns pushed out past the name of the VCC rail, which reaches `half` to each side."""
    if array.supply is None:
        return array
    nearest = min(abs(t.column) for c in array.channels for t in c)
    extra = max(0.0, math.ceil((half + 1.27 - nearest) / 1.27) * 1.27)
    channels = tuple(tuple(Tap(round(t.column + math.copysign(extra, t.column), 3), t.y, t.pin) for t in c)
                     for c in array.channels)
    return replace(array, channels=channels)


def read_array(part: Part) -> Array | None:
    """None if this is not an array with a common GND: a single diode, a common-cathode pair, a filter."""
    names = dict(p.split(":") for p in part.fields["Pinout"].split())
    ground = {*GROUNDS, *(["A"] if "K" in names.values() else [])}
    others = {n: name for n, name in names.items() if name not in (*ground, "VCC", "NC")}
    direction = part.fields.get("Direction", "")
    single = direction == "bidirectional" and "K" in names.values()     # one line across two cathodes
    if single or direction == "pi filter" or not others or not all(name == "K" or name.startswith("IO") for name in others.values()):
        return None
    symbol = gigalib_symbol(part.symbol)
    assert isinstance(symbol, list)
    pins = {p.number: p for p in library_pins(symbol)}
    grouped: dict[str, list[str]] = {}
    for number, name in others.items():                     # IO1 on two pins is one channel
        grouped.setdefault(name if name[-1].isdigit() else number, []).append(number)
    supply = next((-pins[n].y for n, name in names.items() if name == "VCC"), None)
    if len({(pins[n].x, pins[n].y) for n in others}) != len(others) or len(grouped) < 2 and supply is None:
        return None
    grounds = [-pins[n].y for n, name in names.items() if name in ground]
    if not grounds:
        return None

    def tap(number: str) -> Tap:
        p = pins[number]
        if p.angle not in (0, 180):
            return Tap(p.x, -p.y, p.x)
        level = [q for q in (pins[n] for n in others) if q.x == p.x and q.y > p.y]
        out = 2.54 * (1 + len(level))                       # the upper pin takes the inner column
        return Tap(round(p.x - out if p.angle == 0 else p.x + out, 3), -p.y, p.x)

    channels = tuple(tuple(tap(n) for n in numbers) for numbers in grouped.values())
    return Array(part, tuple(names), channels, max(grounds), supply)


def draw_array(s: Sheet, array: Array, ref: str, x: float, hang: float, line: float,
               rows: Sequence[tuple[float, tuple[Tap, ...]]], rail: str) -> None:
    """`rows` are (height of the wire, the channel it uses). Channels left over get no-connect flags.
    The GND pin is wired down to `line`; the symbol there is the caller's."""
    y = round(hang + array.drop, 3)
    upright = all(t.column == t.pin for c in array.channels for t in c)
    if upright:
        edge = max(abs(t.pin) for c in array.channels for t in c) + 3.81
        texts = {"Reference": Text(x - edge, y, 1, upright=True), "Value": Text(x + edge, y, upright=True),
                 "Spec": Text(x + edge + 1.27, y, upright=True)}
    else:
        top, bottom = y + (array.supply or 0.0), y + array.ground
        texts = {"Reference": Text(x + 3.81, top + 1.27, 1, LEFT), "Value": Text(x + 2.54, bottom - 1.27, justify=LEFT),
                 "Spec": Text(x + 2.54, bottom, justify=LEFT)}
    s.part(array.part, ref, x, y, 0, texts, array.numbers)
    for row, channel in rows:
        for t in channel:
            s.wire((x + t.column, row), (x + t.column, y + t.y))
            if t.column != t.pin:
                s.wire((x + t.column, y + t.y), (x + t.pin, y + t.y))
    used = [channel for _, channel in rows]
    for channel in array.channels:
        if channel not in used:
            for t in channel:
                s.no_connect(x + t.pin, y + t.y)
    s.wire((x, y + array.ground), (x, line))
    if array.supply is not None:
        s.wire((x, y + array.supply), (x, y + array.supply - 1.27))
        s.rail(rail, x, y + array.supply - 1.27)
