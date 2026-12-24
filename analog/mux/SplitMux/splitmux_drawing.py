"""The layout of the mux board, which fits an A4 page : the two muxes on the left over its full height, and on
the right, above the title block, the filters over the level shifter. The inputs, the outputs and the control lines are
one bus each."""
import math
from typing import TYPE_CHECKING

from kicad_blocks import Cap, Sheet, Text
from kicad_blocks.sheet import LEFT, PITCH, RIGHT, VALUE_SIZE, value_only
from kicad_blocks.signals import collect
from kicad_filter import drawing as filters

if TYPE_CHECKING:
    from splitmux_gen import SplitMux

EDGE = 13.97                                # the leftmost bus, of the inputs and in the right column of the control lines
GAP = 17.78                                 # between the muxes and the right column, so that A4 keeps its title block free
FILTER_X, FILTER_ROW, FILTER_PITCH = 19.05, 20.32, 34.29        # the wire of the first filter, and down to the second
SHIFTER_Y = 104.14                          # top of the buffer
MUX_Y, MUX_PITCH = 24.13, 86.36             # tops of the muxes
HALF = 12.7                                 # from the middle of a chip to the ends of its side pins
STEP = 5.08                                 # between two inputs, and between two parts below them
FIRST = 12.7                                # from the top of a mux to S1A
ABOVE, BELOW = 11.43, 11.43                 # from S1A up to the GND of the diodes, from S4B down to that of the capacitors
CAPS = 15.24                                # from the middle of a mux to its first supply capacitor
OUT = (20.32, 40.64)                        # DA and DB
BUFFER_ROWS = (2, 3, 4, 5, 9, 10, 11, 12)   # 1A1 to 1A4, 2A1 to 2A4, in 2.54 mm

Point = tuple[float, float]


def grid(x: float) -> float:
    return round(math.ceil(round(x / 1.27, 4)) * 1.27, 4)


def room(name: str, size: float = 1.27) -> float:
    """Length of a wire that holds a net name."""
    return grid(0.9 * size * len(name) + 0.6)


def draw(d: "SplitMux", s: Sheet) -> None:
    s.aliases |= d.aliases()
    low = muxes(d, s)
    for k, line in enumerate(notes(d)):
        s.note(line, EDGE, low + 2.54 * k, 1.27)
    s.ys.append(low + 7.62)
    with s.moved(grid(max(s.xs) + GAP) - EDGE, 0):
        for i, f in enumerate(d.filters):
            with s.moved(FILTER_X - filters.LEFT, FILTER_ROW + FILTER_PITCH * i - filters.ROW):
                filters.draw(f, s)
        control(d, s)


def notes(d: "SplitMux") -> list[str]:
    diodes = f"Every TVS diode is a {d.mux.diode.mpn}, next to the connector. " if d.mux.diode else ""
    return [f"{diodes}Low pass {d.mux.cutoff / 1e3:.3g} kHz. A1 A0 = 00 to 11 select input 1 to 4, EN high to run.",
            f"Switch right after DRDY, use the 4th sample: {d.data_rate / 16:g} samples/s per input at {d.data_rate} SPS.",
            f"U{d.ref_u} shifts the control lines from {d.logic:g} to 2.5 V."]


# -- buses
def bus_in(s: Sheet, starts: dict[float, tuple[float, str]], end: float, turn: float, label: str, kind: str) -> None:
    """Lines from a bus at the left. Their names start at `end`. The bus goes to the height `turn`, above or below them
    all, and there to its label on the right."""
    bus, down = end - 2.54, 2.54 if turn > max(starts) else -2.54
    for line, (start, name) in starts.items():
        s.wire((start, line), (end, line))
        s.label(name, end, line)
        s.bus_entry(end, line, -2.54, down)
    points = [(bus, round(line + down, 3)) for line in sorted(starts, reverse=down < 0)]
    s.bus_wire(*dict.fromkeys([*points, (bus, round(turn - down, 3)), (bus + 2.54, turn)]))
    bus_end(s, label, kind, bus + 2.54, turn, "input")


def bus_end(s: Sheet, label: str, kind: str, x: float, y: float, shape: str) -> None:
    """A label at the right end of a bus."""
    long = grid(1.1 * len(label) + 3.81) if kind == "local" else 1.27
    s.bus_wire((x, y), (x + long, y))
    s.port(label, kind, x + 1.27, y, output=True, shape=shape)
    s.xs.append(x + 2.5 + 1.1 * len(label))


