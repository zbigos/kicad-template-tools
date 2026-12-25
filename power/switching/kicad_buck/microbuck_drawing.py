"""Drawing shared by the Vishay microBUCK templates: enable, boot, output, feedback and power-good."""
import math
from collections.abc import Iterator

from kicad_blocks import Sheet, Text

from .microbuck import Microbuck

X, Y = 152.4, 76.2                  # the symbol's origin, level with the VIN pin
LX, RX = X - 15.24, X + 15.24       # pin ends
PHASE, SW = Y + 2.54, Y + 7.62      # rows that all the symbols share
TOP = Y - 7.62                      # the wire between the boot capacitor and resistor
GND = Y + 38.1                      # the GND symbols below the output
CAPS, STAGGER = 6.35, 5.08          # capacitor pitch in the banks, every other one lower


def room(text: str, per_char: float = 0.55) -> float:
    """Length taken by a label, on the 1.27 mm grid. 0.55 mm per character is 25 mil text."""
    return 1.27 * math.ceil((per_char * len(text) + 1.27) / 1.27)


def place(d: Microbuck, s: Sheet, pins: int) -> None:
    """The regulator's symbol, with its part number above it."""
    s.part(d.ic, f"U{d.ref_u}", X, Y, 0, {"Reference": Text(X, Y - 8.89, 1.27), "Value": Text(X, Y - 6.35, 1.27)},
           [str(n) for n in range(1, pins + 1)])


def draw_enable(d: Microbuck, s: Sheet, left: float, y: float, top: float = Y) -> float:
    """EN to VIN (joining at height `top`) or to a label. Returns the leftmost column used."""
    if not d.en_signal:
        x = LX - 5.08
        s.wire((LX, y), (x, y), (x, top))
        s.junction(x, top)
        return left
    x = LX - (room(d.en_signal, 1.1) if d.en_signal_type == "local" else 2.54)
    s.wire((x, y), (LX, y))
    s.port(d.en_signal, d.en_signal_type, x, y)
    return min(left, LX - room(d.en_signal, 1.1) - 2.54)


def draw_boot(d: Microbuck, s: Sheet) -> None:
    """BOOT - capacitor - resistor - PHASE: the two side by side above their pins."""
    x_cap = RX + max(10.16, room(d.inner_net("BOOT")) + 1.27)
    x_res = x_cap + max(7.62, room(d.inner_net("BR")) + 1.27)
    s.wire((RX, Y), (x_cap, Y), (x_cap, Y - 1.27))
    s.cap(d.boot, d.ref_c, x_cap, Y - 3.81)
    s.wire((x_cap, Y - 6.35), (x_cap, TOP), (x_res, TOP))
    s.resistor(d.r_boot, d.ref_r + 4, x_res, TOP, Y - 3.81, PHASE)
    s.wire((x_res, PHASE), (RX, PHASE))
    s.small_net(d.inner_net("BOOT"), RX + 0.254, Y)
    s.small_net(d.inner_net("PH"), RX + 0.254, PHASE)
    s.small_net(d.inner_net("BR"), x_cap + 0.254, TOP)


def draw_output(d: Microbuck, s: Sheet, refs_c: Iterator[int], sense_y: float | None, fb_y: float, clear: float = 0, first_c: int = 3,
                coil_x: float = 0, sw_taps: tuple[float, ...] = (), out_taps: tuple[float, ...] = (), ff_min: float = 0) -> None:
    """Inductor, sense pin, feedback divider and the output bank. The taps are where the caller's wires
    leave the switch node and the output."""
    sw, fb = d.inner_net("SW"), d.inner_net("FB")
    coil = max(coil_x, RX + max(12.7, room(sw) + 5.08))
    s.wire((RX, SW), *((x, SW) for x in sw_taps), (coil - 2.54, SW))
    for x in sw_taps:
        s.junction(x, SW)
    s.small_net(sw, RX + 1.27, SW)
    s.coil(d.coil, d.ref_l, coil, SW)

    sense = coil + 7.62
    ff_x = max(sense + 7.62, RX + room(fb) + 5.08, ff_min)
    fb_x = max(ff_x + 10.16 if d.ff else ff_x, pg_end(d), clear)
    s.wire((coil + 2.54, SW), *((x, SW) for x in sorted({sense, ff_x, fb_x, *out_taps})))
    for x in out_taps:
        s.junction(x, SW)
    if sense_y is not None:
        s.wire((RX, sense_y), (sense, sense_y), (sense, SW))
        s.junction(sense, SW)
    s.junction(fb_x, SW)
    s.resistor(d.fb.top, d.ref_r, fb_x, SW, SW + 3.81, fb_y)
    s.wire((RX, fb_y), (ff_x, fb_y), (fb_x, fb_y))
    s.small_net(fb, RX + 1.27, fb_y)
    s.junction(fb_x, fb_y)
    s.resistor(d.fb.bottom, d.ref_r + 1, fb_x, fb_y, fb_y + 5.08, s.gnd)
    s.rail("GND", fb_x, s.gnd)
    if d.ff:
        s.cap(d.ff, next(refs_c), ff_x, SW + 3.81)
        s.wire((ff_x, SW), (ff_x, SW + 1.27))
        s.wire((ff_x, SW + 6.35), (ff_x, fb_y))
        s.junction(ff_x, SW)
        s.junction(ff_x, fb_y)
    s.bus = SW
    first = fb_x + (7.62 if d.ref_r < 99 else 10.16)           # past a long designator
    s.output_bank(d.out_rail, list(enumerate(d.cout, d.ref_c + first_c)), fb_x, first, SW - 5.08, CAPS, STAGGER)


def pg_resistor_x(d: Microbuck) -> float:
    return RX + room(d.net("PG"), 1.1 if d.pg_type == "local" else 0.55) + 6.35


def pg_rail_dx(d: Microbuck) -> float:
    """From the pull-up to its rail symbol, whose name is centred under it."""
    return max(5.08, room(d.pg_net or "", 0.55) - 1.27)


def pg_end(d: Microbuck) -> float:
    """The first column that the PG net's names leave free for the feedback divider."""
    label = room(d.net("PG"), 1.1)
    if not (d.r_pg and d.pg_net):
        return RX + label + (7.62 if d.pg_type != "local" else 5.08)
    x = pg_resistor_x(d)
    port = x + label if d.pg_type != "local" else x
    return max(port, x + pg_rail_dx(d) + room(d.pg_net, 0.55)) + 7.62


def draw_power_good(d: Microbuck, s: Sheet, refs_r: Iterator[int], y: float) -> None:
    name = d.net("PG")
    if d.r_pg and d.pg_net:
        x = pg_resistor_x(d)
        s.wire((RX, y), (x - 2.54, y))
        if d.pg_type == "local":
            s.label(name, RX + 1.27, y)
        else:
            s.wire((x - 2.54, y), (x - 2.54, y + 7.62), (x, y + 7.62))
            s.junction(x - 2.54, y)
            s.port(name, d.pg_type, x, y + 7.62, output=True)
        s.resistor_flat(d.r_pg, next(refs_r), x, y)
        end = x + pg_rail_dx(d)
        s.wire((x + 2.54, y), (end, y), (end, y + 1.27))
        s.rail(d.pg_net, end, y + 1.27, 180, below=True)
        return
    end = RX + (room(name, 1.1) + 1.27 if d.pg_type == "local" else 2.54)
    s.wire((RX, y), (end, y))
    if d.pg_type == "local":
        s.label(name, end, y, end=True)
    else:
        s.port(name, d.pg_type, end, y, output=True)
