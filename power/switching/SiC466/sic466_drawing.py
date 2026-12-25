"""The layout of the SiC466 schematic: the shared one, with ILIMIT strapped."""
from typing import TYPE_CHECKING

from kicad_blocks import Sheet
from kicad_buck.microbuck_drawing import LX, Y, draw_output, draw_power_good, room
from kicad_buck.wide_drawing import draw_common, extra_caps, title

if TYPE_CHECKING:
    from sic466_gen import Buck

ILIM, VOUT, FB, PG = (Y + 2.54 * row for row in (7, 5, 6, 8))


def draw(d: "Buck", s: Sheet) -> None:
    refs_r = draw_common(d, s, {"EN": 3, "GL": 10}, Y + 38.1)
    if d.percent == 75:
        s.no_connect(LX, ILIM)
    elif d.percent == 100:                      # to VDD, by name
        name = d.inner_net("VDD")
        s.wire((LX - room(name) - 1.27, ILIM), (LX, ILIM))
        s.small_net(name, LX - room(name) - 1.27, ILIM)
    draw_output(d, s, extra_caps(d), VOUT, FB, first_c=4)
    draw_power_good(d, s, refs_r, PG)
    title(d, s, f"current limit {d.percent} %")
