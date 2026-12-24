"""One SFP port: supply filter on the left, pull-ups and buses on the right. The ports stand below each other."""
import math
from collections.abc import Sequence
from itertools import pairwise
from typing import TYPE_CHECKING

from kicad_blocks import Cap, Resistor, Sheet, Text
from kicad_blocks.banks import CAP_PITCH, ladder
from kicad_blocks.sheet import LEFT as FROM_LEFT
from kicad_blocks.sheet import value_only
from kicad_blocks.signals import box, bus_label, collect, netclass, width

if TYPE_CHECKING:
    from sfp_gen import SfpPorts

# gigalib's symbol: rows from the pin of VccT, half the width with the pins, its middle below that row
ROW, HALF, MIDDLE = 2.54, 11.43, 15.24
SUPPLY_ROWS = {"VCCT": 0, "VCCR": 6}
VEE_ROWS = (11, 12)
CONTROL_PINS = ("TX_FAULT", "RX_LOS", "MOD_ABS", "SCL", "SDA", "TX_DISABLE", "RS0", "RS1")     # rows 0 to 7
DATA_ROW = 9
CAGE_HALF, CAGE_ROW = 8.89, 10              # to the end of the cage's pin, and its row

LEFT, TOP, HEIGHT = 15.24, 27.94, 60.96     # first port, distance to the next
RAIL, PULLS, GND = -16.51, -13.97, 33.02    # power symbols, wire above the pull-ups, GND symbols
BANK = 12.7                                 # from a supply's wire to the GND wire of its capacitors
STAGGER = 3.81                              # between the capacitors of a bank; leaves room for their text above that wire
COIL = 6.35                                 # from the middle of an inductor to the next wire on each side
PULL_PITCH, PULL_HEIGHTS = 5.08, (-10.16, -5.08)


def draw(d: "SfpPorts", s: Sheet) -> None:
    """From left to right: capacitors of the host, inductors, capacitors of VccT above those of VccR, connector."""
    own = d.chassis_net != "GND"            # a cage on a net of its own stands apart, below its power symbol
    host = LEFT + (2 * CAGE_HALF + 2.54 + round((width(d.chassis_net) + width(d.vcc_net)) / 2 / 1.27) * 1.27 if own else 0)
    drop = host + CAP_PITCH * len(d.c_host) + 2 * COIL          # GND wire next to the inductors
    lx = drop + 2.54 + CAP_PITCH * max(map(len, d.c_out.values()))
    if d.control_members:
        s.aliases[d.control_alias] = d.control_members
    draw_cage(d, s, LEFT + CAGE_HALF if own else host + 1.27 + CAGE_HALF, drop)
    for i, n in enumerate(d.numbers):
        y = TOP + HEIGHT * i
        s.gnd = y + GND
        ref, cx = f"J{d.ref_j + i}", lx + HALF
        s.symbol(d.j.symbol, cx, y + MIDDLE, ref, map(str, range(1, 21)), {"Value": d.j.mpn, **d.j.fields},
                 {"Reference": Text(cx, y - 7.24, 1.27), "Value": Text(cx, y - 4.94, 1.27)})
        draw_filter(d, s, i, ref, host, drop, lx, y)
        draw_control(d, s, i, n, cx + HALF, y)
        draw_data(d, s, n, cx + HALF, y + ROW * DATA_ROW)
        s.ys.append(y + GND + 7.62)
    s.note("\n".join(d.filter_note()).replace(", at", ",\nat"), host + 1.27, TOP + GND + 0.635)


def draw_cage(d: "SfpPorts", s: Sheet, x: float, drop: float) -> None:
    """Below the inductors of the first port, on the GND wire there."""
    y = TOP + ROW * CAGE_ROW
    s.part(d.shell, f"J{d.cage_ref}", x, y, 0,
           {"Reference": Text(x, y - 6.6, 1.27), "Value": Text(x, y - 4.3, 1.27)}, pins=["SH"])
    if d.chassis_net == "GND":
        s.wire((x + CAGE_HALF, y), (drop, y))
        s.junction(drop, y)
        return
    out = x + CAGE_HALF + 2.54
    s.wire((x + CAGE_HALF, y), (out, y), (out, TOP + RAIL))
    s.rail(d.chassis_net, out, TOP + RAIL)


