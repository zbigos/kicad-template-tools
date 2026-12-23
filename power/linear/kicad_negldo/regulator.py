"""Options and checks of a negative adjustable linear regulator."""
from dataclasses import dataclass, field
from typing import ClassVar

from kicad_blocks import PORTS, Cap, Node, Regulator, Sheet, any_cap, biased, cap, fmt_ohms, rail_name

from . import drawing
from .limits import Limits

HEADROOM = 1.0                  # V, where TI specifies the accuracy


def neg_rail(volts: float) -> str:
    """-3.3 -> -3V3, -12 -> -12V"""
    return "-" + rail_name(abs(volts)).lstrip("+")


@dataclass
class NegativeLdo(Regulator):
    """Subclasses set LIMITS, PART and KEY, and the defaults that differ."""

    WHAT = "regulator"             # also ends the default file name

    vin: float = -5.0
    vin_tol: float = 0.05
    vout: float = -3.3
    iout: float = 0.1
    input_caps: list[str] = field(default_factory=lambda: ["GRM21BR61E106KA73L"])
    output_caps: list[str] = field(default_factory=lambda: ["GRM21BR61E106KA73L"])
    nr_cap: str = "none"            # part number, or "none"
    ff_cap: str = "none"            # across Rtop
    # output divider: part number or value; None is picked
    rtop: str | float | None = None
    rbot: str | float | None = None
    vout_tol: float = 0.01          # allowed nominal error of the divider
    r_case: str = "0402"
    # EN is tied on unless a net drives it
    en_signal: str | None = None
    en_signal_type: str = "local"   # "local", "hierarchical" or "global"
    ambient: float = 25.0
    vin_net: str | None = None      # rail names, derived from the voltages when None
    vout_net: str | None = None
    ref_u: int = 5
    ref_r: int = 17                 # Rtop, then Rbot
    ref_c: int = 125                # inputs, NR, CFF, outputs
    ref_pwr: int = 92
    strict: bool = False            # treat warnings as errors

    LIMITS: ClassVar[Limits]        # set by each template
    BOTTOM: ClassVar[str] = "10k"   # default Rbot

    def __post_init__(self) -> None:
        self.errors, self.warnings, self.report = [], [], []
        self.in_rail = self.vin_net or neg_rail(self.vin)
        self.out_rail = self.vout_net or neg_rail(self.vout)
        self.check_ranges()
        self.stop_on_errors()
        lim = self.LIMITS
        self.fb = self.divider("Output divider", lim.vref, abs(self.vout), self.vout_tol,
                               self.rtop, self.rbot, self.BOTTOM)
        self.check_divider()
        self.check_caps()
        self.check_thermal()
        if self.strict:
            self.errors += self.warnings
        self.stop_on_errors()

    def net(self, name: str) -> str:
        """EN_N3V3: N for negative, as a net name shouldn't hold a sign."""
        return f"{name}_N{self.out_rail.lstrip('+-')}"

    def check_ranges(self) -> None:
        lim = self.LIMITS
        if self.vin >= 0 or self.vout >= 0:
            self.errors.append(f"vin={self.vin:g} V and vout={self.vout:g} V must both be negative.")
            return
        low, high = abs(self.vin) * (1 - self.vin_tol), abs(self.vin) * (1 + self.vin_tol)
        if low < lim.vin[0] or high > lim.vin[1]:
            self.errors.append(f"VIN={self.vin:g} V +/-{100 * self.vin_tol:g} % spans -{low:.2f}..-{high:.2f} V; "
                               f"the part needs -{lim.vin[0]:g}..-{lim.vin[1]:g} V.")
        if not lim.vout[0] <= abs(self.vout) <= lim.vout[1]:
            self.errors.append(f"VOUT={self.vout:g} V is outside the {self.PART} range "
                               f"(-{lim.vout[0]:g}..-{lim.vout[1]:g} V).")
        headroom = low - abs(self.vout)
        if headroom < lim.dropout:
            self.errors.append(f"Headroom is {headroom:.2f} V at the lowest input; dropout is up to "
                               f"{lim.dropout:g} V.")
        elif headroom < HEADROOM - 1e-9:
            self.warnings.append(f"Headroom is {headroom:.2f} V; TI specifies the accuracy from {HEADROOM:g} V.")
        if not 0 < self.iout <= lim.iout:
            self.errors.append(f"IOUT={self.iout:g} A: the {self.PART} is rated for {lim.iout:g} A.")
        if self.in_rail == self.out_rail or "GND" in (self.in_rail, self.out_rail):
            self.errors.append(f"Input {self.in_rail} and output {self.out_rail} need different names, "
                               f"neither GND.")
        if self.en_signal_type not in PORTS:
            self.errors.append(f"en_signal_type={self.en_signal_type!r}: use {', '.join(PORTS)}.")
        if not self.input_caps or not self.output_caps:
            self.errors.append("input_caps and output_caps each need at least one part.")

    def check_divider(self) -> None:
        lim, (top, bottom) = self.LIMITS, self.fb
        if bottom.ohms > lim.rbot_max:
            self.errors.append(f"Rbot={fmt_ohms(bottom.ohms)}: at most {fmt_ohms(lim.rbot_max)}.")
        current = abs(self.vout) / (top.ohms + bottom.ohms)
        if current < lim.i_divider:
            self.errors.append(f"The divider draws {current * 1e6:.3g} uA; the output needs at least "
                               f"{lim.i_divider * 1e6:g} uA. Use smaller resistors.")
        nominal = lim.vref * self.fb.gain
        part = 1 - 1 / self.fb.gain
        spread = lim.vref_tol + part * (top.tol + bottom.tol) + lim.i_fb * top.ohms / nominal
        self.report.append(f"VOUT -{nominal:.3f} V nominal ({100 * (nominal / abs(self.vout) - 1):+.1f} %), "
                           f"+/-{100 * spread:.1f} % over reference, resistors and FB current")
        self.report.append(f"Divider current {current * 1e6:.0f} uA")

    def check_caps(self) -> None:
        lim = self.LIMITS
        v_in = abs(self.vin) * (1 + self.vin_tol)
        self.cin, self.cout = [any_cap(c) for c in self.input_caps], [any_cap(c) for c in self.output_caps]
        for what, caps, volts, (least, most) in (("Input", self.cin, v_in, lim.cin),
                                                 ("Output", self.cout, abs(self.vout), lim.cout)):
            for c in dict.fromkeys(caps):
                self.check_cap_voltage(f"{what} cap", c, volts)
            farads = sum(c.farads for c in caps)
            if farads < 0.999 * least:
                self.errors.append(f"{what} capacitance is {farads * 1e6:.3g} uF nominal; the datasheet "
                                   f"asks for at least {least * 1e6:g} uF.")
            if most and farads > 1.001 * most:
                self.warnings.append(f"{what} capacitance is {farads * 1e6:.3g} uF, above the "
                                     f"{most * 1e6:g} uF TI recommends.")
            left = sum(c.farads if c.esr else biased(c, volts) for c in caps)
            self.report.append(f"{what} capacitance {farads * 1e6:.3g} uF, about {left * 1e6:.3g} uF under bias")
        if lim.needs_esr:
            self.check_esr(*lim.needs_esr)
        self.c_nr = self.small_cap("NR", self.nr_cap, lim.nr_max, lim.vref)
        self.c_ff = self.small_cap("CFF", self.ff_cap, lim.cff_max, abs(self.vout) - lim.vref)
        if self.c_nr:
            self.report.append(f"Start-up about {lim.t_ss * self.c_nr.farads * 1e3:.3g} ms, set by the NR cap")
        if self.c_ff and lim.tau_ff_max and self.c_ff.farads * self.fb.top.ohms > lim.tau_ff_max:
            self.warnings.append(f"CFF x Rtop is {self.c_ff.farads * self.fb.top.ohms * 1e6:.0f} us; above "
                                 f"{lim.tau_ff_max * 1e6:g} us it slows the start-up.")

    def check_esr(self, low: float, high: float) -> None:
        if any(c.esr is None for c in self.cout):
            self.errors.append("The output capacitors need ESR to be stable: use tantalum, aluminum or "
                               "polymer parts, not ceramics.")
            return
        esr = 1 / sum(1 / c.esr for c in self.cout if c.esr)
        if not low <= esr <= high:
            self.errors.append(f"Output ESR is {esr * 1e3:.0f} mOhm; stable from {low * 1e3:g} mOhm "
                               f"to {high:g} Ohm.")

    def small_cap(self, what: str, mpn: str, most: float, volts: float) -> Cap | None:
        if mpn == "none":
            return None
        if not most:
            self.errors.append(f"The {self.PART} has no use for a {what} capacitor here.")
            return None
        c = cap(mpn)
        self.check_cap_voltage(f"{what} cap", c, volts)
        if c.farads > 1.001 * most:
            self.errors.append(f"{what} cap {c}: at most {most * 1e9:g} nF.")
        return c

    def check_thermal(self) -> None:
        lim = self.LIMITS
        watts = (abs(self.vin) * (1 + self.vin_tol) - abs(self.vout)) * self.iout
        tj = self.ambient + watts * lim.theta_ja
        self.report.append(f"IC loss {watts:.2f} W at {self.iout:g} A, Tj {tj:.0f} C at {self.ambient:g} C "
                           f"ambient ({lim.theta_ja} C/W)")
        if tj > lim.tj_max:
            self.errors.append(f"Thermal: Tj reaches {tj:.0f} C (limit {lim.tj_max:g} C). Reduce IOUT, VIN "
                               f"or ambient.")
        elif tj > lim.tj_max - 25:
            self.warnings.append(f"Thermal: Tj is {tj:.0f} C, limit {lim.tj_max:g} C. Copper area matters.")

    def summary(self) -> str:
        enable = f"{self.en_signal}: {self.LIMITS.en_note}" if self.en_signal else "always on"
        return "\n".join([f"{self.PART}: {self.in_rail} -> {self.out_rail} @ {self.iout:g} A, {enable}",
                          f"  Divider  Rtop={self.fb.top}  Rbot={self.fb.bottom}",
                          *(f"  {r}" for r in self.report),
                          *(f"  WARNING: {w}" for w in self.warnings)])

    def library_symbol(self) -> Node:
        return drawing.library_symbol(self.LIMITS)

    def draw(self, sheet: Sheet) -> None:
        drawing.draw(self, sheet)
