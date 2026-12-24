"""The layout: filters above the chip, supplies, USB and EEPROM on the left, the bus on the right, the crystal below."""
import math
from collections.abc import Sequence
from typing import TYPE_CHECKING

from kicad_blocks import Cap, Part, Sheet, Text
from kicad_blocks.sheet import LEFT as FROM_LEFT
from kicad_blocks.sheet import VALUE_SIZE, value_only
from kicad_blocks.signals import box, bus_label, collect, netclass, width

if TYPE_CHECKING:
    from ft232h_gen import Ft232h

# gigalib's symbol: middle to pin ends, rows from VREGIN, places of the pins on top and below
ROW, HALF = 2.54, 30.48
VCCD_ROW, VCCIO_ROW, RESET_ROW, DP_ROW, DN_ROW, ROM_ROW, BOTTOM_ROW = 6, 7, 12, 15, 16, 23, 29
SIGNAL_ROWS = (*range(8), *range(10, 20))          # ADBUS0 to 7, ACBUS0 to 9
SENSE, CLOCK_PIN = 15, 13
VPHY, VPLL, TOP_PINS = -12.7, 0, -5.08
OSCI, OSCO, REF, VCCA, VCORE, TEST, GND = -10.16, -5.08, 0, 7.62, 13.97, 16.51, 19.05
TRUNK = 7.62                                            # the 3.3 V wire, left of the pins
FILTER, FEED = -20.32, -30.48                           # filtered node and the 3.3 V wire above, from the VREGIN row
PITCH = 5.08
# EEPROM: its symbol's middle to the pin ends, and the distance of its signal pins from the chip's
ROM_HALF, ROM_X = 10.16, 21.59
SERIES, START, DROP = 8.89, 21.59, 17.78                # from the pins: resistors, names of the bus, where VBUS_GOOD goes down


def draw(d: "Ft232h", s: Sheet) -> None:
    supply = 12.7 if d.power == "bus" else 0
    left = max(TRUNK + PITCH * len(d.c_vcc) + 5.08, TRUNK + PITCH * len(d.c_supply) + 5.08 + supply, ROM_X + 2 * ROM_HALF + 13.97,
               24.13 + max(width(n) for n in d.usb_nets), 33.02)
    pins = round((12.7 + left) / 1.27) * 1.27
    cx, y = pins + HALF, 66.04
    s.symbol(d.ic.symbol, cx, y, f"U{d.ref_u}", map(str, range(1, 50 if "49:GND" in d.ic.fields["Pinout"] else 49)),
             {"Value": d.ic.mpn, **d.ic.fields},
             {"Reference": Text(cx + 2.54, y - 6.9, 1.27, FROM_LEFT), "Value": Text(cx + 2.54, y - 4.6, 1.27, FROM_LEFT)})
    refs = Refs(d.ref_r, d.ref_c)
    draw_supply(d, s, refs, pins, y)
    draw_filters(d, s, refs, pins, cx, y)
    draw_usb(d, s, pins, y)
    if d.rom:
        draw_eeprom(d, s, d.rom, refs, pins, y + ROW * ROM_ROW)
    else:
        for i in range(3):
            s.no_connect(pins, y + ROW * (ROM_ROW + i))
    draw_bottom(d, s, refs, cx, y + ROW * BOTTOM_ROW)
    draw_bus(d, s, refs, cx + HALF, y)
    s.note("\n".join(d.notes()), cx + HALF, y + ROW * BOTTOM_ROW + 6)


class Refs:
    """Counts the designators."""

    def __init__(self, r: int, c: int) -> None:
        self.r, self.c = r - 1, c - 1

    def res(self) -> int:
        self.r += 1
        return self.r

    def cap(self) -> int:
        self.c += 1
        return self.c


def hang(s: Sheet, c: Cap, ref: int, x: float, y: float) -> None:
    """A capacitor from a wire at y down to its own GND symbol, with its text above and below the plates."""
    s.wire((x, y), (x, y + 1.27))
    s.cap(c, ref, x, y + 3.81, tight=True)
    s.wire((x, y + 6.35), (x, y + 8.89))
    s.rail("GND", x, y + 8.89)


def bank(s: Sheet, caps: Sequence[Cap], refs: Refs, x: float, y: float) -> float:
    """Capacitors from x to the left, the first one on the right. Ends the wire at each. Returns the last x."""
    for i, c in enumerate(caps):
        at = x - PITCH * i
        if i:
            s.wire((at + PITCH, y), (at, y))
        s.junction(at, y)
        hang(s, c, refs.cap(), at, y)
    return x - PITCH * (len(caps) - 1)


