"""The layout of the crystal circuit. The crystal's symbol is gigalib's own."""
from typing import TYPE_CHECKING

from kicad_blocks import Sheet, Text
from kicad_clock import width

if TYPE_CHECKING:
    from abm_gen import Crystal


def draw(d: "Crystal", s: Sheet) -> None:
    """From left to right: XOUT, Rs, C2, the crystal with Rf above it, C1, XIN."""
    y = 88.9
    s.gnd = y + 12.7
    local = d.net_type == "local"
    x = 38.1 + (0 if local else width(d.xout))
    start = x

    # XOUT and Rs
    if local:
        s.label(d.xout, x, y)
        x += width(d.xout)
    else:
        s.port(d.xout, d.net_type, x, y)
        x += 2.54
    if d.r_s:
        s.wire((start, y), (x, y))
        s.resistor_flat(d.r_s, d.ref_r, x + 2.54, y)
        x += 5.08
        start = x
        s.small_net(d.inner_net(), x + 1.27, y)
        x += width(d.inner_net(), 0.635) + 1.27
    a, xc = x, x + 7.62
    b = xc + 7.62
    s.wire((start, y), (a, y), (xc - 2.54, y))

    # Crystal: pin 1 left, pin 3 right, 2 and 4 are ground
    p = d.xtal
    top = y - (13.97 if d.r_f else 7.62)
    s.symbol(p.symbol, xc, y, f"Y{d.ref_y}", "1234", {"Value": p.mpn, **p.fields},
             {"Reference": Text(xc, top - 4.2, 1.27), "Value": Text(xc, top - 1.9, 1.27), "Spec": Text(xc, top)})
    s.wire((xc, y - 2.54), (xc, y - 5.08), (xc + 3.81, y - 5.08), (xc + 3.81, y + 5.08), (xc, y + 5.08))
    s.wire((xc, y + 2.54), (xc, y + 5.08))
    s.junction(xc, y + 5.08)
    s.ground(xc, y + 5.08)

    # Rf across the crystal
    if d.r_f:
        up = y - 8.89
        s.resistor_flat(d.r_f, d.ref_r + 1, xc, up)
        s.wire((a, y), (a, up), (xc - 2.54, up))
        s.wire((xc + 2.54, up), (b, up), (b, y))

    # Load capacitors
    s.cap_to_ground(d.cap2, d.ref_c + 1, a, y, y + 5.08)
    s.cap_to_ground(d.cap1, d.ref_c, b, y, y + 5.08)
    s.junction(a, y)
    s.junction(b, y)

    # XIN
    end = b + 2.54 + (width(d.xin) if local else 0)
    s.wire((xc + 2.54, y), (b, y), (end, y))
    s.port(d.xin, d.net_type, b + 1.27 if local else end, y, output=True)
    s.xs.append(end + width(d.xin))
    s.note(f"CL = {d.load:.1f} pF with {d.c_stray:g} pF stray", a - 2.54, s.gnd + 7.62)
