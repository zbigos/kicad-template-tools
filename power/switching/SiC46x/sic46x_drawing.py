"""The layout of the SiC46x schematic: the shared one, plus ripple injection and compensation, all wired."""
from collections.abc import Iterator
from typing import TYPE_CHECKING

from kicad_blocks import Sheet
from kicad_buck.microbuck_drawing import RX, SW, X, Y, draw_output, draw_power_good, pg_end, room
from kicad_buck.wide_drawing import draw_common, extra_caps, title

if TYPE_CHECKING:
    from sic46x_gen import Buck

ULTRA, VSNS, FB, PG, COMP = (Y + 2.54 * row for row in (6, 10, 11, 16, 12))
NET = Y + 17.78                     # the line of Rx and Cx, under the switch node


def draw(d: "Buck", s: Sheet) -> None:
    refs_r = draw_common(d, s, {"EN": 3, "GL": 14}, Y + 50.8)
    refs_c = extra_caps(d)
    if d.mode == "ultrasonic":                  # to VDD, by name
        name = d.inner_net("VDD")
        x = X - 15.24
        s.wire((x - room(name), ULTRA), (x, ULTRA))
        s.small_net(name, x - room(name), ULTRA)
    else:
        s.no_connect(X - 15.24, ULTRA)

    # Under the switch node: SW - Rx - node - Cx - VOUT, with Cy from the node down to VSNS.
    tap = RX + room(d.inner_net("SW")) + 3.81
    coil = tap + 5.08
    node = tap + 7.62 + max(6.35, room(d.inner_net("RN")) + 3.81)
    out = node + 17.78
    comp = max(pg_end(d), RX + room(d.inner_net("COMP")) + 5.08)     # past PGOOD, which it crosses
    draw_output(d, s, refs_c, None, FB, max(out + 7.62, comp + room(d.inner_net("CC")) + 13.97), first_c=4,
                coil_x=coil, sw_taps=(tap,), out_taps=(out,), ff_min=out + 7.62)
    draw_power_good(d, s, refs_r, PG)
    ripple(d, s, refs_r, refs_c, tap, node, out)
    compensation(d, s, refs_r, refs_c, comp)
    title(d, s, f"current limit {d.k_lim / d.r_ilim.ohms:.1f} A valley")


def ripple(d: "Buck", s: Sheet, refs_r: Iterator[int], refs_c: Iterator[int],
           tap: float, node: float, out: float) -> None:
    rx, cx, cy = tap + 7.62, node + 11.43, NET + 3.81
    s.wire((tap, SW), (tap, NET), (rx - 2.54, NET))
    s.resistor_flat(d.r_x, next(refs_r), rx, NET)
    s.wire((rx + 2.54, NET), (node, NET), (cx - 2.54, NET))
    s.small_net(d.inner_net("RN"), rx + 2.794, NET)
    s.junction(node, NET)
    s.cap_flat(d.c_x, next(refs_c), cx, NET)
    s.wire((cx + 2.54, NET), (out, NET), (out, SW))
    s.wire((node, NET), (node, cy - 2.54))
    s.cap(d.c_y, next(refs_c), node, cy)
    s.wire((node, cy + 2.54), (node, VSNS), (RX, VSNS))
    s.small_net(d.inner_net("VSNS"), RX + 1.27, VSNS)


def compensation(d: "Buck", s: Sheet, refs_r: Iterator[int], refs_c: Iterator[int], x: float) -> None:
    """COMP - Rcomp - Ccomp - GND, with a step between the two for the name of their net."""
    name = d.inner_net("CC")
    r_y, c_y = COMP + 3.81, s.gnd - 3.81
    mid, right = c_y - 3.81, x + room(name) + 1.27
    s.wire((RX, COMP), (x, COMP))
    s.small_net(d.inner_net("COMP"), RX + 1.27, COMP)
    s.resistor(d.r_comp, next(refs_r), x, COMP, r_y, mid)
    s.wire((x, mid), (right, mid), (right, c_y - 2.54))
    s.small_net(name, x + 0.254, mid)
    s.cap(d.c_comp, next(refs_c), right, c_y)
    s.wire((right, c_y + 2.54), (right, s.gnd))
    s.rail("GND", right, s.gnd)
