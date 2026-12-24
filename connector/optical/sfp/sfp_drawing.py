"""One SFP port: supply filter on the left, pull-ups and buses on the right. The ports stand below each other."""
import math
from collections.abc import Sequence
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
VCCR_ROW, VEE_ROW = 6, 12                   # VeeT is one row above VeeR
CONTROL_PINS = ("TX_FAULT", "RX_LOS", "MOD_ABS", "SCL", "SDA", "TX_DISABLE", "RS0", "RS1")     # rows 0 to 7
DATA_ROW = 9
CAGE_HALF = 8.89                            # to the end of the cage's pin

LEFT, TOP, HEIGHT = 15.24, 27.94, 60.96     # first port, distance to the next
RAIL, PULLS, GND = -16.51, -13.97, 33.02    # pull-ups: power symbol and wire above them. GND symbol of tied pins
VCCT, VCCR = -ROW, ROW * (VCCR_ROW + 1)     # wires of the supplies, one row off their pins
STAGGER, BANK = 3.81, 11.43                 # between the capacitors of a bank; from its supply to its GND wire
COIL, JOIN = 8.89, 6.35                     # inductor to the first capacitor, and back to the wire of the supply
PULL_PITCH, PULL_HEIGHTS = 5.08, (-10.16, -5.08)
SHIELD = 25.4                               # row of the cage, below the bus labels


def draw(d: "SfpPorts", s: Sheet) -> None:
    """From left to right: capacitors of the host, inductors, capacitors of VccT above those of VccR, connector."""
    coil = LEFT + CAP_PITCH * len(d.c_host) + JOIN
    lx = coil + COIL + CAP_PITCH * max(map(len, d.c_out.values()))
    if d.control_members:
        s.aliases[d.control_alias] = d.control_members
    s.aliases[d.data_alias] = d.data
    out = 0.0
    for i, n in enumerate(d.numbers):
        y = TOP + HEIGHT * i
        s.gnd = y + GND
        ref, cx = f"J{d.ref_j + i}", lx + HALF
        s.symbol(d.j.symbol, cx, y + MIDDLE, ref, map(str, range(1, 21)), {"Value": d.j.mpn, **d.j.fields},
                 {"Reference": Text(cx, y - 7.24, 1.27), "Value": Text(cx, y - 4.94, 1.27)})
        draw_filter(d, s, i, ref, coil, lx, y)
        draw_control(d, s, i, n, cx + HALF, y)
        out = draw_data(d, s, n, cx + HALF, y + ROW * DATA_ROW)
        s.ys.append(y + GND + 7.62)
    s.note("\n".join(d.filter_note()).replace(", at", ",\nat"), LEFT + 2.54, TOP + 24.13)
    draw_cage(d, s, out + CAGE_HALF, TOP + SHIELD + (0 if d.chassis_net == "GND" else 2 * ROW))


def draw_cage(d: "SfpPorts", s: Sheet, x: float, y: float) -> None:
    """Apart from the rest, in the free space below the labels of the first port."""
    s.part(d.shell, f"J{d.cage_ref}", x, y, 0,
           {"Reference": Text(x, y - 6.6, 1.27), "Value": Text(x, y - 4.3, 1.27)}, pins=["SH"])
    out = x + CAGE_HALF + ROW
    end = y + (ROW if d.chassis_net == "GND" else -ROW)
    s.wire((x + CAGE_HALF, y), (out, y), (out, end))
    s.rail(d.chassis_net, out, end)
    s.xs.append(out + 7.62)


# ---------------------------------------------------------------- supplies
def draw_filter(d: "SfpPorts", s: Sheet, port: int, ref: str, coil: float, pins: float, y: float) -> None:
    per_port = len(d.c_host) + sum(map(len, d.c_out.values()))
    first = d.ref_c + per_port * port
    join, top, bottom = coil - JOIN, y + VCCT, y + VCCR
    xs = [LEFT + CAP_PITCH * i for i in range(len(d.c_host))]
    bank(s, d.c_host, first, xs, top, top + BANK + 1.27, 2.54)
    s.wire((xs[0], top), (xs[0], top - 2.54))
    s.rail(d.vcc_net, xs[0], top - 2.54)
    s.wire((xs[-1], top), (join, top))
    s.junction(join, top)
    s.wire((join, top), (join, bottom))
    first += len(d.c_host)
    for i, (rail, row, pin) in enumerate((("VCCT", top, y), ("VCCR", bottom, y + ROW * VCCR_ROW))):
        caps = d.c_out[rail]
        xs = [coil + COIL + CAP_PITCH * k for k in range(len(caps))]
        s.wire((join, row), (coil - 2.54, row))
        s.coil(d.coils[rail], d.ref_l + 2 * port + i, coil, row)
        s.wire((coil + 2.54, row), (xs[0], row))
        s.wire((xs[-1], row), (pins - 3.81, row), (pins - 1.27, pin), (pins, pin))
        s.small_net(f"{ref}_{rail}", xs[0] + 0.635, row)
        bank(s, caps, first, xs, row, y + ROW * VEE_ROW if rail == "VCCR" else row + BANK + (1.27 if len(caps) > 2 else 0), 1.27)
        first += len(caps)
    vee = y + ROW * VEE_ROW                                 # the lower GND wire goes on to VeeR and VeeT
    if len(xs) > 1:
        s.junction(xs[-1], vee)
    s.wire((xs[-1], vee), (pins - 1.27, vee), (pins, vee))
    s.junction(pins - 1.27, vee)
    s.wire((pins - 1.27, vee), (pins - 1.27, vee - ROW), (pins, vee - ROW))


def bank(s: Sheet, caps: Sequence[Cap], ref: int, xs: Sequence[float], row: float, gnd: float, drop: float) -> None:
    """Staggered between a supply's wire and a GND wire, with the GND symbol below the first one."""
    heights = [row + 3.81, row + 3.81 + STAGGER]            # the last one is low, clear of the wire to the pin
    ladder(s, caps, ref, xs, row, heights if len(caps) % 2 == 0 else heights[::-1], gnd)
    for x in {xs[0], xs[-1]}:
        s.junction(x, row)
    s.junction(xs[0], gnd)
    s.wire((xs[0], gnd), (xs[0], gnd + drop))
    s.rail("GND", xs[0], gnd + drop)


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


def draw_data(d: "SfpPorts", s: Sheet, n: int, pins: float, y: float) -> float:
    """Returns the x where its label starts."""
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
    return out[0]
