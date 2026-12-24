"""The layout: MOSFETs above the chip, VBUS and CC on the left, the output and the strap resistors on the right."""
from typing import TYPE_CHECKING

from kicad_blocks import Cap, Sheet, Text
from kicad_blocks.sheet import LEFT as FROM_LEFT
from kicad_blocks.signals import width

if TYPE_CHECKING:
    from tps25730_gen import PdSink

# gigalib's symbol: middle to pin ends, rows from the VBUS pin, places of the pins on top
ROW, HALF = 2.54, 15.24
CC_ROW, VIN_ROW, FAULT_ROW, SCL_ROW, SDA_ROW, LDO1V5_ROW = 2, 10, 13, 14, 15, 17
STATUS_ROW, LDO3V3_ROW, ADCIN_ROW, BOTTOM_ROW = 2, 10, 14, 21
GATE_VBUS, GATE_VSYS = -5.08, 1.27
# above the row of the VBUS pin
TOP_PINS, GATES, FETS, POWER = -5.08, -11.43, -17.78, -20.32
FET_X = 10.16                                   # MOSFETs left and right of the chip's middle
TURN = 20.32                                    # where VBUS and the output go up to the MOSFETs
CAP_DROP, PITCH = 5.08, 7.62
STRAPS, STRAP_PITCH = 24.13, 8.89


def far_left(d: "PdSink") -> float:
    """From the pins to the capacitor of VIN_3V3, clear of the labels below it and the CC capacitors above."""
    names = [*d.i2c, *([d.fault_in] if d.fault_in else [])]
    rail = [round((15.24 + width(d.vin_3v3_net) / 2) / 1.27) * 1.27] if d.vin_3v3_net else []
    return max([22.86, *rail, *(12.7 + width(n) + 7.62 for n in names)])


def draw(d: "PdSink", s: Sheet) -> None:
    left = max(PITCH * len(d.c_vbus) + 15.24, 25.4 + max(width(n) for n in d.cc), far_left(d) + 10.16)
    cx = round((12.7 + left + HALF) / 1.27) * 1.27
    y = 45.72
    ref = f"U{d.ref_u}"
    s.symbol(d.ic.symbol, cx, y, ref, map(str, range(1, 34)), {"Value": d.ic.mpn, **d.ic.fields},
             {"Reference": Text(cx + 2.54, y - 6.6, 1.27, FROM_LEFT), "Value": Text(cx + 2.54, y - 4.3, 1.27, FROM_LEFT)})
    draw_switch(d, s, cx, y)
    draw_vbus(d, s, cx - TURN, y)
    draw_output(d, s, cx + TURN, y)
    draw_cc(d, s, cx - HALF, y)
    draw_left(d, s, cx - HALF, y)
    draw_status(d, s, cx + HALF, y)
    draw_straps(d, s, cx, y)
    for x in (cx - ROW, cx + ROW):                          # GND, RESERVED
        s.wire((x, y + ROW * BOTTOM_ROW), (x, y + ROW * BOTTOM_ROW + 2.54))
        s.rail("GND", x, y + ROW * BOTTOM_ROW + 2.54)
    bottom = y + ROW * BOTTOM_ROW + 7.62
    s.note("\n".join(d.notes()), cx + STRAPS + 4 * STRAP_PITCH, y + ROW * BOTTOM_ROW)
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


def draw_left(d: "PdSink", s: Sheet, pins: float, y: float) -> None:
    first = d.ref_c + len(d.c_vbus) + len(d.c_vout) + 2
    vin, x = y + ROW * VIN_ROW, pins - far_left(d)
    s.wire((pins, vin), (x, vin))
    hang(s, d.c_vin, first, x, vin)
    if d.vin_3v3_net:
        s.junction(x, vin)
        s.wire((x, vin), (x, vin - 2.54))
        s.rail(d.vin_3v3_net, x, vin - 2.54)
    else:
        s.small_net(f"U{d.ref_u}_VIN_3V3", pins - 10.16, vin)

    end = pins - 12.7
    row = y + ROW * FAULT_ROW
    s.wire((pins, row), (end, row))
    if d.fault_in:
        port(s, d.fault_in, d.signal_type, end, row, "input")
    else:
        s.small_net(d.inner_net("LDO_3V3"), end, row)
    scl, sda = y + ROW * SCL_ROW, y + ROW * SDA_ROW
    if d.i2c:
        for net, at, shape in zip(d.i2c, (scl, sda), ("input", "bidirectional")):
            s.wire((pins, at), (end, at))
            port(s, net, d.signal_type, end, at, shape)
    else:
        s.wire((pins, scl), (end, scl), (end, sda), (end, sda + 2.54))
        s.wire((pins, sda), (end, sda))
        s.junction(end, sda)
        s.rail("GND", end, sda + 2.54)
    ldo, x = y + ROW * LDO1V5_ROW, pins - 7.62
    s.wire((pins, ldo), (x, ldo))
    s.small_net(d.inner_net("LDO_1V5"), x + 0.3, ldo)
    hang(s, d.c_1v5, first + 1, x, ldo)


# ---------------------------------------------------------------- right side
def draw_status(d: "PdSink", s: Sheet, pins: float, y: float) -> None:
    for i, net in enumerate(d.status.values()):
        row = y + ROW * (STATUS_ROW + i)
        if not net:
            s.no_connect(pins, row)
            continue
        local = d.signal_type == "local"
        end = pins + (width(net) if local else 5.08)
        s.wire((pins, row), (end, row))
        s.port(net, d.signal_type, pins + 0.635 if local else end, row, output=True)
        s.xs.append(end + width(net) + 5.08)


def draw_straps(d: "PdSink", s: Sheet, cx: float, y: float) -> None:
    """Four dividers between LDO_3V3 and GND. The wire of a tap crosses the dividers before its own."""
    pins, rail = cx + HALF, y + ROW * LDO3V3_ROW
    columns = [cx + STRAPS + STRAP_PITCH * i for i in range(4)]
    last = y + ROW * (ADCIN_ROW + 3)
    start = pins
    for i, (pair, x) in enumerate(zip(d.straps, columns)):
        tap = y + ROW * (ADCIN_ROW + i)
        s.wire((start, rail), (x, rail))
        s.junction(x, rail)
        s.wire((pins, tap), (x, tap))
        s.small_net(d.inner_net(f"ADCIN{i + 1}"), pins + 0.6, tap)
        s.junction(x, tap)
        s.resistor(pair.top, d.ref_r + 2 * i, x, rail, rail + 5.08, tap)
        s.resistor(pair.bottom, d.ref_r + 2 * i + 1, x, tap, last + 6.35, last + 11.43)
        s.rail("GND", x, last + 11.43)
        start = x
    x = columns[-1] + 10.16
    s.small_net(d.inner_net("LDO_3V3"), pins + 0.3, rail)
    s.wire((start, rail), (x, rail))
    hang(s, d.c_3v3, d.ref_c + len(d.c_vbus) + len(d.c_vout) + 4, x, rail)
    if d.vbus_good:
        local = d.vbus_good_type == "local"
        end = x + (width(d.vbus_good) + 5.08 if local else 7.62)
        s.junction(x, rail)
        s.wire((x, rail), (end, rail))
        s.port(d.vbus_good, d.vbus_good_type, x + 1.27 if local else end, rail, output=True)
        s.xs.append(end + width(d.vbus_good) + 5.08)
    s.xs.append(x + 35)
    s.ys.append(last + 20)
