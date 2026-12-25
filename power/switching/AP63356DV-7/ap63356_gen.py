#!/usr/bin/env python3
"""Generate a checked AP63356DV-7 or AP63357DV-7 buck converter as a KiCad 10 schematic.

    python3 ap63356_gen.py                                  # +12V -> +5V, 3 A
    python3 ap63356_gen.py --vin 24 --vout 3.3 --inductor IHLP4040DZEK4R7M01 -o buck_3v3.kicad_sch

or, as a library:

    from ap63356_gen import Buck
    Buck(vin_on=10, vin_off=9).write("buck_5v.kicad_sch")

The regulator, R, L and C are gigalib parts; resistors can also be values (see README).

Invalid designs raise DesignError listing every problem found.
"""
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parents[3] / "common")]
import ap63356_drawing as drawing  # noqa: E402
from kicad_blocks import (E96, PORTS, Cap, Divider, Node, Sheet, cap, find_load_cap,  # noqa: E402
                          library_part, main, nearest, resistor)
from kicad_buck import Converter  # noqa: E402

# ---------------------------------------------------------------- datasheet
# Diodes DS41949 Rev. 3-2 (August 2019), AP63356/AP63357.
MPNS = {"AP63356DV-7": "forced PWM", "AP63357DV-7": "PFM at light load"}
VREF, VREF_TOL = 0.800, 0.01
VIN_MIN, VIN_MAX = 3.8, 32.0
VOUT_MAX = 31.0
IOUT_MAX = 3.5
FSW, FSW_MIN, FSW_MAX = 450e3, 400e3, 500e3     # typ, and its limits
T_ON_MIN = 120e-9                   # max of the minimum on-time
T_SS = 4e-3                         # typ soft-start
RDS_HS, RDS_LS = 0.074, 0.040       # typ
I_PEAK_MIN, I_PEAK_TYP = 4.0, 5.0   # high-side peak current limit
I_VALLEY_MIN = 3.2                  # low-side valley current limit
EN_ON, EN_OFF = 1.18, 1.08          # typ thresholds
I_EN, I_EN_ON = 1.5e-6, 5.5e-6      # current out of EN below and above the threshold
EN_ABS_MAX = 35.0
PG_ABS_MAX = 6.0
THETA_JA, TJ_MAX = 25.0, 125.0      # 4 layers, 2 oz
L_MIN, L_MAX = 2.2e-6, 10e-6        # "approximately 2.2 uH to 10 uH"
RIPPLE_MIN, RIPPLE_MAX = 0.30, 0.50 # of 3.5 A
DCR_MAX = 0.030
IRMS_MARGIN = 1.35                  # inductor DC rating >= 135 % of load
CIN_MIN = 10e-6                     # nominal
# Table 1 (internal compensation): VOUT -> L, total COUT, feedforward capacitor
TABLE = ((1.2, 2.2e-6, 66e-6, None), (1.5, 2.2e-6, 44e-6, None), (1.8, 2.2e-6, 44e-6, None),
         (2.5, 3.3e-6, 44e-6, 27e-12), (3.3, 4.7e-6, 44e-6, 33e-12), (5.0, 6.8e-6, 44e-6, 47e-12),
         (12.0, 10e-6, 88e-6, None))


# ---------------------------------------------------------------- design
def uvlo(v_on: float, v_off: float, rtop: str | float | None, rbot: str | float | None,
         r_case: str) -> tuple[Divider, float, float] | None:
    """The EN divider for thresholds across it, by datasheet Eq. 2 and 3, and what it really gives.
    None if v_off is too close to v_on for any divider."""
    ideal = (EN_OFF / EN_ON * v_on - v_off) / (I_EN_ON - EN_OFF / EN_ON * I_EN)
    if ideal <= 0:
        return None
    top = resistor(nearest(E96, ideal) if rtop is None else rtop, r_case)
    low = EN_OFF * top.ohms / (v_off - EN_OFF + I_EN_ON * top.ohms)
    bottom = resistor(nearest(E96, low) if rbot is None else rbot, r_case)
    on = EN_ON + top.ohms * (EN_ON / bottom.ohms - I_EN)
    off = EN_OFF + top.ohms * (EN_OFF / bottom.ohms - I_EN_ON)
    return Divider(top, bottom), on, off


