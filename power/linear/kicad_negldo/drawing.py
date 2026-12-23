"""The IC symbol and the layout: input left, output right, ground at the bottom."""
import math
from typing import TYPE_CHECKING

from kicad_blocks import Cap, Node, Sheet, Text
from kicad_blocks.symbols import gigalib_symbol, library_pins

from .limits import Limits

if TYPE_CHECKING:
    from .regulator import NegativeLdo

PITCH, STAGGER = 7.62, 5.08
LIBRARY = "TI_LDO"                  # gigalib's symbol library of the regulators


def library_symbol(lim: Limits) -> Node:
    """gigalib's own symbol of the part."""
    return gigalib_symbol(f"{LIBRARY}:{lim.value}")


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
    symbol = library_symbol(d.LIMITS)
    assert isinstance(symbol, list)
    pins = library_pins(symbol)
    at: dict[str, tuple[float, float]] = {}      # name -> where the symbol has the pin
    for p in pins:
        at.setdefault(p.name, (p.x, p.y))
    reach = -at["IN"][0]                        # pin ends, from the middle
    lx = draw_input(d, s, 63.5, ic_y)
    ic_x = lx + reach
    s.symbol(f"{LIBRARY}:{d.LIMITS.value}", ic_x, ic_y, f"U{d.ref_u}", [p.number for p in pins],
             {"Value": d.LIMITS.value, "Footprint": d.LIMITS.footprint, "Datasheet": "", "Description": ""},
             {"Reference": Text(ic_x, ic_y - 10.16, 1.27), "Value": Text(ic_x, ic_y - 7.86, 1.27)})
    gnd_x, gnd_y = ic_x + at["GND"][0], ic_y - at["GND"][1]
    s.wire((gnd_x, gnd_y), (gnd_x, s.gnd))
    s.rail("GND", gnd_x, s.gnd)
    state = f"{d.en_signal}: {d.LIMITS.en_note}" if d.en_signal else "always on"
    s.note(f"{d.out_rail} = -{d.LIMITS.vref:g} V x (1 + {d.fb.top.ohms / 1e3:.4g}/"
           f"{d.fb.bottom.ohms / 1e3:.4g}) = -{d.LIMITS.vref * d.fb.gain:.3f} V\n{state}",
           ic_x - reach, s.gnd + 10.16)
    draw_output(d, s, ic_x, ic_y, at)


def draw_input(d: "NegativeLdo", s: Sheet, left: float, ic_y: float) -> float:
    """Input bank, then EN. Returns the x of the pins."""
    vin, en = ic_y - 2.54, ic_y
    xs = [left + PITCH * i for i in range(len(d.cin))]
    room = width(d.en_signal) + 12.7 if d.en_signal else 12.7
    lx = xs[-1] + math.ceil(room / 2.54) * 2.54
    s.wire((xs[0], vin - 5.08), (xs[0], vin))
    s.rail(d.in_rail, xs[0], vin - 5.08)
    s.wire(*((x, vin) for x in xs))
    for i, (c, x) in enumerate(zip(d.cin, xs)):
        upright(s, c, d.ref_c + i, x, vin, ic_y + 5.08 + (STAGGER if i % 2 else 0))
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


def draw_output(d: "NegativeLdo", s: Sheet, ic_x: float, ic_y: float,
                at: dict[str, tuple[float, float]]) -> None:
    """NR cap, then the divider with CFF beside it, then the output bank. The pins are 2.54
    apart, so the divider's tap sits lower than the FB pin."""
    rx = ic_x + at["OUT"][0]
    out, fb, tap = ic_y - at["OUT"][1], ic_y, ic_y + 7.62
    feedback = "FB" if "FB" in at else "ADJ"
    first = d.ref_c + len(d.cin)
    nr_name = next((name for name in at if name.startswith("NR")), None)
    if nr_name:
        nr = ic_y - at[nr_name][1]
        if d.c_nr:
            nr_x = rx + 10.16
            s.wire((rx, nr), (nr_x, nr))
            s.small_net(d.inner_net("NR"), rx + 0.635, nr)
            upright(s, d.c_nr, first, nr_x, nr, nr + 7.62)
            first += 1
        else:
            s.no_connect(rx, nr)

    turn_x = rx + 22.86
    div_x = turn_x + 5.08
    if feedback == "FB":
        s.wire((rx, fb), (turn_x, fb), (turn_x, tap), (div_x, tap))
        s.small_net(d.inner_net("FB"), rx + 0.635, fb)
    else:                                       # LM2991: ADJ is at the bottom of the symbol
        x, y = ic_x + at["ADJ"][0], ic_y - at["ADJ"][1]
        low = y + 7.62
        s.wire((x, y), (x, low), (turn_x, low), (turn_x, tap), (div_x, tap))
        s.small_net(d.inner_net("FB"), rx + 0.635, low)
    s.resistor(d.fb.top, d.ref_r, div_x, out, ic_y + 2.54, tap)
    s.resistor(d.fb.bottom, d.ref_r + 1, div_x, tap, tap + 7.62, s.gnd)
    s.rail("GND", div_x, s.gnd)
    s.junction(div_x, tap)
    s.junction(div_x, out)
    end = div_x
    if d.c_ff:
        end = div_x + 10.16
        s.cap(d.c_ff, first, end, ic_y + 2.54)
        s.wire((end, out), (end, ic_y))
        s.wire((end, ic_y + 5.08), (end, tap), (div_x, tap))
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
        upright(s, c, first + i, x, out, ic_y + 5.08 + (STAGGER if i % 2 else 0))
        s.junction(x, out)
    s.wire((xs[-1], out - 5.08), (xs[-1], out))
    s.rail(d.out_rail, xs[-1], out - 5.08)
