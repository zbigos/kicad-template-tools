"""The layout: the connector on the left with its grounds, and to the right one row for every net
that has parts or belongs to a bus. A label joins each row to its pins."""
import math
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from itertools import count
from typing import TYPE_CHECKING

import conn_symbols as symbols
from conn_pins import Net
from kicad_blocks import Cap, Resistor, Sheet, Text
from kicad_blocks.sheet import LEFT, VALUE_SIZE, name_width
from kicad_blocks.signals import bus_label, collect, width
from kicad_blocks.symbols import is_ground

if TYPE_CHECKING:
    from conn_gen import Conn

TOP, BOTTOM = 30.48, 190.5          # of the rows on A4
SHUNT, SERIES = 12.7, 12.7          # room along a row for a part to GND or a rail, and for one in line
GAP = 7.62                          # between columns
SHAPE = 3.81                        # of a global or hierarchical label, on top of its name


@dataclass
class Row:
    label: str                      # at the left end, the same as at the connector
    net: Net


def ported(d: "Conn", net: Net) -> bool:
    """Its pins and its row are joined by the labels that leave the block, not by a label of its own."""
    return not net.series and not net.bus and net.kind in ("signal", "power")


def pin_label(d: "Conn", pin: int) -> str:
    """The net on the connector's side of the series part."""
    net = d.nets[pin]
    if not net.series:
        return net.name
    first = min(p for p, n in d.nets.items() if n.name == net.name)
    return f"J{d.ref_j}_P{first}"


def needs_row(net: Net) -> bool:
    return net.kind == "power" or bool(net.parts) or bool(net.bus)


def draw(d: "Conn", s: Sheet) -> None:
    right = connector(d, s)
    refs = {"d": count(d.ref_d), "fb": count(d.ref_fb), "r": count(d.ref_r), "c": count(d.ref_c)}
    rows(d, s, refs, right + GAP)


# ---------------------------------------------------------------- the connector
def stub(d: "Conn", left: bool) -> float:
    """Length of the wires on one side: past the GND wire, with room for the longest name."""
    used = [(p, n) for p, n in d.nets.items() if side_of(d, p) == left and n.kind in ("signal", "power")]
    names = [name_width(pin_label(d, p), VALUE_SIZE) if needs_row(n) and not ported(d, n)
             else name_width(n.name) if d.label == "local" and n.kind == "signal" else 0.0 for p, n in used]
    ground = any(n.kind == "gnd" and side_of(d, p) == left for p, n in d.nets.items())
    return (5.08 if ground else 1.27) + max([5.08, *names]) + 1.27


def side_of(d: "Conn", pin: int) -> bool:
    """True if the pin leaves the sheet's symbol to the left. A single row is mirrored to the right."""
    if d.rows == 1:
        return False
    return not symbols.positions(d.rows, d.per_row, d.numbering)[pin - 1].right


def connector(d: "Conn", s: Sheet) -> float:
    """Returns the right end of what it drew."""
    places = symbols.positions(d.rows, d.per_row, d.numbering)
    top, lstub, rstub = symbols.top_y(d.per_row), stub(d, True) if d.rows == 2 else 0.0, stub(d, False)
    named = [(side_of(d, p), name_width(n.name) + SHAPE) for p, n in d.nets.items()
             if ported(d, n) if port_kind(d, n) != "local"]
    ports = [w for left, w in named if not left]
    lports = max([w for left, w in named if left], default=0.0)
    cx = 1.27 * math.ceil((17.78 + lstub + lports) / 1.27) if d.rows == 2 else 25.4
    cy = 1.27 * math.ceil((TOP + top) / 1.27)
    bottom = cy - top + 2.54 * (d.per_row - 1)                      # of the last row of pins
    value = d.value or d.symbol_name().split(":")[1]
    middle = cx + (1.27 if d.rows == 2 else 0)
    mirror = d.rows == 1
    s.symbol(d.symbol_name(), cx, cy, f"J{d.ref_j}", [*(str(p.number) for p in places),
             *([] if d.shell == "none" else ["SH" if d.shell == "shield" else "MP"])],
             {"Value": value, "Footprint": d.footprint, "Datasheet": "", "Description": ""},
             {"Reference": Text(middle, cy - top - 6.35, 1.27), "Value": Text(middle, cy - top - 3.81, 1.27)},
             mirror=mirror)
    ends: dict[bool, float] = {True: cx - 5.08, False: cx + (5.08 if mirror else 7.62)}
    grounds: dict[bool, list[float]] = {True: [], False: []}
    for place in places:
        pin, left = place.number, side_of(d, place.number)
        x, y, out = ends[left], cy - top + 2.54 * place.row, -1 if left else 1
        net = d.nets.get(pin)
        if not net or net.kind == "nc":
            s.no_connect(x, y)
        elif net.kind == "gnd":
            s.wire((x, y), (x + out * 2.54, y))
            grounds[left].append(y)
        else:
            far = x + out * (lstub if left else rstub)
            s.wire((x, y), (far, y))
            if needs_row(net) and ported(d, net):
                name_at(s, port_kind(d, net), net, far, y, not left)
            elif needs_row(net):
                s.label(pin_label(d, pin), far, y, VALUE_SIZE, end=not left)
            else:
                name_at(s, d.label, net, far, y, not left)
    for left, ys in grounds.items():
        if ys:
            ground_wire(s, ends[left] + (-2.54 if left else 2.54), sorted(ys), bottom + 7.62)
    shell(d, s, cx + (0 if d.rows == 1 else 1.27), bottom)
    if any({"esd", "tvs"} & n.parts.keys() for n in d.nets.values()):
        s.note(f"ESD and TVS parts go next to J{d.ref_j}.", 17.78, bottom + 27.94)
    s.ys.append(bottom + 30.48)
    right = ends[False] + rstub + (max(ports, default=0.0) + 2.54)
    s.xs.append(right)
    return 1.27 * math.ceil(right / 1.27)


