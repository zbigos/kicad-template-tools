#!/usr/bin/env python3
"""Generate a checked AP61300Z6-7 buck converter as a KiCad 10 schematic.

    python3 ap61300_gen.py                                  # the original +3V3 stage
    python3 ap61300_gen.py --vout 1.8 --cout 3xGRM21BR61A226ME44L -o buck_1v8.kicad_sch

or, as a library:

    from ap61300_gen import Buck
    Buck(vout=1.8, output_caps=["GRM21BR61A226ME44L"] * 3).write("buck_1v8.kicad_sch")

R, L and C are gigalib part numbers; resistors can also be values (see README).

Invalid designs raise DesignError listing every problem found.
"""
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parents[3] / "common")]
import ap61300_drawing as drawing  # noqa: E402
from kicad_blocks import (PORTS, Divider, Node, Sheet, fmt_ohms, main,  # noqa: E402
                          rail_name)
from kicad_buck import Converter  # noqa: E402

# ---------------------------------------------------------------- datasheet
# Diodes DS43404 (AP61300/AP61302). Electrical table read from Rev. 1; VOUT_MAX
# is the tighter limit of Rev. 5 (Rev. 1 said "up to VIN").
VREF, VREF_TOL = 0.600, 0.02
VIN_MIN, VIN_MAX = 2.4, 5.5
VOUT_MAX = 3.6
IOUT_MAX = 3.0
FSW = 2.2e6                         # typ
T_ON_MIN = T_OFF_MIN = 70e-9        # typ
T_SS = 0.5e-3                       # typ soft-start
RDS_HS, RDS_LS = 0.070, 0.050
I_PEAK_MIN, I_PEAK_TYP = 3.5, 5.5   # high-side peak current limit
EN_RISE, EN_FALL = 0.91, 0.83       # typ only, no min/max published
EN_PFM_GAP = 0.200                  # EN > VIN - 200 mV selects PFM
THETA_JA, TJ_MAX = 141.0, 125.0
L_MIN, L_MAX = 0.47e-6, 2.2e-6      # recommended inductor range
L_TABLE = 1.0e-6                    # Table 1 uses 1 uH for every VOUT
RIPPLE_MIN, RIPPLE_MAX = 0.30, 0.50 # of 3 A
DCR_MAX = 0.030
IRMS_MARGIN = 1.35                  # inductor DC rating >= 135 % of load
CIN_MIN, COUT_MIN = 10e-6, 22e-6    # nominal
FB_RPAR_MAX = 121e3                 # largest R1||R2 in Table 1 (200k||301k)


