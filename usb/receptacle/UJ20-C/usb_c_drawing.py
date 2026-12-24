"""The layout: the connector on the left, the TVS on the VBUS line above, D+ and D- in the middle, CC around them."""
from collections.abc import Iterator
from typing import TYPE_CHECKING

from kicad_blocks import Part, Sheet, Text
from kicad_blocks.sheet import LEFT as FROM_LEFT
from kicad_blocks.signals import box, netclass, width
from kicad_blocks.symbols import is_ground

if TYPE_CHECKING:
    from usb_c_gen import UsbC

# gigalib's symbol, from its middle: pin ends on the right, and below
HALF, VBUS, CC, DP, DN, BOTTOM = 10.16, -10.16, (-5.08, -2.54), (5.08, 2.54), (7.62, 10.16), 17.78
CONTACTS = ("A4", "A9", "B4", "B9", "A5", "B5", "A6", "B6", "A7", "B7", "SH", "A1", "A12", "B1", "B12")
RAIL = -24.13                                           # the VBUS line, above the CC lines with the TVS between
TVS, SUPPLY = 12.7, 27.94                               # from the pins: diode and power symbol
ESD, LABEL = 12.7, 33.02                                # the same for D+ and D-


def draw(d: "UsbC", s: Sheet) -> None:
    cx, cy = 25.4, 48.26
    pins = cx + HALF
    s.symbol(d.j.symbol, cx, cy, f"J{d.ref_j}", CONTACTS, {"Value": d.j.mpn, **d.j.fields},
             {"Reference": Text(cx, cy - 17.0, 1.27), "Value": Text(cx, cy - 14.7, 1.27)})
    refs = iter(range(d.ref_d, d.ref_d + 3))
    draw_vbus(d, s, refs, pins, cy)
    end = draw_data(d, s, refs, pins, cy)
    draw_cc(d, s, refs, pins, end, cy)
    y = cy + BOTTOM
    s.wire((cx + 2.54, y), (cx + 2.54, y + 2.54))
    s.rail("GND", cx + 2.54, y + 2.54)
    shield = cx - 2.54
    if d.shield_net == "GND":
        s.wire((shield, y), (shield, y + 2.54))
        s.rail("GND", shield, y + 2.54)
    else:                                               # another net stands beside the connector, with room for its name
        half = max(2.54, 1.27 * round(0.55 * len(d.shield_net) / 1.27))
        down = is_ground(d.shield_net)
        side = shield - 2.54 - half if down else cx - HALF - half
        s.wire((shield, y), (shield, y + 2.54), (side, y + 2.54), (side, y + (5.08 if down else 0)))
        s.rail(d.shield_net, side, y + (5.08 if down else 0))
        s.xs.append(side - half)
    s.ys.append(y + 7.62)


def texts(x: float, y: float) -> dict[str, Text]:
    return {"Reference": Text(x, y - 1.6, 1.27, FROM_LEFT), "Value": Text(x, y + 0.4, justify=FROM_LEFT),
            "Spec": Text(x, y + 1.7, justify=FROM_LEFT)}


def draw_vbus(d: "UsbC", s: Sheet, refs: Iterator[int], pins: float, cy: float) -> None:
    line, up, out = cy + RAIL, pins + 5.08, pins + SUPPLY
    s.wire((pins, cy + VBUS), (up, cy + VBUS), (up, line))
    if d.d_vbus:
        x = pins + TVS
        s.wire((up, line), (x, line), (out, line))
        s.junction(x, line)
        s.wire((x, line), (x, line + 2.54))
        s.part(d.d_vbus, f"D{next(refs)}", x, line + 6.35, 270, texts(x + 2.5, line + 6.35))
        s.wire((x, line + 10.16), (x, line + 12.7))
        s.rail("GND", x, line + 12.7)
    else:
        s.wire((up, line), (out, line))
    s.wire((out, line), (out, line - 2.54))
    s.rail(d.vbus_net, out, line - 2.54)
    s.xs.append(out + 0.6 * len(d.vbus_net) + 2.54)


def name(s: Sheet, net: str, kind: str, x: float, y: float) -> None:
    """At the right end of a wire. A local label lies on it."""
    if kind == "local":
        s.label(net, x, y, end=True)
    else:
        s.port(net, kind, x, y, output=True, shape="bidirectional")


def pair(s: Sheet, p: Part, ref: str, x: float, lines: tuple[float, float], top: float) -> None:
    """Two diodes with a common anode, hanging from two lines."""
    for dx, y in zip((-2.54, 2.54), lines):
        s.junction(x + dx, y)
        s.wire((x + dx, y), (x + dx, top))
    s.part(p, ref, x, top + 5.08, 0, texts(x + 5.2, top + 5.08), "123")
    s.wire((x, top + 12.7), (x, top + 15.24))
    s.rail("GND", x, top + 15.24)


def draw_data(d: "UsbC", s: Sheet, refs: Iterator[int], pins: float, cy: float) -> float:
    """Both sides of the plug come together at the pins. Returns where the labels end."""
    lines = (cy + DP[0], cy + DN[0])
    join, local = pins + 2.54, d.usb_type == "local"
    room = max(width(n) for n in d.usb_nets)
    end = pins + LABEL + (room - 2.54 if local else 0)
    for net, y, other in zip(d.usb_nets, lines, (cy + DP[1], cy + DN[1])):
        s.wire((pins, y), (join, y))
        s.wire((pins, other), (join, other), (join, y))
        s.junction(join, y)
        stops = [join, *([pins + ESD + (-2.54 if y == lines[0] else 2.54)] if d.d_usb else []), end]
        for a, b in zip(stops, stops[1:]):
            s.wire((a, y), (b, y))
        name(s, net, d.usb_type, end, y)
        if not d.no_netclasses:
            netclass(s, d.usb_class, pins + 20.32, y)
    box(s, pins + 19.05, lines[0] - 3.4, pins + LABEL - 3.81, lines[1] + 1.27, d.usb_class)
    if d.d_usb:
        pair(s, d.d_usb, f"D{next(refs)}", pins + ESD, lines, cy + 12.7)
    return end + (0 if local else room + 2.54)


def draw_cc(d: "UsbC", s: Sheet, refs: Iterator[int], pins: float, start: float, cy: float) -> None:
    """The CC lines pass above D+ and D-, their diodes stand to the right of those labels."""
    lines = (cy + CC[0], cy + CC[1])
    stops: tuple[list[float], list[float]] = ([pins], [pins])
    x = round((start + 5.08) / 1.27) * 1.27
    if d.d_cc:
        pair(s, d.d_cc, f"D{next(refs)}", x, lines, cy + 1.27)
        stops[0].append(x - 2.54)
        stops[1].append(x + 2.54)
        x += 15.24
    if d.r_cc:
        for i in (0, 1):
            at = x + 8.89 * i
            s.junction(at, lines[i])
            s.resistor(d.r_cc, d.ref_r + i, at, lines[i], cy + 5.08, cy + 10.16)
            s.rail("GND", at, cy + 10.16)
            stops[i].append(at)
        x += 17.78
    local, room = d.cc_type == "local", max(width(n) for n in d.cc)
    end = x + (room if local else 0)
    for net, y, on in zip(d.cc, lines, stops):
        for a, b in zip(on, [*on[1:], end]):
            s.wire((a, y), (b, y))
        name(s, net, d.cc_type, end, y)
    s.xs.append(end + room + 2.54)
