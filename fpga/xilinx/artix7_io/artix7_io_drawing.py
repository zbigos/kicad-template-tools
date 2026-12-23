"""Layout of the FPGA's units: groups of nets on both sides, VREF with its capacitors, unused pins below."""
import math
from typing import TYPE_CHECKING, NamedTuple

from artix7_part import fields
from artix7_symbol import ROW, Places, bank_half, bank_pin
from interfaces import Group, Wire
from kicad_blocks import DesignError, LibraryPin, Sheet, Text
from kicad_blocks.signals import box, bus_label, collect, inner_box, netclass, width

if TYPE_CHECKING:
    from artix7_io_gen import Pins

TOP, BELOW = 35.56, 22.86           # first pins, and from the end of a line of units to the next one's
LABEL = -7.62                       # bus label, from the first pin of its group
MARKS = 5.08                        # room on the wires for the directive and the text of an inner box
CAP_PITCH = 5.08
PAPERS = (("A4", 297, 210), ("A3", 420, 297), ("A2", 594, 420), ("A1", 841, 594), ("A0", 1189, 841))


class Unit(NamedTuple):
    """What goes where on one unit. Side -1 is left, 1 is right; rows count down from the first pin."""
    places: Places
    groups: list[tuple[Group, int, int]]    # group, side, first row
    vref: list[str]                         # balls, on the right
    unused: list[str]
    rows: int


