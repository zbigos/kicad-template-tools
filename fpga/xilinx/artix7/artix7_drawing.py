"""Layout: the supply unit on the left, and to the right of each rail's pins its capacitors."""
import re
from collections import Counter
from itertools import pairwise
from typing import TYPE_CHECKING, NamedTuple

from artix7_symbol import HALF, PIN
from kicad_blocks import Cap, Sheet, Text

if TYPE_CHECKING:
    from artix7_gen import Rail, Supplies

GRID = 1.27
PITCH = 7.62            # cap to cap
WIDE = 11.43            # after a tantalum, which shows its part number
ROW = 26 * PITCH        # longest row
ROW_STEP = 20.32        # row to row on one rail
LEFT, TOP = 25.4, 35.56


class Group(NamedTuple):
    """The supply pins of one net."""
    net: str
    names: list[str]
    y: float                    # of the first pin, down from the first pin of the unit
    rail: "Rail | None"         # None if it has no capacitors

    @property
    def rows(self) -> list[list[tuple[Cap, float]]]:
        """The capacitors line by line, each with its distance from the first."""
        out: list[list[tuple[Cap, float]]] = []
        x = ROW
        for c in self.rail.caps if self.rail else []:
            if x >= ROW:
                out.append([])
                x = 0.0
            out[-1].append((c, x))
            x += WIDE if c.esr else PITCH
        return out


def groups(d: "Supplies") -> list[Group]:
    """One per net: rails with capacitors first, GND last."""
    def natural(name: str) -> list[object]:
        return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", name)]
    names = sorted({p.name for p in d.pins if d.net_of(p.name)}, key=natural)
    of_net: dict[str, list[str]] = {net: [] for net in d.rails}
    for name in names:
        of_net.setdefault(d.net_of(name) or "", []).append(name)
    of_net["GND"] = of_net.pop("GND")                       # last
    out: list[Group] = []
    y = 0.0
    for net, members in of_net.items():
        if out and out[-1].rail and net not in d.rails and net != "GND":
            y += 7.62                       # its power symbol is close to the GND of the last row
        g = Group(net, members, y, d.rails.get(net))
        out.append(g)
        y += max(len(g.rows) * ROW_STEP + 2.54, len(members) * 2.54 + 7.62)
    return out


def pin_rows(d: "Supplies") -> dict[str, float]:
    return {name: g.y + 2.54 * i for g in groups(d) for i, name in enumerate(g.names)}


def describe(r: "Rail") -> str:
    values = Counter(c.fields["Capacitance"] for c in r.caps)
    return f"{r.net}  {' + '.join(r.supplies)}: " + ", ".join(f"{n}x {v}" for v, n in values.items())


def snap(value: float) -> float:
    return round(value / GRID) * GRID


def draw(d: "Supplies", s: Sheet) -> None:
    x = LEFT + HALF
    place(d, s, d.split.units[-1], x, TOP, TOP - 10.16)
    pins_x = x + HALF + PIN
    s.note(f"Decoupling: UG483 v1.14 Table 2-2, {d.device} in {d.package}"
           + (f", plus {100 * d.extra:g} %" if d.extra else "")
           + ("; UG482 v1.9 Table 5-14 for the GTPs" if d.mgtavcc_net and d.rref else "")
           + f". Tie CFGBVS to {d.cfgbvs}" + (f", MGTRREF {d.rref}." if d.rref else "."), pins_x + 12.7, TOP - 10.16, 1.27)
    ref = d.ref_c
    for g in groups(d):
        ref = draw_group(s, g, pins_x, TOP + g.y, ref)
    if d.io_units:
        draw_io(d, s, max(s.ys) + 25.4)


