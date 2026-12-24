"""The analog unit: the input bus on the left, supplies above and below, the
internal nodes and the bias drive on the right."""
import math
from typing import TYPE_CHECKING

from kicad_blocks import Cap, Sheet, Text
from kicad_blocks.banks import supply_bank
from kicad_blocks.signals import bus_label, collect, width

if TYPE_CHECKING:
    from ads1299_gen import Ads1299

X, Y = 114.3, 101.6                         # centre of the unit
L, R = X - 34.29, X + 50.8                  # ends of the left and right pins
T, B = Y - 68.58, Y + 66.04                 # ends of the top and bottom pins
PITCH = 7.62                                # between the capacitors of a supply bank
AVDD_TIE, REF_TIE = L - 2.54, L - 5.08      # where tied inputs join


def row(channel: int) -> float:
    """y of INxP; INxN is 5.08 mm below."""
    return Y - 50.8 + 10.16 * channel


def place(d: "Ads1299", s: Sheet) -> None:
    s.parts.add(d.chip.symbol)
    s.symbol(d.chip.symbol, X, Y, f"U{d.ref_u}", map(str, range(1, 65)), {"Value": d.part, **d.chip.fields},
             {"Reference": Text(X + 17.78, B + 1.27, 1.27), "Value": Text(X + 17.78, B + 3.81, 1.27)})


def avss(d: "Ads1299", s: Sheet, x: float, y: float) -> None:
    """The symbol of the negative side of the analog supply, hanging at the end of a wire."""
    s.rail(d.avss_net, x, y, 180 if d.bipolar else 0)


class Refs:
    def __init__(self, d: "Ads1299") -> None:
        self.r, self.c = d.ref_r, d.ref_c

    def resistor(self) -> int:
        self.r += 1
        return self.r - 1

    def cap(self) -> int:
        self.c += 1
        return self.c - 1


def inputs(d: "Ads1299", s: Sheet) -> None:
    """INxP, and INxN unless it is tied, leave as one bus: EEG{P[1..8] N[1..8]}."""
    parked: list[float] = []                # to AVDD
    tied: list[float] = []                  # together, to REF
    rows: dict[float, str] = {}
    for n in range(d.size):
        p, m = row(n), row(n) + 5.08
        if n >= d.used:
            parked += [p, m]
            continue
        rows[p] = f"{d.electrodes}.P{n + 1}"
        if d.n_pins == "bus":
            rows[m] = f"{d.electrodes}.N{n + 1}"
        else:
            (parked if d.n_pins == "avdd" else tied).append(m)
    top, srb1 = row(0) - 7.62, Y + 33.02
    room = width(f"{d.electrodes}.P{d.used}") + 7.62
    if d.n_pins != "bus" and d.shared_analog:
        shared(d, s, "REF", REF_TIE if d.n_pins == "ref" else L, srb1)
    elif d.n_pins != "bus":
        rows[srb1] = f"{d.electrodes}.REF"
    if d.n_pins != "avdd":
        s.no_connect(L, srb1)
    for i in range(d.input_buses):
        first, last = d.bus_channels(i)[0] - 1, d.bus_channels(i)[-1] - 1
        part = {y: name for y, name in rows.items() if d.input_buses == 1 or row(first) <= y <= row(last) + 5.08}
        turn = row(first) - 5.08 if i else top
        if d.n_pins == "ref":
            end = collect_around(s, part, srb1, room, turn)
        else:
            end = collect(s, part, L, -room, turn, -1)
        bus_label(s, d.bus_members(i), d.electrode_type, *end, "passive", -1)
    if tied:
        join(s, tied, REF_TIE, srb1)
    if parked:
        x = AVDD_TIE - max(0, width(d.avdd_net) - 8.89)     # a long name moves clear of the body
        join(s, parked, AVDD_TIE, top)
        if x < AVDD_TIE:
            s.wire((AVDD_TIE, top), (x, top))
        s.rail(d.avdd_net, x, top)


