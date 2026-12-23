"""Layout of the data banks: bytes on both sides, VREF with its capacitors, unused pins below."""
import math
from typing import TYPE_CHECKING

from artix7_part import fields
from artix7_symbol import ROW, Places, bank_half, bank_of, bank_pin, site
from kicad_blocks import Sheet, Text, library_pins
from kicad_blocks.signals import box, bus_label, byte_signals, collect, inner_box, netclass, width

if TYPE_CHECKING:
    from artix7_ddr3_gen import DataBanks

STEP = 16                           # rows from a byte to the one below it
TOP = 35.56                         # first pins
LABEL = -7.62                       # bus label, from the first pin of its byte
MARKS = 5.08                        # room on the wires for the directive and the text "DQS"
CAP_PITCH = 5.08


def layout(d: "DataBanks", bank: int) -> Places:
    """Bytes right, left, right, ... from the top, their pins in order. Then VREF on the right, and the
    other pins, spread so that both sides end level."""
    places: Places = {}
    end = {-1: 0, 1: 0}                                     # next free row of each side
    for i, lane in enumerate(d.banks[bank]):
        side, first = (-1 if i % 2 else 1), i // 2 * STEP
        for row, signal in enumerate(byte_signals(lane), first):
            places[d.ball[signal].number] = side, row
        end[side] = first + 12
    end[1] += 2                                             # the power symbol goes there
    vref = d.vref_pins(bank)
    for p in vref:
        places[p.number] = 1, end[1]
        end[1] += 1
    end[1] += 1
    rest = sorted((p for p in library_pins(d.stock) if bank_of(p.name) == bank and p.number not in places), key=site)
    left = min(max((len(rest) + end[1] - end[-1] + 1) // 2, 0), len(rest))
    for i, p in enumerate(rest):
        places[p.number] = (-1, end[-1] + i) if i < left else (1, end[1] + i - left)
    return places


def draw(d: "DataBanks", s: Sheet) -> None:
    """The banks side by side."""
    x, ref = 20.32, d.ref_c
    wires = width(d.member("DQS0_P")) + MARKS
    outside = wires + 7.62 + max(width(d.bus(n)) for n in d.lanes())
    for bank in d.banks:
        pins = [p for p in library_pins(d.stock) if bank_of(p.name) == bank]
        places = layout(d, bank)
        edge = bank_half(pins, places) + bank_pin(pins)     # where the pins end
        x = math.ceil((x + outside + edge) / 1.27) * 1.27
        unit = d.split.banks[bank]
        s.symbol(d.lib_id, x, TOP, f"U{d.ref_u}", [p.number for p in d.split.pins if p.unit == unit],
                 fields(d.stock, d.part, d.footprint),
                 {"Reference": Text(x, TOP - 7.24, 1.27), "Value": Text(x, TOP - 4.94, 1.27)}, unit=unit)
        for lane in d.banks[bank]:
            side, row = places[d.ball[f"DQ{8 * lane}"].number]
            draw_byte(d, s, lane, x + side * edge, TOP + ROW * row, side, wires)
        vref = d.vref_pins(bank)
        rows = [places[p.number][1] for p in vref]
        draw_vref(d, s, x + edge, [TOP + ROW * r for r in rows], ref)
        ref += len(vref)
        used = {p.number for p in [*d.ball.values(), *vref]}
        for p in pins:
            if p.number not in used and not d.open_unused:
                side, row = places[p.number]
                s.no_connect(x + side * edge, TOP + ROW * row)
        s.ys.append(TOP + ROW * (max(row for _, row in places.values()) + 2))
        x += edge + outside
    s.xs.append(x)


def draw_byte(d: "DataBanks", s: Sheet, lane: int, x: float, y: float, side: int, wires: float) -> None:
    """One byte on its own bus, with a net class directive on every wire, and the boxes around it."""
    signals = byte_signals(lane)
    end = collect(s, {y + ROW * i: d.member(n) for i, n in enumerate(signals)}, x, side * wires, y + LABEL, side)
    bus_label(s, d.bus(lane), d.dq_type, *end, "bidirectional", side)
    if d.bus_alias:
        s.aliases[d.alias(lane)] = [f"DQ[{8 * lane}..{8 * lane + 7}]", *signals[8:]]
    if not d.classes:
        return
    name = f"{d.classes}_B{lane}"
    strobes = [i for i, n in enumerate(signals) if n.startswith("DQS")]
    for i in range(len(signals)):
        netclass(s, name + ("_DQS" if i in strobes else ""), x + side * 1.27, y + ROW * i)
    inner = round(x + side * 0.4, 2)
    box(s, inner, y - 3.4, round(x + side * (wires + 3.5), 2), y + ROW * (len(signals) - 1) + 0.9, name)
    first, last = y + ROW * strobes[0], y + ROW * strobes[-1]
    text = x + (2.3 if side > 0 else -4.4)
    inner_box(s, round(inner + side * 0.4, 2), first - 2.1, round(x + side * (wires + 0.3), 2), last + 0.5, "DQS",
              round(text, 2), first - 0.3)


def draw_vref(d: "DataBanks", s: Sheet, x: float, ys: list[float], ref: int) -> None:
    """The VREF pins meet next to the chip and go right to one capacitor each, the power symbol above
    the last one."""
    join, y, rail = x + 2.54, ys[0], ys[0] - 2.54
    middle, gnd = ys[-1] + 3.81, ys[-1] + 8.89
    for i, at in enumerate(ys):
        s.wire((x, at), (join, at))
        if i:
            s.wire((join, ys[i - 1]), (join, at))
        if len(ys) > 1 and i < len(ys) - 1:
            s.junction(join, at)
    left = join
    for i in range(len(ys)):
        at = x + 7.62 + CAP_PITCH * i
        s.wire((left, y), (at, y), (at, middle - 2.54))
        s.junction(at, y)
        s.cap(d.c_vref, ref + i, at, middle, tight=True)
        s.wire((at, middle + 2.54), (at, gnd))
        s.rail("GND", at, gnd)
        left = at
    s.wire((left, y), (left, rail))
    s.rail(d.vref_net, left, rail)
