"""The layout of the clock buffer."""
from typing import TYPE_CHECKING

from kicad_blocks import Sheet, Text
from kicad_blocks.banks import supply_bank
from kicad_blocks.signals import width

if TYPE_CHECKING:
    from lmk1c_gen import Buffer

X, Y = 127.0, 76.2                  # origin of the symbol: the middle of its top edge
HALF = 15.24                        # from there to the ends of the side pins


def out_y(i: int) -> float:
    return Y + 7.62 + 5.08 * i


def draw(d: "Buffer", s: Sheet) -> None:
    bottom = Y + 2.54 * (2 * d.size + 2)
    s.symbol(d.chip.symbol, X, Y, f"U{d.ref_u}", map(str, range(1, len(d.pins) + 7)),
             {"Value": d.mpn, **d.chip.fields},
             {"Reference": Text(X + 16.51, Y - 5.08, 1.27), "Value": Text(X + 16.51, Y - 2.54, 1.27)})
    supplies(d, s, bottom)
    r = enable(d, s)
    clock_in(d, s)
    low = max(bottom + 17.78, outputs(d, s, r) + 10.16)
    s.note(f"A 100 nF at each VDD pin{f', the series resistors next to U{d.ref_u}' if d.r_s else ''}.",
           X - HALF, low, 1.27)
    s.xs.append(X + 60.96)
    s.ys.append(low + 5.08)


def supplies(d: "Buffer", s: Sheet, bottom: float) -> None:
    """The symbol stacks its supply pins, so there is one VDD wire and one GND wire."""
    bus = Y - 15.24
    supply_bank(s, d.rail, [(d.ref_c + i, c) for i, c in enumerate(d.bypass)], X - 7.62, X, bus)
    s.wire((X, bus), (X, Y - 2.54))
    s.wire((X, bottom + 2.54), (X, bottom + 5.08))
    s.rail("GND", X, bottom + 5.08)


def clock_in(d: "Buffer", s: Sheet) -> None:
    y = Y + 5.08
    wire = max(7.62, width(d.in_net) + 1.27) if d.in_type == "local" else 7.62
    s.wire((X - HALF - wire, y), (X - HALF, y))
    s.port(d.in_net, d.in_type, X - HALF - wire, y)


def enable(d: "Buffer", s: Sheet) -> int:
    """Returns the next free resistor."""
    y, pin = Y + 10.16, X - HALF
    if d.en_signal:
        wire = max(7.62, width(d.en_signal) + 1.27) if d.en_signal_type == "local" else 7.62
        s.wire((pin - wire, y), (pin, y))
        s.port(d.en_signal, d.en_signal_type, pin - wire, y)
        return d.ref_r
    x = pin - 10.16
    s.wire((x + 2.54, y), (pin, y))
    s.small_net(f"U{d.ref_u}_1G", x + 3.175, y)
    s.resistor_flat(d.r_up, d.ref_r, x, y)
    s.wire((x - 3.81, y), (x - 2.54, y))
    s.rail(d.rail, x - 3.81, y, 90)
    return d.ref_r + 1


def outputs(d: "Buffer", s: Sheet, r: int) -> float:
    """Straight to the labels, the series resistors in one column.
    Returns the height of the lowest line."""
    pin = X + HALF
    used = [(i, n) for i, n in enumerate(d.outputs) if n]
    for i in range(d.size):
        if i >= len(d.outputs) or not d.outputs[i]:
            s.no_connect(pin, out_y(i))
    nets = [f"U{d.ref_u}_Y{i}" for i, _ in used]
    x = pin + max(width(n) for n in nets) * 0.6 + 7.62      # room for the net name and the designator
    y = 0.0
    for k, (i, name) in enumerate(used):
        y = out_y(i)
        if not d.r_s:
            end = pin + (max(7.62, width(name) + 1.27) if d.out_type == "local" else 7.62)
            s.wire((pin, y), (end, y))
            s.port(name, d.out_type, pin if d.out_type == "local" else end, y, output=True)
            continue
        s.wire((pin, y), (x - 2.54, y))
        s.small_net(nets[k], pin + 0.635, y)
        s.resistor_flat(d.r_s, r + k, x, y, beside=True)
        s.wire((x + 2.54, y), (x + 7.62, y))
        s.port(name, d.out_type, x + 7.62, y, output=True)
    return y
