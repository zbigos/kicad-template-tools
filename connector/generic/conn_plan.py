"""Where everything on one side of the connector goes: the rows, the parts on them and the buses.
conn_side.py draws it."""
import math
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from conn_pins import Net
from kicad_blocks.sheet import name_width
from kicad_blocks.signals import width

if TYPE_CHECKING:
    from conn_gen import Conn

ROW = 7.62                  # between rows
SLOT = 12.7                 # room for one part above or below the rows
SERIES = 20.32              # room for the parts in line, with their net names
SHAPE = 3.81                # of a global or hierarchical label, on top of its name
NEAR, FAR = ("tvs", "esd"), ("cap", "pu", "pd", "c")


def snap(x: float) -> float:
    return math.ceil(x / 1.27 - 1e-6) * 1.27


@dataclass
class Lane:
    """One row: a net and the pins of this side that are on it."""
    net: Net
    pins: list[float]               # their heights; none for the shell
    y: float = 0.0
    taps: dict[str, float] = field(default_factory=dict)    # part or "rail" -> distance from the pins

    def end(self, common: float) -> float:
        """Where its wire stops, from the pins."""
        if self.net.kind == "signal":
            return common
        return max(self.taps.values())


class Plan:
    """Where the rows of one side and the parts on them go. Distances along a row are counted from
    the end of the connector's pins, outwards."""

    def __init__(self, d: "Conn", out: int, pins: list[tuple[int, float]], bottom: float) -> None:
        self.d, self.out, self.pins, self.bottom = d, out, pins, bottom
        self.lanes: list[Lane] = []
        self.grounds = [y for p, y in pins if p in d.nets and d.nets[p].kind == "gnd"]
        by_name: dict[str, Lane] = {}
        for pin, y in pins:
            net = d.nets.get(pin)
            if not net or net.kind not in ("signal", "power"):
                continue
            if net.name in by_name:
                by_name[net.name].pins.append(y)
            else:
                by_name[net.name] = Lane(net, [y])
                self.lanes.append(by_name[net.name])
        self.fanned = len(self.lanes)                       # rows that need a column
        if d.shell_pin and out == 1:
            self.lanes.append(Lane(d.shell_pin, []))

    # -- where everything goes
    def plan(self, pin_x: float, text_edge: float) -> None:
        """`pin_x` and `text_edge`, the outer end of the connector's texts, are from its origin."""
        self.pin_x = pin_x
        y = -ROW
        for lane in self.lanes:
            y = max(y + ROW, lane.pins[0] if lane.pins else self.bottom + 17.78)
            lane.y = y
        self.first = 5.08 if self.grounds else 2.54         # past the wire that joins the GND pins
        columns = self.first + 2.54 * max(0, self.fanned - 1)
        x = snap(max(columns + 5.08, (text_edge - pin_x) * self.out + 2.54))
        for lane in self.lanes:
            for key in NEAR:
                if key in lane.net.parts:
                    x = self.place(lane, key, x)
        self.series_at = x + 10.16
        if any(lane.net.series for lane in self.lanes):
            x += SERIES
        for lane in self.lanes:
            for key in (*FAR, "rail"):
                if key in lane.net.parts or key == "rail" and lane.net.kind == "power":
                    x = self.place(lane, key, x)
        self.common = x + 2.54                              # where the signals' labels start

    def place(self, lane: Lane, key: str, x: float) -> float:
        """Takes the next slot for a part, with a long net name centred in it. Returns where it ends."""
        name = lane.net.name if key == "rail" else self.d.pull_rail if key == "pu" else (
            self.d.shell_net if lane.net.kind == "shell" else "")
        room = max(SLOT, snap(name_width(name)) + 2.54) if name else SLOT
        lane.taps[key] = x + 1.27 * ((room - SLOT) // 2.54)
        return x + room

    def port_room(self) -> float:
        names = [name_width(lane.net.name) + SHAPE for lane in self.lanes
                 if lane.net.kind == "signal" and not lane.net.bus]
        return snap(max(names, default=0.0))

    def buses(self) -> Iterator[tuple[str, list[Lane], float]]:
        """(bus, its rows, where it runs). Buses whose rows interleave stand side by side."""
        lanes = [lane for lane in self.lanes if lane.net.bus]
        if not lanes:
            return
        members = max(width(lane.net.name) for lane in lanes)
        x = self.common + max(self.port_room(), snap(members)) + 2.54
        low, used = -math.inf, x
        for bus in dict.fromkeys(lane.net.bus for lane in lanes):
            rows = [lane for lane in lanes if lane.net.bus == bus]
            if rows[0].y <= low:
                used = used + snap(width(self.d.bus_name(bus))) + 7.62
            else:
                used = x
            low = rows[-1].y
            yield bus, rows, used

    def extent(self) -> float:
        """From the connector's origin to the outer end of this side."""
        ends = [self.common + self.port_room()]
        ends += [at + snap(width(self.d.bus_name(bus))) + 7.62 for bus, _, at in self.buses()]
        return abs(self.pin_x) + max(ends)
