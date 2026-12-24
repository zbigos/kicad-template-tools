"""The checks of a filter. They add to its errors and warnings."""
import math
from typing import TYPE_CHECKING

from .model import overshoot, si
from .parts import Bead, Stage

from kicad_blocks import Inductor, fmt_ohms

if TYPE_CHECKING:
    from filter_gen import RailFilter

ISAT_MARGIN = 1.3                       # below it a warning: ripple and load steps come on top of iout
MARGIN_CERAMIC, MARGIN_ESR = 1.5, 1.2   # rated voltage over the rail, below it a warning
SWITCHER_MARGIN = 2                     # 6 dB between |Zin| of a converter and the filter's output impedance
BEAD_LEFT = 0.25                        # share of the inductance, below it a warning
HIGH = 10                               # above this many times the corner, a peak comes from the ESL
LOADS = ("linear", "switching")


def ranges(d: "RailFilter") -> None:
    if d.volts <= 0 or d.amps <= 0 or d.freq <= 0:
        d.errors.append("vin, iout and freq must be above 0. For a negative rail, turn the polarized capacitors yourself.")
    if (d.freq2 is None) != (d.atten2 is None) or (d.freq2 is not None and d.freq2 <= 0):
        d.errors.append("freq2 and atten2 belong together, and freq2 must be above 0.")
    if d.source_r < 0 or d.source_l < 0:
        d.errors.append("source_r and source_l can't be negative.")
    if d.load not in LOADS:
        d.errors.append(f"load={d.load!r}: use {' or '.join(LOADS)}.")
    if d.in_rail == d.out_rail:
        d.errors.append(f"Input and output rails are both called {d.in_rail}; the filter would be shorted.")


def common_mode(d: "RailFilter") -> None:
    c = d.choke
    if not c:
        return
    if (rated := c.amps(d.ambient)) < d.amps:
        d.errors.append(f"{c}: " + (f"rated {rated:g} A at {d.ambient:g} C, the rail draws {d.amps:g} A." if rated else f"not made for {d.ambient:g} C."))
    if c.volts < d.volts:
        d.errors.append(f"{c}: rated {c.volts:g} V, the rail is {d.volts:g} V.")
    if d.gnd_in_net == "GND":
        d.errors.append("gnd_in_net: GND on both sides shorts one winding of the choke. Give the return in front of it a name of its own.")
    elif not d.gnd_in_net.startswith("GND_"):
        d.errors.append(f"gnd_in_net={d.gnd_in_net!r}: start it with GND_, so that it gets a ground symbol.")


def one_stage(d: "RailFilter", stage: Stage, where: str) -> None:
    c, amps = stage.coil, d.amps
    if isinstance(c, Inductor):
        if c.irms < amps:
            d.errors.append(f"{where}{c}: rated {c.irms:g} A, the rail draws {amps:g} A.")
        if c.isat < amps:
            d.errors.append(f"{where}{c}: saturates at {c.isat:g} A, the rail draws {amps:g} A.")
        elif c.isat < ISAT_MARGIN * amps:
            d.warnings.append(f"{where}{c}: Isat {c.isat:g} A leaves under 30 % for ripple and load steps on {amps:g} A.")
    elif isinstance(c, Bead):
        rated = c.amps if d.ambient <= 85 else c.amps_hot
        if rated < amps:
            d.errors.append(f"{where}{c}: rated {rated:g} A at {d.ambient:g} C, the rail draws {amps:g} A.")
        if c.left(amps) < BEAD_LEFT:
            d.warnings.append(f"{where}{c}: at {100 * amps / c.amps:.0f} % of its rated current a bead keeps only about "
                                 f"{100 * c.left(amps):.0f} % of its inductance. Take one rated {5 * amps:.2g} A or more.")
    if stage.lp and stage.lp_share * amps > min(stage.lp.irms, stage.lp.isat):
        d.errors.append(f"{where}LP {stage.lp}: {stage.lp_share * amps:.2g} A of the rail's current go through it. Take one for more.")
    through_r = amps * amps * stage.r.ohms if stage.r else 0
    across = amps * stage.coil.dcr if stage.coil else 0
    for name, r, watts in (("series resistor", stage.r, through_r), ("RP", stage.rp, across ** 2 / stage.rp.ohms if stage.rp else 0)):
        if r and "Power" in r.fields:
            rated = float(r.fields["Power"].rstrip("W"))
            if watts > rated:
                d.errors.append(f"{where}{name} {r}: dissipates {watts:.2g} W, rated {rated:g} W.")
            elif watts > rated / 2:
                d.warnings.append(f"{where}{name} {r}: dissipates {watts:.2g} W, over half of its {rated:g} W.")


