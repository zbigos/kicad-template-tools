"""The layout: MOSFETs above the chip, VBUS, CC and the strap resistors on the left, the output and the bus on the right."""
import math
from typing import TYPE_CHECKING

from kicad_blocks import Cap, Sheet, Text
from kicad_blocks.sheet import LEFT as FROM_LEFT
from kicad_blocks.sheet import VALUE_SIZE
from kicad_blocks.signals import bus_label, collect, group, width

if TYPE_CHECKING:
    from tps25730_gen import PdSink

# gigalib's symbol: middle to pin ends, rows from the VBUS pin, places of the pins on top
ROW, HALF = 2.54, 15.24
CC_ROW, VIN_ROW, LDO3V3_ROW, ADCIN_ROW, LDO1V5_ROW, BOTTOM_ROW = 2, 10, 11, 15, 14, 22
# the signals: gen's SIGNALS has their rows
GATE_VBUS, GATE_VSYS = -5.08, 1.27
# above the row of the VBUS pin
TOP_PINS, GATES, FETS, POWER = -5.08, -11.43, -17.78, -20.32
FET_X = 10.16                                   # MOSFETs left and right of the chip's middle
TURN = 20.32                                    # where VBUS and the output go up to the MOSFETs
CAP_DROP, PITCH = 5.08, 7.62
STRAP_PITCH = 8.89


def first_strap(d: "PdSink") -> float:
    """From the pins to the first divider, with room for the name of LDO_3V3."""
    return max(10.16, math.ceil((0.66 * len(d.ldo_net) + 1.9) / 1.27) * 1.27)


def c_ldo(d: "PdSink") -> float:
    """From the pins to the capacitor of LDO_3V3. That of VIN_3V3 is next to it."""
    return first_strap(d) + 3 * STRAP_PITCH + 10.16


def draw(d: "PdSink", s: Sheet) -> None:
    left = max(PITCH * len(d.c_vbus) + 15.24, 25.4 + max(width(n) for n in d.cc),
               c_ldo(d) + 7.62 + (width(d.vin_3v3_net) / 2 if d.vin_3v3_net else 2.54))
    cx = round((12.7 + left + HALF) / 1.27) * 1.27
    y = 45.72
    ref = f"U{d.ref_u}"
    s.symbol(d.ic.symbol, cx, y, ref, map(str, range(1, 34)), {"Value": d.ic.mpn, **d.ic.fields},
             {"Reference": Text(cx + 2.54, y - 6.6, 1.27, FROM_LEFT), "Value": Text(cx + 2.54, y - 4.3, 1.27, FROM_LEFT)})
    draw_switch(d, s, cx, y)
    draw_vbus(d, s, cx - TURN, y)
    draw_output(d, s, cx + TURN, y)
    draw_cc(d, s, cx - HALF, y)
    draw_vin(d, s, cx - HALF, y)
    draw_straps(d, s, cx - HALF, y)
    draw_signals(d, s, cx + HALF, y)
    for x in (cx - ROW, cx + ROW):                          # GND, RESERVED
        s.wire((x, y + ROW * BOTTOM_ROW), (x, y + ROW * BOTTOM_ROW + 2.54))
        s.rail("GND", x, y + ROW * BOTTOM_ROW + 2.54)
    bottom = y + ROW * BOTTOM_ROW + 7.62
    s.note("\n".join(d.notes()), cx + HALF + 5.08, y + ROW * BOTTOM_ROW)
    s.ys.append(bottom + 7.62)


