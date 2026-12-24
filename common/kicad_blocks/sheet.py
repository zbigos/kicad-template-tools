"""Places symbols, wires and text. Coordinates are mm, y pointing down."""
import uuid
from collections.abc import Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import replace
from itertools import pairwise
from typing import Any, NamedTuple

from .parts import Cap, Inductor, Part, Resistor
from .sexpr import Node, Point, Q, effects, prop
from .symbols import is_ground, gigalib_symbol, power_symbol
from .values import fmt_ohms

VALUE_SIZE = 0.635      # 25 mil, all component values
PITCH = 7.62            # cap to cap


class Text(NamedTuple):
    """Where a visible field goes. Horizontal, unless `upright`."""
    x: float
    y: float
    size: float = VALUE_SIZE
    justify: tuple[str, ...] = ()
    upright: bool = False


LEFT, RIGHT = ("left",), ("right",)
PORTS = {"local": "label", "hierarchical": "hierarchical_label", "global": "global_label"}


def value_only(r: Resistor) -> Resistor:
    """The drawing shows "10k", not "10k 1% 0.1W"; the hidden fields have the rest."""
    return replace(r, fields={**r.fields, "Spec": fmt_ohms(r.ohms)})


def shift(node: Any, dx: float, dy: float) -> None:
    if node[0] in ("at", "xy", "start", "end"):
        node[1], node[2] = round(node[1] + dx, 4), round(node[2] + dy, 4)
    for child in node:
        if isinstance(child, list):
            shift(child, dx, dy)


