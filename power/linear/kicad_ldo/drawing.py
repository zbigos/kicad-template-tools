"""The layout of an LDO's schematic around gigalib's IC symbol."""
import math
from typing import TYPE_CHECKING

from kicad_blocks import Cap, Sheet, Text
from kicad_blocks.symbols import gigalib_symbol, library_pins

if TYPE_CHECKING:
    from .regulator import LinearRegulator

LIBRARY = "TI_LDO"                   # gigalib's symbol library of the regulators
PITCH, STAGGER = 6.35, 5.08          # capacitors of one bank
CAP_Y = 7.62                         # below the input and output rails
Y_IN, IC_X = 88.9, 101.6
Points = dict[str, tuple[float, float]]          # pin name -> where it is on the sheet


def width(name: str, size: float = 1.27) -> float:
    """Length of a net name, rounded up to the grid."""
    return math.ceil((0.95 * size * len(name) + 1.27) / 1.27) * 1.27


def room(c: Cap) -> float:
    """Width a capacitor and the text beside it take; polarized ones also show their part number."""
    return 11.43 if c.esr is not None else 6.35


def draw(d: "LinearRegulator", s: Sheet) -> None:
    lib = f"{LIBRARY}:{d.ic.part.mpn}"
    symbol = gigalib_symbol(lib)
    assert isinstance(symbol, list)
    pins = library_pins(symbol)
    named: Points = {}
    for p in pins:
        named.setdefault(p.name, (p.x, p.y))
    ic_y = Y_IN + named["IN"][1]
    at = {name: (round(IC_X + x, 3), round(ic_y - y, 3)) for name, (x, y) in named.items()}
    stagger = STAGGER if max(len(d.cin), len(d.cout)) > 1 else 0
    grounds = [at[n] for n in ("GND", "EP") if n in at]
    lowest = max([Y_IN + CAP_Y + 2.54 + stagger, *(y for _, y in grounds),
                  Y_IN + (16.51 if d.fb else 12.7)])
    s.gnd = lowest + 2.54
    s.symbol(lib, IC_X, ic_y, f"U{d.ref_u}", [p.number for p in pins],
             {"Value": d.ic.part.mpn, **d.ic.part.fields},
             {"Reference": Text(IC_X, Y_IN - 6.9, 1.27), "Value": Text(IC_X, Y_IN - 4.6, 1.27)})
    for x, y in grounds:
        s.ground(x, y)
    left = draw_input(d, s, at)
    s.note("\n".join(d.notes), left, s.gnd + 6.35 + 1.03 * len(d.notes))
    draw_output(d, s, at)


def draw_input(d: "LinearRegulator", s: Sheet, at: Points) -> float:
    """Input bank beside the IN pin, then EN. Returns the left end."""
    pin_x = at["IN"][0]
    pitch = max(PITCH, *(room(c) for c in d.cin))
    last = pin_x - room(d.cin[-1])
    xs = [last - pitch * (len(d.cin) - 1 - i) for i in range(len(d.cin))]
    signal = d.enable() if "EN" in at else None
    s.wire((xs[0], Y_IN - 2.54), (xs[0], Y_IN))
    s.rail(d.in_rail, xs[0], Y_IN - 2.54)
    s.wire(*((x, Y_IN) for x in xs))
    for i, (c, x) in enumerate(zip(d.cin, xs)):
        drop = STAGGER if (len(xs) - 1 - i) % 2 else 0
        s.cap_to_ground(c, d.ref_c + i, x, Y_IN, Y_IN + CAP_Y + drop)
        s.junction(x, Y_IN)
    if "EN" in at and not signal:
        tie, en = pin_x - 2.54, at["EN"][1]
        s.wire((xs[-1], Y_IN), (tie, Y_IN), (pin_x, Y_IN))
        s.wire((pin_x, en), (tie, en))
        s.wire((tie, en), (tie, Y_IN))
        s.junction(tie, Y_IN)
        return xs[0]
    s.wire((xs[-1], Y_IN), (pin_x, Y_IN))
    if signal:
        # a local label reads to the right: it has to end before the first capacitor
        start = xs[0] - (width(signal[0]) + 1.27 if signal[1] == "local" else 5.08)
        s.wire((pin_x, at["EN"][1]), (start, at["EN"][1]))
        s.port(signal[0], signal[1], start, at["EN"][1])
    return xs[0]


def draw_output(d: "LinearRegulator", s: Sheet, at: Points) -> None:
    """The divider or the sense wire, then the output bank."""
    rx, out = at["OUT"]
    end = rx
    if d.fb:
        name = d.inner_net("ADJ" if "ADJ" in at else "FB")
        end = rx + max(10.16, width(name, 0.635) + 5.08)        # past the net name
        tap = out + 10.16
        if "ADJ" in at:                             # leaves the bottom of the IC
            x, y = at["ADJ"]
            s.wire((x, y), (x, tap), (end, tap))
            s.small_net(name, x + 0.635, tap)
        else:
            _, fb = at["FB"]
            turn = end - 2.54
            s.wire((rx, fb), (turn, fb), (turn, tap), (end, tap))
            s.small_net(name, rx + 0.635, fb)
        s.resistor(d.fb.top, d.first_r, end, out, out + 5.08, tap)
        s.resistor(d.fb.bottom, d.first_r + 1, end, tap, tap + 3.81, s.gnd)
        s.rail("GND", end, s.gnd)
        s.junction(end, tap)
        s.junction(end, out)
    elif "SNS" in at:                               # sense, tied to the output
        end = rx + 2.54
        s.wire(at["SNS"], (end, at["SNS"][1]), (end, out))
        s.junction(end, out)
    pitch = max(PITCH, *(room(c) for c in d.cout))
    xs = [end + 7.62 + pitch * i for i in range(len(d.cout))]
    s.wire((rx, out), (end, out), (xs[0], out))
    s.wire(*((x, out) for x in xs))
    for i, (c, x) in enumerate(zip(d.cout, xs)):
        s.cap_to_ground(c, d.ref_c + len(d.cin) + i, x, out, out + CAP_Y + (STAGGER if i % 2 else 0))
        s.junction(x, out)
    s.wire((xs[-1], out - 2.54), (xs[-1], out))
    s.rail(d.out_rail, xs[-1], out - 2.54)