def port_kind(d: "Conn", net: Net) -> str:
    return "global" if net.kind == "power" else d.label


def name_at(s: Sheet, kind: str, net: Net, x: float, y: float, right: bool) -> None:
    """A label at the far end of a wire: pointing out to the right, or to the left."""
    if kind == "local":
        s.label(net.name, x, y, end=right)
    else:
        s.port(net.name, kind, x, y, output=right, shape=net.shape)


def ground_wire(s: Sheet, x: float, ys: list[float], gnd: float) -> None:
    """Joins the GND pins of one side and takes them down to a symbol."""
    for a, b in zip(ys, [*ys[1:], gnd]):
        s.wire((x, a), (x, b))
    for y in ys[1:]:
        s.junction(x, y)
    s.rail("GND", x, gnd)


def shell(d: "Conn", s: Sheet, x: float, bottom: float) -> None:
    if d.shell == "none":
        return
    y = bottom + 5.08
    if d.shell_net == "nc":
        s.no_connect(x, y)
    elif d.shell_pin:                                       # through the RC, which has a row
        down = y + name_width(d.shell_pin.name, VALUE_SIZE)
        s.wire((x, y), (x, down))
        s.upright(d.shell_pin.name, x, down)
        s.ys.append(down + 7.62)
    else:                                                   # another net than GND hangs lower, clear of it
        end = y + (2.54 if d.shell_net == "GND" else 7.62)
        s.wire((x, y), (x, end))
        hanging(s, d.shell_net, x, end)
        s.ys.append(end + 5.08)


def hanging(s: Sheet, net: str, x: float, y: float) -> None:
    """A power symbol below what it is on. A chassis net without "GND" in front is turned for that."""
    if is_ground(net):
        s.rail(net, x, y)
    else:
        s.rail(net, x, y, rot=180, below=True)


# ---------------------------------------------------------------- rows
def height(net: Net) -> tuple[float, float]:
    """Room a row needs above and below its wire."""
    up = 17.78 if "pu" in net.parts else 10.16 if net.kind == "power" else 5.08
    down = 17.78 if {"esd", "tvs"} & net.parts.keys() else 15.24 if {"pd", "c", "cap"} & net.parts.keys() else 3.81
    return up, down


def start_room(d: "Conn", row: Row) -> float:
    """From the left end of a row to its first part. A global label points left of its wire."""
    if not ported(d, row.net):
        return snap(name_width(row.label, VALUE_SIZE)) + 2.54
    return 2.54 if port_kind(d, row.net) != "local" else snap(name_width(row.label)) + 2.54


def pitch(d: "Conn", net: Net) -> float:
    """Room along a row for a part to GND. The shell's parts may stand on a net with a long name."""
    return max(SHUNT, snap(name_width(d.shell_net)) + 2.54) if net.kind == "shell" else SHUNT


def length(d: "Conn", row: Row) -> float:
    """From the left end of a row to the end of its parts."""
    shunts = sum(k in row.net.parts for k in ("tvs", "esd", "pu", "pd", "c", "cap"))
    return (start_room(d, row) + pitch(d, row.net) * shunts
            + (SERIES + snap(name_width(row.net.name, VALUE_SIZE)) if row.net.series else 0))


def snap(x: float) -> float:
    return 1.27 * math.ceil(x / 1.27)


def groups(d: "Conn") -> Iterator[tuple[str, list[Row]]]:
    """(bus, rows): single rows first, supplies on top, then one group per bus."""
    done: set[str] = set()
    singles = sorted((p for p, n in d.nets.items() if needs_row(n) and not n.bus),
                     key=lambda p: (d.nets[p].kind != "power", p))
    for pin in singles:
        if d.nets[pin].name not in done:
            done.add(d.nets[pin].name)
            yield "", [Row(pin_label(d, pin), d.nets[pin])]
    if d.shell_pin:
        yield "", [Row(d.shell_pin.name, d.shell_pin)]
    for bus, members in d.buses().items():
        yield bus, [Row(pin_label(d, p), n) for p, n in members]


