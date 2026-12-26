"""Where everything on one side of the connector goes: the rows, the parts on them and the buses.
conn_side.py draws it."""
import math
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from conn_array import Array, Tap, clear_of, read_array
from conn_pins import Net
from kicad_blocks.sheet import VALUE_SIZE, name_width
from kicad_blocks.signals import width

if TYPE_CHECKING:
    from conn_gen import Conn

SLOT = 12.7                 # room for one part above or below the rows
SERIES = 10.16              # room for the parts in line, with their net names
SHAPE = 3.81                # of a global or hierarchical label, on top of its name
DIODE = 7.62                # room for one diode with its texts, which read upwards beside it
FB_STEP = 10.16             # from the resistors to the ferrites
NEAR, FAR = ("tvs", "esd"), ("cap", "pu", "pd", "c")


def snap(x: float) -> float:
    return math.ceil(x / 1.27 - 1e-6) * 1.27


@dataclass
class Package:
    """An array on this side, and the rows on its channels."""
    array: Array
    at: float                                       # its origin, from the pins
    used: list[tuple["Lane", tuple[Tap, ...]]]


@dataclass
class Lane:
    """One row: a net and the pins of this side that are on it. It runs at its first pin's height."""
    net: Net
    pins: list[float]               # their heights; none for the shell
    y: float = 0.0
    taps: dict[str, float] = field(default_factory=dict)    # part or "rail" -> distance from the pins
    column: float = 0.0             # where its other pins join it, from the pins
    array: Array | None = None      # of its ESD protection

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
        if d.shell_pin and out == 1:
            self.lanes.append(Lane(d.shell_pin, []))

    # -- where everything goes
    def plan(self, pin_x: float, text_edge: float) -> None:
        """`pin_x` and `text_edge`, the outer end of the connector's texts, are from its origin."""
        self.pin_x = pin_x
        column = 5.08 if self.grounds else 2.54             # past the wire that joins the GND pins
        for lane in self.lanes:
            lane.y = lane.pins[0] if lane.pins else self.bottom + 7.62
            if len(lane.pins) > 1:
                lane.column, column = column, column + 2.54
        x = 5.08
        self.name_at = column - 1.27                        # of the nets between a pin and its series part
        if any(lane.net.series for lane in self.lanes):
            longest = max(name_width(f"J{self.d.ref_j}_P{pin}", VALUE_SIZE) for pin, _ in self.pins)
            x = max(x, self.name_at + longest)
        x = snap(max(x, column + 2.54))
        upright = bool(self.grounds) or column > 2.54     # wires that run down next to the pins
        if self.out < 0 and upright and any(key in lane.net.parts for lane in self.lanes for key in NEAR):
            x = max(x, snap(column + 5.08))         # a diode's texts stay clear of the columns
        self.packages: list[Package] = []
        for lane in self.lanes:
            pinout = lane.net.parts["esd"].fields["Pinout"] if "esd" in lane.net.parts else ""
            if pinout not in ("", "1:K 2:A", "1:A1 2:A2"):
                lane.array = read_array(lane.net.parts["esd"])
        for lane in self.lanes:
            for key in NEAR:
                if key == "esd" and lane.array:
                    if not any(lane is other for p in self.packages for other, _ in p.used):
                        x = self.pack(lane, x)
                elif key in lane.net.parts:
                    lane.taps[key], x = x, x + DIODE
        kinds = {lane.net.series for lane in self.lanes} - {""}
        # Past the last diode there must be room for the texts of what comes next.
        diodes = any(key in lane.net.parts for lane in self.lanes for key in NEAR)
        if kinds:
            more = (2.54 if "r" in kinds else 5.08) if self.out < 0 else 3.81
        else:
            more = 2.54
        self.series_at = x + (more if diodes else 8.89)
        if not kinds and diodes:
            x += more
        # A ferrite is taller than the pin pitch, so beside resistors it stands further out.
        self.fb_at = self.series_at + (FB_STEP if "r" in kinds else 0.0)
        if kinds:
            x = self.fb_at + SERIES
        for lane in self.lanes:
            if lane.net.kind == "shell":                        # the last row: room for its name
                x += snap(name_width(f"J{self.d.ref_j}_SHELL", VALUE_SIZE))
            for key in (*FAR, "rail"):
                if key in lane.net.parts or key == "rail" and lane.net.kind == "power":
                    if key in ("pu", "rail"):               # above the rows, so past the texts there
                        x = max(x, snap((text_edge - pin_x) * self.out + 2.54))
                    x = self.place(lane, key, x)
        self.common = x + 2.54                              # where the signals' labels start

    def pack(self, first: Lane, x: float) -> float:
        """Takes room for an array and gives its channels to the next rows that name it, the upper
        ones nearest the connector. Returns where it ends."""
        assert first.array
        array = clear_of(first.array, name_width(self.d.pull_rail) / 2)
        at = snap(x + array.half - 2.54)
        channels = sorted(array.channels, key=lambda c: min(at + self.out * t.column for t in c))
        taken = [id(other) for p in self.packages for other, _ in p.used]
        waiting = [n for n in self.lanes if n.array and n.array.part.mpn == array.part.mpn and id(n) not in taken]
        package = Package(array, at, list(zip(waiting, channels)))
        for lane, channel in package.used:
            for i, t in enumerate(channel):
                lane.taps[f"esd{i}"] = round(at + self.out * t.column, 3)
        self.packages.append(package)
        return snap(at + array.half + 2.54)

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
            if rows[0].y - 5.08 <= low:
                used = used + snap(max(width(self.d.bus_name(bus)), members)) + 7.62
            else:
                used = x
            low = rows[-1].y
            yield bus, rows, used

    def extent(self) -> float:
        """From the connector's origin to the outer end of this side."""
        ends = [self.common + self.port_room()]
        ends += [at + snap(width(self.d.bus_name(bus))) + 7.62 for bus, _, at in self.buses()]
        return abs(self.pin_x) + max(ends)
