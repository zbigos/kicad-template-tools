"""One SFP port: supply filter on the left, pull-ups and buses on the right. The ports stand below each other."""
import math
from collections.abc import Sequence
from typing import TYPE_CHECKING

from kicad_blocks import Cap, Sheet, Text
from kicad_blocks.sheet import PITCH
from kicad_blocks.signals import box, bus_label, collect, netclass, width

if TYPE_CHECKING:
    from sfp_gen import SfpPorts

# gigalib's symbol: rows from the pin of VccT, half the width with the pins, middle and ground pins below that row
ROW, HALF, MIDDLE, VEE, VEE_X = 2.54, 12.7, 15.24, 38.1, 2.54
SUPPLY_ROWS = {"VCCT": 0, "VCCR": 6}
CONTROL_PINS = ("TX_FAULT", "RX_LOS", "MOD_ABS", "SCL", "SDA", "TX_DISABLE", "RS0", "RS1")     # rows 0 to 7
DATA_ROW = 9
CAGE_HALF = 10.16                       # to the end of the cage's pin

LEFT, TOP, HEIGHT = 15.24, 27.94, 68.58     # first port, distance to the next
RAIL, PULLS, GND = -15.24, -12.7, 40.64     # power symbols, wire above the pull-ups, GND symbols
CAP_DROP = 6.35                             # from a supply's wire to the middle of its capacitors
COIL = 15.24                                # room for an inductor
PULL_PITCH = 8.89                           # pull-up to pull-up


def draw(d: "SfpPorts", s: Sheet) -> None:
    apart = 5.08 if d.chassis_net == "GND" else round((width(d.chassis_net) + width(d.vcc_net)) / 2 / 1.27) * 1.27
    host = LEFT + 2 * CAGE_HALF + 2.54 + apart                  # first capacitor
    cx = host + PITCH * len(d.c_host) + COIL + PITCH * (len(d.c_out["VCCT"]) + len(d.c_out["VCCR"])) + HALF
    if d.control_members:
        s.aliases[d.control_alias] = d.control_members
    s.gnd = TOP + GND
    draw_cage(d, s, LEFT + CAGE_HALF, TOP + MIDDLE)
    for i, n in enumerate(d.numbers):
        y = TOP + HEIGHT * i
        s.gnd = y + GND
        ref = f"J{d.ref_j + i}"
        s.symbol(d.j.symbol, cx, y + MIDDLE, ref, map(str, range(1, 21)), {"Value": d.j.mpn, **d.j.fields},
                 {"Reference": Text(cx, y - 7.24, 1.27), "Value": Text(cx, y - 4.94, 1.27)})
        for x in (cx - VEE_X, cx + VEE_X):
            s.ground(x, y + VEE)
        draw_filter(d, s, i, ref, host, cx - HALF, y)
        draw_control(d, s, i, n, cx + HALF, y)
        draw_data(d, s, n, cx + HALF, y + ROW * DATA_ROW)
        s.ys.append(y + GND + 7.62)


def draw_cage(d: "SfpPorts", s: Sheet, x: float, y: float) -> None:
    s.part(d.shell, f"J{d.cage_ref}", x, y, 0,
           {"Reference": Text(x, y - 8.2, 1.27), "Value": Text(x, y - 5.9, 1.27)}, pins=["SH"])
    out = x + CAGE_HALF + 2.54
    s.wire((x + CAGE_HALF, y), (out, y))
    if d.chassis_net == "GND":
        s.ground(out, y)
    else:
        s.wire((out, y), (out, TOP + RAIL))
        s.rail(d.chassis_net, out, TOP + RAIL)
    s.note("\n".join(d.filter_note()), x - 7.62, y + 11.43)


# ---------------------------------------------------------------- supplies
def draw_filter(d: "SfpPorts", s: Sheet, port: int, ref: str, host: float, pins: float, y: float) -> None:
    """Capacitors of the host, then both inductors, then the capacitors of VccT and those of VccR next to the pins."""
    per_port = len(d.c_host) + sum(map(len, d.c_out.values()))
    first = d.ref_c + per_port * port
    rows = {rail: y + ROW * row for rail, row in SUPPLY_ROWS.items()}
    top, bottom = rows["VCCT"], rows["VCCR"]
    join = host + PITCH * len(d.c_host)
    coil = join + COIL / 2 - 1.27
    bank(s, d.c_host, first, host, top)
    s.wire((host, top), (host, y + RAIL))
    s.rail(d.vcc_net, host, y + RAIL)
    for i in range(len(d.c_host)):
        s.wire((host + PITCH * i, top), (host + PITCH * (i + 1), top))
    s.junction(join, top)
    s.wire((join, top), (join, bottom))
    first += len(d.c_host)
    start = join + COIL
    for i, (rail, row) in enumerate(rows.items()):
        s.wire((join, row), (coil - 2.54, row))
        s.coil(d.coils[rail], d.ref_l + 2 * port + i, coil, row)
        caps = d.c_out[rail]
        bank(s, caps, first, start, row)
        stops = [coil + 2.54, *(start + PITCH * k for k in range(len(caps))), pins]
        for a, b in zip(stops, stops[1:]):
            s.wire((a, row), (b, row))
        first += len(caps)
        start += PITCH * len(caps)
    s.small_net(f"{ref}_VCCT", start - PITCH * len(d.c_out["VCCR"]) + 0.635, top)
    s.small_net(f"{ref}_VCCR", join + COIL + 0.635, bottom)


def bank(s: Sheet, caps: Sequence[Cap], ref: int, x: float, row: float) -> None:
    """Capacitors from a horizontal wire to GND. The caller draws that wire."""
    for i, c in enumerate(caps):
        s.junction(x + PITCH * i, row)
        s.cap_to_ground(c, ref + i, x + PITCH * i, row, row + CAP_DROP)


# ---------------------------------------------------------------- signals
def draw_control(d: "SfpPorts", s: Sheet, port: int, n: int, pins: float, y: float) -> None:
    rows = {pin: y + ROW * i for i, pin in enumerate(CONTROL_PINS)}
    names = dict(zip(CONTROL_PINS, d.control))
    columns = {pin: pins + 7.62 + PULL_PITCH * i for i, pin in enumerate(d.pulls)}
    end = max([pins + 2.54, *columns.values()]) + 2.54
    for i, (pin, x) in enumerate(columns.items()):
        s.resistor(d.pulls[pin], d.ref_r + len(d.pulls) * port + i, x, y + PULLS, y - 7.62, rows[pin])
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


def bus_end(d: "SfpPorts", pins: float) -> float:
    """Where the names of the nets start, the same for both buses."""
    return pins + 5.08 + (PULL_PITCH * len(d.pulls) if d.pulls else 0)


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
