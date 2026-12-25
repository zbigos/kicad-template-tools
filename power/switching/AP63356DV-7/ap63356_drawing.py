"""The layout of the AP63356's schematic. The symbol is gigalib's."""
import math
from collections.abc import Iterator
from typing import TYPE_CHECKING

from kicad_blocks import Sheet, Text

if TYPE_CHECKING:
    from ap63356_gen import Buck

X, Y = 127.0, 76.2                  # the symbol's origin, level with the VIN pin
LX, RX = X - 12.7, X + 12.7         # pin ends
EN, COMP, SW, FB, PG = (Y + 2.54 * row for row in (3, 6, 3, 6, 8))
GND = Y + 33.02                     # one line for all GND symbols


def room(text: str, per_char: float = 0.55) -> float:
    """Length taken by a label, on the 1.27 mm grid. 0.55 mm per character is 25 mil text."""
    return 1.27 * math.ceil((per_char * len(text) + 1.27) / 1.27)


def draw(d: "Buck", s: Sheet) -> None:
    s.gnd = GND
    refs_c = iter(range(d.ref_c + 1 + len(d.cout) + len(d.cin), 10000))
    refs_r = iter(range(d.ref_r + 2, 10000))
    s.part(d.ic, f"U{d.ref_u}", X, Y, 0, {"Reference": Text(X, Y - 8.89, 1.27), "Value": Text(X, Y - 6.35, 1.27),
                                          "Spec": Text(X, Y - 3.81)}, "123456789")
    s.wire((X, Y + 30.48), (X, GND))
    s.rail("GND", X, GND)

    left = draw_compensation(d, s, refs_c, refs_r)
    left = draw_enable(d, s, left, refs_r)
    s.bus = Y
    x_last = left - 10.16
    s.input_bank(d.in_rail, list(enumerate(d.cin, d.ref_c + 1 + len(d.cout))), x_last, LX, Y - 5.08)
    draw_output(d, s, refs_c, refs_r)

    s.note(f"U{d.ref_u}: 450 kHz, forced PWM, {'external' if d.external else 'internal'} compensation",
           X - 12.7, Y + 43.18)


def draw_compensation(d: "Buck", s: Sheet, refs_c: Iterator[int], refs_r: Iterator[int]) -> float:
    """COMP to GND, or the RC network. Returns the leftmost column used."""
    node = d.inner_net("CC")        # between r_comp and c_comp
    x = LX - max(7.62, room(node) + 3.81)
    if not d.comp:
        s.wire((LX, COMP), (LX - 2.54, COMP))
        s.ground(LX - 2.54, COMP)
        return LX - 2.54
    r, c = d.comp
    s.wire((LX, COMP), (x, COMP))
    s.resistor(r, next(refs_r), x, COMP, COMP + 5.08, COMP + 8.89)
    s.cap_to_ground(c, next(refs_c), x, COMP + 8.89, COMP + 11.43)
    s.wire((x, COMP + 8.89), (x + 1.27, COMP + 8.89))     # a stub, so the name clears the wire
    s.junction(x, COMP + 8.89)
    s.small_net(node, x + 1.27, COMP + 8.89)
    if not d.comp_hf:
        return x
    hf = x - 10.16
    s.wire((x, COMP), (hf, COMP))
    s.junction(x, COMP)
    s.cap_to_ground(d.comp_hf, next(refs_c), hf, COMP, COMP + 11.43)
    return hf


def draw_enable(d: "Buck", s: Sheet, left: float, refs_r: Iterator[int]) -> float:
    """EN to VIN, to a UVLO divider or to a label. Returns the leftmost column used."""
    if d.en_signal:
        # a local label sits on its wire, the others extend to the left of it
        x = LX - (room(d.en_signal, 1.1) if d.en_signal_type == "local" else 2.54)
        s.wire((x, EN), (LX, EN))
        s.port(d.en_signal, d.en_signal_type, x, EN)
        return min(left, LX - room(d.en_signal, 1.1) - 2.54)
    if not d.en:
        x = LX - 5.08
        s.wire((LX, EN), (x, EN), (x, Y))
        s.junction(x, Y)
        return min(left, x)
    x = min(left - 10.16, LX - 17.78)
    s.resistor(d.en.top, next(refs_r), x, Y, Y + 3.81, EN)
    s.junction(x, Y)
    s.wire((x, EN), (LX, EN))
    s.junction(x, EN)
    s.label(d.net("EN"), x + 0.635, EN, 0.635)
    s.resistor(d.en.bottom, next(refs_r), x, EN, EN + 5.08, GND)
    s.rail("GND", x, GND)
    return x