def rows(d: "Conn", s: Sheet, refs: Mapping[str, Iterator[int]], x: float) -> None:
    y, widest = TOP - 10.16, 0.0
    for bus, group in groups(d):
        head = 7.62 if bus else 0.0
        need = head + sum(sum(height(r.net)) for r in group)
        if widest and y + need > BOTTOM:
            x, y, widest = x + snap(widest) + GAP, TOP - 10.16, 0.0
        y = snap(y + head)
        x0 = x + max([name_width(r.label) + SHAPE for r in group if ported(d, r.net)], default=0.0)     # room for its label
        end = x0 + max(length(d, r) for r in group)
        wires: dict[float, str] = {}
        for row in group:
            up, down = height(row.net)
            y = snap(y + up)
            draw_row(d, s, refs, row, x0, y, end)
            if bus:
                wires[y] = row.net.name
            else:
                finish(d, s, row, end, y)
            y = snap(y + down)
        if not bus:
            right = end + max(width(group[0].net.name), 10.16) + 5.08
        else:
            room = snap(max(width(n) for n in wires.values()) + 2.54)
            out = collect(s, wires, end, room, min(wires) - 7.62)
            bus_label(s, d.bus_name(bus), d.label, *out, "bidirectional")
            right = out[0] + width(d.bus_name(bus)) + 7.62
        widest = max(widest, right - x)
        s.xs.append(right)
        s.ys.append(y + 5.08)


def finish(d: "Conn", s: Sheet, row: Row, x: float, y: float) -> None:
    """What the net of a row ends in. A signal without a series part ends at its last part."""
    if row.net.kind == "signal" and row.net.series:
        s.wire((x, y), (x + 2.54, y))
        name_at(s, d.label, row.net, x + 2.54, y, True)
    elif row.net.kind == "power":
        s.wire((x, y), (x + 5.08, y), (x + 5.08, y - 2.54))
        s.rail(row.net.name, x + 5.08, y - 2.54)


def draw_row(d: "Conn", s: Sheet, refs: Mapping[str, Iterator[int]], row: Row, x: float, y: float, end: float) -> None:
    """The label and the parts, from the connector's side outwards. Ends the wire at `end`."""
    net, taps = row.net, [x]
    if ported(d, net):
        name_at(s, port_kind(d, net), net, x, y, False)
    else:
        s.label(row.label, x, y, VALUE_SIZE)
    at = x + start_room(d, row)
    for key in ("tvs", "esd"):                              # at the connector
        if key in net.parts:
            diode(s, net, key, f"D{next(refs['d'])}", at, y)
            taps.append(at)
            at += SHUNT
    gap: tuple[float, float] | None = None
    if net.series:
        part, cx = net.parts[net.series], at + 3.81
        if isinstance(part, Resistor):
            s.resistor_flat(part, next(refs["r"]), cx, y)
        else:
            s.part(part, f"FB{next(refs['fb'])}", cx, y, 0,
                   {"Reference": Text(cx, y - 3.2, 1.27), "Spec": Text(cx, y + 2.9)})
        gap = (cx - 2.54, cx + 2.54)
        at += SERIES
        if not net.bus and net.kind == "signal":            # a bus or a power symbol names the others
            s.label(net.name, gap[1] + 1.27, y, VALUE_SIZE)
        at += snap(name_width(net.name, VALUE_SIZE))
    for key in ("pu", "pd", "c", "cap"):                    # on the board's side
        if key in net.parts:
            shunt(d, s, refs, net, key, at, y)
            taps.append(at)
            at += pitch(d, net)
    if net.kind == "shell" or ported(d, net) and net.kind == "signal":
        end = taps[-1]
    for tap in taps[1:]:
        if tap != end:
            s.junction(tap, y)
    stops = sorted({*taps, end, *(gap or ())})
    for a, b in zip(stops, stops[1:]):
        if (a, b) != gap:
            s.wire((a, y), (b, y))


def side_texts(x: float, y: float) -> dict[str, Text]:
    return {"Reference": Text(x + 2.2, y - 1.6, 1, LEFT), "Value": Text(x + 2.2, y + 0.4, justify=LEFT),
            "Spec": Text(x + 2.2, y + 1.7, justify=LEFT)}


def diode(s: Sheet, net: Net, key: str, ref: str, x: float, y: float) -> None:
    s.wire((x, y), (x, y + 2.54))
    s.part(net.parts[key], ref, x, y + 6.35, 270, side_texts(x, y + 6.35))
    s.wire((x, y + 10.16), (x, y + 11.43))
    s.rail("GND", x, y + 11.43)


def shunt(d: "Conn", s: Sheet, refs: Mapping[str, Iterator[int]], net: Net, key: str, x: float, y: float) -> None:
    part = net.parts[key]
    if key == "pu":
        assert isinstance(part, Resistor)
        s.resistor(part, next(refs["r"]), x, y - 8.89, y - 5.08, y)
        s.rail(d.pull_rail, x, y - 8.89)
        return
    if isinstance(part, Resistor):
        s.resistor(part, next(refs["r"]), x, y, y + 5.08, y + 8.89)
    else:
        assert isinstance(part, Cap)
        s.wire((x, y), (x, y + 2.54))
        s.cap(part, next(refs["c"]), x, y + 5.08)
        s.wire((x, y + 7.62), (x, y + 8.89))
    hanging(s, "GND" if net.kind != "shell" else d.shell_net, x, y + 8.89)
