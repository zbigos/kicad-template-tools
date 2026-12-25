"""The layout of the SiC43x schematic. The symbol is gigalib's."""
from typing import TYPE_CHECKING

from kicad_blocks import Cap, Resistor, Sheet
from kicad_buck.microbuck_drawing import (CAPS, GND, LX, PHASE, RX, STAGGER, SW, X, Y, draw_boot, draw_enable,
                                          draw_output, draw_power_good, place, room)

if TYPE_CHECKING:
    from sic43x_gen import Buck

EN, MODE1, MODE2, VDD, VDRV = (Y + 2.54 * row for row in (3, 5, 6, 8, 9))
VOUT, FB, PG, GL = (Y + 2.54 * row for row in (5, 6, 8, 9))
MODE_R = Y + 22.86                  # centre of the MODE resistors
BIAS = Y + 27.94                    # the wire from the MODE resistors to VDD


def draw(d: "Buck", s: Sheet) -> None:
    s.gnd = GND
    refs_c = iter(range(d.ref_c + 3 + len(d.cout) + len(d.cin), 10000))
    refs_r = iter(range(d.ref_r + 5, 10000))
    place(d, s, 28)
    for x in (X - 5.08, X + 5.08):
        s.wire((x, Y + 33.02), (x, GND))
        s.rail("GND", x, GND)
    s.no_connect(RX, GL)

    left = draw_bias(d, s)
    left = draw_modes(d, s, left)
    left = draw_enable(d, s, left, EN)
    s.bus = Y
    s.input_bank(d.in_rail, list(enumerate(d.cin, d.ref_c + 3 + len(d.cout))), left - 2.54, LX, Y - 5.08,
                 CAPS, STAGGER)
    draw_boot(d, s)
    draw_output(d, s, refs_c, VOUT, FB)
    draw_power_good(d, s, refs_r, PG)

    s.note(f"U{d.ref_u}: {d.fsw:g} kHz, {'forced PWM' if d.mode == 'ccm' else 'skip mode'}, "
           f"soft-start {d.soft_start} ms, current limit {d.percent} %", X - 17.78, GND + 8.89)


def bias_cap(s: Sheet, c: Cap, ref: int, x: float, y: float) -> None:
    s.cap_to_ground(c, ref, x, y, Y + 33.02)


def draw_bias(d: "Buck", s: Sheet) -> float:
    """VDD and VDRV with their capacitors. Returns the x of the VDD capacitor."""
    vdrv_x = LX - max(7.62, room(d.inner_net("VDRV")) + 1.27)
    vdd_x = min(vdrv_x - 7.62, LX - room(d.inner_net("VDD")) - 1.27)
    s.wire((vdrv_x, VDRV), (LX, VDRV))
    bias_cap(s, d.vdrv, d.ref_c + 2, vdrv_x, VDRV)
    s.wire((vdd_x, VDD), (LX, VDD))
    s.wire((vdd_x, VDD), (vdd_x, BIAS))
    bias_cap(s, d.vdd, d.ref_c + 1, vdd_x, BIAS)
    if not d.external_bias:
        s.small_net(d.inner_net("VDRV"), vdrv_x + 0.254, VDRV)
        s.small_net(d.inner_net("VDD"), vdd_x + 0.254, VDD)
    else:                           # both from the outside rail
        s.wire((vdrv_x, VDRV), (vdrv_x, VDD))
        s.junction(vdrv_x, VDRV)
        s.junction(vdrv_x, VDD)
    return vdd_x


def draw_modes(d: "Buck", s: Sheet, vdd_x: float) -> float:
    """MODE2 nearer the IC, MODE1 further out, each to AGND or to VDD. Returns the leftmost column used."""
    x2, x1 = vdd_x - 7.62, vdd_x - 15.24
    to_vdd = []
    for r, ref, pin, y, x, high in ((d.r_mode2, d.ref_r + 3, "MODE2", MODE2, x2, d.soft_start == 6),
                                    (d.r_mode1, d.ref_r + 2, "MODE1", MODE1, x1, d.mode == "ccm")):
        s.wire((x, y), (LX, y))
        s.small_net(d.inner_net(pin), LX - room(d.inner_net(pin)), y)
        s.resistor(r, ref, x, y, MODE_R, BIAS if high else GND, text_left=True)
        if high:
            to_vdd.append(x)
        else:
            s.rail("GND", x, GND)
    left = x1 - 7.62
    if d.external_bias:             # the rail symbol sits at the far end of the VDD wire
        end = x1 - 7.62           # left of both MODE wires
        to_vdd.append(end)
        s.rail(d.bias_net, end, BIAS, 90)
        left = min(left, end - room(d.bias_net, 1.1) - 6.35)
    if to_vdd:
        xs = sorted([*to_vdd, vdd_x])
        s.wire(*((x, BIAS) for x in xs))
        for x in xs[1:]:
            s.junction(x, BIAS)
    return left
