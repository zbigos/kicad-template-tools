"""The layout of the TPS51200's schematic around gigalib's symbol."""
import math
from typing import TYPE_CHECKING, NamedTuple

from kicad_blocks import Cap, Sheet, Text
from kicad_blocks.symbols import gigalib_symbol, library_pins

if TYPE_CHECKING:
    from tps51200_gen import Ldo

PITCH, STAGGER = 6.35, 5.08         # capacitors of one bank
IC_Y = 88.9                         # height of VIN and VO; the other pins are below


def width(name: str, size: float = 1.27) -> float:
    """Room for a name, rounded up to the grid."""
    return math.ceil((0.95 * size * len(name) + 1.27) / 1.27) * 1.27


def apart(a: str, b: str, least: float) -> float:
    """Distance between two power symbols, so that their names stay clear."""
    return max(least, math.ceil(((width(a) + width(b)) / 2 + 1.27) / 1.27) * 1.27)


class Columns(NamedTuple):
    """Where the parts left of the pins stand, as distances from the pins (negative: to the left)."""
    stub: float                     # wire from EN to its label
    vin: float
    vldoin: list[float]
    refin: float                    # the filter cap
    divider: float


def grid(length: float) -> float:
    return math.ceil(length / 1.27) * 1.27


def columns(d: "Ldo") -> Columns:
    """From the pins leftwards: EN's tie, the VIN cap, the VLDOIN bank, the REFIN filter, the divider."""
    stub, reach = 0.0, 10.16
    if d.en_signal:
        local = d.en_signal_type == "local"
        stub = width(d.en_signal) if local else 2.54
        reach = max(reach, stub + (0 if local else width(d.en_signal) + 3.81) + 2.54)
    vin = -grid(reach)
    last = vin - apart(d.ldoin_rail, d.in_rail, 7.62)
    vldoin = [last - PITCH * (len(d.cin) - 1 - i) for i in range(len(d.cin))]
    # the inner net's name sits where no wire crosses
    refin = vldoin[0] - grid(width(d.inner_net("REFIN"), 0.635) + 3.81)
    divider = refin - max(10.16, apart(d.vddq_rail, d.ldoin_rail, 10.16) - (vldoin[0] - refin))
    return Columns(stub, vin, vldoin, refin, divider)


def draw(d: "Ldo", s: Sheet) -> None:
    symbol = gigalib_symbol(d.ic.symbol)
    assert isinstance(symbol, list)
    pins = library_pins(symbol)
    col = columns(d)
    # move right when the left side needs the room
    ic_x = max(101.6, grid(25.4 - col.divider - min(p.x for p in pins)))
    at = {p.number: (round(ic_x + p.x, 3), round(IC_Y - p.y, 3)) for p in pins}
    s.gnd = at["4"][1] + 2.54
    s.part(d.ic, f"U{d.ref_u}", ic_x, IC_Y, 0,
           {"Reference": Text(ic_x, IC_Y - 6.9, 1.27), "Value": Text(ic_x, IC_Y - 4.6, 1.27)},
           [p.number for p in pins])
    for ground in ("4", "8"):                       # PGND, and GND with the thermal pad under it
        s.ground(*at[ground])
    draw_inputs(d, s, at, col)
    draw_outputs(d, s, at)
    enable = f"EN follows {d.in_rail}" if d.en_signal is None else f"{d.en_signal} low: VTT off, VREF stays on"
    s.note(f"VTT = VREF = {d.vddq_rail} x {d.fb.bottom.ohms / 1e3:.4g}/"
           f"{(d.fb.top.ohms + d.fb.bottom.ohms) / 1e3:.4g} = {d.vddq / d.fb.gain:.3f} V\n{enable}",
           at["10"][0] + col.divider, s.gnd + 8.89)


