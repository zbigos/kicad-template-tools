"""The TPS51200's symbol and the layout of its schematic."""
import math
from typing import TYPE_CHECKING

from kicad_blocks import Cap, Field, Node, Pin, Sheet, lib_symbol, style

if TYPE_CHECKING:
    from tps51200_gen import Ldo

SYMBOL = "a7_board:TPS51200DRC"
FOOTPRINT = "Package_SON:Texas_DRC0010J_ThermalVias"
VALUE = "TPS51200DRCR"
PITCH, STAGGER = 6.35, 5.08         # alternate cap heights

# In pin order: type, side (-1 left, 1 right), y, name
PINS = (("input", -1, -2.54, "REFIN"), ("power_in", -1, 5.08, "VLDOIN"), ("power_out", 1, 10.16, "VO"),
        ("power_in", 1, -2.54, "PGND"), ("input", 1, 7.62, "VOSNS"), ("power_out", 1, 2.54, "REFOUT"),
        ("input", -1, 7.62, "EN"), ("power_in", 1, -5.08, "GND"), ("open_collector", -1, -7.62, "PGOOD"),
        ("power_in", -1, 10.16, "VIN"), ("passive", 1, -7.62, "PAD"))


def library_symbol() -> Node:
    body: Node = ["rectangle", ["start", -10.16, 12.7], ["end", 10.16, -10.16], *style(0.254, "background")]
    pins = [Pin(kind, (side * 12.7, y, 180 if side > 0 else 0), 2.54, name, str(i))
            for i, (kind, side, y, name) in enumerate(PINS, 1)]
    return lib_symbol(SYMBOL, Field("Reference", "U"), Field("Value", VALUE, (0, -2.54, 0)),
                      [Field("Footprint", FOOTPRINT, hidden=True)], [[body]], pins, name_offset=1.016)


def width(name: str, size: float = 1.27) -> float:
    """Room for a label, rounded up to the grid."""
    return math.ceil((0.95 * size * len(name) + 1.27) / 1.27) * 1.27


def draw(d: "Ldo", s: Sheet) -> None:
    s.gnd = 101.6
    ic_y = 88.9
    lx = draw_inputs(d, s, 64.77, ic_y)          # pin ends, left and right
    ic_x, rx = lx + 12.7, lx + 25.4
    s.ic(SYMBOL, ic_x, ic_y, f"U{d.ref_u}", VALUE, FOOTPRINT, 11, ic_y - 17.2)
    enable = f"EN follows {d.in_rail}" if d.en_signal is None else f"{d.en_signal} low: VTT off, VREF stays on"
    s.note(f"VTT = VREF = {d.vddq_rail} x {d.fb.bottom.ohms / 1e3:.4g}/"
           f"{(d.fb.top.ohms + d.fb.bottom.ohms) / 1e3:.4g} = {d.vddq / d.fb.gain:.3f} V\n{enable}",
           ic_x - 10.16, s.gnd + 2.54)
    draw_outputs(d, s, rx, ic_y)