# ---------------------------------------------------------------- power path
def draw_switch(d: "PdSink", s: Sheet, cx: float, y: float) -> None:
    """Drains together in the middle, sources outside, gates down to the chip."""
    a, b, line = cx - FET_X, cx + FET_X, y + POWER
    for i, x in enumerate((a, b)):
        s.part(d.q, f"Q{d.ref_q + i}", x, y + FETS, 90,
               {"Reference": Text(x, line - 5.2, 1.27), "Value": Text(x, line - 2.9, 1.27)}, "12345", mirror=i == 0)
    s.wire((cx - TURN, line), (a - 5.08, line))
    s.wire((a + 5.08, line), (b - 5.08, line))
    s.small_net(f"U{d.ref_u}_DRAIN", cx - 4.4, line)
    s.wire((b + 5.08, line), (cx + TURN, line))
    for x, pin, net in ((a, GATE_VBUS, "GATE_VBUS"), (b, GATE_VSYS, "GATE_VSYS")):
        s.wire((x, y + FETS + 5.08), (x, y + GATES), (cx + pin, y + GATES), (cx + pin, y + TOP_PINS))
        s.small_net(f"U{d.ref_u}_{net}", min(x, cx + pin) + 0.3, y + GATES)


def hang(s: Sheet, c: Cap, ref: int, x: float, y: float) -> None:
    """A capacitor from a wire at y down to its own GND symbol."""
    s.wire((x, y), (x, y + CAP_DROP - 2.54))
    s.cap(c, ref, x, y + CAP_DROP)
    s.wire((x, y + CAP_DROP + 2.54), (x, y + CAP_DROP + 5.08))
    s.rail("GND", x, y + CAP_DROP + 5.08)


def draw_vbus(d: "PdSink", s: Sheet, x: float, y: float) -> None:
    line, start = y + POWER, x
    s.wire((x, line), (x, y), (x + TURN - HALF, y))
    s.junction(x, line)
    for i, c in enumerate(d.c_vbus):
        at = x - PITCH * (i + 1)
        s.wire((at, line), (start, line))
        s.junction(at, line)
        hang(s, c, d.ref_c + i, at, line)
        start = at
    s.wire((start, line), (start, line - 2.54))
    s.rail(d.vbus_net, start, line - 2.54)


def draw_output(d: "PdSink", s: Sheet, x: float, y: float) -> None:
    line, start = y + POWER, x
    s.wire((x - TURN + HALF, y), (x, y), (x, line))
    s.junction(x, line)
    for i, c in enumerate(d.c_vout):
        at = x + PITCH + (PITCH + 2.54) * i                 # part numbers of polymer capacitors are long
        s.wire((start, line), (at, line))
        s.junction(at, line)
        hang(s, c, d.ref_c + len(d.c_vbus) + i, at, line)
        start = at
    s.wire((start, line), (start, line - 2.54))
    s.rail(d.out_rail, start, line - 2.54)
    s.xs.append(start + 15.24)


# ---------------------------------------------------------------- left side
def draw_cc(d: "PdSink", s: Sheet, pins: float, y: float) -> None:
    first = d.ref_c + len(d.c_vbus) + len(d.c_vout)
    end = pins - 17.78
    for i, (net, x) in enumerate(zip(d.cc, (pins - 12.7, pins - 5.08))):
        row = y + ROW * (CC_ROW + i)
        s.wire((pins, row), (x, row))
        s.wire((x, row), (end, row))
        s.junction(x, row)
        port(s, net, d.cc_type, end, row, "bidirectional")
        lower = y + ROW * (CC_ROW + 1)                      # both GND symbols on one line
        if row != lower:
            s.wire((x, row), (x, lower))
        hang(s, d.c_cc, first + i, x, lower)
        s.xs.append(x)


def port(s: Sheet, net: str, kind: str, x: float, y: float, shape: str) -> None:
    """At the left end of a wire. A local label gets a wire to lie on."""
    if kind == "local":
        s.wire((x, y), (x - width(net), y))
        s.label(net, x - width(net), y)
    else:
        s.port(net, kind, x, y, shape=shape)