def draw_output(d: "Buck", s: Sheet, refs_c: Iterator[int], refs_r: Iterator[int]) -> None:
    """Boot capacitor, inductor, feedback, power-good and the output bank."""
    boot = RX + 5.08
    s.cap(d.boot, d.ref_c, boot, Y + 3.81)
    s.wire((RX, Y), (boot, Y), (boot, Y + 1.27))
    s.wire((boot, Y + 6.35), (boot, SW))
    s.small_net(d.inner_net("BST"), RX + 0.254, Y)

    sw, fb = d.inner_net("SW"), d.inner_net("FB")
    coil = boot + 6.35 + max(7.62, room(sw) + 2.54)
    s.wire((RX, SW), (boot, SW), (coil - 2.54, SW))
    s.junction(boot, SW)
    s.small_net(sw, boot + 6.35, SW)
    s.coil(d.coil, d.ref_l, coil, SW)

    ff_x = max(coil + 7.62, RX + room(fb) + 5.08)
    fb_x = ff_x + 10.16 if d.ff else ff_x
    fb_x = max(fb_x, pg_end(d))
    s.wire((coil + 2.54, SW), (ff_x, SW), (fb_x, SW))
    s.junction(fb_x, SW)
    s.resistor(d.fb.top, d.ref_r, fb_x, SW, SW + 3.81, FB)
    s.wire((RX, FB), (ff_x, FB), (fb_x, FB))
    s.small_net(fb, RX + 1.27, FB)
    s.junction(fb_x, FB)
    s.resistor(d.fb.bottom, d.ref_r + 1, fb_x, FB, FB + 5.08, GND)
    s.rail("GND", fb_x, GND)
    if d.ff:
        s.cap(d.ff, next(refs_c), ff_x, SW + 3.81)
        s.wire((ff_x, SW), (ff_x, SW + 1.27))
        s.wire((ff_x, SW + 6.35), (ff_x, FB))
        s.junction(ff_x, SW)
        s.junction(ff_x, FB)

    draw_power_good(d, s, refs_r)
    s.bus = SW
    s.output_bank(d.out_rail, list(enumerate(d.cout, d.ref_c + 1)), fb_x, fb_x + 12.7, SW - 5.08)


def pg_resistor_x(d: "Buck") -> float:
    """The pull-up's column. A local label lies on the wire before it, in 50 mil text."""
    return RX + room(d.net("PG"), 1.1 if d.pg_type == "local" else 0.55) + 6.35


def pg_end(d: "Buck") -> float:
    """The first column that the PG net's names leave free for the feedback divider."""
    label = room(d.net("PG"), 1.1)
    if not (d.r_pg and d.pg_net):
        return RX + label + (7.62 if d.pg_type != "local" else 5.08)
    x = pg_resistor_x(d)
    port = x + label if d.pg_type != "local" else x
    return max(port, x + 5.08 + room(d.pg_net, 1.1)) + 7.62


def draw_power_good(d: "Buck", s: Sheet, refs_r: Iterator[int]) -> None:
    name = d.net("PG")
    if d.r_pg and d.pg_net:
        x = pg_resistor_x(d)
        s.wire((RX, PG), (x - 2.54, PG))
        if d.pg_type == "local":
            s.label(name, RX + 1.27, PG)
        else:
            s.wire((x - 2.54, PG), (x - 2.54, PG + 5.08), (x, PG + 5.08))
            s.junction(x - 2.54, PG)
            s.port(name, d.pg_type, x, PG + 5.08, output=True)
        s.resistor_flat(d.r_pg, next(refs_r), x, PG)
        s.wire((x + 2.54, PG), (x + 5.08, PG))
        s.rail(d.pg_net, x + 5.08, PG, 270)
        return
    end = RX + (room(name, 1.1) + 1.27 if d.pg_type == "local" else 2.54)
    s.wire((RX, PG), (end, PG))
    if d.pg_type == "local":
        s.label(name, end, PG, end=True)
    else:
        s.port(name, d.pg_type, end, PG, output=True)
