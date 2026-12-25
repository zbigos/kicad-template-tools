"""The layout of the inverting AP63356: the buck's, with the negative rail where its ground was."""
import math
from typing import TYPE_CHECKING

from ap63356_drawing import room
from kicad_blocks import LEFT, PITCH, Cap, Sheet, Text

if TYPE_CHECKING:
    from ap63356_inv_gen import Inverter

Y = 76.2                            # the symbol's origin, level with the VIN pin
EN, COMP, SW, FB, PG = (Y + 2.54 * row for row in (3, 6, 3, 6, 8))
LOW = Y + 33.02                     # one line for the symbols below


def to_neg(d: "Inverter", s: Sheet, x: float, y: float) -> None:
    """Wire from y down to a symbol of the negative rail."""
    s.wire((x, y), (x, LOW))
    s.rail(d.out_rail, x, LOW, 180, below=True)


def shunt(d: "Inverter", s: Sheet, c: Cap, ref: int, x: float, top: float) -> None:
    """A capacitor from the wire at y = top down to the negative rail."""
    s.cap(c, ref, x, top + 5.08)
    s.wire((x, top), (x, top + 2.54))
    to_neg(d, s, x, top + 7.62)


def apart(d: "Inverter") -> float:
    """How far apart two symbols of the negative rail must be, for their names."""
    return max(PITCH, room(d.out_rail, 1.1))


def origin(d: "Inverter") -> float:
    """The symbol's x. The buck's, unless long rail names need more room on the left."""
    need = 12.7 + 10.16 + 2 * apart(d) + apart(d) * len(d.cin) + PITCH * len(d.bulk) + 16
    return max(127.0, 1.27 * math.ceil((need + 15) / 1.27))


def draw(d: "Inverter", s: Sheet) -> None:
    cx = origin(d)
    lx, rx = cx - 12.7, cx + 12.7                     # pin ends
    s.gnd = LOW
    first_out = d.ref_c + 1
    first_in = first_out + len(d.cout)
    first_bulk = first_in + len(d.cin)
    first_ff = first_bulk + len(d.bulk)
    s.part(d.ic, f"U{d.ref_u}", cx, Y, 0, {"Reference": Text(cx, Y - 8.89, 1.27), "Value": Text(cx, Y - 6.35, 1.27),
                                          "Spec": Text(cx, Y - 3.81)}, "123456789")
    to_neg(d, s, cx, Y + 30.48)                      # the chip's GND pin
    comp = min(lx - 2.54, cx - apart(d))
    s.wire((lx, COMP), (comp, COMP))
    to_neg(d, s, comp, COMP)
    s.no_connect(rx, PG)

    # EN: a wire to VIN, or the divider down to the negative rail
    left = lx - 5.08
    if d.en:
        left = min(lx - 17.78, comp - apart(d))
        s.resistor(d.en.top, d.ref_r + 2, left, Y, Y + 3.81, EN)
        s.wire((left, EN), (lx, EN))
        s.junction(left, EN)
        s.label(d.net("EN"), left + 0.635, EN, 0.635)
        s.resistor(d.en.bottom, d.ref_r + 3, left, EN, EN + 5.08, LOW)
        s.rail(d.out_rail, left, LOW, 180, below=True)
    else:
        s.wire((lx, EN), (left, EN), (left, Y))
    s.junction(left, Y)

    # VIN: the capacitors to the negative rail next to the chip, then those to ground
    x = min(left - (max(10.16, apart(d)) if d.en else 10.16), comp - apart(d))
    wire_from = lx
    for ref, c in reversed(list(enumerate(d.cin, first_in))):
        s.wire((wire_from, Y), (x, Y))
        s.junction(x, Y)
        shunt(d, s, c, ref, x, Y)
        wire_from, x = x, x - apart(d)
    x -= 7.62                                       # a gap between the two groups
    for ref, c in reversed(list(enumerate(d.bulk, first_bulk))):
        s.wire((wire_from, Y), (x, Y))
        s.junction(x, Y)
        s.cap(c, ref, x, Y + 5.08)
        s.wire((x, Y), (x, Y + 2.54))
        s.ground(x, Y + 7.62)
        wire_from, x = x, x - PITCH
    s.wire((wire_from, Y), (wire_from, Y - 5.08))
    s.rail(d.in_rail, wire_from, Y - 5.08)
    s.xs.append(wire_from - 7.62)

    draw_output(d, s, rx, first_out, first_ff)
    s.note(f"U{d.ref_u}: 450 kHz, {d.mode}. Inverting buck-boost: GND of the chip is {d.out_rail}",
           cx - 12.7, Y + 43.18)
    s.note(f"Pin 8, COMP, the chip's copper area and its vias are {d.out_rail}, not ground.",
           cx - 12.7, Y + 45.72)


