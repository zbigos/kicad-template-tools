"""The layout of the mux board: the filters above the level shifter on the left, the two muxes on the right. The
inputs, the outputs and the control lines are one bus each."""
from typing import TYPE_CHECKING

import lvc244_drawing as shifter
import tmux1109_drawing as muxes
from kicad_blocks import Sheet
from kicad_blocks.sheet import VALUE_SIZE
from kicad_blocks.signals import bus_label, collect, fan_in, width
from kicad_filter import drawing as filters

if TYPE_CHECKING:
    from splitmux_gen import SplitMux

EDGE = 12.7
FILTER_ROW, FILTER_PITCH = 27.94, 48.26     # the wire of the first filter, and from there to the second
SHIFTER_Y = 130.81                          # top of the buffer
MUX_Y, MUX_PITCH = 46.99, 110.49            # tops of the muxes
grid = muxes.grid


def draw(d: "SplitMux", s: Sheet) -> None:
    for i, f in enumerate(d.filters):
        with s.moved(0, FILTER_ROW + FILTER_PITCH * i - filters.ROW):
            filters.draw(f, s)
    right = max(max(s.xs), control(d, s))
    analog(d, s, grid(right + 5.08))
    low = MUX_Y + MUX_PITCH + 85.09
    for k, line in enumerate(notes(d)):
        s.note(line, 20.32, low + 2.54 * k, 1.27)
    s.ys.append(low + 7.62)


def notes(d: "SplitMux") -> list[str]:
    diodes = f"Every TVS diode is a {d.mux.diode.mpn}, next to the connector. " if d.mux.diode else ""
    return [f"{diodes}Low pass {d.mux.cutoff / 1e3:.3g} kHz. A1 A0 = 00 to 11 select input 1 to 4, EN high to run.",
            f"Switch right after DRDY, use the 4th sample: {d.data_rate / 16:g} samples/s per input at {d.data_rate} SPS.",
            f"U{d.ref_u} shifts the control lines from {d.logic:g} to 2.5 V."]


def small(name: str) -> float:
    """Length of a wire that holds a 25 mil net name."""
    return grid(0.62 * len(name) + 2.54)


def control(d: "SplitMux", s: Sheet) -> float:
    """The level shifter with the control bus. Returns how far it reaches to the right."""
    b, y = d.buffer, SHIFTER_Y
    name = b.bus(b.in_bus)
    label = 1.27 * len(name) + 12.7 if b.in_type != "local" else width(name) + 5.08
    nets = [f"{b.in_bus}.{n}" for n in b.nets if n]
    x = grid(EDGE + label + max(map(width, nets)) + 5.08 + len(shifter.columns(b)) * shifter.STEP + shifter.FIRST)
    shifter.chip(b, s, x, y)
    starts = shifter.inputs(b, s, x, y)
    end = fan_in(s, starts, min(at for at, _ in starts.values()) - 2.54, y - 2.54)
    bus_label(s, name, b.in_type, *end, "input", -1)
    pin = x + shifter.HALF
    for r, n in zip(shifter.ROWS, b.nets):
        line = y + shifter.GRID * r
        if n:
            tip = pin + small(d.shifted(n))
            s.wire((pin, line), (tip, line))
            s.label(d.shifted(n), tip, line, VALUE_SIZE, end=True)
        else:
            s.no_connect(pin, line)
    return max(pin + max(small(d.shifted(n)) for n in b.nets if n), x + 11.43 + 1.25 * len(d.buffer_part))


def analog(d: "SplitMux", s: Sheet, x: float) -> None:
    """Both muxes, one above the other, with the input bus on their left and the output bus on their right."""
    m, bus = d.mux, d.input_bus()
    label = 1.27 * len(bus) + 12.7 if d.input_type != "local" else width(bus) + 5.08
    left = grid(x + label + width(f"{d.inputs}.CH{d.first_channel}_1") + 5.08)
    pins = grid(left + 2 * muxes.BANK + 17.78 + 0.65 * len(f"U{m.ref_u + 1}_S1A") + 1.27)
    middle = pins + muxes.HALF
    starts: dict[float, tuple[float, str]] = {}
    rows: dict[float, str] = {}
    for i in (0, 1):
        y = MUX_Y + MUX_PITCH * i
        muxes.chip(m, s, i, middle, y)
        for k, pin in enumerate(("EN", "A0", "A1")):
            net, line = d.shifted(f"{m.address_bus(i)}_{pin}"), y + 2.54 * k
            s.wire((pins - small(net), line), (pins, line))
            s.small_net(net, pins - small(net), line)
        starts |= muxes.inputs(m, s, i, left, y + muxes.FIRST, pins)
        muxes.grounds(m, s, left, y + muxes.FIRST)
        rows |= {y + at: f"{d.electrodes}.P{n}" for at, n in zip(muxes.OUT, m.output_channels(i))}
    end = fan_in(s, starts, left, MUX_Y + muxes.FIRST - 10.16)
    bus_label(s, bus, d.input_type, *end, "input", -1)
    # the bus passes the capacitors of the upper mux's VSS
    caps = 2.54 + 10.16 + 0.55 * len(m.vss_net) + 7.62 * (len(m.c_vss) - 1) + 0.6 * len(m.vss_net) + 5.08
    out = middle + muxes.HALF
    end = collect(s, rows, out, grid(max(width(f"{d.electrodes}.P1") + 2.54, caps - muxes.HALF)), MUX_Y + 10.16)
    bus_label(s, d.output_bus(), d.electrode_type, *end, "passive")
