"""The MAX20408's symbol and the layout of its schematic."""
from typing import TYPE_CHECKING

from kicad_blocks import Field, Node, Pin, Q, Sheet, effects, lib_symbol, style

if TYPE_CHECKING:
    from max20408_gen import Buck

SYMBOL = "a7_board:MAX20408"
FOOTPRINT = "libs:Maxim_FC2QFN-17_3.5x3.75mm_F173A3FY-4"
VALUE = "MAX20408AFOE/VY+ (8A, 2.1MHz)"

# In pin order: type, side (-1 left, 1 right), y, name. Repeated names are stacked and hidden.
PINS = (("input", -1, 5.08, "EN"), ("passive", 1, 2.54, "BST"), ("power_in", -1, 10.16, "SUP"),
        ("power_in", -1, -10.16, "PGND"), ("passive", -1, -10.16, "PGND"),
        ("power_out", 1, 10.16, "LX"), ("passive", -1, -10.16, "PGND"),
        ("passive", -1, -10.16, "PGND"), ("passive", -1, 10.16, "SUP"),
        ("power_in", -1, -7.62, "GND"), ("power_out", -1, -2.54, "BIAS"), ("input", 1, -2.54, "FB"),
        ("passive", 1, 0, "OUT"), ("passive", 1, -10.16, "VEA"), ("open_collector", 1, -7.62, "PGOOD"),
        ("input", -1, 2.54, "SYNC"), ("output", 1, -12.7, "SYNCOUT"))


def library_symbol() -> Node:
    shapes: list[Node] = [
        ["rectangle", ["start", -12.7, 15.24], ["end", 12.7, -15.24], *style(0.254, "background")],
        ["text", Q("MAX20408 8A buck"), ["at", 0, 13.64, 0], effects()]]
    names = [name for *_, name in PINS]
    pins = [Pin(kind, (side * 15.24, y, 180 if side > 0 else 0), 2.54, name, str(i + 1),
                hidden=name in names[:i])
            for i, (kind, side, y, name) in enumerate(PINS)]
    return lib_symbol(SYMBOL, Field("Reference", "U"), Field("Value", VALUE, (0, -2.54, 0)),
                      [Field("Footprint", "a7_board:Maxim_FC2QFN-17_3.5x3.75mm", hidden=True)],
                      [shapes], pins, name_offset=1.016)