def voltages(d: "RailFilter") -> None:
    for c in dict.fromkeys([*d.cin, *(c for s in d.chain for c in (*s.caps, *s.cd))]):
        margin = MARGIN_CERAMIC if c.esr is None else MARGIN_ESR
        if c.volts < d.volts:
            d.errors.append(f"{c}: rated {c.volts:g} V, the rail is {d.volts:g} V.")
        elif c.volts < margin * d.volts:
            d.warnings.append(f"{c}: {c.volts:g} V leaves under {100 * (margin - 1):.0f} % margin on {d.volts:g} V"
                                 + ("; expect heavy DC-bias loss." if c.esr is None else "."))
    for s in d.chain:
        if s.cn and s.cn.volts < d.volts:
            d.errors.append(f"CN {s.cn}: rated {s.cn.volts:g} V. It sees the {d.volts:g} V of the rail when that is switched on.")
    lowest = min(c.volts for s in d.chain for c in (*s.caps, *s.cd))
    if d.volts <= lowest < d.volts * (1 + d.overshoot):
        d.warnings.append(f"Plugged into a live supply, the output can jump to about {d.volts * (1 + d.overshoot):.1f} V; "
                             f"a capacitor is rated {lowest:g} V. Use a higher damping factor.")
    jump = d.volts * (1 + overshoot(d.front_damping))
    for c in dict.fromkeys(d.cin):
        if d.volts <= c.volts < jump:
            d.warnings.append(f"Input {c}: plugged into a live supply through {si(d.source_l, 'H')}, it can ring up to about {jump:.0f} V.")


def result(d: "RailFilter") -> None:
    if d.drop > d.max_drop / 100 * d.volts:
        d.errors.append(f"The filter drops {si(d.drop, 'V')} at {d.amps:g} A, {100 * d.drop / d.volts:.1f} % of {d.volts:g} V. "
                           f"max_drop is {d.max_drop:g} %.")
    for name, freq, needed in (("atten", d.freq, d.atten), ("atten2", d.freq2, d.atten2)):
        if freq and needed is not None and (worst := d.attenuation_at(freq)[1]) < needed:
            d.errors.append(f"{worst:.0f} dB at {si(freq, 'Hz')} with L and C at the wrong end of their tolerances; {name} asks for {needed:g} dB.")
    if d.damping_factor < d.min_damping:
        d.errors.append(f"Damping factor {d.damping_factor:.2f} is below {d.min_damping:g}: noise at {si(d.curve.peak[1], 'Hz')} comes out "
                           f"{d.curve.peak[0]:.0f} dB larger. Add RD and CD, about {advice(d)}, or set min_damping=0 if that is fine.")
    peak, at = d.curve.peak
    if peak > 1 and at > HIGH * d.curve.corner:
        d.warnings.append(f"The gain rises to +{peak:.0f} dB at {si(at, 'Hz')}, where the ESL of the capacitors resonates.")
    if d.load == "switching":
        z_in, (z_out, f) = d.volts / d.amps, d.curve.peak_zout
        text = f"Output impedance peaks at {si(z_out, 'Ohm')} at {si(f, 'Hz')}; the converter's input looks like -{si(z_in, 'Ohm')}"
        if z_out >= z_in:
            d.errors.append(f"{text}. It can oscillate. Use more capacitance or more damping.")
        elif z_out * SWITCHER_MARGIN > z_in:
            d.warnings.append(f"{text}. That is less than 6 dB of margin.")


def advice(d: "RailFilter") -> str:
    """Values of a damping branch for the last coil, n = 4, from Erickson's optimum."""
    stage = next((s for s in reversed(d.chain) if s.coil), d.chain[-1])
    _, sections = d.model(parasitics=False)
    section = sections[-len(d.chain) + d.chain.index(stage)]
    farad = sum(b.den[1] for b in section.shunt)
    z = section.series.at(2j * math.pi * d.curve.peak[1])
    henry = z.imag / (2 * math.pi * d.curve.peak[1])
    n = 4
    r = math.sqrt(henry / farad) * math.sqrt((2 + n) * (4 + 3 * n) / (2 * n * n * (4 + n)))
    return f"{fmt_ohms(float(f'{r:.2g}'))} and {si(n * farad, 'F')} (after DC bias)"
