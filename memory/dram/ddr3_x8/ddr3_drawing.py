"""The 78-ball DDR3 x8 symbol and the layout of one chip, repeated for each."""
import math
from itertools import pairwise
from typing import TYPE_CHECKING

from kicad_blocks import Cap, Field, Node, Pin, Sheet, Text, lib_symbol, style
from kicad_blocks.sexpr import Point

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
              | {"DQS": 8, "DQS#": 9, "DM/TDQS": 10, "NF/TDQS#": 11, "NC": 12, "VDD": 20, "VDDQ": 21,
                 "VREFCA": 23, "VREFDQ": 24, "ZQ": 25, "VSSQ": 26, "VSS": 27})
KIND = {"VDD": "power_in", "VDDQ": "power_in", "VSS": "power_in", "VSSQ": "power_in", "NC": "no_connect",
        "NF/TDQS#": "no_connect", "VREFCA": "passive", "VREFDQ": "passive", "ZQ": "passive"}
CAP_PITCH, STAGGER = 5.08, 5.08
LEFT, TOP = 25.4, 55.88                     # first chip
# Above the first pins: bus labels, GND wire of the capacitors
DQ_LABEL, BUS_LABEL, BANK = -7.62, -11.43, -22.86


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
    """Chips side by side. Their address buses meet in one above them, with the label over the last chip."""
    body = HALF + PIN
    bank = CAP_PITCH * (len(d.c_vdd) - 1) / 2
    before = max(body + width(d.member("RESET_N")) + 2.54, bank + 5.08)     # room left and right of the
    after = max(body + dq_width(d) + 7.62 + max(width(d.bus(lane)) for lane in d.lanes),    # chip's middle
                body + 22.86 + CAP_PITCH * len(d.c_vref), bank + 7.62)
    column = math.ceil((before + after + 5.08) / 2.54) * 2.54
    first = LEFT + math.ceil((before - body) / 1.27) * 1.27
    ends = [draw_chip(d, s, i, lane, first + column * i, TOP) for i, lane in enumerate(d.lanes)]
    for (a, y), (b, _) in pairwise(ends):
        s.bus_wire((a, y), (b, y))
        s.junction(b, y)
    bus_label(s, d.bus(), d.bus_type, *ends[-1], "input")
    if d.bus_alias:
        s.aliases.update(d.buses())


def draw_chip(d: "Ddr3", s: Sheet, index: int, lane: int, lx: float, y: float) -> Point:
    """lx is where the wires on the left start, y the row of the first pins. Returns the end of its
    address bus."""
    x, ref = lx + HALF + PIN, d.ref_u + index
    s.symbol(SYMBOL, x, y, f"U{ref}", [ball for _, ball in BALL_OF],
             {"Value": d.part, "Footprint": d.footprint, "Datasheet": "", "Description": ""},
             {"Reference": Text(x, y - 7.24, 1.27), "Value": Text(x, y - 4.94, 1.27)})
    rx = x + HALF + PIN
    draw_dq(d, s, lane, rx, y)
    s.no_connect(rx, y + ROW * RIGHT_ROWS["NF/TDQS#"])
    s.no_connect(rx, y + ROW * RIGHT_ROWS["NC"])
    draw_supplies(d, s, index, rx, y)
    draw_decoupling(d, s, index, x, y)
    return draw_address(d, s, lx, y)


# ---------------------------------------------------------------- signals
def draw_address(d: "Ddr3", s: Sheet, lx: float, y: float) -> Point:
    """Every pin on the left goes into one bus, up to a corner above the chip."""
    rows = {}
    for name, row in LEFT_ROWS.items():
        if A_ROW + d.address_bits <= row < A_ROW + 16:
            s.no_connect(lx, y + ROW * row)
        else:
            rows[y + ROW * row] = d.member(CONTROL.get(name, name.split("/")[0]))
    return collect(s, rows, lx, -width(d.member("RESET_N")), y + BUS_LABEL)


def dq_width(d: "Ddr3") -> float:
    return width(d.member("DQS0_P"))


def draw_dq(d: "Ddr3", s: Sheet, lane: int, rx: float, y: float) -> None:
    """The chip's own bus."""
    signals = [*(f"DQ{8 * lane + i}" for i in range(8)), f"DQS{lane}_P", f"DQS{lane}_N", f"DM{lane}"]
    end = collect(s, {y + ROW * i: d.member(n) for i, n in enumerate(signals)}, rx, dq_width(d), y + DQ_LABEL)
    bus_label(s, d.bus(lane), d.dq_type, *end, "bidirectional")


def collect(s: Sheet, rows: dict[float, str], x: float, length: float, top: float) -> Point:
    """Named wires from pins at x into a bus, which goes up and turns right at `top`. A negative
    length goes left. Returns the bus's end."""
    end = x + length
    bus = end + math.copysign(2.54, length)
    for y, name in rows.items():
        s.wire((x, y), (end, y))
        s.label(name, end, y, end=length > 0)
        s.bus_entry(end, y, bus - end, -2.54)
    s.bus_wire(*((bus, y - 2.54) for y in sorted(rows, reverse=True)), (bus, top + 2.54), (bus + 2.54, top))
    return bus + 2.54, top


