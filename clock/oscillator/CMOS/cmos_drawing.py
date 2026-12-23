"""The layout of the CMOS oscillator circuit."""
from typing import TYPE_CHECKING

from kicad_blocks import Sheet
from kicad_clock import draw_label, draw_oscillator, part_flat, width

if TYPE_CHECKING:
    from cmos_gen import Clock


def draw(d: "Clock", s: Sheet) -> None:
    y = 88.9
    s.gnd = y + 10.16
    x = draw_oscillator(d, s, y, y - 6.35)
    if d.r_s:
        net = d.inner_net("OUT")
        r = x + 1.27 + width(net, 0.635)
        s.wire((x, y), (r, y))
        s.small_net(net, x + 1.27, y)
        part_flat(s, d.r_s, d.ref_r, r + 2.54, y)
        x = r + 5.08
    draw_label(s, d.out, d.out_type, x, y)
    first = f"Put {'R' + str(d.ref_r) if d.r_s else 'the load'} next to the oscillator"
    s.note(f"{first}\nLoad: {d.osc.fields['Output load']}", x + (-5.08 if d.r_s else 1.27), y + 5.08)