# ---------------------------------------------------------------- design
@dataclass
class Buck(Converter):
    PART, KEY, WHAT = "AP61300", "ap61300", "buck converter"

    vout: float = 3.3
    iout: float = 3.0
    vin: float = 5.0
    vin_tol: float = 0.05
    input_caps: list[str] = field(
        default_factory=lambda: ["GRM21BR61A226ME44L", "GRM155R71C104KA88D"])
    output_caps: list[str] = field(
        default_factory=lambda: ["GRM21BR61A226ME44L"] * 2)
    inductor: str = "IHLP2020BZEK1R0M01"
    r_case: str = "0402"            # for resistors given as values or picked
    # feedback divider: part number or value; None is picked
    rtop: str | float | None = None
    rbot: str | float | None = None
    vout_tol: float = 0.015         # allowed nominal setpoint error
    # enable from a net instead of the divider below
    en_signal: str | None = None
    en_signal_type: str = "local"   # "local", "hierarchical" or "global" label
    # enable divider, hung off another rail for sequencing
    en_rail: float = 1.35
    en_rail_tol: float = 0.05
    en_on: float = 0.90             # start when en_rail reaches this fraction
    en_on_tol: float = 0.02
    en_rtop: str | float | None = None
    en_rbot: str | float | None = None
    ambient: float = 25.0
    # net names, derived from the voltages when None
    vin_net: str | None = None
    vout_net: str | None = None
    en_net: str | None = None
    # first reference designators
    ref_u: int = 12
    ref_l: int = 8
    ref_c: int = 176                # output caps first, then input caps
    ref_fb: int = 38
    ref_en: int = 42
    ref_pwr: int = 210
    strict: bool = False            # treat warnings as errors

    def check(self) -> None:
        self.check_ranges(VREF, VOUT_MAX, IOUT_MAX, VIN_MIN, VIN_MAX, self.vin_tol)
        self.en: Divider | None = None
        self.en_target = self.en_on * self.en_rail
        if self.en_signal:
            self.check_enable_signal()
        else:
            self.check_enable_rail()
        self.stop_on_errors()

        self.fb = self.divider("Feedback divider", VREF, self.vout, self.vout_tol,
                               self.rtop, self.rbot, "100k")
        self.report_vout(VREF, VREF_TOL)
        rpar = self.fb.top.ohms / self.fb.gain
        if rpar > FB_RPAR_MAX:
            self.warnings.append(f"Feedback divider is {fmt_ohms(rpar)} in parallel, higher "
                                 f"than anything in datasheet Table 1; FB will pick up "
                                 f"noise. Lower both resistors.")
        if not self.en_signal:
            self.en = self.divider("Enable divider", EN_RISE, self.en_target, self.en_on_tol,
                                   self.en_rtop, self.en_rbot, "10k")
            self.check_enable(self.en)
        self.check_timing()
        self.check_ripple()
        self.check_thermal(RDS_HS, RDS_LS, THETA_JA, TJ_MAX)

    def check_enable_signal(self) -> None:
        if self.en_signal_type not in PORTS:
            self.errors.append(f"en_signal_type={self.en_signal_type!r}: use {', '.join(PORTS)}.")
        if self.en_rtop is not None or self.en_rbot is not None:
            self.errors.append("en_signal replaces the enable divider; drop en_rtop and en_rbot.")
        if self.en_signal in (self.out_rail, self.inner_net("SW"), self.inner_net("FB")):
            self.errors.append(f"EN is fed from the converter's own net {self.en_signal}; "
                               f"it would never start.")
        self.v_on = EN_RISE
        self.report.append(
            f"EN from {self.en_signal} ({self.en_signal_type}), level not checked: on above "
            f"{EN_RISE} V, off below {EN_FALL} V (typical), at most VIN + 0.3 V")
        self.report.append("Light load mode: forced PWM if that level stays below VIN - 200 mV, "
                           "otherwise PFM")

    def check_enable_rail(self) -> None:
        self.en_from = self.en_net or rail_name(self.en_rail)
        if self.en_from == self.out_rail:
            self.errors.append(f"EN is fed from the converter's own output "
                               f"({self.out_rail}); it would never start.")
        for name, v in ((self.in_rail, self.vin), (self.out_rail, self.vout)):
            if name == self.en_from and abs(v / self.en_rail - 1) > 1e-6:
                self.errors.append(f"Enable rail {self.en_from} is set to {self.en_rail:g} V "
                                   f"but the same net is {v:g} V elsewhere.")
        if self.en_target <= EN_RISE:
            self.errors.append(f"Enable rail {self.en_from}: {100 * self.en_on:g} % of "
                               f"{self.en_rail:g} V is {self.en_target:.2f} V, not above the "
                               f"{EN_RISE} V EN threshold, so no divider can work. Use a "
                               f"higher rail.")

    def check_enable(self, en: Divider) -> None:
        top, bottom = en
        self.report.append(f"EN  Rtop={top}  Rbot={bottom}")
        self.v_on = EN_RISE * en.gain
        v_en = self.en_rail / en.gain
        worst = EN_RISE * (1 + top.ohms * (1 + top.tol) / (bottom.ohms * (1 - bottom.tol)))
        rail_low = self.en_rail * (1 - self.en_rail_tol)
        self.report.append(f"EN {v_en:.3f} V; on at {self.en_from} > {self.v_on:.2f} V, "
                           f"off below {EN_FALL * en.gain:.2f} V (typical thresholds)")
        if worst >= rail_low:
            self.errors.append(f"Enable divider: may need {worst:.3f} V on {self.en_from}, "
                               f"but that rail can sit at {rail_low:.3f} V; the converter "
                               f"might never start. Lower Rtop.")
        if v_en * (1 + self.en_rail_tol) > self.vlo + 0.3:
            self.errors.append(f"EN pin at {v_en:.2f} V exceeds its absolute maximum of "
                               f"VIN + 0.3 V.")
        gap = self.vin - v_en
        if abs(gap - EN_PFM_GAP) < 0.1:
            self.warnings.append(f"EN is {1e3 * gap:.0f} mV below VIN, too close to the "
                                 f"200 mV PFM/PWM boundary; the mode is ambiguous.")
        self.report.append("Light load mode: " + ("PFM" if gap < EN_PFM_GAP
                                                  else "forced PWM (EN < VIN - 200 mV)"))

    def check_timing(self) -> None:
        self.check_on_time(FSW, T_ON_MIN)
        t_off = (1 - self.vout / self.vlo) / FSW
        if self.check_dropout(RDS_HS) and t_off < T_OFF_MIN:
            self.warnings.append(f"Off-time at VIN={self.vlo:.2f} V is {t_off * 1e9:.0f} ns, below "
                                 f"the {T_OFF_MIN * 1e9:.0f} ns minimum; the part enters its "
                                 f"low-dropout mode and the frequency drops.")

    def check_ripple(self) -> None:
        ind, tag = self.coil, f"Inductor {self.coil}"
        ripple = self.check_inductor(FSW, I_PEAK_MIN, I_PEAK_TYP, "typical")
        frac = ripple.nominal / IOUT_MAX
        if not 0.999 * L_MIN <= ind.henries <= 1.001 * L_MAX:
            self.errors.append(f"{tag}: outside the recommended 0.47..2.2 uH.")
        if frac > RIPPLE_MAX:
            lmin = ind.henries * frac / RIPPLE_MAX
            self.errors.append(f"{tag}: ripple is {ripple.nominal:.2f} A ({100 * frac:.0f} % of 3 A); the "
                     f"datasheet wants 30..50 %. Use at least {lmin * 1e6:.2f} uH.")
        elif frac < RIPPLE_MIN and ind.henries > 1.001 * L_TABLE:
            self.warnings.append(f"{tag}: ripple is only {ripple.nominal:.2f} A ({100 * frac:.0f} % of 3 A), "
                     f"below the 30..50 % guideline.")
        if ind.irms < IRMS_MARGIN * self.iout:
            self.errors.append(f"{tag}: rated {ind.irms:g} A DC; the datasheet asks for 135 % "
                     f"of load, {IRMS_MARGIN * self.iout:.2f} A.")
        if ind.dcr > DCR_MAX:
            self.warnings.append(f"{tag}: DCR {ind.dcr * 1e3:g} mOhm is above the recommended "
                     f"30 mOhm.")
        self.report.append(f"Ripple {ripple.nominal:.2f} A ({100 * frac:.0f} % of 3 A), peak {ripple.peak:.2f} A"
                 + ("; below the 30 % guideline, but 1 uH is datasheet Table 1"
                    if frac < RIPPLE_MIN and
                    abs(ind.henries / L_TABLE - 1) < 1e-3 else ""))

        self.check_caps(CIN_MIN, COUT_MIN)
        self.check_output_ripple(ripple, FSW)
        self.check_soft_start(T_SS, I_PEAK_MIN)

    def library_symbol(self) -> Node:
        return drawing.library_symbol()

    def draw(self, sheet: Sheet) -> None:
        drawing.draw(self, sheet)


if __name__ == "__main__":
    main(Buck)
