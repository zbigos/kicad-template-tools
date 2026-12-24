"""What the oscillator drawings have in common. The oscillator's symbol is gigalib's own: VDD, enable
and GND on the left at y - 2.54, y and y + 2.54, outputs on the right."""
from typing import TYPE_CHECKING

from kicad_blocks import Sheet, Text

from .labels import width

if TYPE_CHECKING:
    from .oscillator import Oscillator

HALF, ROW = 10.16, 2.54             # symbol centre to pin ends, and between pins
PITCH = 7.62


def draw_oscillator(d: "Oscillator", s: Sheet, y: float, rail_y: float) -> float:
    """The bypass capacitors, the enable and the oscillator. Set s.gnd first. Returns the x of the
    output pins."""
    vdd = y - ROW
    caps = [30.48 + PITCH * i for i in range(len(d.bypass))]
    turn = caps[-1] + PITCH                     # where the enable or GND turns
    local = d.en_signal_type == "local"
    if d.en_signal:
        start = turn + (0 if local else width(d.en_signal))
        turn = start + (width(d.en_signal) if local else 2.54)
    left = turn + ROW
    x = left + HALF

    # Supply
    s.wire((caps[0], rail_y), (caps[0], vdd))
    s.rail(d.rail, caps[0], rail_y)
    stops = [*caps, *([turn] if not d.en_signal and not d.active_low else []), left]
    s.wire(*((at, vdd) for at in stops))
    for i, (c, at) in enumerate(zip(d.bypass, caps)):
        s.cap_to_ground(c, d.ref_c + i, at, vdd, vdd + 5.08)
        s.junction(at, vdd)

    # Enable and GND
    s.wire((left, y + ROW), (turn, y + ROW))
    s.ground(turn, y + ROW)
    if d.en_signal:
        s.wire((left, y), (start, y))
        s.port(d.en_signal, d.en_signal_type, start, y)
    else:
        level = y + ROW if d.active_low else vdd
        s.wire((left, y), (turn, y), (turn, level))
        s.junction(turn, level)

    p = d.osc
    s.symbol(p.symbol, x, y, f"X{d.ref_x}", d.pins, {"Value": p.mpn, **p.fields},
             {"Reference": Text(x, y - 9.4, 1.27), "Value": Text(x, y - 7.1, 1.27), "Spec": Text(x, y + 4.9)})
    return x + HALF