def flat(s: Sheet, p: Part, ref: str, x: float, y: float) -> None:
    """A resistor or bead lying in a wire, from x - 2.54 to x + 2.54."""
    s.part(p, ref, x, y, 0, {"Reference": Text(x, y - 2.2, 1.27), "Spec": Text(x, y + 1.9)})


def between(s: Sheet, p: Part, ref: str, x: float, y: float) -> None:
    """The same between two other wires, with its text on the wire to the right."""
    s.part(p, ref, x, y, 0, {"Reference": Text(x + 2.9, y - 0.95, 1.27, FROM_LEFT), "Spec": Text(x + 2.9, y + 0.75, justify=FROM_LEFT)})


# ---------------------------------------------------------------- supplies
def draw_supply(d: "Ft232h", s: Sheet, refs: Refs, pins: float, y: float) -> None:
    """VCCD and VCCIO on the 3.3 V trunk, which goes up to the filters and down to the pull-up of RESET#."""
    x, vccd, vccio = pins - TRUNK, y + ROW * VCCD_ROW, y + ROW * VCCIO_ROW
    s.wire((pins, vccd), (x, vccd))
    s.wire((pins, vccio), (x, vccio))
    s.junction(x, vccd)
    s.junction(x, vccio)
    s.wire((x, vccd), (x, vccio))
    first = x - 5.08
    s.wire((x, vccd), (first, vccd))
    bank(s, d.c_vcc, refs, first, vccd)
    if d.power == "3v3":
        s.wire((pins, y), (x, y))
        s.junction(x, y)
        s.wire((x, y), (x, vccd))
        s.wire((x, y), (x, y + FEED))
    else:
        s.wire((x, vccd), (x, y + FEED))
        s.wire((pins, y), (first, y))                       # in the room above the capacitors of VCCD
        end = bank(s, d.c_supply, refs, first, y)
        if d.power == "bus":
            s.wire((end, y), (end - 5.08, y))
            s.part(d.fb, f"FB{d.ref_fb + 2}", end - 7.62, y, 0,
                   {"Reference": Text(end - 7.62, y + 3.0, 1.27), "Spec": Text(end - 7.62, y + 4.6)})
            s.small_net(d.inner_net("VREGIN"), x + 0.5, y)
            s.wire((end - 10.16, y), (end - 12.7, y))
            end -= 12.7
        clear = x - math.ceil((0.55 * len(d.supply) + 1.27) / 1.27) * 1.27
        if clear < end:                                     # a long name must not reach the 3.3 V wire
            s.wire((end, y), (clear, y))
            end = clear
        s.wire((end, y), (end, y - 2.54))
        s.rail(d.supply, end, y - 2.54)
    # RESET#
    reset = y + ROW * RESET_ROW
    s.resistor(d.r["reset"], refs.res(), x, vccio, vccio + 6.35, reset)
    s.wire((pins, reset), (x, reset))
    if d.reset_net:
        s.junction(x, reset)
        s.wire((x, reset), (x - 5.08, reset))
        s.port(d.reset_net, "global", x - 5.08, reset)
        s.xs.append(x)
    else:
        s.small_net(d.inner_net("RESET_N"), x + 0.3, reset)


def draw_filters(d: "Ft232h", s: Sheet, refs: Refs, pins: float, cx: float, y: float) -> None:
    """Beads hang from the 3.3 V wire above VPHY and VPLL."""
    x, feed, node = pins - TRUNK, y + FEED, y + FILTER
    s.wire((x, feed), (x, feed - 2.54))
    s.junction(x, feed)
    s.rail(d.vcc, x, feed - 2.54)
    a, b = cx + VPHY, cx + VPLL
    s.wire((x, feed), (a, feed))
    s.junction(a, feed)
    s.wire((a, feed), (b, feed))
    for i, (at, net) in enumerate(((a, "VPHY"), (b, "VPLL"))):
        s.wire((at, feed), (at, feed + 2.54))
        s.part(d.fb, f"FB{d.ref_fb + i}", at, feed + 5.08, 270,
               {"Reference": Text(at + 2, feed + 4.2, 1.27, FROM_LEFT), "Spec": Text(at + 2, feed + 6.2, justify=FROM_LEFT)})
        s.wire((at, feed + 7.62), (at, node))
        s.junction(at, node)
        s.wire((at, node), (at, y + TOP_PINS))
        side = at - 7.62
        s.wire((at, node), (side, node))
        s.small_net(d.inner_net(net), side + 0.9, node)
        hang(s, d.c_100n, refs.cap(), side, node)


