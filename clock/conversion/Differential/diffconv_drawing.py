"""The layout of the converter between differential standards."""
from typing import TYPE_CHECKING

from kicad_blocks import Sheet
from kicad_blocks.signals import netclass
from kicad_clock import Pair, between, draw_input, width

if TYPE_CHECKING:
    from diffconv_gen import DiffConverter


def draw(d: "DiffConverter", s: Sheet) -> None:
    """From left to right: what the driver needs, the capacitors, what the receiver needs."""
    y = 88.9
    s.gnd = y + 15.24
    x = 25.4 + (0 if d.in_type == "local" else width(d.in_net + "_P"))
    p = Pair(s, x, y, d.ref_r, d.ref_c, d.net_class, ["", f"{d.out_net}_A", f"{d.out_net}_B"])
    for line, sign in ((p.up, "P"), (p.down, "N")):
        p.x = draw_input(s, f"{d.in_net}_{sign}", d.in_type, x, line)
    if not (d.r_s or d.r_a) and d.net_class != "none" and (d.r_g or d.r_up or (d.r_x and d.x_first)):
        for line in (p.up, p.down):
            netclass(s, d.net_class, p.x + 1.27, line)      # the parts in series bring their own

    near: list[int] = []
    far: list[int] = []
    if d.r_s:
        near += [p.r, p.r + 1]
        p.in_series(d.r_s)
    if d.r_up:
        near += p.columns(d.r_up, d.source_rail, None)
    if d.r_g:
        near += p.columns(None, "", d.r_g)
    if d.r_a:
        near += [p.r, p.r + 1]
        p.in_series(d.r_a)
    if d.r_x and d.x_first:
        far += p.across(d.r_x)
    p.in_series(d.c)
    if d.divider:
        far += p.columns(d.divider.top, d.rail, d.divider.bottom)
    if d.pull:
        far += p.columns(d.pull, d.rail, None)
    if d.r_x and not d.x_first:
        far += p.across(d.r_x)
    p.finish(d.out_net, d.out_type, [*([f"{between(near)} next to the driver"] if near else []),
                                     *([f"{between(far)} next to the receiver"] if far else []), *d.notes])
