"""The layout of an LDO's schematic."""
import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

from kicad_blocks import Cap, Sheet, Text

from .symbol import lib_id, pin_length, places

if TYPE_CHECKING:
    from .regulator import LinearRegulator

BUS = 76.2                              # VIN and VOUT
LEFT = 38.1                             # first input capacitor
STAGGER = 5.08
NR_CAP = 8.89                           # from the NR pin to its capacitor
SENSE = ("SNS", "SENSE/FB")             # tied to OUT, unless it is the divider's tap
FEEDBACK = ("FB", "SENSE/FB", "ADJ")


@dataclass
class Layout:
    """The sheet and where the IC's pins are on it."""
    sheet: Sheet
    x: float                            # centre of the IC
    half: float                         # half the width of its body
    reach: float                        # from the centre to the ends of the pins
    pins: dict[str, list[tuple[float, float]]]      # by name, without stacked ones

    def pin(self, *names: str) -> tuple[float, float] | None:
        return next((self.pins[n][0] for n in names if n in self.pins), None)


def width(name: str, size: float = 1.27) -> float:
    """Room for a label, rounded up to the grid."""
    return snap(0.95 * size * len(name) + 1.27)


def snap(x: float) -> float:
    return math.ceil(x / 1.27 - 1e-6) * 1.27


def pitch(caps: list[Cap]) -> float:
    """Polarized capacitors show their part number, which is longer."""
    return 10.16 if any(c.esr is not None for c in caps) else 7.62


def draw(d: "LinearRegulator", s: Sheet) -> None:
    part = d.ic.part
    half, pins = places(part)
    reach = half + pin_length(part)
    clear = snap(width(part.mpn) / 2 + 1.9)         # how far from the IC's middle a rail passes its name
    signal = d.enable()

    # Room between the last input capacitor and the pins: its text, the enable signal, the NR capacitor
    room = max(pitch(d.cin), clear - reach)
    if signal:
        room = max(room, width(signal[0]) + (1.27 if signal[1] == "local" else 6.35))
    if any(name == "NR" for _, name, *_ in pins):
        room = max(room, NR_CAP + pitch(d.cin))
    x = LEFT + pitch(d.cin) * (len(d.cin) - 1) + room + reach
    layout = Layout(s, x, half, reach, {})
    for _, name, px, py, stacked in pins:
        if not stacked:
            layout.pins.setdefault(name, []).append((round(x + px, 3), round(BUS + py, 3)))

    grounded = [layout.pins[n][0] for n in d.grounded() if n in layout.pins]
    nr = layout.pin("NR")
    s.bus = BUS
    s.gnd = max(BUS + (20.32 if d.fb else 15.24), *(y + 2.54 for _, y in grounded), nr[1] + 10.16 if nr else 0)
    s.symbol(lib_id(part), x, BUS, f"U{d.ref_u}", [p[0] for p in pins], {"Value": part.mpn, **part.fields},
             {"Reference": Text(x, BUS - 6.8, 1.27), "Value": Text(x, BUS - 4.5, 1.27)})
    draw_input(d, layout, room)
    draw_ground(s, sorted(grounded, key=lambda p: p[1]))
    draw_output(d, layout, clear)
    d.draw_more(layout)
    for name in d.left_open():
        for at in layout.pins.get(name, []):
            s.no_connect(*at)
    s.note("\n".join(d.notes), x - half, s.gnd + 6.35 + 1.03 * len(d.notes))


def draw_input(d: "LinearRegulator", layout: Layout, room: float) -> None:
    s = layout.sheet
    lx = layout.x - layout.reach
    end = lx
    enable, signal = layout.pin("EN"), d.enable()
    if enable and signal:
        x = lx - (width(signal[0]) if signal[1] == "local" else 2.54)
        s.wire(enable, (x, enable[1]))
        s.port(signal[0], signal[1], x, enable[1])
    elif enable:
        end = lx - 2.54
        s.wire(enable, (end, enable[1]), (end, BUS))
        s.junction(end, BUS)
        s.wire((end, BUS), (lx, BUS))
    s.input_bank(d.in_rail, list(enumerate(d.cin, d.ref_c)), lx - room, end, BUS - 5.08, pitch(d.cin),
                 STAGGER if len(d.cin) > 1 else 0)


def draw_ground(s: Sheet, pins: list[tuple[float, float]]) -> None:
    """All pins into one column, from top to bottom."""
    if not pins:
        return
    column = pins[0][0] + 2.54
    for i, (x, y) in enumerate(pins):
        s.wire((x, y), (column, y))
        if i:
            s.wire((column, pins[i - 1][1]), (column, y))
            s.junction(column, y)
    s.ground(column, pins[-1][1])


def draw_output(d: "LinearRegulator", layout: Layout, clear: float) -> None:
    s = layout.sheet
    rx = layout.x + layout.reach
    start = rx
    first = max(rx + 7.62, layout.x + clear)        # clear of the ground column and the part number
    sense = layout.pin(*SENSE)
    if d.fb:
        start = draw_divider(d, layout)
        first = max(first, start + 8.89)
    elif sense:
        start = rx + 2.54
        s.wire(sense, (start, sense[1]), (start, BUS))
        s.wire((rx, BUS), (start, BUS))
        s.junction(start, BUS)
    s.output_bank(d.out_rail, list(enumerate(d.cout, d.ref_c + len(d.cin))), start, first, BUS - 5.08,
                  pitch(d.cout), STAGGER if len(d.cout) > 1 else 0)


def draw_divider(d: "LinearRegulator", layout: Layout) -> float:
    """The output divider and the wire from its tap to FB or ADJ. Returns its x."""
    s = layout.sheet
    feedback = layout.pin(*FEEDBACK)
    assert d.fb and feedback
    rx, y = feedback
    name = d.inner_net("ADJ" if "ADJ" in layout.pins else "FB")
    bend, tap = rx + width(name, 0.635) + 1.27, BUS + 10.16
    x = bend + 3.81
    s.wire(feedback, (bend, y), (bend, tap), (x, tap))
    s.small_net(name, rx + 0.635, y)
    s.wire((rx, BUS), (x, BUS))
    s.junction(x, BUS)
    s.resistor(d.fb.top, d.first_r, x, BUS, BUS + 5.08, tap)
    s.junction(x, tap)
    s.resistor(d.fb.bottom, d.first_r + 1, x, tap, tap + 5.08, s.gnd)
    s.rail("GND", x, s.gnd)
    return x