# ---------------------------------------------------------------- USB and EEPROM
def draw_usb(d: "Ft232h", s: Sheet, pins: float, y: float) -> None:
    rows = [y + ROW * DP_ROW, y + ROW * DN_ROW]
    local = d.usb_type == "local"
    end = pins - (width(max(d.usb_nets, key=len)) + 7.62 if local else 15.24)
    for net, row in zip(d.usb_nets, rows):
        s.wire((pins, row), (end, row))
        s.port(net, d.usb_type, end + 0.6 if local else end, row, shape="bidirectional")
        if not d.no_netclasses:
            netclass(s, d.usb_class, pins - 3.81, row)
    box(s, end + (0 if local else 1.27), rows[0] - 3.4, pins - 1.27, rows[1] + 1.27, d.usb_class)


def draw_eeprom(d: "Ft232h", s: Sheet, rom: Part, refs: Refs, pins: float, y: float) -> None:
    """Mirrored, so that CS, CLK and DI run straight to the chip. DO comes back through its resistor."""
    signals = pins - ROM_X
    x = signals - ROM_HALF
    numbers = [p.split(":")[0] for p in rom.fields["Pinout"].split()]
    s.symbol(rom.symbol, x, y, f"U{d.ref_u + 1}", numbers, {"Value": rom.mpn, **rom.fields},
             {"Reference": Text(x, y - 6.6, 1.27), "Value": Text(x, y - 4.3, 1.27)}, mirror=True)
    data, back = y + 2 * ROW, y + 3 * ROW
    turn = pins - 5.08
    for row, net in ((y, "EECS"), (y + ROW, "EECLK")):
        s.wire((signals, row), (pins, row))
        s.small_net(d.inner_net(net), turn - 7.62, row)
    s.wire((signals, data), (turn, data), (pins, data))
    s.small_net(d.inner_net("EEDATA"), turn - 7.62, data)
    s.junction(turn, data)
    pull = signals + 6.35
    s.wire((signals, back), (pull, back), (turn - 7.62, back))
    s.part(value_only(d.r["do"]), f"R{refs.res()}", turn - 5.08, back, 0,           # its text below, clear of EEDATA
           {"Reference": Text(turn - 5.08, back + 2.2, 1.27), "Spec": Text(turn - 5.08, back + 3.8)})
    s.wire((turn - 2.54, back), (turn, back), (turn, data))
    s.junction(pull, back)
    s.resistor(d.r["pull"], refs.res(), pull, y - 7.62, y - 3.81, back)
    s.rail(d.vcc, pull, y - 7.62)
    s.small_net(d.inner_net("EEDO"), signals + 0.2, back)
    # supply on the other side
    out = x - ROM_HALF
    s.wire((out, y), (out - 6.35, y))
    s.junction(out - 6.35, y)
    s.wire((out - 6.35, y), (out - 6.35, y - 2.54))
    s.rail(d.vcc, out - 6.35, y - 2.54)
    hang(s, d.c_100n, refs.cap(), out - 6.35, y)
    s.wire((out, back), (out - 1.27, back), (out - 1.27, back + 2.54))
    s.rail("GND", out - 1.27, back + 2.54)