class Sheet:
    """Collects schematic items. Set `bus` and `gnd` (y) before using the cap banks."""

    def __init__(self, seed: str, project: str, path: str, first_pwr: int) -> None:
        self.seed = uuid.uuid5(uuid.NAMESPACE_URL, seed)
        self.project, self.path = project, path
        self.items: list[Node] = []
        self.aliases: dict[str, list[str]] = {}         # bus alias -> members
        self.xs: list[float] = []
        self.ys: list[float] = []
        self.paper = ""                 # page size, if the drawing picks its own
        self.nets: set[str] = set()
        self.local: set[str] = set()    # rails that end at this sheet, so that copies of it keep theirs apart
        self.parts: set[str] = set()
        self.symbols: list[Node] = []   # library symbols besides the IC, of parts that gigalib lacks
        self.count, self.pwr = 0, first_pwr
        self.bus = self.gnd = 0.0

    def body(self, ic: Node | None) -> list[Node]:
        """The embedded library symbols, then everything placed. `ic` is None if there is none."""
        nets = [*sorted(self.nets - {"GND"}), *(["GND"] if ic or "GND" in self.nets else [])]
        return [["lib_symbols", *(gigalib_symbol(p) for p in sorted(self.parts)),
                 *(power_symbol(n, n in self.local) for n in nets), *([ic] if ic else []), *self.symbols], *self.items]

    @contextmanager
    def moved(self, dx: float, dy: float) -> Iterator[None]:
        """Whatever is drawn inside ends up dx, dy further. For the drawing of another template on the same sheet."""
        first, nx, ny = len(self.items), len(self.xs), len(self.ys)
        yield
        for item in self.items[first:]:
            shift(item, dx, dy)
        self.xs[nx:] = [x + dx for x in self.xs[nx:]]
        self.ys[ny:] = [y + dy for y in self.ys[ny:]]

    def uid(self) -> Node:
        u = uuid.uuid5(self.seed, f"{len(self.items)}/{self.count}")
        self.count += 1
        return ["uuid", Q(str(u))]

    # -- plain items
    def wire(self, *points: Point) -> None:
        """One KiCad wire per segment, none where two points are the same."""
        for a, b in pairwise(points):
            if a == b:
                continue
            self.items.append(["wire", ["pts", ["xy", *a], ["xy", *b]],
                               ["stroke", ["width", 0], ["type", "default"]], self.uid()])

    def bus_wire(self, *points: Point) -> None:
        for a, b in pairwise(points):
            self.items.append(["bus", ["pts", ["xy", *a], ["xy", *b]],
                               ["stroke", ["width", 0], ["type", "default"]], self.uid()])

    def bus_entry(self, x: float, y: float, dx: float, dy: float) -> None:
        """From the end of a wire at x, y to a bus at x + dx, y + dy. The wire needs a label."""
        self.items.append(["bus_entry", ["at", x, y], ["size", dx, dy],
                           ["stroke", ["width", 0], ["type", "default"]], self.uid()])

    def junction(self, x: float, y: float) -> None:
        self.items.append(["junction", ["at", x, y], ["diameter", 0], ["color", 0, 0, 0, 0],
                           self.uid()])

    def no_connect(self, x: float, y: float) -> None:
        self.items.append(["no_connect", ["at", x, y], self.uid()])

    def label(self, name: str, x: float, y: float, size: float = 1.27, end: bool = False) -> None:
        """On a wire, starting at x, or ending there with `end`."""
        self.items.append(["label", Q(name), ["at", x, y, 180 if end else 0],
                           effects(size, "right" if end else "left", "bottom"), self.uid()])

    def small_net(self, name: str, x: float, y: float) -> None:
        """Name a net that stays inside the block, such as the switch node. 25 mil."""
        self.label(name, x, y, VALUE_SIZE)

    def upright(self, name: str, x: float, y: float) -> None:
        """The same on a vertical wire, reading upwards from y."""
        self.items.append(["label", Q(name), ["at", x, y, 90], effects(VALUE_SIZE, "left", "bottom"), self.uid()])

    def port(self, name: str, kind: str, x: float, y: float, output: bool = False,
             shape: str | None = None) -> None:
        """A local, hierarchical or global label: an input at the left end of a wire or an
        output at its right end. A local one lies on the wire, to the right of x. The name of
        a bus, such as A[0..15], makes it a bus label."""
        if kind == "local":
            self.label(name, x, y)
            return
        self.items.append([PORTS[kind], Q(name), ["shape", shape or ("output" if output else "input")],
                           ["at", x, y, 0 if output else 180],
                           effects(1.27, "left" if output else "right"), self.uid()])

    def note(self, text: str, x: float, y: float, size: float = VALUE_SIZE) -> None:
        self.items.append(["text", Q(text), ["exclude_from_sim", "no"], ["at", x, y, 0],
                           effects(size, "left", "bottom"), self.uid()])

    # -- symbols
    def symbol(self, lib_id: str, x: float, y: float, ref: str, pins: Iterable[str],
               fields: Mapping[str, str], texts: Mapping[str, Text], rot: int = 0, unit: int = 1,
               mirror: bool = False) -> None:
        """Every field is stored; the ones in `texts` are shown. `mirror` swaps left and right after the rotation;
        give the texts of a mirrored symbol without a justification."""
        power = ref.startswith("#")

        def placed(key: str, value: str) -> Node:
            t = texts.get(key)
            if t is None:
                return prop(key, value, (x, y, 0), True)
            angle = 90 if (rot in (90, 270)) != t.upright else 0        # relative to the symbol
            return prop(key, value, (t.x, t.y, angle), False, t.size, *t.justify)
        self.items.append([
            "symbol", ["lib_id", Q(lib_id)], ["at", x, y, rot], *([["mirror", "y"]] if mirror else []), ["unit", unit], ["body_style", 1],
            ["exclude_from_sim", "no"], ["in_bom", "no" if power else "yes"],
            ["on_board", "no" if power else "yes"], ["in_pos_files", "yes"], ["dnp", "no"],
            self.uid(),
            *(placed(k, v) for k, v in {"Reference": ref, **fields}.items()),
            *[["pin", Q(number), self.uid()] for number in pins],
            ["instances", ["project", Q(self.project),
                           ["path", Q(self.path), ["reference", Q(ref)], ["unit", unit]]]]])
        self.xs.append(x)
        self.ys.append(y)

    def ic(self, lib_id: str, x: float, y: float, ref: str, value: str, footprint: str, pins: int,
           ref_y: float) -> None:
        self.symbol(lib_id, x, y, ref, map(str, range(1, pins + 1)),
                    {"Value": value, "Footprint": footprint, "Datasheet": "", "Description": ""},
                    {"Reference": Text(x, ref_y, 1.27), "Value": Text(x, ref_y + 2.3, 1.27)})

    def part(self, p: Part, ref: str, x: float, y: float, rot: int, texts: Mapping[str, Text],
             pins: Iterable[str] = "12", mirror: bool = False) -> None:
        """Place a gigalib part with all its fields. Its Value is the part number, which
        stays hidden unless `texts` places it (only the inductor does)."""
        self.parts.add(p.symbol)
        self.symbol(p.symbol, x, y, ref, pins, {"Value": p.mpn, **p.fields}, texts, rot, mirror=mirror)

    def rail(self, net: str, x: float, y: float, rot: int = 0, beside: bool = False) -> None:
        """A power symbol. GND can lie down or hang upwards: `rot` 270 points left, 90 right,
        180 up. `beside` puts the name to the right of the arrow, where there is no room above it."""
        # Power symbols keep KiCad's standard 50 mil net name.
        side = max(6.08, 0.55 * len(net) + 2.5) if rot != 90 else -max(6.08, 0.55 * len(net) + 3.8)     # lying down: beyond the arrow
        side += (1.27 if side > 0 else -1.27) if net in self.local else 0       # and KiCad marks a local one in front of its name
        tx, ty = (x, y + 4.6) if is_ground(net) else (x + side, y) if rot else (x, y - 4.3)
        text = Text(tx, ty, 1.27)
        if is_ground(net) and rot == 180:
            text = Text(x, y - 4.6, 1.27)
        elif is_ground(net) and rot:
            text = Text(x + (4.6 if rot == 90 else -4.6), y, 1.27, upright=True)
        elif beside:
            text = Text(x + (3.302 if net in self.local else 1.27), y - 1.27, 1.27, LEFT)
        ref = f"#PWR{self.pwr:04d}"
        self.pwr += 1
        self.nets.add(net)
        self.symbol(f"a7_board:{net}", x, y, ref, "1",
                    {"Value": net, "Footprint": "", "Datasheet": "", "Description": ""},
                    {"Value": text}, rot)

    def ground(self, x: float, y: float) -> None:
        self.wire((x, y), (x, self.gnd))
        self.rail("GND", x, self.gnd)

    def cap(self, c: Cap, ref: int, x: float, y: float, tight: bool = False) -> None:
        """Upright, pin 1 on top. Tantalums also show their part number. `tight` puts the text
        above and below the plates instead of beside them, for a pitch of 5.08 mm."""
        side, up, down = (0.6, 1.6, 1.55) if tight else (2.1, 0.4, 1.2)
        beside = 2.1 if c.esr else side                     # a polarized one has its plus there
        texts = {"Reference": Text(x + beside, y - up, 1, LEFT)}
        shown = ("Capacitance", "Voltage", "Value" if c.esr else "Dielectric")
        for i, key in enumerate(shown):
            texts[key] = Text(x + side, y + down + 1.05 * i, justify=LEFT)
        self.part(c, f"C{ref}", x, y, 270, texts)

    def cap_flat(self, c: Cap, ref: int, x: float, y: float) -> None:
        """Lying down, pin 1 on the right, with upright text below the plates."""
        texts = {"Reference": Text(x + 1.6, y + 0.6, 1, LEFT, True)}
        for i, key in enumerate(("Capacitance", "Voltage", "Dielectric")):
            texts[key] = Text(x - 1.55 - 1.05 * i, y + 0.6, justify=LEFT, upright=True)
        self.part(c, f"C{ref}", x, y, 180, texts)

    def cap_to_ground(self, c: Cap, ref: int, x: float, y_from: float, y: float) -> None:
        """Wire from y_from down to a cap centred on y, then on to the GND line."""
        self.cap(c, ref, x, y)
        if y_from != y - 2.54:
            self.wire((x, y_from), (x, y - 2.54))
        self.ground(x, y + 2.54)

    def resistor(self, r: Resistor, ref: int, x: float, y_top: float, y: float, y_bottom: float,
                 text_left: bool = False) -> None:
        """Upright, pin 1 on top, centred on y and wired to y_top and y_bottom."""
        texts = {"Reference": Text(x + 2, y - 1.27, 1.27, LEFT), "Spec": Text(x + 2, y + 1.27, justify=LEFT)}
        if text_left:
            texts = {"Reference": Text(x - 1.27, y - 1.016, 1.27, RIGHT),
                     "Spec": Text(x - 1.524, y + 0.508, justify=RIGHT)}
        self.part(value_only(r), f"R{ref}", x, y, 270, texts)
        self.wire((x, y_top), (x, y - 2.54))
        self.wire((x, y + 2.54), (x, y_bottom))

    def resistor_flat(self, r: Resistor, ref: int, x: float, y: float, beside: bool = False) -> None:
        """Lying down, pin 1 on the right. `beside` puts the designator and the value left and right of
        it, on top of the wire, for resistors on lines that are close together."""
        texts = {"Reference": Text(x, y - 2.2, 1.27), "Spec": Text(x, y + 1.9)}
        if beside:                                  # a part turned by 180 mirrors the justification
            texts = {"Reference": Text(x - 2.794, y - 1.016, 1.27, LEFT), "Spec": Text(x + 2.794, y - 0.889, justify=RIGHT)}
        self.part(value_only(r), f"R{ref}", x, y, 180, texts)

    def coil(self, ind: Inductor, ref: int, x: float, y: float) -> None:
        """Lying down, pin 1 on the left."""
        self.part(ind, f"L{ref}", x, y, 0, {"Reference": Text(x, y - 4.2, 1),
                                            "Spec": Text(x, y - 2.7), "Value": Text(x, y - 1.6)})

    # -- capacitor banks: (ref, cap) from left to right
    def input_bank(self, net: str, caps: Sequence[tuple[int, Cap]], x_last: float, x_end: float,
                   rail_y: float, pitch: float = PITCH, stagger: float = 0) -> None:
        """The last cap sits at x_last and the bus ends at x_end.

        `stagger` drops every other cap, starting with the one next to the IC."""
        n = len(caps)
        xs = [x_last - pitch * (n - 1 - i) for i in range(n)]
        self.rail(net, xs[0], rail_y)
        self.wire((xs[0], self.bus), (xs[0], rail_y))
        for i, ((ref, c), x) in enumerate(zip(caps, xs)):
            drop = stagger if (n - 1 - i) % 2 == 0 else 0
            self.cap_to_ground(c, ref, x, self.bus, self.bus + 5.08 + drop)
            self.wire((x, self.bus), (xs[i + 1] if i + 1 < n else x_end, self.bus))
            self.junction(x, self.bus)

    def output_bank(self, net: str, caps: Sequence[tuple[int, Cap]], x_from: float, x_first: float,
                    rail_y: float, pitch: float = PITCH, stagger: float = 0) -> None:
        """The bus starts at x_from; the rail symbol sits on the last cap."""
        x = x_from
        for i, (ref, c) in enumerate(caps):
            self.wire((x, self.bus), (x_first + pitch * i, self.bus))
            x = x_first + pitch * i
            drop = stagger if i % 2 == 0 else 0
            self.cap_to_ground(c, ref, x, self.bus, self.bus + 5.08 + drop)
            self.junction(x, self.bus)
        self.wire((x, rail_y), (x, self.bus))
        self.rail(net, x, rail_y)