# ---------------------------------------------------------------- supplies
def draw_filter(d: "SfpPorts", s: Sheet, port: int, ref: str, host: float, drop: float, pins: float, y: float) -> None:
    per_port = len(d.c_host) + sum(map(len, d.c_out.values()))
    first = d.ref_c + per_port * port
    top, bottom = (y + ROW * SUPPLY_ROWS[rail] for rail in ("VCCT", "VCCR"))
    coil, join = drop - COIL, drop - 2 * COIL
    xs = [host + CAP_PITCH * i for i in range(len(d.c_host))]
    bank(s, d.c_host, first, xs, top)
    s.wire((xs[0], top), (xs[0], y + RAIL))
    s.rail(d.vcc_net, xs[0], y + RAIL)
    s.wire((xs[0], top + BANK), (xs[0], s.gnd))
    s.rail("GND", xs[0], s.gnd)
    for x in {xs[0], xs[-1]}:
        s.junction(x, top)
    if len(xs) > 1:
        s.junction(xs[0], top + BANK)
    s.wire((xs[-1], top), (join, top))
    s.junction(join, top)
    s.wire((join, top), (join, bottom))
    first += len(d.c_host)
    for i, (rail, row) in enumerate((("VCCT", top), ("VCCR", bottom))):
        caps = d.c_out[rail]
        xs = [drop + 2.54 + CAP_PITCH * k for k in range(len(caps))]
        s.wire((join, row), (coil - 2.54, row))
        s.coil(d.coils[rail], d.ref_l + 2 * port + i, coil, row)
        s.wire((coil + 2.54, row), (xs[0], row))
        bank(s, caps, first, xs, row)
        for x in {xs[0], xs[-1]}:
            s.junction(x, row)
        s.wire((xs[-1], row), (pins, row))
        s.wire((drop, row + BANK), (xs[0], row + BANK))
        if len(xs) > 1:
            s.junction(xs[0], row + BANK)
        first += len(caps)
        s.small_net(f"{ref}_{rail}", xs[0] + 0.635, row)
    draw_ground(d, s, port, drop, pins, (top + BANK, bottom + BANK), xs[-1])


def draw_ground(d: "SfpPorts", s: Sheet, port: int, drop: float, pins: float, banks: tuple[float, float], last: float) -> None:
    """One GND symbol for the capacitors of both supplies, the ground pins and the cage. The lower bank's wire
    leads straight to VeeT."""
    upper, lower = banks
    cage = [lower - ROW * (VEE_ROWS[0] - CAGE_ROW)] if port == 0 and d.chassis_net == "GND" else []
    for a, b in pairwise([upper, *cage, lower, s.gnd]):
        s.wire((drop, a), (drop, b))
    s.junction(drop, lower)
    s.rail("GND", drop, s.gnd)
    join, vee = pins - 1.27, lower + ROW
    s.junction(last, lower)
    s.wire((last, lower), (join, lower), (pins, lower))
    s.junction(join, lower)
    s.wire((join, lower), (join, vee), (pins, vee))


def bank(s: Sheet, caps: Sequence[Cap], ref: int, xs: Sequence[float], row: float) -> None:
    """Staggered between a supply's wire and a GND wire. The caller does the junctions at both ends."""
    ladder(s, caps, ref, xs, row, [row + 3.81, row + 3.81 + STAGGER], row + BANK)