def draw(d: "Buck", s: Sheet) -> None:
    s.bus, s.gnd = 78.74, 104.14
    pitch, stagger = 6.35, 5.08                 # alternate cap heights
    ic_x, ic_y = 114.3, s.bus + 10.16
    lx, rx = ic_x - 15.24, ic_x + 15.24         # pin ends, left and right
    en_x, fb_x = lx - 20.32, rx + 27.94
    bias_x, boot_x = lx - 10.16, rx + 7.62
    c_out = d.ref_c + 1
    c_in = c_out + len(d.cout)
    c_bias = c_in + len(d.cin)

    # Input bank, biggest caps first so the 100n end up next to the IC
    bank = sorted(enumerate(d.cin, c_in), key=lambda rc: -rc[1].farads)
    s.input_bank(d.in_rail, bank, en_x - 6.35, en_x, 76.2, pitch, stagger)
    s.wire((en_x, s.bus), (lx, s.bus))
    s.junction(en_x, s.bus)

    # EN: RC delay straight off the VIN bus
    node = s.bus + 7.62
    s.resistor(d.r_en, d.ref_r + 2, en_x, s.bus, s.bus + 3.81, node)
    s.cap_to_ground(d.en_c, c_bias + 1, en_x, node, node + 5.08)
    s.junction(en_x, node)
    s.wire((en_x, node), (bias_x, node), (bias_x, ic_y - 5.08), (lx, ic_y - 5.08))
    s.label(d.net("EN"), lx - 7.62, ic_y - 5.08)

    # BIAS cap, SYNC strap, grounds
    x, bias = lx - 2.54, ic_y + 2.54
    s.wire((lx, ic_y - 2.54), (x, ic_y - 2.54))
    if d.mode == "fpwm":
        s.wire((x, ic_y - 2.54), (x, bias))
        s.wire((lx, bias), (x, bias), (bias_x, bias))
        s.junction(x, bias)
    else:
        s.wire((x, ic_y - 2.54), (x, ic_y + 7.62))  # crosses BIAS, no junction
        s.wire((lx, bias), (bias_x, bias))
        s.junction(x, ic_y + 7.62)
    s.cap_to_ground(d.bias, c_bias, bias_x, bias, bias + 3.81)
    s.small_net(d.inner_net("BIAS"), bias_x + 0.254, bias)
    s.wire((lx, ic_y + 7.62), (x, ic_y + 7.62), (x, ic_y + 10.16))
    s.wire((lx, ic_y + 10.16), (x, ic_y + 10.16))
    s.junction(x, ic_y + 10.16)
    s.ground(x, ic_y + 10.16)

    # Converter
    s.ic(SYMBOL, ic_x, ic_y, f"U{d.ref_u}", VALUE, FOOTPRINT, 17, 69.16)
    s.note(f"{d.net('EN')} RC delay: U{d.ref_u} on {d.t_en[0]:.0f}.."
           f"{d.t_en[1]:.0f} ms after {d.in_rail}\n"
           f"SYNC: {'forced PWM' if d.mode == 'fpwm' else 'skip mode'}",
           ic_x - 12.7, 107.3)
    s.no_connect(rx, ic_y + 10.16)
    s.no_connect(rx, ic_y + 12.7)

    # Switch node: boot cap, inductor
    coil_x, pg_x = rx + 13.97, rx + 12.7
    s.wire((rx, s.bus), (boot_x, s.bus), (coil_x - 2.54, s.bus))
    s.small_net(d.inner_net("SW"), rx + 0.254, s.bus)
    s.junction(boot_x, s.bus)
    s.cap(d.boot, d.ref_c, boot_x, s.bus + 3.81)
    s.wire((boot_x, s.bus), (boot_x, s.bus + 1.27))
    s.wire((rx, ic_y - 2.54), (boot_x, ic_y - 2.54), (boot_x, ic_y - 3.81))
    s.small_net(d.inner_net("BST"), rx + 0.254, ic_y - 2.54)
    s.coil(d.coil, d.ref_l, coil_x, s.bus)
    s.wire((coil_x + 2.54, s.bus), (fb_x, s.bus))
    s.junction(fb_x, s.bus)
    s.wire((rx, ic_y), (rx + 5.08, ic_y))
    s.rail(d.out_rail, rx + 5.08, ic_y, 270)

    # Feedback divider, tapped level with the FB pin
    s.resistor(d.fb.top, d.ref_r, fb_x, s.bus, bias - 6.35, bias)
    s.wire((rx, bias), (fb_x, bias))
    s.small_net(d.inner_net("FB"), rx + 1.27, bias)
    s.junction(fb_x, bias)
    s.resistor(d.fb.bottom, d.ref_r + 1, fb_x, bias, bias + 6.35, s.gnd)
    s.rail("GND", fb_x, s.gnd)

    # PGOOD pull-up in line with its pin; pin 1 faces the rail
    pg = ic_y + 7.62
    s.wire((rx, pg), (pg_x - 2.54, pg))
    s.label(d.net("PG"), rx + 1.27, pg)
    s.resistor_flat(d.r_pg, d.ref_r + 3, pg_x, pg)
    s.wire((pg_x + 2.54, pg), (pg_x + 5.08, pg))
    s.rail(d.pull_rail, pg_x + 5.08, pg, 270)

    s.output_bank(d.out_rail, list(enumerate(d.cout, c_out)),
                  fb_x, fb_x + 11.43, 76.2, pitch, stagger)