# ---------------------------------------------------------------- where the pins go
def plan(d: "Pins", bank: int) -> Unit:
    """Each group goes to the side that is shorter so far, the first one to the right. Then VREF,
    and the unused pins so that both sides end level."""
    pins = d.bank_pins(bank)
    balls = {p.number for p in pins}
    places: Places = {}
    end = {-1: 0, 1: 0}                                     # next free row of each side
    placed = []
    for g in (g.part(balls) for g in d.groups):
        if not g.wires:
            continue
        side = -1 if end[-1] < end[1] else 1
        first = end[side] + (above(g) - 1 if end[side] else 0)
        for row, w in enumerate(g.wires, first):
            places[w.ball] = side, row
        end[side] = first + len(g.wires) + 1
        placed.append((g, side, first))
    vref = [p.number for p in d.vref_pins(bank)] if bank in d.vref else []
    if vref:
        end[1] += 2                                         # the power symbol goes there
        places |= {b: (1, end[1] + i) for i, b in enumerate(vref)}
        end[1] += len(vref) + 1
    rest = [p.number for p in pins if p.number not in places]
    left = min(max((len(rest) + end[1] - end[-1] + 1) // 2, 0), len(rest))
    for i, b in enumerate(rest):
        places[b] = (-1, end[-1] + i) if i < left else (1, end[1] + i - left)
    return Unit(places, placed, vref, rest, max(row for _, row in places.values()) + 1)


def above(g: Group) -> int:
    """Rows a group needs above its first pin: for the bus and its label, or only for the box."""
    return 5 if g.prefix else 3


# ---------------------------------------------------------------- units on the page
def draw(d: "Pins", s: Sheet) -> None:
    """Side by side, in as many lines as it takes to fill the smallest page that they fit on."""
    bank = {d.split.banks[b]: b for b in d.units}
    order = sorted([*bank, *d.kept])
    size = {u: extent(d, bank[u]) if u in bank else kept_extent(d, u) for u in order}
    tall = {u: d.units[bank[u]].rows * ROW if u in bank else kept_height(d, u) for u in order}
    for name, page_w, page_h in PAPERS:
        lines: list[list[int]] = [[]]
        for u in order:
            if lines[-1] and sum(sum(size[v]) for v in [*lines[-1], u]) > page_w - 20:
                lines.append([])
            lines[-1].append(u)
        heights = [max(tall[u] for u in line) + BELOW for line in lines]
        if max(sum(sum(size[u]) for u in line) for line in lines) < page_w - 20 and TOP + sum(heights) < page_h:
            break
    else:
        raise DesignError(["The drawing does not fit on A0. Draw some of the banks with `banks`."])
    s.paper = name
    ref, y = d.ref_c, TOP
    for line, height in zip(lines, heights):
        x = 10.16
        for u in line:
            left, right = size[u]
            middle = math.ceil((x + left) / 1.27) * 1.27
            if u in bank:
                ref = draw_unit(d, s, bank[u], middle, y, ref)
            else:
                draw_kept(d, s, u, middle, y)
            x += left + right
        y = math.ceil((y + height) / ROW) * ROW
    s.aliases |= d.aliases()


# ---------------------------------------------------------------- KiCad's own units
def kept_pins(d: "Pins", unit: int) -> list[LibraryPin]:
    return [p for p in d.split.pins if p.unit == unit]


def kept_extent(d: "Pins", unit: int) -> tuple[float, float]:
    """KiCad's bodies are symmetrical, also with pins on one side only."""
    half = max(abs(p.x) for p in kept_pins(d, unit)) + 7.62
    return half, half


def kept_height(d: "Pins", unit: int) -> float:
    ys = [p.y for p in kept_pins(d, unit)]
    return max(ys) - min(ys) + ROW


def draw_kept(d: "Pins", s: Sheet, unit: int, x: float, y: float) -> None:
    """A transceiver or configuration unit, without wires. Its first pin is at y."""
    top = y + max(p.y for p in kept_pins(d, unit))
    s.symbol(d.lib_id, x, round(top, 2), f"U{d.ref_u}", [p.number for p in kept_pins(d, unit)],
             fields(d.stock, d.part, d.footprint),
             {"Reference": Text(x, y - 9.78, 1.27), "Value": Text(x, y - 7.48, 1.27)}, unit=unit)


# ---------------------------------------------------------------- sizes
def edge(d: "Pins", bank: int) -> float:
    """From the middle of a unit to where its pins end."""
    pins = d.bank_pins(bank)
    return bank_half(pins, d.units[bank].places) + bank_pin(pins)


def wires(g: Group) -> float:
    return max(width(g.net(w)) for w in g.wires) + (MARKS if any(w.netclass for w in g.wires) else 1.27)


def reach(d: "Pins", g: Group) -> float:
    """How far a group goes out from the pins."""
    if g.prefix:
        return wires(g) + 5.08 + width(g.bus(not d.long_labels)) + 5.08
    return wires(g) + 2.54 if g.label == "local" else MARKS + max(width(g.net(w)) for w in g.wires) + 5.08


def extent(d: "Pins", bank: int) -> tuple[float, float]:
    """The room a unit needs left and right of its middle."""
    out = {-1: 5.08, 1: 22.86 if bank in d.vref else 5.08}
    for g, side, _ in d.units[bank].groups:
        out[side] = max(out[side], reach(d, g))
    return out[-1] + edge(d, bank) + 2.54, out[1] + edge(d, bank) + 2.54


# ---------------------------------------------------------------- one unit
def draw_unit(d: "Pins", s: Sheet, bank: int, x: float, y: float, ref: int) -> int:
    """x is its middle, y the first pins. Returns the next free capacitor number."""
    unit, number, out = d.units[bank], d.split.banks[bank], edge(d, bank)
    s.symbol(d.lib_id, x, y, f"U{d.ref_u}", [p.number for p in d.split.pins if p.unit == number],
             fields(d.stock, d.part, d.footprint),
             {"Reference": Text(x, y - 7.24, 1.27), "Value": Text(x, y - 4.94, 1.27)}, unit=number)
    for g, side, first in unit.groups:
        draw_group(d, s, g, x + side * out, y + ROW * first, side)
    for ball in unit.unused if not d.open_unused else []:
        side, row = unit.places[ball]
        s.no_connect(x + side * out, y + ROW * row)
    if unit.vref:
        draw_vref(d, s, d.vref[bank], x + out, [y + ROW * unit.places[b][1] for b in unit.vref], ref)
    return ref + len(unit.vref)


def draw_group(d: "Pins", s: Sheet, g: Group, x: float, y: float, side: int) -> None:
    """The wires with their labels, bus and net class directives, and the boxes around them."""
    length, last = wires(g), y + ROW * (len(g.wires) - 1)
    inner = round(x + side * 0.4, 2)
    if g.prefix:
        end = collect(s, {y + ROW * i: g.net(w) for i, w in enumerate(g.wires)}, x, side * length, y + LABEL, side)
        bus_label(s, g.bus(not d.long_labels), g.label, *end, g.shape, side)
        top, outer = y - 3.4, length + 3.5
    else:
        for i, w in enumerate(g.wires):
            net_label(s, g.label, w, x, y + ROW * i, side, length)
        top, outer = y - 2.4, reach(d, g) - (0.8 if g.label == "local" else 1.6)
    for i, w in enumerate(g.wires):
        if w.netclass and not d.no_netclasses:
            netclass(s, w.netclass, x + side * 1.27, y + ROW * i)
    bottom = last + (0.9 if g.prefix or g.label == "local" else 1.8)
    box(s, inner, top, round(x + side * outer, 2), bottom, g.title)
    for cls, text in g.marks.items():
        rows = [y + ROW * i for i, w in enumerate(g.wires) if w.netclass == cls]
        if rows:
            at = x + (2.3 if side > 0 else -2.3 - 0.7 * len(text))
            inner_box(s, round(inner + side * 0.4, 2), rows[0] - 2.1, round(x + side * (length + 0.3), 2),
                      rows[-1] + 0.5, text, round(at, 2), rows[0] - 0.3)


def net_label(s: Sheet, kind: str, w: Wire, x: float, y: float, side: int, length: float) -> None:
    """A net without a bus."""
    if kind == "local":
        s.wire((x, y), (x + side * length, y))
        s.label(w.net, x + side * length, y, end=side > 0)
    else:
        s.wire((x, y), (x + side * MARKS, y))
        s.port(w.net, kind, x + side * MARKS, y, output=side > 0, shape=w.shape)


def draw_vref(d: "Pins", s: Sheet, net: str, x: float, ys: list[float], ref: int) -> None:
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
    s.rail(net, left, rail)
