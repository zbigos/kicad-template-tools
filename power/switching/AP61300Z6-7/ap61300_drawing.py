"""The AP61300's symbol and the layout of its schematic."""
import math
from typing import TYPE_CHECKING

from kicad_blocks import Field, Node, Pin, Q, Sheet, effects, lib_symbol, style

if TYPE_CHECKING:
    from ap61300_gen import Buck

SYMBOL = "a7_board:AP61300"
FOOTPRINT = "Package_TO_SOT_SMD:SOT-563"
VALUE = "AP61300Z6-7 (3A, 2.2MHz)"
EN_PIN = 213.36                     # x of the wire end at the EN pin
NOTE = (215.138, 151.892)           # text below the IC


def library_symbol() -> Node:
    shapes: list[Node] = [
        ["rectangle", ["start", -7.62, 10.16], ["end", 7.62, -7.62], *style(0.254, "background")],
        ["text", Q("AP61300"), ["at", 0, 8.56, 0], effects()]]
    pins = [Pin("input", (10.16, -2.54, 180), 2.54, "FB", "1"),
            Pin("power_in", (-10.16, -5.08, 0), 2.54, "GND", "2"),
            Pin("power_in", (-10.16, 5.08, 0), 2.54, "VIN", "3"),
            Pin("power_out", (10.16, 5.08, 180), 2.54, "SW", "4"),
            Pin("input", (-10.16, 0, 0), 2.54, "EN", "5"),
            Pin("passive", (10.16, 0, 180), 2.54, "OUT", "6")]
    return lib_symbol(SYMBOL, Field("Reference", "U"), Field("Value", VALUE, (0, -2.54, 0)),
                      [Field("Footprint", FOOTPRINT, hidden=True)], [shapes], pins, name_offset=1.016)


def draw(d: "Buck", s: Sheet) -> None:
    s.bus, s.gnd = 135.89, 153.67
    en_y, fb_y = 140.97, 143.51
    fb_x, out_x = 251.46, 264.16
    n_out = len(d.cout)

    # a long enable signal name pushes the input caps to the left
    label = label_width(d.en_signal) if d.en_signal else 0
    caps_x = min(193.04, EN_PIN - 2.54 - label - 7.62)
    s.input_bank(d.in_rail, list(enumerate(d.cin, d.ref_c + n_out)),
                 caps_x, 213.36, 124.46)

    draw_enable(d, s, en_y)

    # Converter
    s.ic(SYMBOL, 223.52, 140.97, f"U{d.ref_u}", VALUE, FOOTPRINT, 6, 126.31)
    s.wire((210.82, 146.05), (213.36, 146.05))
    s.ground(210.82, 146.05)
    s.wire((233.68, s.bus), (240.03, s.bus))
    s.small_net(d.inner_net("SW"), 233.68, s.bus)
    s.coil(d.coil, d.ref_l, 242.57, s.bus)
    s.wire((233.68, en_y), (238.76, en_y))
    s.rail(d.out_rail, 238.76, en_y, 270)

    # Feedback divider
    s.wire((245.11, s.bus), (fb_x, s.bus))
    s.junction(fb_x, s.bus)
    s.resistor(d.fb.top, d.ref_fb, fb_x, s.bus, 139.7, fb_y)
    s.wire((233.68, fb_y), (fb_x, fb_y))
    s.small_net(d.inner_net("FB"), 234.95, fb_y)
    s.junction(fb_x, fb_y)
    s.resistor(d.fb.bottom, d.ref_fb + 1, fb_x, fb_y, 147.32, s.gnd)
    s.rail("GND", fb_x, s.gnd)

    s.output_bank(d.out_rail, list(enumerate(d.cout, d.ref_c)),
                  fb_x, out_x, 133.35)


def label_width(name: str) -> float:
    """Room for a label with its outline, on the 1.27 mm grid."""
    return 1.27 * math.ceil((1.1 * len(name) + 3) / 1.27)


def draw_enable(d: "Buck", s: Sheet, y: float) -> None:
    """The divider, or a label where it would be. The note below the IC follows."""
    if d.en_signal:
        # a local label sits on its wire, the others extend to the left of it
        x = EN_PIN - (label_width(d.en_signal) if d.en_signal_type == "local" else 2.54)
        s.wire((x, y), (EN_PIN, y))
        s.port(d.en_signal, d.en_signal_type, x, y)
        s.note(f"U{d.ref_u} on at {d.en_signal} > {d.v_on:.2f} V", *NOTE)
        return
    assert d.en
    x = 200.66
    en = d.net("EN")
    s.rail(d.en_from, x, 124.46)
    s.resistor(d.en.top, d.ref_en, x, 124.46, 130.81, y)    # crosses VIN, no junction
    s.wire((x, y), (EN_PIN, y))
    s.junction(x, y)
    s.resistor(d.en.bottom, d.ref_en + 1, x, y, 147.32, s.gnd)
    s.rail("GND", x, s.gnd)
    s.label(en, 203.2, y)
    low, total = d.en.bottom.ohms / 1e3, (d.en.top.ohms + d.en.bottom.ohms) / 1e3
    s.note(f"{en} = {d.en_from} x {low:.4g}/{total:.4g}: \nU{d.ref_u} on at "
           f"{d.en_from} > {d.v_on:.2f} V ({100 * d.v_on / d.en_rail:.0f} %)", *NOTE)