def draw_inputs(d: "Ldo", s: Sheet, at: dict[str, tuple[float, float]], col: Columns) -> None:
    """REFIN's wire crosses the capacitor wires."""
    lx, vin = at["10"]
    ldoin, refin, en = at["2"][1], at["1"][1], at["7"][1]
    rails = vin - 2.54
    vin_x, filter_x, div_x = lx + col.vin, lx + col.refin, lx + col.divider
    xs = [lx + x for x in col.vldoin]

    # VIN, with EN tied to it or driven by a net
    s.wire((vin_x, rails), (vin_x, vin))
    s.rail(d.in_rail, vin_x, rails)
    if d.en_signal:
        s.wire((vin_x, vin), (lx, vin))
        s.wire((lx, en), (lx - col.stub, en))
        s.port(d.en_signal, d.en_signal_type, lx - col.stub, en)
    else:
        tie = lx - 2.54
        s.wire((vin_x, vin), (tie, vin), (lx, vin))
        s.wire((tie, vin), (tie, en))
        s.wire((tie, en), (lx, en))
        s.junction(tie, vin)
    s.cap_to_ground(d.c_vin, d.ref_c + 1, vin_x, vin, refin + 7.62)

    # Supply of the output stage
    s.wire((xs[0], rails), (xs[0], ldoin))
    s.rail(d.ldoin_rail, xs[0], rails)
    s.wire(*((x, ldoin) for x in xs), (lx, ldoin))
    for i, (c, x) in enumerate(zip(d.cin, xs)):
        s.cap_to_ground(c, d.ref_c + 2 + i, x, ldoin, refin + 7.62 + (STAGGER if i % 2 else 0))
        s.junction(x, ldoin)

    # Reference divider and its filter
    s.resistor(d.fb.top, d.ref_r, div_x, rails, ldoin, refin)
    s.rail(d.vddq_rail, div_x, rails)
    s.resistor(d.fb.bottom, d.ref_r + 1, div_x, refin, refin + 5.08, s.gnd)
    s.rail("GND", div_x, s.gnd)
    s.junction(div_x, refin)
    s.wire((div_x, refin), (filter_x, refin), (lx, refin))
    s.junction(filter_x, refin)
    s.cap_to_ground(d.c_refin, d.ref_c, filter_x, refin, refin + 5.08)
    s.small_net(d.inner_net("REFIN"), filter_x + 1.27, refin)


def draw_outputs(d: "Ldo", s: Sheet, at: dict[str, tuple[float, float]]) -> None:
    rx, vo = at["3"]
    sense, refout, pg = at["5"][1], at["6"][1], at["9"][1]
    rails = vo - 2.54
    first = d.ref_c + 2 + len(d.cin)

    # Reference output. Its cap sits below the PGOOD wire
    cap_x = rx + 7.62
    s.wire((rx, refout), (cap_x, refout))
    s.junction(cap_x, refout)
    s.cap_to_ground(d.c_refout, first + len(d.cout), cap_x, refout, pg + 5.08)
    if d.refout_type == "power":
        s.wire((cap_x, refout), (cap_x, rails))             # crosses VO
        s.rail(d.refout, cap_x, rails)
        # room for both names, which are centred on their wires
        bank_x = max(cap_x + PITCH, cap_x + apart(d.refout, d.out_rail, 0) - PITCH * (len(d.cout) - 1))
    else:
        local = d.refout_type == "local"
        end = cap_x + (width(d.refout) if local else 2.54)
        s.wire((cap_x, refout), (end, refout))
        s.port(d.refout, d.refout_type, cap_x + 0.635 if local else end, refout, output=True)
        bank_x = end + (0 if local else width(d.refout) + 2.54) + 2.54

    # Output bank, with VOSNS joined at the pin
    gx = rx + 2.54
    s.wire((rx, sense), (gx, sense), (gx, vo))
    s.junction(gx, vo)
    xs = [bank_x + PITCH * i for i in range(len(d.cout))]
    s.wire((rx, vo), (gx, vo), (xs[0], vo))
    bank(s, d.cout, first, xs, vo)
    s.wire((xs[-1], rails), (xs[-1], vo))
    s.rail(d.out_rail, xs[-1], rails)

    # PGOOD, pulled up beyond the output bank
    if not d.pg:
        s.no_connect(rx, pg)
        return
    pull_x = xs[-1] + apart(d.out_rail, d.pull_rail, 10.16)
    s.resistor(d.r_pg, d.ref_r + 2, pull_x, rails, vo + 5.08, pg)
    s.rail(d.pull_rail, pull_x, rails)
    s.wire((rx, pg), (pull_x, pg), (pull_x + width(d.pg_name), pg))
    s.junction(pull_x, pg)
    s.label(d.pg_name, pull_x + 0.635, pg)


def bank(s: Sheet, caps: list[Cap], ref: int, xs: list[float], bus: float) -> None:
    """Caps with alternating heights below a bus."""
    s.wire(*((x, bus) for x in xs))
    for i, (c, x) in enumerate(zip(caps, xs)):
        s.cap_to_ground(c, ref + i, x, bus, bus + 5.08 + (STAGGER if i % 2 else 0))
        s.junction(x, bus)
