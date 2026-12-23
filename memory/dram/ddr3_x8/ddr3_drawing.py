"""The 78-ball DDR3 x8 symbol and the layout of one chip, repeated for each."""
import math
from itertools import pairwise
from typing import TYPE_CHECKING

from kicad_blocks import Cap, Field, Node, Pin, Sheet, Text, lib_symbol, style

if TYPE_CHECKING:
    from ddr3_gen import Ddr3

SYMBOL = "a7_board:DDR3_x8_FBGA78"
ROW = 2.54
HALF, PIN = 12.7, 2.54              # half the body's width, pin length

# Ball rows A to N, columns 1 2 3 7 8 9, as in the datasheet's figure
BALLS = """
VSS    VDD    NC     NF/TDQS# VSS    VDD
VSS    VSSQ   DQ0    DM/TDQS  VSSQ   VDDQ
VDDQ   DQ2    DQS    DQ1      DQ3    VSSQ
VSSQ   DQ6    DQS#   VDD      VSS    VSSQ
VREFDQ VDDQ   DQ4    DQ7      DQ5    VDDQ
NC     VSS    RAS#   CK       VSS    NC
ODT    VDD    CAS#   CK#      VDD    CKE
NC     CS#    WE#    A10/AP   ZQ     NC
VSS    BA0    BA2    A15      VREFCA VSS
VDD    A3     A0     A12/BC#  BA1    VDD
VSS    A5     A2     A1       A4     VSS
VDD    A7     A9     A11      A6     VDD
VSS    RESET# A13    A14      A8     VSS
"""
BALL_OF = [(name, f"{row}{column}") for row, line in zip("ABCDEFGHJKLMN", BALLS.split("\n")[1:])
           for name, column in zip(line.split(), "123789")]

# Pin name -> row from the top. Control nets also have their signal name.
CONTROL = {"CK": "CK_P", "CK#": "CK_N", "CKE": "CKE", "CS#": "CS_N", "ODT": "ODT", "RAS#": "RAS_N",
           "CAS#": "CAS_N", "WE#": "WE_N", "RESET#": "RESET_N"}
A_ROW, BA_ROW = 10, 27
SPECIAL = {10: "A10/AP", 12: "A12/BC#"}
LEFT_ROWS = ({name: i for i, name in enumerate(CONTROL)}
             | {SPECIAL.get(i, f"A{i}"): A_ROW + i for i in range(16)} | {f"BA{i}": BA_ROW + i for i in range(3)})
RIGHT_ROWS = ({f"DQ{i}": i for i in range(8)}
              | {"DQS": 8, "DQS#": 9, "DM/TDQS": 10, "NF/TDQS#": 11, "NC": 12, "VDD": 17, "VDDQ": 18,
                 "VREFCA": 20, "VREFDQ": 21, "ZQ": 23, "VSSQ": 26, "VSS": 27})
KIND = {"VDD": "power_in", "VDDQ": "power_in", "VSS": "power_in", "VSSQ": "power_in", "NC": "no_connect",
        "NF/TDQS#": "no_connect", "VREFCA": "passive", "VREFDQ": "passive", "ZQ": "passive"}
CAP_PITCH, STAGGER = 6.35, 7.62
LEFT, TOP, LINE = 25.4, 35.56, 110.49       # first chip; step to the second line


def library_symbol() -> Node:
    names = [name for name, _ in BALL_OF]
    pins = []
    for i, (name, ball) in enumerate(BALL_OF):
        hidden = name in names[:i]                          # equal names are stacked
        left = name in LEFT_ROWS
        kind = KIND.get(name, "input" if left else "bidirectional")
        if hidden and kind == "power_in":
            kind = "passive"
        at = (-HALF - PIN, -ROW * LEFT_ROWS[name], 0) if left else (HALF + PIN, -ROW * RIGHT_ROWS[name], 180)
        pins.append(Pin(kind, at, PIN, name, ball, hidden=hidden))
    body: Node = ["rectangle", ["start", -HALF, ROW], ["end", HALF, -30 * ROW], *style(0.254, "background")]
    return lib_symbol(SYMBOL, Field("Reference", "U"), Field("Value", "DDR3_x8_FBGA78", (0, -2.54, 0)), [],
                      [[body]], pins, name_offset=1.016)


def width(name: str) -> float:
    """Room for a 50 mil label, on the grid."""
    return math.ceil((1.1 * len(name) + 1.27) / 1.27) * 1.27


