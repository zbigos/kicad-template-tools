"""The IC symbol and the layout: input left, output right, ground at the bottom."""
import math
from typing import TYPE_CHECKING

from kicad_blocks import Cap, Field, Node, Pin, Sheet, Text, lib_symbol, style

from .limits import Limits

if TYPE_CHECKING:
    from .regulator import NegativeLdo

PITCH, STAGGER = 7.62, 5.08


def symbol_name(lim: Limits) -> str:
    return "a7_board:" + lim.value.split("/")[0].rstrip("R").removesuffix("SX")


def library_symbol(lim: Limits) -> Node:
    body: Node = ["rectangle", ["start", -10.16, 10.16], ["end", 10.16, -10.16], *style(0.254, "background")]
    p = lim.pins
    pins: list[Pin] = []
    for numbers, kind, at, name in (
            (p.in_, "power_in", (-12.7, 7.62, 0), "IN"), ((p.en,), "input", (-12.7, 2.54, 0), lim.en_pin),
            (p.out, "power_out", (12.7, 7.62, 180), "OUT"), ((p.fb,), "input", (12.7, 0, 180), "FB"),
            ((p.nr,), "passive", (12.7, -7.62, 180), "NR/SS"), (p.gnd, "power_in", (0, -12.7, 90), "GND")):
        for i, number in enumerate(n for n in numbers if n):
            pins.append(Pin(kind if i == 0 else "passive", at, 2.54, name, number, hidden=i > 0))
    pins += [Pin("no_connect", (-10.16, -7.62, 0), 2.54, "NC", n, hidden=True) for n in p.nc]
    return lib_symbol(symbol_name(lim), Field("Reference", "U"), Field("Value", lim.value, (0, 0, 0)),
                      [Field("Footprint", lim.footprint, hidden=True)], [[body]], pins, name_offset=1.016)


def width(name: str, size: float = 1.27) -> float:
    """Room for a label, rounded up to the grid."""
    return math.ceil((0.95 * size * len(name) + 1.27) / 1.27) * 1.27


def upright(s: Sheet, c: Cap, ref: int, x: float, y_from: float, y: float) -> None:
    """From a negative rail at y_from through a cap centred on y to GND. A polarized cap is
    turned so that its plus (pin 1) is at GND."""
    if c.esr is None:
        s.cap_to_ground(c, ref, x, y_from, y)
        return
    texts = {"Reference": Text(x + 2.1, y - 0.4, 1, ("left",))}
    for i, key in enumerate(("Capacitance", "Voltage", "Value")):
        texts[key] = Text(x + 2.1, y + 1.2 + 1.05 * i, justify=("left",))
    s.part(c, f"C{ref}", x, y, 90, texts)
    if y_from != y - 2.54:
        s.wire((x, y_from), (x, y - 2.54))
    s.ground(x, y + 2.54)


def draw(d: "NegativeLdo", s: Sheet) -> None:
    s.gnd = 114.3
    ic_y = 88.9
    lx = draw_input(d, s, 63.5, ic_y)
    ic_x = lx + 12.7
    pins = d.LIMITS.pins
    count = sum(map(len, (pins.in_, pins.out, pins.gnd, pins.nc))) + 2 + bool(pins.nr)
    s.ic(symbol_name(d.LIMITS), ic_x, ic_y, f"U{d.ref_u}", d.LIMITS.value, d.LIMITS.footprint, count,
         ic_y - 15.24)
    s.wire((ic_x, ic_y + 12.7), (ic_x, s.gnd))
    s.rail("GND", ic_x, s.gnd)
    state = f"{d.en_signal}: {d.LIMITS.en_note}" if d.en_signal else "always on"
    s.note(f"{d.out_rail} = -{d.LIMITS.vref:g} V x (1 + {d.fb.top.ohms / 1e3:.4g}/"
           f"{d.fb.bottom.ohms / 1e3:.4g}) = -{d.LIMITS.vref * d.fb.gain:.3f} V\n{d.LIMITS.pins.en and state}",
           ic_x - 10.16, s.gnd + 10.16)
    draw_output(d, s, lx + 25.4, ic_y)


