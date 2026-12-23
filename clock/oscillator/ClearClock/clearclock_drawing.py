"""The layout of the differential oscillator circuits."""
from typing import TYPE_CHECKING

from kicad_blocks import Sheet
from kicad_clock import Pair, between, draw_oscillator

if TYPE_CHECKING:
    from clearclock_gen import DiffClock


def draw(d: "DiffClock", s: Sheet) -> None:
    y = 88.9
    s.gnd = y + 15.24 if d.pair or d.shunt else y + 10.16
    x = draw_oscillator(d, s, y, y - (15.24 if d.pair or d.bias else 8.89))
    p = Pair(s, x + 2.54, y, d.ref_r, d.ref_c + len(d.bypass), d.net_class, [d.inner_net("OUT"), d.inner_net("LINE")])
    for pin, line in ((y - 2.54, p.up), (y + 2.54, p.down)):
        s.wire((x, pin), (p.x, pin), (p.x, line))

    source, far = "", ""
    if d.series:
        source = between([p.r, p.r + 1])
        p.in_series(d.series)
    if d.pair:
        far = between(p.columns(d.pair[0], d.rail, d.pair[1]))
    if d.shunt:
        refs = between(p.columns(None, "", d.shunt))
        if d.output == "LVPECL":
            source = refs
        else:
            far = refs
    if d.across and d.output == "LVDS":
        far = between(p.across(d.across))
    if d.c_couple:
        p.in_series(d.c_couple)
    if d.bias:
        assert d.bias_net
        far = between(p.columns(d.bias, d.bias_net, None))
    if d.across and d.output == "LVPECL":
        far = between(p.across(d.across))

    notes = [*([f"{source} next to the oscillator"] if source else []), *([f"{far} next to the receiver"] if far else []),
             *d.notes]
    p.finish(d.out, d.out_type, notes)
