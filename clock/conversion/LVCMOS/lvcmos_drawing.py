"""The layout of the circuits behind an LVCMOS clock."""
from typing import TYPE_CHECKING

from kicad_blocks import Sheet
from kicad_clock import draw_input, draw_label, width

if TYPE_CHECKING:
    from lvcmos_gen import FromLvcmos


def draw(d: "FromLvcmos", s: Sheet) -> None:
    """The clock on one line: Rs, then the termination up and down, then the coupling capacitor or a
    second column with the reference."""
    y = 88.9
    s.gnd = y + (20.32 if d.sink == "differential" else 10.16)
    rails = y - 10.16
    x = 25.4 + (0 if d.in_type == "local" else width(d.in_net))
    start, x = x, draw_input(s, d.in_net, d.in_type, x, y)
    s.wire((start, y), (x, y))
    s.resistor_flat(d.r_s, d.ref_r, x + 2.54, y)
    x += 5.08
    r = d.ref_r + 1

    # Termination at the receiver
    inner = f"{d.out_net}_A" if d.sink == "crystal" else ""
    node = x + (1.27 + width(inner, 0.635) if inner else 5.08)
    if inner:
        s.small_net(inner, x + 1.27, y)
    s.wire((x, y), (node, y))
    s.junction(node, y)
    if d.r_t:
        s.resistor(d.r_t, r, node, rails, y - 5.08, y)
        s.rail(d.rail, node, rails)
        r += 1
    s.resistor(d.r_b, r, node, y, y + 5.08, s.gnd)
    s.rail("GND", node, s.gnd)
    first, r = d.ref_r + 1, r + 1
    end = node + 8.89

    if d.sink == "crystal":
        assert d.c
        s.wire((node, y), (end, y))
        s.cap_flat(d.c, d.ref_c, end + 2.54, y)
        end += 5.08
        node = end
    outputs = [(d.out_net, y)]
    if d.r_reft and d.r_refb and d.c:
        low = y + 10.16
        column = node + max(8.89, width(d.rail) + 1.27)
        s.resistor(d.r_reft, r, column, rails, low - 5.08, low)               # crosses the clock
        s.rail(d.rail, column, rails)
        s.resistor(d.r_refb, r + 1, column, low, low + 5.08, s.gnd)
        s.rail("GND", column, s.gnd)
        s.junction(column, low)
        r += 2
        at = column + 7.62
        s.wire((column, low), (at, low))
        s.junction(at, low)
        s.cap_to_ground(d.c, d.ref_c, at, low, low + 5.08)
        end = at + 1.27
        s.wire((at, low), (end, low))
        outputs = [(f"{d.out_net}_P", y), (f"{d.out_net}_N", low)]
    s.wire((node, y), (end, y))
    for name, at_y in outputs:
        draw_label(s, name, d.out_type, end, at_y)

    last = r - 1
    parts = f"R{first}" if last == first else f"R{first} to R{last}" if last > first + 1 else f"R{first} and R{last}"
    lines = [f"R{d.ref_r} next to the driver", f"{parts} next to the receiver", *d.notes]
    s.note("\n".join(lines), end + 6.35, outputs[-1][1] + 5.08 + 1.05 * len(lines))