# ---------------------------------------------------------------- one rail
def draw_group(s: Sheet, g: Group, x: float, y: float, ref: int) -> int:
    """Pins to a vertical bus, and from there one line of capacitors per row. Returns the next
    free capacitor number."""
    bus = x + 5.08
    pins = [snap(y + 2.54 * i) for i in range(len(g.names))]
    rows = [snap(y + ROW_STEP * i) for i in range(len(g.rows))]
    for at in pins:
        s.wire((x, at), (bus, at))
    stops = sorted({*pins, *rows})
    for a, b in pairwise(stops):                            # split at every connection
        s.wire((bus, a), (bus, b))
    for at in stops:
        ends = (at in pins) + (at in rows) + (at > stops[0]) + (at < stops[-1])
        if ends > 2:
            s.junction(bus, at)
    if g.rail is None:
        if g.net == "GND":
            s.wire((bus, stops[-1]), (bus, stops[-1] + 2.54))
            s.rail("GND", bus, stops[-1] + 2.54)
        else:
            s.wire((bus, y), (bus + 5.08, y), (bus + 5.08, y - 2.54))
            s.rail(g.net, bus + 5.08, y - 2.54)
        return ref
    s.note(describe(g.rail), title_x(g, bus), y - 1.27, 1.27)
    for i, at in enumerate(rows):
        ref = draw_row(s, g, i, bus, at, ref)
    return ref


def draw_row(s: Sheet, g: Group, row: int, bus: float, y: float, ref: int) -> int:
    """GND goes down from the first capacitor, and on the first row the rail up from the last."""
    caps, offsets = zip(*g.rows[row])
    xs = [snap(bus + 7.62 + x) for x in offsets]
    ground = y + 10.16
    for a, b in pairwise([bus, *xs]):
        s.wire((a, y), (b, y))
    for a, b in pairwise(xs):
        s.wire((a, ground), (b, ground))
    for i, (c, x) in enumerate(zip(caps, xs)):
        s.wire((x, y), (x, y + 2.54))
        s.cap(c, ref + i, x, y + 5.08)
        s.wire((x, y + 7.62), (x, ground))
        if x < xs[-1]:
            s.junction(x, ground)
        if x < xs[-1] or row == 0:
            s.junction(x, y)
    s.wire((xs[0], ground), (xs[0], ground + 2.54))
    s.rail("GND", xs[0], ground + 2.54)
    if row == 0:
        s.wire((xs[-1], y), (xs[-1], y - 2.54))
        s.rail(g.net, xs[-1], y - 2.54)
    s.xs.append(xs[-1] + 7.62)
    s.ys.append(ground + 7.62)
    return ref + len(caps)


def title_x(g: Group, bus: float) -> float:
    """Above the first capacitors, or to the right of the power symbol if that is in the way."""
    assert g.rail
    left, last = bus + 5.08, bus + 7.62 + g.rows[0][-1][1]
    half = 0.65 * len(g.net)
    return left if left + 1.1 * len(describe(g.rail)) < last - half else snap(last + half + 2.54)


# ---------------------------------------------------------------- the FPGA
def place(d: "Supplies", s: Sheet, unit: int, x: float, y: float, ref_y: float) -> None:
    pins = [p for p in d.split.pins if p.unit == unit]
    fields = {str(c[1]): str(c[2]) for c in d.stock
              if isinstance(c, list) and c[0] == "property" and not str(c[1]).startswith("ki_")}
    fields |= {"Value": d.part, "Footprint": d.footprint or f"Package_BGA:Xilinx_{d.package}"}
    del fields["Reference"]
    s.symbol(d.lib_id, x, y, f"U{d.ref_u}", [p.number for p in pins], fields,
             {"Reference": Text(x, ref_y, 1.27), "Value": Text(x, ref_y + 2.3, 1.27)}, unit=unit)
    s.ys.append(y - min(p.y for p in pins) + 7.62)


def draw_io(d: "Supplies", s: Sheet, top: float) -> None:
    """The other units side by side, small ones on top of each other."""
    def box(unit: int) -> tuple[float, float, float]:
        own = [p for p in d.split.pins if p.unit == unit]
        ys = [p.y for p in own]
        return max(abs(p.x) for p in own), max(ys), max(ys) - min(ys)
    units = d.split.units[:-1]
    limit = top + max(box(u)[2] for u in units)
    left, right, y = LEFT, LEFT, top
    for unit in units:
        half, high, height = box(unit)
        if y > top and y + height > limit:
            left, y = right, top
        place(d, s, unit, snap(left + half), snap(y + high), y - 10.16)
        right, y = max(right, left + 2 * half + 12.7), y + height + 25.4
        s.xs.append(right)