def draw_output(d: "Inverter", s: Sheet, rx: float, first_out: int, first_ff: int) -> None:
    """Boot capacitor and coil; system ground on top, the negative rail below."""
    boot = rx + 5.08
    s.cap(d.boot, d.ref_c, boot, Y + 3.81)
    s.wire((rx, Y), (boot, Y), (boot, Y + 1.27))
    s.wire((boot, Y + 6.35), (boot, SW))
    s.small_net(d.inner_net("BST"), rx + 0.254, Y)

    sw, fb = d.inner_net("SW"), d.inner_net("FB")
    coil = boot + 6.35 + max(12.7, room(sw) + 2.54)
    s.wire((rx, SW), (boot, SW), (coil - 2.54, SW))
    s.junction(boot, SW)
    s.small_net(sw, boot + 6.35, SW)
    s.coil(d.coil, d.ref_l, coil, SW)

    ff_x = coil + 10.16
    fb_x = ff_x + 10.16 if d.ff else ff_x
    s.wire((coil + 2.54, SW), (ff_x, SW), (fb_x, SW))
    s.resistor(d.fb.top, d.ref_r, fb_x, SW, SW + 3.81, FB)
    s.wire((rx, FB), (ff_x, FB), (fb_x, FB))
    s.small_net(fb, rx + 1.27, FB)
    s.junction(fb_x, FB)
    s.resistor(d.fb.bottom, d.ref_r + 1, fb_x, FB, FB + 5.08, LOW)
    s.rail(d.out_rail, fb_x, LOW, 180, below=True)
    if d.ff:
        s.cap(d.ff, first_ff, ff_x, SW + 3.81)
        s.wire((ff_x, SW), (ff_x, SW + 1.27))
        s.wire((ff_x, SW + 6.35), (ff_x, FB))
        s.junction(ff_x, SW)
        s.junction(ff_x, FB)

    s.junction(fb_x, SW)
    x = fb_x
    for i, (ref, c) in enumerate(enumerate(d.cout, first_out)):
        x_next = fb_x + max(12.7, apart(d)) + apart(d) * i
        s.wire((x, SW), (x_next, SW))
        x = x_next
        s.junction(x, SW)
        shunt(d, s, c, ref, x, SW)
    if d.diode:                                     # cathode on ground, anode on the negative rail
        x_next = x + max(10.16, apart(d))
        s.wire((x, SW), (x_next, SW))
        x = x_next
        s.junction(x, SW)
        s.part(d.diode, f"D{d.ref_d}", x, SW + 5.08, 270,
               {"Reference": Text(x + 2.0, SW + 3.81, 1.27, LEFT), "Spec": Text(x + 2.0, SW + 6.35, justify=LEFT)})
        s.wire((x, SW), (x, SW + 1.27))
        to_neg(d, s, x, SW + 8.89)
    s.wire((x, SW), (x + 10.16, SW), (x + 10.16, SW + 2.54))
    s.rail("GND", x + 10.16, SW + 2.54)