# -- the level shifter
def control(d: "SplitMux", s: Sheet) -> None:
    """The level shifter with the control bus."""
    b, y = d.buffer, SHIFTER_Y
    nets = {k: n for k, n in enumerate(b.nets) if n}
    names = EDGE + 2.54
    first = names + max(room(f"{b.in_bus}.{n}") for n in nets.values())             # the first pull-down
    x = first + (STEP * (len(nets) - 1) if b.r_pull else 0) + (6.35 if b.ref_r < 90 else 7.62) + HALF
    pin, end, gnd = x - HALF, x + HALF, y + 45.72
    s.symbol(b.chip.symbol, x, y, f"U{b.ref_u}", b.pins.values(), {"Value": b.part, **b.chip.fields},
             {"Reference": Text(x + 6.35, y - 6.35, 1.27, LEFT), "Value": Text(x + 6.35, y - 3.81, 1.27, LEFT)})
    bank(s, b.rail, b.c_vcc, b.ref_c, x + 5.08, y - 5.08, y - 16.51, -1)
    ground_pins(s, x, y + 40.64, "PAD" in b.pins)
    # both enables and the spare inputs, all to GND
    low = [y, y + 7 * 2.54, *(y + 2.54 * r for k, r in enumerate(BUFFER_ROWS) if k not in nets)]
    tie(s, pin, pin - 2.54, sorted(low), gnd)
    starts: dict[float, tuple[float, str]] = {}
    below = first + STEP * (len(nets) - 1)
    for i, (k, n) in enumerate(nets.items()):
        line, at, out = y + 2.54 * BUFFER_ROWS[k], below - STEP * i if b.r_pull else first, d.shifted(n)
        starts[line] = at, f"{b.in_bus}.{n}"
        s.wire((at, line), (pin, line))
        if b.r_pull:
            s.junction(at, line)
            s.wire((at, line), (at, gnd - 6.35))
            s.part(value_only(b.r_pull), f"R{b.ref_r + i}", at, gnd - 3.81, 270,
                   {"Reference": Text(at + 0.6, gnd - 7.0, 1, LEFT), "Spec": Text(at + 1.4, gnd - 3.81, justify=LEFT)})
        s.wire((end, line), (end + room(out, VALUE_SIZE), line))
        s.label(out, end + room(out, VALUE_SIZE), line, VALUE_SIZE, end=True)
    for k in set(range(8)) - set(nets):
        s.no_connect(end, y + 2.54 * BUFFER_ROWS[k])
    if b.r_pull:
        shared_ground(s, [first + STEP * i for i in range(len(nets))], gnd - 1.27, gnd)
    bus_in(s, starts, names, y + 55.88, d.control_bus(), b.in_type)
    s.xs.append(max(end + max(room(d.shifted(n), VALUE_SIZE) for n in nets.values()), x + 6.35 + 1.15 * len(b.part)))


def ground_pins(s: Sheet, x: float, y: float, pad: bool) -> None:
    """GND and the thermal pad beside it on one symbol."""
    if pad:
        s.wire((x + 2.54, y), (x + 2.54, y + 2.54), (x, y + 2.54))
        s.junction(x, y + 2.54)
    s.wire((x, y), (x, y + 2.54))
    s.wire((x, y + 2.54), (x, y + 5.08))
    s.rail("GND", x, y + 5.08)


def tie(s: Sheet, pin: float, x: float, lines: list[float], gnd: float) -> None:
    """Pins on the left to a wire at x, down to GND."""
    for line in lines:
        s.wire((pin, line), (x, line))
    for a, b in zip(lines, [*lines[1:], gnd]):
        s.wire((x, a), (x, b))
    for line in lines[1:]:
        s.junction(x, line)
    s.rail("GND", x, gnd)


# -- the muxes
def muxes(d: "SplitMux", s: Sheet) -> float:
    """One above the other, with the input bus on their left and the output bus on their right. Returns the height below."""
    m, names = d.mux, EDGE + 2.54
    diodes = names + room(f"{d.inputs}.CH{d.first_channel}_1") + 1.27
    to_r = 3.81 + 1.27 * max(1, len(f"{m.ref_r + 15}")) + 1.27                      # from a diode past the designator
    pins = diodes + STEP * 7 + to_r + 5.08 + room(f"U{m.ref_u + 1}_S1A", VALUE_SIZE)
    middle = pins + HALF
    starts: dict[float, tuple[float, str]] = {}
    rows: dict[float, str] = {}
    for i in (0, 1):
        y = MUX_Y + MUX_PITCH * i
        chip(d, s, i, middle, y)
        starts |= inputs(d, s, i, y + FIRST, diodes, to_r, pins)
        rows |= {y + at: f"{d.electrodes}.P{n}" for at, n in zip(OUT, m.output_channels(i))}
    bus_in(s, starts, names, MUX_Y - 7.62, d.input_bus(), d.input_type)
    # the output bus passes the supply capacitors
    caps = CAPS + PITCH * (max(len(m.c_vdd), len(m.c_vss)) - 1) + 6.35
    rails = CAPS + 4.572 + 1.2 * max(len(m.vdd_net), len(m.vss_net))
    wire = max(room(f"{d.electrodes}.P1") + 1.27, grid(max(caps, rails)) - HALF - 2.54)
    end = collect(s, rows, middle + HALF, wire, MUX_Y + 11.43)
    bus_end(s, d.output_bus(), d.electrode_type, *end, "passive")
    return MUX_Y + MUX_PITCH + 76.2