def collect_around(s: Sheet, rows: dict[float, str], ref: float, room: float, top: float) -> tuple[float, float]:
    """As collect(), but the row of REF starts at the tie of the N pins, not at SRB1."""
    end, bus = L - room, L - room - 2.54
    for y, name in rows.items():
        s.wire((REF_TIE if y == ref else L, y), (end, y))
        s.label(name, end, y)
        s.bus_entry(end, y, -2.54, -2.54)
    s.bus_wire(*((bus, y - 2.54) for y in sorted(rows, reverse=True)), (bus, top + 2.54), (bus - 2.54, top))
    return bus - 2.54, top


def join(s: Sheet, pins: list[float], x: float, end: float) -> None:
    """Wires from the pins to a vertical line at x, which runs on to `end`."""
    for y in pins:
        s.wire((L, y), (x, y))
    heights = sorted({*pins, end})
    for a, b in zip(heights, heights[1:]):
        s.wire((x, a), (x, b))
    for y in heights[1:-1]:
        s.junction(x, y)


def supplies(d: "Ads1299", s: Sheet, refs: Refs) -> None:
    x_pins = [X - 7.62 + 2.54 * i for i in range(6)]
    bus = T - 15.24
    supply_bank(s, d.avdd_net, [(refs.cap(), c) for c in d.c_avdd], X - 15.24, x_pins[0], bus)
    for i, x in enumerate(x_pins):
        s.wire((x, T), (x, bus))
        if i < 5:
            s.wire((x, bus), (x_pins[i + 1], bus))
            s.junction(x, bus)
    for x in x_pins:
        s.wire((x, B), (x, B + 2.54))
    for i, (a, b) in enumerate(zip(x_pins, x_pins[1:])):
        s.wire((a, B + 2.54), (b, B + 2.54))
        if i:
            s.junction(a, B + 2.54)
    if not d.bipolar:
        s.wire((x_pins[0], B + 2.54), (x_pins[0], B + 5.08))
        s.rail("GND", x_pins[0], B + 5.08)
        return
    s.junction(x_pins[0], B + 2.54)
    # the rail, on the first capacitor, stays left of the body; the others go on below it
    clear = X - 38.1 - max(0, width(d.avss_net) - 10.16)
    supply_bank(s, d.avss_net, [(refs.cap(), c) for c in d.c_avss], min(X - 22.86, clear + PITCH * (len(d.c_avss) - 1)), x_pins[0], B + 2.54)


def reference(d: "Ads1299", s: Sheet, refs: Refs) -> None:
    """Capacitors between VREFP (the upper wire) and VREFN (the lower one, on AVSS)."""
    p, n, top, low = X + 15.24, X + 17.78, T - 15.24, T - 7.62
    xs = [X + 25.4 + 7.62 * i for i in range(len(d.c_vref))]
    s.wire((p, T), (p, top), (xs[0], top))
    s.wire((n, T), (n, low), (xs[0], low))
    for i, (c, x) in enumerate(zip(d.c_vref, xs)):
        if i:
            s.wire((xs[i - 1], top), (x, top))
            s.wire((xs[i - 1], low), (x, low))
        s.wire((x, top), (x, top + 1.27))
        s.cap(c, refs.cap(), x, top + 3.81)
        s.wire((x, top + 6.35), (x, low))
        if i < len(xs) - 1:
            s.junction(x, top)
            s.junction(x, low)
    end = xs[-1]
    s.junction(end, low)
    s.wire((end, low), (end, low + 2.54))
    avss(d, s, end, low + 2.54)
    if d.reference == "external":
        s.junction(end, top)
        s.wire((end, top), (end, top - 2.54))
        s.rail(d.vref_net, end, top - 2.54)
    else:
        s.small_net(f"U{d.ref_u}_VREFP", p + 1.27, top)


