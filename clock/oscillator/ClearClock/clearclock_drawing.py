"""The layout of the differential oscillator circuits. The two lines leave the pins straight."""
from typing import TYPE_CHECKING

from kicad_blocks import Sheet
from kicad_clock import RAIL, Pair, between, draw_oscillator

if TYPE_CHECKING:
    from clearclock_gen import DiffClock


def draw(d: "DiffClock", s: Sheet) -> None:
    y = 88.9
    up, down = y - 2.54, y + 2.54           # the output pins; VDD and GND are level with them
    s.gnd = down + RAIL if d.pair or d.shunt else y + 10.16
    x = draw_oscillator(d, s, y, up - (RAIL if d.pair or d.shunt or d.bias else 6.35))
    p = Pair(s, x, up, down, d.ref_r, d.ref_c + len(d.bypass), d.net_class, [d.inner_net("OUT"), d.inner_net("LINE")])

    source: list[int] = []
    far: list[int] = []
    if d.series:
        source += p.in_series(d.series)
    if d.pair:
        far += p.columns(d.pair[0], d.rail, d.pair[1])
    if d.shunt:
        (source if d.output == "LVPECL" else far).extend(p.outward(d.shunt))
    if d.across and d.output == "LVDS":
        far += p.across(d.across)
    if d.c_couple:
        p.in_series(d.c_couple)
    if d.bias:
        assert d.bias_net
        far += p.columns(d.bias, d.bias_net)
    if d.across and d.output == "LVPECL":
        far += p.across(d.across)
    p.finish(d.out, d.out_type, [*([f"{between(source)} next to the oscillator"] if source else []),
                                 *([f"{between(far)} next to the receiver"] if far else []), *d.notes])