def bus_label(s: Sheet, name: str, kind: str, x: float, y: float, shape: str) -> None:
    """At the end of a bus, after a straight bit of it. A local label lies on the bus."""
    end = x + (width(name) if kind == "local" else 2.54)
    s.bus_wire((x, y), (end, y))
    s.port(name, kind, x if kind == "local" else end, y, output=True, shape=shape)
    s.xs.append(x + width(name) + 7.62)


# ---------------------------------------------------------------- supplies
def draw_supplies(d: "Ddr3", s: Sheet, index: int, rx: float, y: float) -> None:
    """Equal supplies meet next to the chip. ZQ and VREF go right to their parts, each with its own GND."""
    vdd, vddq, vrefca, vrefdq, zq, vssq, vss = (
        y + ROW * RIGHT_ROWS[n] for n in ("VDD", "VDDQ", "VREFCA", "VREFDQ", "ZQ", "VSSQ", "VSS"))
    join, rails, gnd = rx + 2.54, vdd - 2.54, zq + 8.89
    for first, second in ((vdd, vddq), (vrefca, vrefdq), (vss, vssq)):
        s.wire((rx, first), (join, first))
        s.wire((rx, second), (join, second), (join, first))
        s.junction(join, first)
    s.wire((join, vdd), (join, rails))
    s.rail(d.rail, join, rails)
    s.wire((join, vss), (join, gnd))
    s.rail("GND", join, gnd)

    zq_x, middle = rx + 7.62, zq + 3.81                         # the parts are level with each other
    s.wire((rx, zq), (zq_x, zq))
    s.small_net(f"U{d.ref_u + index}_ZQ", rx + 0.635, zq)
    s.resistor(d.r_zq, d.ref_r + index, zq_x, zq, middle, gnd)
    s.rail("GND", zq_x, gnd)

    names = (width(d.vref) + width(d.rail)) / 2                 # the two power symbols, side by side
    clear = 6.35 if d.ref_r + index < 100 else 8.89             # room for "R100"
    first_x = max(zq_x + clear, join + math.ceil(names / 1.27) * 1.27 - CAP_PITCH * (len(d.c_vref) - 1))
    left = join
    for i, c in enumerate(d.c_vref):
        x = first_x + CAP_PITCH * i
        s.wire((left, vrefca), (x, vrefca), (x, middle - 2.54))
        s.junction(x, vrefca)
        s.cap(c, first_ref(d, index) + i, x, middle, tight=True)
        s.wire((x, middle + 2.54), (x, gnd))
        s.rail("GND", x, gnd)
        left = x
    s.wire((left, vrefca), (left, rails))
    s.rail(d.vref, left, rails)
    s.xs.append(left + 7.62)
    s.ys.append(gnd + 7.62)


def draw_decoupling(d: "Ddr3", s: Sheet, index: int, x: float, y: float) -> None:
    """The capacitors of VDD and VDDQ in a row above the chip, centred on it."""
    span = CAP_PITCH * (len(d.c_vdd) - 1)
    left = x - round(span / 2 / 1.27) * 1.27
    xs = [left + CAP_PITCH * i for i in range(len(d.c_vdd))]
    gnd = y + BANK
    bus = gnd - 8.89 - STAGGER
    ladder(s, d.c_vdd, first_ref(d, index) + len(d.c_vref), xs, bus, [bus + 3.81, bus + 3.81 + STAGGER], gnd)
    if len(xs) > 1:
        s.junction(xs[-1], bus)
        s.junction(xs[0], gnd)
    s.wire((xs[-1], bus), (xs[-1], bus - 2.54))
    s.rail(d.rail, xs[-1], bus - 2.54)
    s.wire((xs[0], gnd), (xs[0], gnd + 2.54))
    s.rail("GND", xs[0], gnd + 2.54)
    s.xs.append(xs[-1] + 7.62)


def first_ref(d: "Ddr3", index: int) -> int:
    return d.ref_c + index * (len(d.c_vref) + len(d.c_vdd))


def ladder(s: Sheet, caps: list[Cap], ref: int, xs: list[float], top: float, heights: list[float],
           gnd: float) -> None:
    """Capacitors between a supply wire and a GND wire. The caller does the junctions at both ends."""
    for (a, b), y in ((pair, y) for y in (top, gnd) for pair in pairwise(xs)):
        s.wire((a, y), (b, y))
    for i, (c, x) in enumerate(zip(caps, xs)):
        middle = heights[i % len(heights)]
        s.wire((x, top), (x, middle - 2.54))
        s.cap(c, ref + i, x, middle, tight=True)
        s.wire((x, middle + 2.54), (x, gnd))
        if 0 < i < len(xs) - 1:
            s.junction(x, top)
            s.junction(x, gnd)