def internal_nodes(d: "Ads1299", s: Sheet, refs: Refs) -> None:
    pitch = max(PITCH, width(d.avss_net) + 5.08) if d.bipolar else PITCH
    for i, caps in enumerate(d.c_vcap):
        y = Y - 50.8 + 25.4 * i
        name = f"U{d.ref_u}_VCAP{i + 1}"
        x = R + 1.27 * math.ceil((0.65 * len(name) + 2.0) / 1.27)     # past the net name
        s.small_net(name, R + 0.635, y)
        for j, c in enumerate(caps):
            at = x + pitch * j
            s.wire((at - pitch if j else R, y), (at, y))
            if j < len(caps) - 1:
                s.junction(at, y)
            s.wire((at, y), (at, y + 1.27))
            s.cap(c, refs.cap(), at, y + 3.81)
            end = y + (8.89 if d.bipolar else 7.62)     # a negative rail has its name beside it
            s.wire((at, y + 6.35), (at, end))
            avss(d, s, at, end)
            d.right = max(d.right, at + width(d.avss_net))


def shared(d: "Ads1299", s: Sheet, pin: str, x: float, y: float) -> None:
    """A pin that several chips share, brought out with a label of its own. It goes right from x if that is R."""
    name, turn = f"{d.electrodes}_{pin}", 1 if x == R else -1
    end = (R if x == R else L) + turn * max(12.7, width(name) + 1.27 if d.control_type == "local" else 0)
    s.wire((x, y), (end, y))
    s.port(name, d.control_type, min(x, end) if d.control_type == "local" else end, y, output=turn > 0, shape="passive")
    d.right = max(d.right, end + width(name) + 2.54 if turn > 0 else 0)


def bias(d: "Ads1299", s: Sheet, refs: Refs) -> None:
    inv, out = Y + 45.72, Y + 48.26
    s.no_connect(L, Y + 35.56)                          # SRB2
    if d.shared_analog:
        for pin, x, y in (("BIASIN", L, Y + 38.1), ("BIASINV", L, inv), ("BIASREF", L, Y + 50.8), ("BIASOUT", R, out)):
            shared(d, s, pin, x, y)
        return
    for y in (Y + 38.1, Y + 50.8):                      # BIASIN, BIASREF
        s.no_connect(L, y)
    if d.no_bias:
        s.no_connect(L, inv)
        s.no_connect(R, out)
        return
    name = f"U{d.ref_u}_BIASINV"
    s.wire((L, inv), (L - 12.7, inv))
    s.label(name, L - 12.7, inv, 0.635)
    out_name = f"U{d.ref_u}_BIASOUT"
    a = R + 1.27 * math.ceil((0.65 * len(out_name) + 2.0) / 1.27)
    middle, b = a + 3.81, a + 7.62
    s.wire((R, out), (b, out))
    s.small_net(out_name, R + 0.635, out)
    for y in (out + 5.08, out + 12.7):
        s.wire((a, y), (middle - 2.54, y))
        s.wire((middle + 2.54, y), (b, y))
    s.resistor_flat(d.r_feedback, refs.resistor(), middle, out + 5.08)
    s.cap_flat(d.c_feedback, refs.cap(), middle, out + 12.7)
    s.wire((a, out + 5.08), (a, out + 12.7))
    s.wire((b, out), (b, out + 5.08))
    s.wire((b, out + 5.08), (b, out + 12.7))
    s.wire((a - 8.89, out + 5.08), (a, out + 5.08))
    s.label(name, a - 8.89, out + 5.08, 0.635)
    for x, y in ((a, out + 5.08), (b, out), (b, out + 5.08)):
        s.junction(x, y)
    s.wire((b, out), (b + 2.54, out))
    s.resistor_flat(d.r_drive, refs.resistor(), b + 5.08, out)
    s.wire((b + 7.62, out), (b + 10.16, out))
    s.port(f"{d.electrodes}_BIAS", d.electrode_type, b + 10.16, out, output=True, shape="passive")
    s.ys.append(out + 22.86)


def draw(d: "Ads1299", s: Sheet) -> None:
    refs = Refs(d)
    place(d, s)
    inputs(d, s)
    supplies(d, s, refs)
    reference(d, s, refs)
    internal_nodes(d, s, refs)
    bias(d, s, refs)
    d.next_refs = (refs.r, refs.c)