def chip(d: "SplitMux", s: Sheet, i: int, x: float, y: float) -> None:
    """A mux with its supplies and control lines. The capacitors stand to the right of it, at the heights of its supply pins."""
    m, pins = d.mux, x - HALF
    first = m.ref_c + 16 + (len(m.c_vdd) + len(m.c_vss)) * i
    s.symbol(m.chip.symbol, x, y, f"U{m.ref_u + i}", map(str, range(1, 17)), {"Value": m.part, **m.chip.fields},
             {"Reference": Text(x - 2.54, y - 6.35, 1.27, RIGHT), "Value": Text(x - 2.54, y - 3.81, 1.27, RIGHT)})
    bank(s, m.vdd_net, m.c_vdd, first, x, y - 5.08, y - 6.35, 1, CAPS)
    s.wire((x - 2.54, y + 58.42), (x - 2.54, y + 60.96))
    s.rail("GND", x - 2.54, y + 60.96)
    bank(s, m.vss_net, m.c_vss, first + len(m.c_vdd), x + 2.54, y + 58.42, y + 60.96, 1, CAPS - 2.54)
    for k, pin in enumerate(("EN", "A0", "A1")):
        net, line = d.shifted(f"{m.address_bus(i)}_{pin}"), y + 2.54 * k
        long = room(net, VALUE_SIZE)
        s.wire((pins - long, line), (pins, line))
        s.small_net(net, pins - long, line)


def bank(s: Sheet, rail: str, caps: list[Cap], ref: int, x: float, y: float, bus: float, side: int, gap: float = PITCH) -> None:
    """From a supply pin at x, y to a wire at the height `bus`, and capacitors on it to the right, or to the left with
    side = -1. The rail is on the first one, or with side = -1 on the last. On the right its name is beside the arrow."""
    s.wire((x, y), (x, bus))
    at = x
    for i, c in enumerate(caps):
        end = x + side * (gap + PITCH * i)
        s.wire((at, bus), (end, bus))
        if side < 0 or i == 0 or i < len(caps) - 1:                             # otherwise it is a corner
            s.junction(end, bus)
        s.wire((end, bus), (end, bus + 1.27))
        s.cap(c, ref + i, end, bus + 3.81)
        s.wire((end, bus + 6.35), (end, bus + 7.62))
        s.rail("GND", end, bus + 7.62)
        at = end
    top = x + gap if side > 0 else at
    s.wire((top, bus), (top, bus - 2.54))
    s.rail(rail, top, bus - 2.54, beside=side > 0)
    s.xs.append(max(at + 4.5, top + 3.302 + 1.2 * len(rail) if side > 0 else at))


def inputs(d: "SplitMux", s: Sheet, i: int, y: float, first: float, to_r: float, pins: float) -> dict[float, tuple[float, str]]:
    """The eight lines of a mux from y down. The diodes stand above them, the capacitors below, and each resistor between
    its own two, so the parts go up to the right in steps and the wires cross as few lines as possible. `first` is the
    leftmost diode, `to_r` the way from a diode to its resistor. Returns where each line starts, with its net."""
    m = d.mux
    top, gnd = y - ABOVE, y + STEP * 7 + BELOW
    starts: dict[float, tuple[float, str]] = {}
    names = [f"{d.inputs}.CH{n}_{k}" for n in m.output_channels(i) for k in range(1, 5)]
    for k, name in enumerate(names):
        line, diode, n = y + STEP * k, first + STEP * (7 - k), 8 * i + k
        r, c = diode + to_r, diode + to_r + 5.08
        starts[line] = (diode if m.diode else r - 2.54), name
        if m.diode:
            s.junction(diode, line)
            s.wire((diode, line), (r - 2.54, line))
            s.wire((diode, line), (diode, top + 8.89))
            s.part(m.diode, f"D{m.ref_d + n}", diode, top + 5.08, 90, {"Reference": Text(diode - 0.6, top + 9.4, 1, LEFT)})
        s.resistor_flat(m.r_in, m.ref_r + n, r, line, beside=True)
        s.wire((r + 2.54, line), (c, line), (pins, line))
        s.junction(c, line)
        s.small_net(f"U{m.ref_u + i}_S{k % 4 + 1}{'AB'[k // 4]}", first + STEP * 7 + to_r + 5.715, line)
        s.wire((c, line), (c, gnd - 7.62))
        s.cap(m.c_in, m.ref_c + n, c, gnd - 5.08, tight=True)
    if m.diode:
        shared_ground(s, [first + STEP * k for k in range(7, -1, -1)], top + 1.27, top, up=True)
    shared_ground(s, [first + to_r + 5.08 + STEP * k for k in range(8)], gnd - 2.54, gnd)
    return starts


def shared_ground(s: Sheet, xs: list[float], pins: float, y: float, up: bool = False) -> None:
    """One GND symbol for more than five parts, on a common wire at y, at the first of them. `pins` is where they end."""
    for a, b in zip(xs, xs[1:]):
        s.wire((a, y), (b, y))
        s.junction(a, y)
    for x in xs:
        s.wire((x, pins), (x, y))
    end = y - 1.27 if up else y + 1.27
    s.wire((xs[0], y), (xs[0], end))
    s.rail("GND", xs[0], end, 180 if up else 0)
