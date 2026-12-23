"""The layout of the circuits behind an LVCMOS clock."""
from typing import TYPE_CHECKING

from kicad_blocks import Resistor, Sheet
from kicad_clock import GAP, RAIL, REACH, draw_input, draw_label, part_flat, width

if TYPE_CHECKING:
    from lvcmos_gen import FromLvcmos

COLUMN = 8.89


def draw(d: "FromLvcmos", s: Sheet) -> None:
    """The clock on one line: Rs, the termination above and below it, then the coupling capacitor or, on
    a second line, the reference for N."""
    y = 88.9
    low = y + GAP                           # the N line
    top = y - REACH
    foot = (low if d.r_reft else y) + REACH
    rails, s.gnd = y - RAIL, foot + RAIL - REACH
    x = 25.4 + (0 if d.in_type == "local" else width(d.in_net))
    start, x = x, draw_input(s, d.in_net, d.in_type, x, y)
    s.wire((start, y), (x, y))
    part_flat(s, d.r_s, d.ref_r, x + 2.54, y)
    x += 5.08
    refs = iter(range(d.ref_r + 1, d.ref_r + 5))
    used = [d.ref_r]

    def stand(r: Resistor, x: float, above: float, centre: float, below: float, net: str) -> None:
        used.append(next(refs))
        s.resistor(r, used[-1], x, above, centre, below)
        s.rail(net, x, s.gnd if net == "GND" else rails)

    # Termination at the receiver
    inner = f"{d.out_net}_A" if d.sink == "crystal" else ""
    node = x + (1.27 + width(inner, 0.635) if inner else 3.81)
    if inner:
        s.small_net(inner, x + 1.27, y)
    s.wire((x, y), (node, y))
    s.junction(node, y)
    if d.r_t:
        stand(d.r_t, node, rails, top, y, d.rail)
    stand(d.r_b, node, y, foot, s.gnd, "GND")

    if d.sink == "crystal":
        assert d.c
        end = node + COLUMN + 2.54              # clear of the text of the column
        s.wire((node, y), (end - 2.54, y))
        part_flat(s, d.c, d.ref_c, end, y)
        end = draw_label(s, d.out_net, d.out_type, end + 2.54, y)
        notes_x = end + 2.54
    elif d.r_reft and d.r_refb and d.c:
        column = node + max(COLUMN, width(d.rail))
        stand(d.r_reft, column, rails, top, low, d.rail)        # crosses the clock
        stand(d.r_refb, column, low, foot, s.gnd, "GND")
        s.junction(column, low)
        at = column + COLUMN
        s.wire((column, low), (at, low), (at + 1.27, low))
        s.junction(at, low)
        s.cap_to_ground(d.c, d.ref_c, at, low, foot)
        s.wire((node, y), (at + 1.27, y))
        draw_label(s, f"{d.out_net}_P", d.out_type, at + 1.27, y)
        draw_label(s, f"{d.out_net}_N", d.out_type, at + 1.27, low)
        notes_x = at + 7.62
    else:
        draw_label(s, d.out_net, d.out_type, node, y)
        notes_x = node + COLUMN

    first, last = used[1], used[-1]
    parts = f"R{first}" if last == first else f"R{first}{' to ' if last > first + 1 else ' and '}R{last}"
    lines = [f"R{d.ref_r} next to the driver", f"{parts} next to the receiver", *d.notes]
    s.note("\n".join(lines), notes_x, (low if d.r_reft else y) + 3.81 + 1.05 * len(lines))