# ---------------------------------------------------------------- below the chip
def draw_bottom(d: "Ft232h", s: Sheet, refs: Refs, cx: float, y: float) -> None:
    """y is where the pins end."""
    level = y + 16.51
    b = cx + OSCO
    xc, a = b - 7.62, b - 15.24
    s.wire((cx + OSCI, y), (cx + OSCI, y + 2.54), (a, y + 2.54), (a, level))
    s.wire((b, y), (b, level))
    s.small_net(d.inner_net("OSCI"), a + 0.4, y + 2.54)
    s.upright(d.inner_net("OSCO"), b, y + 12.7)
    p = d.xtal
    s.symbol(p.symbol, xc, level, f"Y{d.ref_y}", "1234", {"Value": p.mpn, **p.fields},
             {"Reference": Text(xc, level - 6.1, 1.27), "Spec": Text(xc, level - 4.6)})
    s.wire((a, level), (xc - 2.54, level))
    s.wire((xc + 2.54, level), (b, level))
    s.wire((xc, level - 2.54), (xc, level - 3.81), (xc + 3.81, level - 3.81), (xc + 3.81, level + 3.81), (xc, level + 3.81))
    s.wire((xc, level + 2.54), (xc, level + 3.81))
    s.junction(xc, level + 3.81)
    s.wire((xc, level + 3.81), (xc, level + 7.62))
    s.rail("GND", xc, level + 7.62)
    for c, x in zip(d.c_xtal, (a, b)):
        s.junction(x, level)
        hang(s, c, refs.cap(), x, level)
    x = cx + REF
    s.resistor(d.r["ref"], refs.res(), x, y, y + 7.62, y + 11.43)
    s.upright(d.inner_net("REF"), x, y + 5.08)
    s.rail("GND", x, y + 11.43)
    for x, net in ((cx + VCCA, "VCCA"), (cx + VCORE, "VCORE")):
        s.wire((x, y), (x, y + 13.97))
        s.upright(d.inner_net(net), x, y + 13.7)
        hang(s, d.c_100n, refs.cap(), x, y + 13.97)
    s.wire((cx + TEST, y), (cx + TEST, y + 1.27), (cx + GND, y + 1.27))
    s.wire((cx + GND, y), (cx + GND, y + 1.27))
    s.junction(cx + GND, y + 1.27)
    s.wire((cx + GND, y + 1.27), (cx + GND, y + 3.81))
    s.rail("GND", cx + GND, y + 3.81)
    s.ys.append(level + 13.97)


# ---------------------------------------------------------------- signals
def draw_bus(d: "Ft232h", s: Sheet, refs: Refs, pins: float, y: float) -> None:
    start = pins + START
    room = math.ceil((width(max((f"{d.bus}.{n}" for n in d.members), key=len)) + 2.54) / 1.27) * 1.27
    rows: dict[float, str] = {}
    for i, name in enumerate(d.names):
        row = y + ROW * SIGNAL_ROWS[i]
        if i == SENSE and d.sense:
            continue
        if name == "-":
            s.no_connect(pins, row)
            continue
        rows[row] = f"{d.bus}.{name}"
        if i == CLOCK_PIN and d.has_clock:
            s.wire((pins, row), (pins + SERIES - 2.54, row))
            s.small_net(d.inner_net("CLK"), pins + 0.3, row)
            between(s, value_only(d.r["clk"]), f"R{refs.res()}", pins + SERIES, row)
            s.wire((pins + SERIES + 2.54, row), (start, row))
        else:
            s.wire((pins, row), (start, row))
    out = collect(s, rows, start, room, y - 7.62)
    if d.alias:
        s.aliases[d.alias] = d.alias_members
    bus_label(s, d.bus_label(), d.label, *out, "bidirectional")
    if not d.no_netclasses:
        for row in rows:
            netclass(s, d.bus, start - 1.27, row)
    middle = y + ROW * 9                                    # between ADBUS and ACBUS
    for half in ([r for r in rows if r < middle], [r for r in rows if r > middle]):
        if half:
            box(s, start - 2.54, min(half) - 3.4, start + room + 0.8, max(half) + 1.27, d.bus)
    if d.sense:
        draw_sense(d, s, d.sense, refs, pins, y + ROW * SIGNAL_ROWS[SENSE])


def draw_sense(d: "Ft232h", s: Sheet, net: str, refs: Refs, pins: float, row: float) -> None:
    """ACBUS7 is high while USB is plugged in. The wire goes down and leaves below the other signals."""
    s.wire((pins, row), (pins + SERIES - 2.54, row))
    s.small_net(d.inner_net("ACBUS7"), pins + 0.2, row)
    between(s, value_only(d.r["sense"]), f"R{refs.res()}", pins + SERIES, row)
    power, local = d.sense_type == "power", d.sense_type == "local"
    x, out = pins + DROP, row + ROW * (6 if power else 4)
    end = x + (width(net) if local else 2.54)
    s.wire((pins + SERIES + 2.54, row), (x, row), (x, out), (end, out))
    if power:
        s.wire((end, out), (end, out - 2.54))
        s.rail(net, end, out - 2.54)
        return
    s.port(net, d.sense_type, x + 0.6 if local else end, out, output=True, shape="input")
    s.xs.append(end + width(net) + 5.08)