# ---------------------------------------------------------------- signals
def draw_control(d: "SfpPorts", s: Sheet, port: int, n: int, pins: float, y: float) -> None:
    rows = {pin: y + ROW * i for i, pin in enumerate(CONTROL_PINS)}
    names = dict(zip(CONTROL_PINS, d.control))
    columns = {pin: first_pull(d, pins) + PULL_PITCH * i for i, pin in enumerate(d.pulls)}
    end = max([pins, *columns.values()]) + 2.54
    for i, (pin, x) in enumerate(columns.items()):
        draw_pull(s, d.pulls[pin], d.ref_r + len(d.pulls) * port + i, x, y + PULLS, y + PULL_HEIGHTS[i % 2], rows[pin])
        if names[pin] != "-":
            s.junction(x, rows[pin])
    xs = list(columns.values())
    for a, b in zip(xs, xs[1:]):
        s.wire((a, y + PULLS), (b, y + PULLS))
    if xs:
        if len(xs) > 1:
            s.junction(xs[-1], y + PULLS)
        s.wire((xs[-1], y + PULLS), (xs[-1], y + RAIL))
        s.rail(d.pull_rail, xs[-1], y + RAIL)
    tied = [rows[pin] for pin, name in names.items() if name == "GND"]
    for i, row in enumerate(tied):
        s.wire((pins, row), (pins + 2.54, row))
        s.wire((pins + 2.54, row), (pins + 2.54, tied[i + 1] if i + 1 < len(tied) else s.gnd))
        if i:
            s.junction(pins + 2.54, row)
    if tied:
        s.rail("GND", pins + 2.54, s.gnd)
    for pin, name in names.items():
        if name == "-" and pin in columns:
            s.wire((pins, rows[pin]), (columns[pin], rows[pin]))
            s.small_net(f"J{d.ref_j + port}_{pin}", pins + 0.635, rows[pin])
        elif name == "-":
            s.no_connect(pins, rows[pin])
    wires = {rows[pin]: f"{d.port_bus(n)}.{name}" for pin, name in names.items() if name in d.control_members}
    if wires:
        for pin in columns:                                     # the wires end at every junction
            if rows[pin] in wires:
                s.wire((pins, rows[pin]), (columns[pin], rows[pin]))
                s.wire((columns[pin], rows[pin]), (end, rows[pin]))
        for row in wires:
            if row not in {rows[pin] for pin in columns}:
                s.wire((pins, row), (end, row))
        out = collect(s, wires, end, room(d) + bus_end(d, pins) - end, y - 7.62)
        bus_label(s, d.control_bus(n), d.control_label, *out, "bidirectional")


def draw_pull(s: Sheet, r: Resistor, ref: int, x: float, top: float, y: float, bottom: float) -> None:
    """Upright, with text small enough to end before the next wire, also as R101."""
    s.part(value_only(r), f"R{ref}", x, y, 270, {"Reference": Text(x + 1.2, y - 0.7, 1, FROM_LEFT), "Spec": Text(x + 1.2, y + 0.9, justify=FROM_LEFT)})
    s.wire((x, top), (x, y - 2.54))
    s.wire((x, y + 2.54), (x, bottom))


def first_pull(d: "SfpPorts", pins: float) -> float:
    """The wire that ties pins to GND comes before the pull-ups."""
    return pins + (5.08 if "GND" in d.control else 2.54)


def bus_end(d: "SfpPorts", pins: float) -> float:
    """Where the names of the nets start, the same for both buses."""
    return first_pull(d, pins) + PULL_PITCH * max(0, len(d.pulls) - 1) + 2.54


def room(d: "SfpPorts") -> float:
    return width(max((f"{d.port_bus(n)}.{name}" for n in d.numbers for name in (*d.data, *d.control_members)), key=len)) + 2.54


def draw_data(d: "SfpPorts", s: Sheet, n: int, pins: float, y: float) -> None:
    end = bus_end(d, pins)
    rows = [y + ROW * i for i in range(4)]
    for row in rows:
        s.wire((pins, row), (end, row))
        if not d.no_netclasses:
            netclass(s, d.netclass, end - 1.27, row)
    length = math.floor(room(d) / 1.27 + 0.5) * 1.27
    out = collect(s, {row: f"{d.port_bus(n)}.{name}" for row, name in zip(rows, d.data)}, end, length, y - 7.62)
    bus_label(s, d.data_bus(n), d.data_label, *out, "bidirectional")
    box(s, end - 3.81, y - 3.4, end + length + 0.8, rows[-1] + 0.9, d.netclass)