@dataclass
class Buck(Converter):
    PART, KEY, WHAT = "AP63356", "ap63356", "buck converter"

    mpn: str = "AP63356DV-7"      # or "AP63357DV-7"
    vout: float = 5.0
    iout: float = 3.0
    vin: float = 12.0
    vin_tol: float = 0.05
    input_caps: list[str] = field(
        default_factory=lambda: ["GRM31CD71H106KE11L", "GRM155R71H104KE14D"])
    output_caps: list[str] = field(
        default_factory=lambda: ["GRM32ER71E226KE15L"] * 2)
    inductor: str = "IHLP4040DZEK6R8M01"
    boot_cap: str = "GRM155R71H104KE14D"
    r_case: str = "0402"            # for resistors given as values or picked
    # feedback divider: part number or value; None is picked
    rtop: str | float | None = None
    rbot: str | float | None = None
    vout_tol: float = 0.015         # allowed nominal setpoint error
    ff_cap: str = "auto"            # across rtop: "auto" (Table 1), "none" or a part number
    # external compensation instead of COMP on GND: r_comp and c_comp in series, c_comp_hf across both
    r_comp: str | float | None = None
    c_comp: str | None = None
    c_comp_hf: str | None = None
    # enable: tied to VIN, unless there are UVLO voltages or a net
    vin_on: float | None = None     # start above this VIN
    vin_off: float | None = None    # stop below this VIN
    en_rtop: str | float | None = None
    en_rbot: str | float | None = None
    en_signal: str | None = None
    en_signal_type: str = "local"   # "local", "hierarchical" or "global" label
    # power-good: always a PG_<rail> net; with pg_net and pg_rail also a pull-up
    pg_type: str = "local"
    pg_net: str | None = None
    pg_rail: float | None = None
    pg_r: str | float = "100k"
    ambient: float = 25.0
    # net names, derived from the voltages when None
    vin_net: str | None = None
    vout_net: str | None = None
    # first reference designators
    ref_u: int = 1
    ref_l: int = 1
    ref_c: int = 1                  # boot, output, input, feedforward, compensation
    ref_r: int = 1                  # feedback, compensation, enable, power-good
    ref_pwr: int = 310
    strict: bool = False            # treat warnings as errors

    def check(self) -> None:
        self.check_ranges(VREF, VOUT_MAX, IOUT_MAX, VIN_MIN, VIN_MAX, self.vin_tol)
        self.check_options()
        self.stop_on_errors()

        self.ic = library_part(self.mpn, "ic")
        self.mode = MPNS[self.mpn]
        if self.mpn == "AP63357DV-7":
            self.report.append("PFM at light load: output ripple there is not estimated")
        self.boot = cap(self.boot_cap)
        self.fb = self.divider("Feedback divider", VREF, self.vout, self.vout_tol,
                               self.rtop, self.rbot, "30k")
        self.report_vout(VREF, VREF_TOL)
        self.check_compensation()
        self.check_enable()
        self.check_pg()
        self.check_on_time(FSW_MAX, T_ON_MIN)
        self.check_dropout(RDS_HS)
        self.check_ripple()
        self.check_thermal(RDS_HS, RDS_LS, THETA_JA, TJ_MAX)

    def check_options(self) -> None:
        if self.mpn not in MPNS:
            self.errors.append(f"mpn={self.mpn!r}: use {', '.join(MPNS)}.")
        for name, kind in (("en_signal_type", self.en_signal_type), ("pg_type", self.pg_type)):
            if kind not in PORTS:
                self.errors.append(f"{name}={kind!r}: use {', '.join(PORTS)}.")
        if (self.r_comp is None) != (self.c_comp is None):
            self.errors.append("Set r_comp and c_comp together (external compensation).")
        if self.c_comp_hf and self.r_comp is None:
            self.errors.append("c_comp_hf needs r_comp and c_comp.")
        if (self.vin_on is None) != (self.vin_off is None):
            self.errors.append("Set vin_on and vin_off together.")
        if self.vin_on is None and (self.en_rtop is not None or self.en_rbot is not None):
            self.errors.append("en_rtop and en_rbot need vin_on and vin_off.")
        if self.en_signal and self.vin_on is not None:
            self.errors.append("en_signal replaces the UVLO divider; drop vin_on and vin_off.")
        if self.en_signal in (self.out_rail, self.inner_net("SW"), self.inner_net("FB")):
            self.errors.append(f"EN is fed from the converter's own net {self.en_signal}; "
                               f"it would never start.")
        if (self.pg_net is None) != (self.pg_rail is None):
            self.errors.append("Set pg_net and pg_rail together (name and voltage of the PG pull-up rail).")

    def check_compensation(self) -> None:
        row = next((r for r in TABLE if abs(r[0] / self.vout - 1) < 0.02), None)
        self.external = self.r_comp is not None
        self.ff: Cap | None = None
        if self.ff_cap == "auto":
            if row and row[3] and not self.external:
                self.ff = find_load_cap(row[3])
        elif self.ff_cap != "none":
            self.ff = cap(self.ff_cap)
        if self.ff:
            self.check_cap_voltage("Feedforward cap", self.ff, self.vout)
        self.comp = None
        if self.r_comp is not None and self.c_comp is not None:
            self.comp = (resistor(self.r_comp, self.r_case), cap(self.c_comp))
        self.comp_hf = cap(self.c_comp_hf) if self.c_comp_hf else None
        self.report.append("Compensation: " + ("external, on COMP" if self.external else "internal (COMP on GND)"))

    def check_enable(self) -> None:
        self.en: Divider | None = None
        if self.en_signal:
            self.report.append(f"EN from {self.en_signal} ({self.en_signal_type}), level not checked: on above "
                               f"{EN_ON} V, off below {EN_OFF} V (typical), at most {EN_ABS_MAX:g} V")
            return
        if self.vin_on is None or self.vin_off is None:
            self.report.append("EN tied to VIN: starts with the input")
            return
        divider = uvlo(self.vin_on, self.vin_off, self.en_rtop, self.en_rbot, self.r_case)
        if divider is None:
            self.errors.append(f"UVLO: vin_off={self.vin_off:g} V must be below {EN_OFF / EN_ON:.3f} x vin_on "
                               f"({EN_OFF / EN_ON * self.vin_on:.2f} V).")
            return
        self.en, on, off = divider
        top, bottom = self.en
        self.report.append(f"EN  Rtop={top}  Rbot={bottom}: on at {on:.2f} V, off at {off:.2f} V (typical)")
        for name, got, wanted in (("on", on, self.vin_on), ("off", off, self.vin_off)):
            if abs(got / wanted - 1) > 0.05:
                self.errors.append(f"UVLO: turns {name} at {got:.2f} V, wanted {wanted:g} V (over 5 % off).")
        if on >= self.vlo:
            self.errors.append(f"UVLO: needs {on:.2f} V to start, but VIN can sit at {self.vlo:.2f} V.")
        if self.vin_off < VIN_MIN:
            self.errors.append(f"UVLO: vin_off={self.vin_off:g} V is below the {VIN_MIN} V input minimum.")

    def check_pg(self) -> None:
        self.r_pg = None
        if self.pg_net is None or self.pg_rail is None:
            self.report.append("PG: open drain with the internal 5M pull-up only")
            return
        self.r_pg = resistor(self.pg_r, self.r_case)
        if self.pg_rail > PG_ABS_MAX:
            self.errors.append(f"PG is pulled up to {self.pg_rail:g} V but the pin's absolute maximum is "
                               f"{PG_ABS_MAX:g} V.")

    def check_ripple(self) -> None:
        ind, tag = self.coil, f"Inductor {self.coil}"
        ripple = self.check_inductor(FSW, I_PEAK_MIN, I_PEAK_TYP, "typical", FSW_MIN)
        frac = ripple.nominal / IOUT_MAX
        row = min(TABLE, key=lambda r: abs(r[0] - self.vout))
        if not 0.999 * L_MIN <= ind.henries <= 1.001 * L_MAX:
            self.warnings.append(f"{tag}: outside the recommended 2.2..10 uH.")
        if frac > RIPPLE_MAX:
            lmin = ind.henries * frac / RIPPLE_MAX
            self.errors.append(f"{tag}: ripple is {ripple.nominal:.2f} A ({100 * frac:.0f} % of 3.5 A); the "
                               f"datasheet wants 30..50 %. Use at least {lmin * 1e6:.2f} uH.")
        elif frac < RIPPLE_MIN and ind.henries > 1.001 * row[1]:
            self.warnings.append(f"{tag}: ripple is only {ripple.nominal:.2f} A ({100 * frac:.0f} % of 3.5 A), "
                                 f"below the 30..50 % guideline.")
        valley = self.iout - ripple.nominal / 2
        if valley > I_VALLEY_MIN:
            self.errors.append(f"Valley inductor current {valley:.2f} A exceeds the guaranteed "
                               f"{I_VALLEY_MIN} A low-side limit; reduce IOUT or lower L.")
        if ind.irms < IRMS_MARGIN * self.iout:
            self.errors.append(f"{tag}: rated {ind.irms:g} A DC; the datasheet asks for 135 % "
                               f"of load, {IRMS_MARGIN * self.iout:.2f} A.")
        if ind.dcr > DCR_MAX:
            self.warnings.append(f"{tag}: DCR {ind.dcr * 1e3:g} mOhm is above the recommended 30 mOhm.")
        self.report.append(f"Ripple {ripple.nominal:.2f} A ({100 * frac:.0f} % of 3.5 A), peak {ripple.peak:.2f} A "
                           f"(L at -{100 * ind.tol:g} %, {FSW_MIN / 1e3:g} kHz)")

        self.check_cap_voltage("Boot cap", self.boot, 6.0)
        self.check_caps(CIN_MIN, row[2])
        self.check_output_ripple(ripple, FSW_MIN)
        self.check_soft_start(T_SS, I_PEAK_MIN)

    def library_symbol(self) -> Node | None:
        return None                 # the regulator's symbol comes from gigalib

    def draw(self, sheet: Sheet) -> None:
        drawing.draw(self, sheet)


if __name__ == "__main__":
    main(Buck)
