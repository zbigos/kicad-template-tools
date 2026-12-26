"""One side of the connector. Every net runs straight out from its pin, at the pin pitch. Parts to GND hang in one line below the rows, pull-ups and supply
symbols stand in one line above them. Signals end in their label, or in their bus."""
from collections.abc import Iterator
from itertools import count, groupby

from conn_plan import FAR, NEAR, Lane, Plan, snap
from kicad_blocks import Cap, Resistor, Sheet, Text
from kicad_blocks.sheet import LEFT, RIGHT, VALUE_SIZE, name_width
from kicad_blocks.signals import bus_label, collect
from kicad_blocks.symbols import is_ground


class Side(Plan):
    # -- drawing
    def x(self, distance: float) -> float:
        return round(self.cx + self.pin_x + self.out * distance, 3)

    def draw(self, s: Sheet, cx: float, hang: float) -> float:
        """`hang` is the line the parts below the rows start on, the same on both sides.
        Returns the lowest point it used."""
        self.cx = cx
        refs = self.references()
        self.join_grounds(s, hang + 8.89)
        for pin, y in self.pins:
            net = self.d.nets.get(pin)
            if not net or net.kind == "nc":
                s.no_connect(self.x(0), y)
        stand = self.pins[0][1] - 5.08
        grounds: list[tuple[float, str]] = []
        for lane in self.lanes:
            self.row(s, lane)
            for key, at in sorted(lane.taps.items(), key=lambda t: t[1]):
                x = self.x(at)
                if key == "rail":
                    s.wire((x, lane.y), (x, stand - 6.35))
                    s.rail(lane.net.name, x, stand - 6.35)
                elif key == "pu":
                    part = lane.net.parts[key]
                    assert isinstance(part, Resistor)
                    s.resistor(part, next(refs["r"]), x, stand - 6.35, stand - 2.54, lane.y)
                    s.rail(self.d.pull_rail, x, stand - 6.35)
                else:
                    self.shunt(s, refs, lane, key, x, hang)
                    grounds.append((x, self.d.shell_net if lane.net.kind == "shell" else "GND"))
            self.series(s, refs, lane)
        ground_line(s, grounds, hang + 8.89)
        for bus, rows, at in self.buses():
            start = self.x(self.common)
            out = collect(s, {lane.y: lane.net.name for lane in rows}, start, self.x(at) - start,
                          rows[0].y - 5.08, self.out)
            bus_label(s, self.d.bus_name(bus), self.d.label, *out, "bidirectional", self.out)
        s.xs.append(cx + self.out * self.extent())
        return hang + 13.97 if grounds or self.grounds else hang

    def references(self) -> dict[str, Iterator[int]]:
        """Designators go on from the left side to the right one."""
        before = [n for p, n in self.d.nets.items() if self.out == 1 and self.d.rows == 2
                  and p not in dict(self.pins)]
        seen = list({n.name: n for n in before if n.kind in ("signal", "power")}.values())
        used = {k: sum(k in n.parts for n in seen) for k in ("tvs", "esd", "fb", "r", "pu", "pd", "c", "cap")}
        d = self.d
        return {"d": count(d.ref_d + used["tvs"] + used["esd"]), "fb": count(d.ref_fb + used["fb"]),
                "r": count(d.ref_r + used["r"] + used["pu"] + used["pd"]),
                "c": count(d.ref_c + used["c"] + used["cap"])}

    def join_grounds(self, s: Sheet, gnd: float) -> None:
        """The GND pins of this side on one wire, down to a symbol."""
        if not self.grounds:
            return
        x = self.x(2.54)
        for y in self.grounds:
            s.wire((self.x(0), y), (x, y))
        for a, b in zip(self.grounds, [*self.grounds[1:], gnd]):
            s.wire((x, a), (x, b))
        for y in self.grounds[1:]:
            s.junction(x, y)
        s.rail("GND", x, gnd)

    def row(self, s: Sheet, lane: Lane) -> None:
        """The wire straight from the pin to the last part, and on to the label of a signal."""
        net = lane.net
        local = self.d.label == "local" and net.kind == "signal" and not net.bus
        end = self.x(lane.end(self.common + (snap(name_width(net.name)) if local else 0)))
        joins: list[float] = []
        if len(lane.pins) > 1:                              # the other pins come up or down a column
            column = self.x(lane.column)
            joins = [column]
            for y in lane.pins[1:]:
                s.wire((self.x(0), y), (column, y))
            for a, b in zip(lane.pins, lane.pins[1:]):
                s.wire((column, a), (column, b))
            for y in lane.pins[:-1]:
                s.junction(column, y)
        start = self.x(0)
        if not lane.pins:                                   # the shell: down from its pin, then out
            start = self.x(-self.pin_x + (0.0 if self.d.rows == 1 else 1.27))
            s.wire((start, self.bottom + 5.08), (start, lane.y))
        taps = [self.x(at) for at in lane.taps.values()]
        gap: tuple[float, float] | None = None
        if net.series:
            middle = self.x(self.fb_at if net.series == "fb" else self.series_at)
            gap = (round(middle - 2.54, 3), round(middle + 2.54, 3))
        stops = sorted({start, end, *joins, *taps, *(gap or ())})
        for a, b in zip(stops, stops[1:]):
            if (a, b) != gap:
                s.wire((a, lane.y), (b, lane.y))
        for x in taps:
            if x != end:
                s.junction(x, lane.y)
        if net.kind == "signal" and not net.bus:
            if self.d.label == "local":
                s.label(net.name, end, lane.y, end=self.out > 0)
            else:
                s.port(net.name, self.d.label, end, lane.y, output=self.out > 0, shape=net.shape)
        elif net.kind == "shell":
            s.label(net.name, self.x(min(lane.taps.values()) - 2.54), lane.y, VALUE_SIZE, end=True)

    def series(self, s: Sheet, refs: dict[str, Iterator[int]], lane: Lane) -> None:
        """The ferrite or resistor, and the name of the net between the pin and it."""
        net = lane.net
        if not net.series:
            return
        part, x = net.parts[net.series], self.x(self.fb_at if net.series == "fb" else self.series_at)
        if isinstance(part, Resistor):
            s.resistor_flat(part, next(refs["r"]), x, lane.y, beside=True)
        else:
            texts = {"Reference": Text(x - 2.794, lane.y - 1.016, 1.27, RIGHT),
                     "Spec": Text(x + 2.794, lane.y - 0.889, justify=LEFT)}
            s.part(part, f"FB{next(refs['fb'])}", x, lane.y, 0, texts)
        pin = min(p for p, n in self.d.nets.items() if n.name == net.name and p in dict(self.pins))
        name = f"J{self.d.ref_j}_P{pin}"
        s.label(name, self.x(self.name_at), lane.y, VALUE_SIZE, end=self.out < 0)

    def shunt(self, s: Sheet, refs: dict[str, Iterator[int]], lane: Lane, key: str, x: float, y: float) -> None:
        """A part from a row to GND, or for the shell to its net. `y` is the line they all start on."""
        part = lane.net.parts[key]
        if key in NEAR:
            s.wire((x, lane.y), (x, y))
            s.part(part, f"D{next(refs['d'])}", x, y + 3.81, 270, diode_texts(x, y + 3.81))
            s.wire((x, y + 7.62), (x, y + 8.89))
        elif isinstance(part, Resistor):
            s.resistor(part, next(refs["r"]), x, lane.y, y + 3.81, y + 8.89)
        else:
            assert isinstance(part, Cap)
            s.wire((x, lane.y), (x, y + 1.27))
            s.cap(part, next(refs["c"]), x, y + 3.81)
            s.wire((x, y + 6.35), (x, y + 8.89))


def ground_line(s: Sheet, parts: list[tuple[float, str]], y: float) -> None:
    """A symbol under each part, or one on a common wire for more than five next to each other."""
    for net, group in groupby(sorted(parts), key=lambda p: p[1]):
        xs = [x for x, _ in group]
        if len(xs) <= 5:
            for x in xs:
                hanging(s, net, x, y)
            continue
        for a, b in zip(xs, xs[1:]):
            s.wire((a, y), (b, y))
        for x in xs[:-1]:
            s.junction(x, y)
        s.wire((xs[0], y), (xs[0], y + 2.54))
        hanging(s, net, xs[0], y + 2.54)


def hanging(s: Sheet, net: str, x: float, y: float) -> None:
    """A power symbol below what it is on. A chassis net without "GND" in front is turned for that."""
    if is_ground(net):
        s.rail(net, x, y)
    else:
        s.rail(net, x, y, rot=180, below=True)


def diode_texts(x: float, y: float) -> dict[str, Text]:
    """Reading upwards: the designator left of the diode, the part number and ratings right of it."""
    return {"Reference": Text(x - 2.032, y, 1, upright=True), "Value": Text(x + 2.032, y, upright=True),
            "Spec": Text(x + 3.302, y, upright=True)}