def draw_vin(d: "PdSink", s: Sheet, pins: float, y: float) -> None:
    row, x = y + ROW * VIN_ROW, pins - c_ldo(d) - 7.62
    s.wire((pins, row), (x, row))
    hang(s, d.c_vin, d.ref_c + len(d.c_vbus) + len(d.c_vout) + 2, x, row)
    if d.vin_3v3_net:
        s.junction(x, row)
        s.wire((x, row), (x, row - 2.54))
        s.rail(d.vin_3v3_net, x, row - 2.54)
    else:
        s.small_net(d.inner_net("VIN_3V3"), pins - 8.89, row)


def draw_straps(d: "PdSink", s: Sheet, pins: float, y: float) -> None:
    """Four dividers between LDO_3V3 and GND. The wire of a tap crosses the dividers before its own."""
    rail, last, start = y + ROW * LDO3V3_ROW, y + ROW * (ADCIN_ROW + 3), pins
    for i, pair in enumerate(d.straps):
        x, tap = pins - first_strap(d) - STRAP_PITCH * i, y + ROW * (ADCIN_ROW + i)
        s.wire((start, rail), (x, rail))
        s.junction(x, rail)
        s.wire((pins, tap), (x, tap))
        s.small_net(d.inner_net(f"ADCIN{i + 1}"), pins - 8.89, tap)
        s.junction(x, tap)
        s.resistor(pair.top, d.ref_r + 2 * i, x, rail, rail + 5.08, tap)
        s.resistor(pair.bottom, d.ref_r + 2 * i + 1, x, tap, last + 6.35, last + 11.43)
        s.rail("GND", x, last + 11.43)
        start = x
    s.small_net(d.ldo_net, pins - first_strap(d) + 1.27, rail)
    s.wire((start, rail), (pins - c_ldo(d), rail))
    hang(s, d.c_3v3, d.ref_c + len(d.c_vbus) + len(d.c_vout) + 4, pins - c_ldo(d), rail)
    s.ys.append(last + 20)


# ---------------------------------------------------------------- right side
def draw_signals(d: "PdSink", s: Sheet, pins: float, y: float) -> None:
    """What is in d.signals goes into the bus. The other inputs are tied, the other outputs stay open."""
    end = pins + 5.08
    rows = {y + ROW * row: f"{d.bus}.{name}" for name, row in d.rows.items() if name in d.signals}
    if rows:
        room = math.ceil((width(max(rows.values(), key=len)) + 1.27) / 1.27) * 1.27
        for row in rows:
            if row != y + ROW * d.rows["VBUS_GOOD"]:        # that one is LDO_3V3, joined by its name
                s.wire((pins, row), (end, row))
        out = collect(s, rows, end, room, y - 2.54, loose=(f"{d.bus}.VBUS_GOOD",))
        bus_label(s, group(d.bus, "", d.members), d.label, *out, "bidirectional")
    for name in ("SINK_EN_N", "CAP_MIS", "DBG_ACC", "PLUG_EVENT", "PLUG_FLIP"):
        if name not in d.signals:
            s.no_connect(pins, y + ROW * d.rows[name])
    if "FAULT_IN_N" not in d.signals:
        row = y + ROW * d.rows["FAULT_IN_N"]
        out_x = pins + math.ceil((0.66 * len(d.ldo_net) + 0.6) / 1.27) * 1.27
        s.wire((pins, row), (out_x, row))
        s.label(d.ldo_net, out_x, row, VALUE_SIZE, end=True)
    if "SCL" not in d.signals:
        scl, sda = (y + ROW * d.rows[n] for n in ("SCL", "SDA"))
        s.wire((pins, scl), (end, scl), (end, sda), (end, sda + 2.54))
        s.wire((pins, sda), (end, sda))
        s.junction(end, sda)
        s.rail("GND", end, sda + 2.54)
    ldo, x = y + ROW * LDO1V5_ROW, pins + 8.89
    s.wire((pins, ldo), (x, ldo))
    s.small_net(d.inner_net("LDO_1V5"), pins + 0.6, ldo)
    hang(s, d.c_1v5, d.ref_c + len(d.c_vbus) + len(d.c_vout) + 3, x, ldo)
    s.xs.append(pins + 50)
