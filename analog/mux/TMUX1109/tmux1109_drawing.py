"""The layout of the input multiplexer. Each chip is a cell: the inputs run straight from their bus to the chip, with
the resistors in one column. The TVS diodes and the capacitors hang below the lines."""
import math
from typing import TYPE_CHECKING

from kicad_blocks import Sheet, Text
from kicad_blocks.banks import supply_bank
from kicad_blocks.signals import bus_label, collect, group, width

if TYPE_CHECKING:
    from tmux1109_gen import InputMux

HALF = 12.7                                 # from the middle of the symbol to the ends of its side pins
STEP = 5.08                                 # between two inputs, and between two parts below them
FIRST = 12.7                                # S1A, below the top edge of the symbol
OUT = (20.32, 40.64)                        # DA and DB
BOTTOM = 58.42                              # ends of the GND and VSS pins
TOP = 34.29                                 # room above a chip
CELL_H = 110.49
BANK = 8 * STEP                             # width of the diodes, and of the capacitors


def draw(d: "InputMux", s: Sheet) -> None:
    name = f"{d.inputs}.CH{d.first_channel}_1"
    label = 1.27 * len(d.input_bus(0)) + 12.7 if d.input_type != "local" else width(d.input_bus(0)) + 5.08
    left = grid(label + width(name) + 5.08)                 # from the edge of the cell to the first diode
    node = grid(0.65 * len(f"U{d.ref_u + d.chips - 1}_S1A") + 1.27)
    to_chip = left + BANK + 17.78 + BANK + node
    outputs = f"{d.electrodes}{{P1 P2}}"
    cell = to_chip + 2 * HALF + width(f"{d.electrodes}.P1") + 1.27 * len(outputs) + 15.24
    cell = max(cell, to_chip + HALF + 1.27 + 7.62 * len(d.c_vss) + 1.65 * len(d.vss_net) + 22.86)
    for i in range(d.chips):
        x, y = 12.7 + grid(cell) * (i % 2), 12.7 + TOP + CELL_H * (i // 2)
        chip(d, s, i, grid(x + to_chip + HALF), y)
        inputs(d, s, i, x + left, y + FIRST, grid(x + to_chip))
        s.xs.append(x + cell - 10.16)
        s.ys.append(y + 78.74)
    low = 12.7 + TOP + CELL_H * ((d.chips - 1) // 2) + 80.01
    for k, line in enumerate(notes(d)):
        s.note(line, 20.32, low + 2.54 * k, 1.27)
    s.ys.append(low + 2.54)


def grid(x: float) -> float:
    return round(math.ceil(round(x / 1.27, 4)) * 1.27, 4)


def notes(d: "InputMux") -> list[str]:
    diodes = f"Every TVS diode is a {d.diode.mpn}, next to the connector. " if d.diode else ""
    return [f"{diodes}Low pass {d.cutoff / 1e3:.3g} kHz. A1 A0 = 00 to 11 select input 1 to 4 on every chip.",
            f"Switch right after DRDY, use the 4th sample: {d.data_rate / 16:g} samples/s per input at {d.data_rate} SPS."]


def chip(d: "InputMux", s: Sheet, i: int, x: float, y: float) -> None:
    u, first = d.ref_u + i, d.ref_c + 8 * d.chips + (len(d.c_vdd) + len(d.c_vss)) * i
    s.symbol(d.chip.symbol, x, y, f"U{u}", map(str, range(1, 17)), {"Value": d.part, **d.chip.fields},
             {"Reference": Text(x + 11.43, y - 6.35, 1.27), "Value": Text(x + 11.43, y - 3.81, 1.27)})
    bus = y - 24.13
    supply_bank(s, d.vdd_net, [(first + k, c) for k, c in enumerate(d.c_vdd)], x - 7.62, x, bus)
    s.wire((x, bus), (x, y - 5.08))
    low = y + BOTTOM
    s.wire((x - 2.54, low), (x - 2.54, low + 2.54))
    s.rail("GND", x - 2.54, low + 2.54)
    negative(d, s, x + 2.54, low, first + len(d.c_vdd))
    control(d, s, x - HALF, y)
    rows = {y + at: f"{d.electrodes}.P{n}" for at, n in zip(OUT, d.output_channels(i))}
    end = collect(s, rows, x + HALF, width(f"{d.electrodes}.P1") + 2.54, y + 10.16)
    bus_label(s, group(d.electrodes, "", [f"P{n}" for n in d.output_channels(i)]), d.electrode_type, *end, "passive")


def negative(d: "InputMux", s: Sheet, x: float, y: float, first: int) -> None:
    """VSS: to GND, or to its rail with capacitors on the right."""
    s.wire((x, y), (x, y + 2.54))
    if not d.bipolar:
        s.rail("GND", x, y + 2.54)
        return
    bus, at = y + 2.54, x
    clear = grid(10.16 + 0.55 * len(d.vss_net))             # the name of the rail stays clear of the chip
    for k, c in enumerate(d.c_vss):
        end = x + clear + 7.62 * k
        s.wire((at, bus), (end, bus))
        s.wire((end, bus), (end, bus + 1.27))
        s.cap(c, first + k, end, bus + 3.81)
        s.wire((end, bus + 6.35), (end, bus + 7.62))
        s.rail("GND", end, bus + 7.62)
        s.junction(end, bus)
        at = end
    s.wire((at, bus), (at, bus - 2.54))
    s.rail(d.vss_net, at, bus - 2.54)


def control(d: "InputMux", s: Sheet, x: float, y: float) -> None:
    """A0 and A1, and EN if it is not tied to VDD, leave to the left above the inputs."""
    rows = {y + 2.54: f"{d.control_bus}.A0", y + 5.08: f"{d.control_bus}.A1"}
    names = ["A0", "A1"]
    if d.en_signal:
        rows[y] = f"{d.control_bus}.EN"
        names.append("EN")
    else:
        s.wire((x, y), (x - 2.54, y), (x - 2.54, y - 2.54))
        s.rail(d.vdd_net, x - 2.54, y - 2.54)
    end = collect(s, rows, x, -(width(f"{d.control_bus}.A0") + 5.08), y - 5.08, -1)
    bus_label(s, group(d.control_bus, "", names), d.control_type, *end, "input", -1)


def inputs(d: "InputMux", s: Sheet, i: int, x: float, y: float, pins: float) -> None:
    """x is the first diode, y the first line, `pins` where the chip's pins end."""
    names = [f"CH{n}_{k}" for n in d.output_channels(i) for k in range(1, 5)]
    nodes = [f"U{d.ref_u + i}_S{k}{side}" for side in "AB" for k in range(1, 5)]
    lines = [y + STEP * k for k in range(8)]
    gnd = lines[-1] + 12.7
    r, caps = x + BANK + 5.08, x + BANK + 17.78
    for k, line in enumerate(lines):
        # the lowest line has its parts first, so the wires down cross as few lines as possible
        diode, c = x + STEP * (7 - k), caps + STEP * (7 - k)
        if d.diode:
            s.wire((diode, line), (diode, gnd - 8.89))
            s.junction(diode, line)
            s.part(d.diode, f"D{d.ref_d + 8 * i + k}", diode, gnd - 5.08, 270,
                   {"Reference": Text(diode + 0.6, gnd - 8.4, 1, ("left",))})
            s.wire((diode, line), (r - 2.54, line))
        s.resistor_flat(d.r_in, d.ref_r + 8 * i + k, r, line, beside=True)
        s.wire((r + 2.54, line), (c, line), (pins, line))
        s.junction(c, line)
        s.small_net(nodes[k], caps + BANK - 3.81, line)
        s.wire((c, line), (c, gnd - 7.62))
        s.cap(d.c_in, d.ref_c + 8 * i + k, c, gnd - 5.08, tight=True)
        s.wire((c, gnd - 2.54), (c, gnd))
    starts = {line: x + STEP * (7 - k) if d.diode else r - 2.54 for k, line in enumerate(lines)}
    end = fan_in(d, s, starts, names, x, y - 10.16)
    bus_label(s, d.input_bus(i), d.input_type, *end, "input", -1)
    for bank in ([x] if d.diode else []) + [caps]:
        ground(s, bank, gnd, wired=bank == caps)


def fan_in(d: "InputMux", s: Sheet, starts: dict[float, float], names: list[str], x: float, top: float) -> tuple[float, float]:
    """As collect(), but the lines have different lengths. Returns the end of the bus."""
    end = x - width(f"{d.inputs}.{names[0]}")
    bus = end - 2.54
    for (line, start), name in zip(starts.items(), names):
        s.wire((start, line), (end, line))
        s.label(f"{d.inputs}.{name}", end, line)
        s.bus_entry(end, line, -2.54, -2.54)
    s.bus_wire(*((bus, line - 2.54) for line in sorted(starts, reverse=True)), (bus, top + 2.54), (bus - 2.54, top))
    return bus - 2.54, top


def ground(s: Sheet, x: float, y: float, wired: bool) -> None:
    """One GND symbol for a bank of eight, on a common wire."""
    xs = [x + STEP * k for k in range(8)]
    for k, at in enumerate(xs):
        if not wired:
            s.wire((at, y - 1.27), (at, y))
        if k:
            s.wire((xs[k - 1], y), (at, y))
        if k < 7:
            s.junction(at, y)
    s.wire((xs[0], y), (xs[0], y + 2.54))
    s.rail("GND", xs[0], y + 2.54)
