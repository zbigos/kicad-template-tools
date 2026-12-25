"""The layout that the 45..60 V microBUCK templates share."""
from collections.abc import Iterator

from kicad_blocks import Cap, Sheet

from .microbuck_drawing import CAPS, LX, RX, STAGGER, X, Y, draw_boot, draw_enable, place, room
from .wide import Wide

PITCH = 6.35                        # between the columns of parts on the left
GND_MIN = Y + 48.26                 # the one line of all the GND symbols is here, or below a taller symbol


def draw_left(d: Wide, s: Sheet) -> float:
    """The parts to ground of the left-hand pins, each in a column with its own GND symbol, all of them left
    of the net names. Returns the leftmost one."""
    parts = d.left_parts()
    x = LX - max(room(d.inner_net(pin)) for pin, _, _ in parts) - 1.27 + PITCH
    for i, (pin, row, part) in enumerate(parts):
        y, name = Y + 2.54 * row, d.inner_net(pin)
        x -= PITCH
        s.wire((x, y), (LX, y))
        if part is not None:
            s.small_net(name, LX - room(name), y)
        centre = s.gnd - 12.7 + 5.08 * (i % 2)     # every other one lower
        if part is None:                                # tied to ground
            s.wire((x, y), (x, s.gnd))
        elif isinstance(part, Cap):
            refs = {"VDD": d.ref_c + 1, "VDRV": d.ref_c + 2, "SS": d.ref_c + 3}
            s.cap(part, refs[pin], x, centre)
            s.wire((x, y), (x, centre - 2.54))
            s.wire((x, centre + 2.54), (x, s.gnd))
        else:
            refs = {"MODE": d.ref_r + 2, "FSW": d.ref_r + 3, "ILIM": d.ref_r + 5}
            s.resistor(part, refs[pin], x, y, centre, s.gnd, text_left=True)
        s.rail("GND", x, s.gnd)
    return x


def draw_common(d: Wide, s: Sheet, rows: dict[str, int], bottom: float) -> Iterator[int]:
    """The symbol, its supply pins, the input side and boot. rows: pin -> row of EN and GL; bottom: where the
    symbol's ground pins end.     Returns the designators for further resistors."""
    s.gnd = max(GND_MIN, bottom + 2.54)
    place(d, s, 30)
    for gx in (X - 5.08, X + 5.08):
        s.wire((gx, bottom), (gx, s.gnd))
        s.rail("GND", gx, s.gnd)
    s.no_connect(RX, Y + 2.54 * rows["GL"])

    used = 5 + any(pin == "ILIM" and part is not None for pin, _, part in d.left_parts())
    refs_r = iter(range(d.ref_r + used, 10000))
    left = draw_left(d, s)
    vcin, x = Y + 2.54, LX - 5.08                       # EN joins VCIN from below
    left = draw_enable(d, s, left, Y + 2.54 * rows["EN"], vcin)
    left = draw_vcin(d, s, left - 12.7, vcin, next(refs_r))
    s.bus = Y
    first = d.ref_c + 4 + len(d.cout)
    s.input_bank(d.in_rail, list(enumerate(d.cin, first)), left - 10.16, LX, Y - 5.08, CAPS, STAGGER)
    draw_boot(d, s)
    return refs_r


def draw_vcin(d: Wide, s: Sheet, x: float, y: float, ref_r: int) -> float:
    """VIN - resistor - VCIN, with the pin's own capacitor in the column at x. Returns where it leaves VIN."""
    r, up = x - 7.62, x - 17.78
    s.wire((LX, y), (x, y), (r + 2.54, y))
    s.junction(x, y)
    s.resistor_flat(d.r_vcin, ref_r, r, y, beside=True)
    s.wire((r - 2.54, y), (up, y), (up, Y))
    s.junction(up, Y)
    s.small_net(d.inner_net("VCIN"), LX - room(d.inner_net("VCIN")) - 5.08, y)
    centre = s.gnd - 10.16
    s.cap(d.vcin, d.ref_c + 4 + len(d.cout) + len(d.cin), x, centre)
    s.wire((x, y), (x, centre - 2.54))
    s.wire((x, centre + 2.54), (x, s.gnd))
    s.rail("GND", x, s.gnd)
    return up


def extra_caps(d: Wide) -> Iterator[int]:
    return iter(range(d.ref_c + 5 + len(d.cout) + len(d.cin), 10000))


def title(d: Wide, s: Sheet, limit: str) -> None:
    mode = {"ccm": "forced PWM", "skip": "power save", "ultrasonic": "ultrasonic power save"}[d.mode]
    s.note(f"U{d.ref_u}: {d.fsw:g} kHz, {mode}, {limit}", X - 17.78, s.gnd + 11.43)
