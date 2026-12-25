"""The IC symbol and the layout: input left, output right, ground at the bottom."""
from typing import TYPE_CHECKING

from kicad_blocks import Cap, Node, Sheet, Text
from kicad_blocks.sheet import name_width
from kicad_blocks.symbols import gigalib_symbol, library_pins

from .limits import Limits

if TYPE_CHECKING:
    from .regulator import NegativeLdo

PITCH, STAGGER = 6.35, 5.08          # capacitors of one bank
CAP_Y = 7.62                         # below the input and output rails
LIBRARY = "TI_LDO"                   # gigalib's symbol library of the regulators


def library_symbol(lim: Limits) -> Node:
    """gigalib's own symbol of the part."""
    return gigalib_symbol(f"{LIBRARY}:{lim.value}")


def room(c: Cap) -> float:
    """Width a capacitor and the text beside it take; polymers also show their part number."""
    return 11.43 if c.esr else 6.35


def upright(s: Sheet, c: Cap, ref: int, x: float, y_from: float, y: float) -> None:
    """From a negative rail at y_from through a cap centred on y to GND. A polarized cap is
    turned so that its plus (pin 1) is at GND."""
    if c.esr is None:
        s.cap_to_ground(c, ref, x, y_from, y)
        return
    right = ("right",)                           # KiCad mirrors it on the turned symbol: reads as left
    texts = {"Reference": Text(x + 2.1, y - 0.4, 1, right)}
    for i, key in enumerate(("Capacitance", "Voltage", "Value")):
        texts[key] = Text(x + 2.1, y + 1.2 + 1.05 * i, justify=right)
    s.part(c, f"C{ref}", x, y, 90, texts)
    s.wire((x, y_from), (x, y - 2.54))
    s.ground(x, y + 2.54)


def thermal_note(d: "NegativeLdo") -> str:
    """Dissipation at the nominal input, and what it adds to the ambient temperature."""
    vin, vout = abs(d.vin), abs(d.vout)
    watts = (vin - vout) * d.iout
    return (f"P = (Vin - Vout) x Iout = ({vin:g} V - {vout:g} V) x {d.iout:g} A = {watts:.2f} W\n"
            f"dT = P x theta JA = {watts:.2f} W x {d.LIMITS.theta_ja:g} C/W = {watts * d.LIMITS.theta_ja:.1f} C "
            f"above ambient")


def draw(d: "NegativeLdo", s: Sheet) -> None:
    symbol = library_symbol(d.LIMITS)
    assert isinstance(symbol, list)
    pins = library_pins(symbol)
    at: dict[str, tuple[float, float]] = {}      # name -> where the symbol has the pin, y up
    for p in pins:
        at.setdefault(p.name, (p.x, p.y))
    y_in = 88.9                                  # the IN and OUT rails
    ic_x, ic_y = 101.6, y_in + at["IN"][1]
    lowest = max(CAP_Y + 2.54 + (STAGGER if max(len(d.cin), len(d.cout)) > 1 else 0), ic_y - at["GND"][1] - y_in)
    s.gnd = y_in + max(lowest + 2.54, 16.51)     # the divider ends 13.97 below the rails
    s.symbol(f"{LIBRARY}:{d.LIMITS.value}", ic_x, ic_y, f"U{d.ref_u}", [p.number for p in pins],
             {"Value": d.LIMITS.value, "Footprint": d.LIMITS.footprint, "Datasheet": "", "Description": ""},
             {"Reference": Text(ic_x, y_in - 6.9, 1.27), "Value": Text(ic_x, y_in - 4.6, 1.27)})
    s.ground(ic_x + at["GND"][0], ic_y - at["GND"][1])
    left = draw_input(d, s, ic_x + at["IN"][0], y_in, ic_y - at["EN" if "EN" in at else "~{ON}/OFF"][1])
    state = f"{d.en_signal}: {d.LIMITS.en_note}" if d.en_signal else "always on"
    s.note(f"{d.out_rail} = -{d.LIMITS.vref:g} V x (1 + {d.fb.top.ohms / 1e3:.4g}/"
           f"{d.fb.bottom.ohms / 1e3:.4g}) = -{d.LIMITS.vref * d.fb.gain:.3f} V, {state}\n{thermal_note(d)}",
           left, s.gnd + 11.43)
    draw_output(d, s, ic_x + at["OUT"][0], y_in, ic_y, at)