def draw_input(d: "NegativeLdo", s: Sheet, left: float, ic_y: float) -> float:
    """Input bank, then EN. Returns the x of the pins."""
    vin, en = ic_y - 7.62, ic_y - 2.54
    xs = [left + PITCH * i for i in range(len(d.cin))]
    room = width(d.en_signal) + 12.7 if d.en_signal else 12.7
    lx = xs[-1] + math.ceil(room / 2.54) * 2.54
    s.wire((xs[0], vin - 5.08), (xs[0], vin))
    s.rail(d.in_rail, xs[0], vin - 5.08)
    s.wire(*((x, vin) for x in xs))
    for i, (c, x) in enumerate(zip(d.cin, xs)):
        upright(s, c, d.ref_c + i, x, vin, ic_y + (STAGGER if i % 2 else 0))
        s.junction(x, vin)
    tie = lx - 5.08
    if d.en_signal:
        start = lx - (width(d.en_signal) if d.en_signal_type == "local" else 2.54)
        s.wire((xs[-1], vin), (lx, vin))
        s.wire((lx, en), (start, en))
        s.port(d.en_signal, d.en_signal_type, start, en)
    elif d.LIMITS.en_high_is_off:
        s.wire((xs[-1], vin), (lx, vin))
        s.wire((lx, en), (tie, en))
        s.ground(tie, en)
    else:
        s.wire((xs[-1], vin), (tie, vin), (lx, vin))
        s.wire((lx, en), (tie, en), (tie, vin))
        s.junction(tie, vin)
    return lx


def draw_output(d: "NegativeLdo", s: Sheet, rx: float, ic_y: float) -> None:
    out, fb, nr = ic_y - 7.62, ic_y, ic_y + 7.62
    first = d.ref_c + len(d.cin)
    if d.c_nr:
        nr_x = rx + 10.16
        s.wire((rx, nr), (nr_x, nr))
        s.small_net(d.inner_net("NR"), rx + 0.635, nr)
        upright(s, d.c_nr, first, nr_x, nr, nr + 5.08)
        first += 1
    elif d.LIMITS.pins.nr:
        s.no_connect(rx, nr)

    # Divider, with CFF beside the top resistor
    div_x = rx + 22.86
    s.wire((rx, fb), (div_x, fb))
    s.small_net(d.inner_net("FB"), rx + 0.635, fb)
    s.resistor(d.fb.top, d.ref_r, div_x, out, ic_y - 3.81, fb)
    s.resistor(d.fb.bottom, d.ref_r + 1, div_x, fb, ic_y + 6.35, s.gnd)
    s.rail("GND", div_x, s.gnd)
    s.junction(div_x, fb)
    s.junction(div_x, out)
    end = div_x
    if d.c_ff:
        end = div_x + 10.16
        s.cap(d.c_ff, first, end, ic_y - 3.81)
        s.wire((end, out), (end, ic_y - 6.35))
        s.wire((end, ic_y - 1.27), (end, fb), (div_x, fb))
        first += 1

    xs = [end + 12.7 + PITCH * i for i in range(len(d.cout))]
    s.wire((rx, out), (div_x, out))
    if d.c_ff:
        s.wire((div_x, out), (end, out), (xs[0], out))
        s.junction(end, out)
    else:
        s.wire((div_x, out), (xs[0], out))
    s.wire(*((x, out) for x in xs))
    for i, (c, x) in enumerate(zip(d.cout, xs)):
        upright(s, c, first + i, x, out, ic_y - 2.54 + (STAGGER if i % 2 else 0))
        s.junction(x, out)
    s.wire((xs[-1], out - 5.08), (xs[-1], out))
    s.rail(d.out_rail, xs[-1], out - 5.08)