def draw_inputs(d: "Ldo", s: Sheet, left: float, ic_y: float) -> float:
    """From left to right: VLDOIN bank, reference divider and its filter, PGOOD pull-up, VIN cap.
    Returns the x of the pins."""
    vin, en, ldoin, refin, pg = (ic_y + y for y in (-10.16, -7.62, -5.08, 2.54, 7.62))
    rails, upper = vin - 2.54, ic_y - 1.27      # all rails on one line; parts between VLDOIN and REFIN
    refin_net = d.inner_net("REFIN")
    caps_x = [left + PITCH * i for i in range(len(d.cin))]
    div_x = caps_x[-1] + 7.62
    filter_x = div_x + 7.62

    # Signals leave to the left of the pull-up and the VIN cap: room for their names
    names = [width(refin_net, 0.635) + 2.54]
    en_x = pg_x = 0.0
    if d.en_signal:
        en_x = width(d.en_signal) if d.en_signal_type == "local" else 2.54
        names.append(width(d.en_signal) + (0 if d.en_signal_type == "local" else 6.35) - 5.08)
    if d.pg:
        pg_x = width(d.pg_name) - 1.27
        names.append(pg_x + 7.62)               # clear of the filter cap's text
    first_x = filter_x + max(names)             # the pull-up, or the VIN cap without it
    shared_pull = d.pg and d.pull_rail == d.in_rail
    vin_x = first_x
    if d.pg:
        vin_x += 3.81 if shared_pull else 2.54 + (width(d.pull_rail) + width(d.in_rail)) // 2.54 * 1.27
    lx = vin_x + 5.08

    # VIN, with EN tied to it or driven by a net
    rail_x = first_x if shared_pull else vin_x
    s.wire((rail_x, rails), (rail_x, vin))
    s.rail(d.in_rail, rail_x, rails)
    s.wire((rail_x, vin), (vin_x, vin), (lx, vin))
    for x in sorted({rail_x, vin_x}):
        s.junction(x, vin)
    if d.en_signal:
        s.cap_to_ground(d.c_vin, d.ref_c + 1, vin_x, vin, upper)
        s.wire((lx, en), (first_x - en_x, en))
        s.port(d.en_signal, d.en_signal_type, first_x - en_x, en)
    else:
        s.wire((vin_x, vin), (vin_x, en), (lx, en))
        s.junction(vin_x, en)
        s.cap_to_ground(d.c_vin, d.ref_c + 1, vin_x, en, upper)

    # Supply of the output stage. The divider hangs off it unless VDDQ is another rail
    s.wire((caps_x[0], rails), (caps_x[0], ldoin))
    s.rail(d.ldoin_rail, caps_x[0], rails)
    bank(s, d.cin, d.ref_c + 2, caps_x, ldoin, ic_y - 1.27)
    if d.vddq_rail == d.ldoin_rail:
        s.wire((caps_x[-1], ldoin), (div_x, ldoin), (lx, ldoin))
        s.junction(div_x, ldoin)
        top = ldoin
    else:
        s.wire((caps_x[-1], ldoin), (lx, ldoin))
        s.rail(d.vddq_rail, div_x, rails)
        top = rails

    # Reference divider and its filter
    s.resistor(d.fb.top, d.ref_r, div_x, top, upper, refin)
    s.resistor(d.fb.bottom, d.ref_r + 1, div_x, refin, refin + 5.08, s.gnd)
    s.rail("GND", div_x, s.gnd)
    s.junction(div_x, refin)
    s.wire((div_x, refin), (filter_x, refin), (lx, refin))
    s.junction(filter_x, refin)
    s.cap_to_ground(d.c_refin, d.ref_c, filter_x, refin, refin + 5.08)
    s.small_net(refin_net, first_x - width(refin_net, 0.635) - 1.27, refin)

    # PGOOD, pulled up to VIN or to a rail of its own
    if d.pg:
        s.resistor(d.r_pg, d.ref_r + 2, first_x, vin if shared_pull else rails, upper, pg, text_left=True)
        if not shared_pull:
            s.rail(d.pull_rail, first_x, rails)
        s.wire((lx, pg), (first_x, pg), (first_x - pg_x, pg))
        s.junction(first_x, pg)
        s.label(d.pg_name, first_x - pg_x, pg)
    else:
        s.no_connect(lx, pg)
    return lx


def draw_outputs(d: "Ldo", s: Sheet, rx: float, ic_y: float) -> None:
    vo, sense, refout = ic_y - 10.16, ic_y - 7.62, ic_y - 2.54
    first = d.ref_c + 2 + len(d.cin)

    # Grounds
    gx = rx + 2.54
    for y in (ic_y + 2.54, ic_y + 5.08, ic_y + 7.62):
        s.wire((rx, y), (gx, y))
    s.wire((gx, ic_y + 2.54), (gx, ic_y + 5.08), (gx, ic_y + 7.62))
    s.junction(gx, ic_y + 5.08)
    s.junction(gx, ic_y + 7.62)
    s.ground(gx, ic_y + 7.62)

    # Reference output
    cap_x = rx + 7.62
    s.wire((rx, refout), (cap_x, refout))
    s.junction(cap_x, refout)
    s.cap_to_ground(d.c_refout, first + len(d.cout), cap_x, refout, refout + 5.08)
    bank_x = cap_x + PITCH
    if d.refout_type == "power":
        s.wire((cap_x, refout), (cap_x, vo - 2.54))         # crosses VO
        s.rail(d.refout, cap_x, vo - 2.54)
        # room for both names, which are centred on their wires
        bank_x = max(bank_x, cap_x + (width(d.refout) + width(d.out_rail)) / 2 // 1.27 * 1.27 + 2.54
                     - PITCH * (len(d.cout) - 1))
    else:
        local = d.refout_type == "local"
        end = cap_x + (width(d.refout) if local else 2.54)
        s.wire((cap_x, refout), (end, refout))
        s.port(d.refout, d.refout_type, cap_x + 0.635 if local else end, refout, output=True)
        bank_x = end + (0 if local else width(d.refout) + 2.54) + 2.54

    # Output bank
    s.wire((rx, sense), (gx, sense), (gx, vo))
    s.junction(gx, vo)
    xs = [bank_x + PITCH * i for i in range(len(d.cout))]
    s.wire((rx, vo), (gx, vo), (xs[0], vo))
    bank(s, d.cout, first, xs, vo, ic_y - 2.54, high_first=True)
    s.wire((xs[-1], vo - 2.54), (xs[-1], vo))
    s.rail(d.out_rail, xs[-1], vo - 2.54)


def bank(s: Sheet, caps: list[Cap], ref: int, xs: list[float], bus: float, y: float,
         high_first: bool = False) -> None:
    """Caps with alternating heights below a bus."""
    s.wire(*((x, bus) for x in xs))
    for i, (c, x) in enumerate(zip(caps, xs)):
        s.cap_to_ground(c, ref + i, x, bus, y + (0 if (i % 2 == 0) == high_first else STAGGER))
        s.junction(x, bus)