def draw_input(d: "NegativeLdo", s: Sheet, pin_x: float, vin: float, en: float) -> float:
    """Input bank beside the IN pin, then EN. Returns the left end."""
    grounded = not d.en_signal and d.LIMITS.en_high_is_off
    last = pin_x - room(d.cin[-1]) - (2.54 if grounded else 0)
    pitch = max(PITCH, *(room(c) for c in d.cin))
    xs = [last - pitch * (len(d.cin) - 1 - i) for i in range(len(d.cin))]
    s.wire((xs[0], vin - 2.54), (xs[0], vin))
    s.rail(d.in_rail, xs[0], vin - 2.54)
    s.wire(*((x, vin) for x in xs))
    for i, (c, x) in enumerate(zip(d.cin, xs)):
        drop = STAGGER if (len(xs) - 1 - i) % 2 else 0
        upright(s, c, d.ref_c + i, x, vin, vin + CAP_Y + drop)
        s.junction(x, vin)
    tie = pin_x - 2.54
    if d.en_signal:
        # a local label reads to the right: it has to end before the first capacitor
        start = xs[0] - (name_width(d.en_signal) + 1.27 if d.en_signal_type == "local" else 5.08)
        s.wire((xs[-1], vin), (pin_x, vin))
        s.wire((pin_x, en), (start, en))
        s.port(d.en_signal, d.en_signal_type, start, en)
    else:
        s.wire((xs[-1], vin), (tie, vin), (pin_x, vin))
        s.wire((pin_x, en), (tie, en))
        if grounded:
            s.ground(tie, en)
        else:
            s.wire((tie, en), (tie, vin))
            s.junction(tie, vin)
    return xs[0]


def draw_output(d: "NegativeLdo", s: Sheet, rx: float, out: float, ic_y: float,
                at: dict[str, tuple[float, float]]) -> None:
    """NR cap, then the divider with CFF beside it, then the output bank."""
    feedback = "FB" if "FB" in at else "ADJ"
    fb, tap = ic_y - at[feedback][1], out + 7.62
    first = d.ref_c + len(d.cin)
    nr_name = next((name for name in at if name.startswith("NR")), None)
    div_x = rx + max(10.16, name_width(d.inner_net("FB"), 0.635) + 5.08)        # past the net name
    if nr_name:
        nr = ic_y - at[nr_name][1]
        if d.c_nr:
            nr_x = rx + max(5.08, name_width(d.inner_net("NR"), 0.635) + 2.54)
            s.wire((rx, nr), (nr_x, nr))
            s.small_net(d.inner_net("NR"), rx + 0.635, nr)
            upright(s, d.c_nr, first, nr_x, nr, out + CAP_Y + 2.54)
            first += 1
            div_x = max(div_x, nr_x + 7.62)     # past the text of the NR cap
        else:
            s.no_connect(rx, nr)

    turn_x = div_x - 2.54
    s.wire((rx, fb), (turn_x, fb), (turn_x, tap), (div_x, tap))
    s.small_net(d.inner_net("FB"), rx + 0.635, fb)
    s.resistor(d.fb.top, d.ref_r, div_x, out, out + 3.81, tap)
    s.resistor(d.fb.bottom, d.ref_r + 1, div_x, tap, out + 11.43, s.gnd)
    s.rail("GND", div_x, s.gnd)
    s.junction(div_x, tap)
    s.junction(div_x, out)
    end = div_x
    if d.c_ff:
        end = div_x + 7.62
        s.cap(d.c_ff, first, end, out + 3.81)
        s.wire((end, out), (end, out + 1.27))
        s.wire((end, out + 6.35), (end, tap), (div_x, tap))
        first += 1

    pitch = max(PITCH, *(room(c) for c in d.cout))
    xs = [end + 7.62 + pitch * i for i in range(len(d.cout))]
    s.wire((rx, out), (div_x, out), (end, out), (xs[0], out))
    if d.c_ff:
        s.junction(end, out)
    s.wire(*((x, out) for x in xs))
    for i, (c, x) in enumerate(zip(d.cout, xs)):
        upright(s, c, first + i, x, out, out + CAP_Y + (STAGGER if i % 2 else 0))
        s.junction(x, out)
    s.wire((xs[-1], out - 2.54), (xs[-1], out))
    s.rail(d.out_rail, xs[-1], out - 2.54)