def draw(d: "Ddr3", s: Sheet) -> None:
    """Two chips per line."""
    labels = 5.08 + max(width(d.net("RESET_N")), width(d.net("A15")) + 5.08 + width(d.net("A[0..15]")))
    used = 2 * (HALF + PIN) + 30.48 + CAP_PITCH * len(d.c_vdd)
    column = math.ceil((labels + used + 10.16) / 12.7) * 12.7
    for i, lane in enumerate(d.lanes):
        x = LEFT + math.ceil(labels / 1.27) * 1.27 + column * (i % 2)
        y = TOP + LINE * (i // 2)
        draw_chip(d, s, i, lane, x, y)


def draw_chip(d: "Ddr3", s: Sheet, index: int, lane: int, lx: float, y: float) -> None:
    """lx is where the wires on the left start, y the row of the first pins."""
    x, ref = lx + HALF + PIN, d.ref_u + index
    s.symbol(SYMBOL, x, y, f"U{ref}", [ball for _, ball in BALL_OF],
             {"Value": d.part, "Footprint": d.footprint, "Datasheet": "", "Description": ""},
             {"Reference": Text(x, y - 7.24, 1.27), "Value": Text(x, y - 4.94, 1.27)})
    for name, signal in CONTROL.items():
        signal_out(s, d.net(signal), d.control_type, lx, y + ROW * LEFT_ROWS[name], left=True)
    draw_bus(d, s, "A", d.address_bits, 16, lx, y + ROW * A_ROW)
    draw_bus(d, s, "BA", 3, 3, lx, y + ROW * BA_ROW)

    rx = x + HALF + PIN
    signals = [*(f"DQ{8 * lane + i}" for i in range(8)), f"DQS{lane}_P", f"DQS{lane}_N", f"DM{lane}"]
    for i, signal in enumerate(signals):
        signal_out(s, d.net(signal), d.dq_type, rx, y + ROW * i, left=False)
    s.no_connect(rx, y + ROW * RIGHT_ROWS["NF/TDQS#"])
    s.no_connect(rx, y + ROW * RIGHT_ROWS["NC"])
    draw_supplies(d, s, index, rx, y)


# ---------------------------------------------------------------- signals
def signal_out(s: Sheet, name: str, kind: str, x: float, y: float, left: bool) -> None:
    """A label on a pin that ends at x. A local one lies on its wire."""
    away = -1 if left else 1
    end = x + away * (width(name) if kind == "local" else 2.54)
    s.wire((x, y), (end, y))
    at = min(x, end) + (0 if left else 0.635) if kind == "local" else end
    s.port(name, kind, at, y, output=not left, shape="input" if left else "bidirectional")


def draw_bus(d: "Ddr3", s: Sheet, name: str, bits: int, pins: int, lx: float, y: float) -> None:
    """Every pin with its own net name to a bus, and the bus to one label at its lower end."""
    length = width(d.net(f"{name}{pins - 1}"))
    for i in range(pins):
        at = y + ROW * i
        if i >= bits:
            s.no_connect(lx, at)
            continue
        s.wire((lx, at), (lx - length, at))
        s.label(d.net(f"{name}{i}"), lx - length, at)
        s.bus_entry(lx - length, at, -2.54, 2.54)
    bus, end = lx - length - 2.54, y + ROW * bits
    label = d.net(f"{name}[0..{bits - 1}]")
    out = bus - (width(label) if d.address_type == "local" else 2.54)
    s.bus_wire(*((bus, y + ROW * i) for i in range(1, bits + 1)), (out, end))
    s.port(label, d.address_type, out, end)


# ---------------------------------------------------------------- supplies
def draw_supplies(d: "Ddr3", s: Sheet, index: int, rx: float, y: float) -> None:
    """VDD, VREF and ZQ each go right to their parts, and those down to one GND wire."""
    vdd, vddq, vrefca, vrefdq, zq, vssq, gnd = (
        y + ROW * RIGHT_ROWS[n] for n in ("VDD", "VDDQ", "VREFCA", "VREFDQ", "ZQ", "VSSQ", "VSS"))
    join, rails = rx + 2.54, vdd - 2.54
    zq_x = rx + 7.62
    vref_x = [zq_x + 7.62 + CAP_PITCH * i for i in range(len(d.c_vref))]
    names = (width(d.vref) + width(d.rail)) / 2             # both sit above the last cap of their bank
    first = max(8.89, math.ceil(names / 1.27) * 1.27 - CAP_PITCH * (len(d.c_vdd) - 1))
    vdd_x = [vref_x[-1] + first + CAP_PITCH * i for i in range(len(d.c_vdd))]
    ref = d.ref_c + index * (len(d.c_vref) + len(d.c_vdd))

    # Equal supplies meet next to the chip
    for first, second in ((vdd, vddq), (vrefca, vrefdq), (gnd, vssq)):
        s.wire((rx, first), (join, first))
        s.wire((rx, second), (join, second), (join, first))
        s.junction(join, first)

    # ZQ
    s.wire((rx, zq), (zq_x, zq))
    s.small_net(f"U{d.ref_u + index}_ZQ", rx + 0.635, zq)
    s.resistor(d.r_zq, d.ref_r + index, zq_x, zq, zq + 5.08, gnd)

    bank(s, d.c_vref, ref, d.vref, join, vref_x, vrefca, [zq + 5.08], gnd, rails)
    high = vdd + 7.62
    bank(s, d.c_vdd, ref + len(d.c_vref), d.rail, join, vdd_x, vdd, [high, high + STAGGER], gnd, rails)

    # GND
    drops = [zq_x, *vref_x, *vdd_x]
    for a, b in pairwise([join, *drops]):
        s.wire((a, gnd), (b, gnd))
    for x in drops[:-1]:
        s.junction(x, gnd)
    s.wire((join, gnd), (join, gnd + 2.54))
    s.rail("GND", join, gnd + 2.54)
    s.xs.append(drops[-1] + 7.62)
    s.ys.append(gnd + 10.16)


def bank(s: Sheet, caps: list[Cap], ref: int, net: str, start: float, xs: list[float], y: float,
         heights: list[float], gnd: float, rails: float) -> None:
    """Capacitors from the wire at y down to gnd; the power symbol is above the last one."""
    for a, b in pairwise([start, *xs]):
        s.wire((a, y), (b, y))
    for i, (c, x) in enumerate(zip(caps, xs)):
        middle = heights[i % len(heights)]
        s.wire((x, y), (x, middle - 2.54))
        s.cap(c, ref + i, x, middle)
        s.wire((x, middle + 2.54), (x, gnd))
        s.junction(x, y)
    s.wire((xs[-1], y), (xs[-1], rails))
    s.rail(net, xs[-1], rails)

