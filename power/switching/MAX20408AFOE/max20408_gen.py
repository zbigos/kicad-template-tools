#!/usr/bin/env python3
"""Generate a checked MAX20408AFOE/VY+ buck converter as a KiCad 10 schematic.

    python3 max20408_gen.py                                 # the original +1V0 stage
    python3 max20408_gen.py --vout 1.8 --iout 6 -o buck_1v8.kicad_sch

or, as a library:

    from max20408_gen import Buck
    Buck(output_caps=["GRM32ER70J476KE20L"] * 6).write("core.kicad_sch")

R, L and C are gigalib part numbers; resistors can also be values (see README).

Invalid designs raise DesignError listing every problem found.
"""
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parents[3] / "common")]
import max20408_drawing as drawing  # noqa: E402
from kicad_blocks import Node, Sheet, biased, cap, main, resistor  # noqa: E402
from kicad_buck import Converter  # noqa: E402

# ---------------------------------------------------------------- datasheet
# Analog Devices MAX20408/MAX20410, non-E part, 2.1 MHz option (AFOE).
VREF, VREF_TOL = 0.800, 0.015
VIN_MIN, VIN_MAX = 3.0, 36.0
UVLO_RISE_MAX = 3.2
VOUT_MAX = 6.0                      # adjustable range of the 2.1 MHz non-E part
IOUT_MAX = 8.0
FSW = 2.1e6
T_ON_MIN = 60e-9                    # max of the minimum on-time
DUTY_MAX = 0.98
T_SS = 2.5e-3
RDS_HS, RDS_LS = 0.025, 0.012       # typ
I_LIM_MIN, I_LIM_MAX = 10.0, 14.0   # high-side current limit
EN_LOW, EN_HIGH = 0.5, 1.2          # guaranteed off / guaranteed on
PG_ABS_MAX, PG_SINK = 6.0, 1e-3     # PGOOD pin voltage; sink at which VOL is specified
THETA_JA, TJ_MAX = 38.6, 150.0      # JEDEC 4-layer board
L_REC, L_SPAN = 0.47e-6, 0.50       # recommended 0.47 uH, stay within +/-50 %
COUT_MIN = 70e-6                    # recommended minimum at 2.1 MHz
SUP_HF, SUP_BULK = 0.1e-6, 4.7e-6   # one of each on both sides of the IC
RBOT_MAX = 20e3
V_BIAS, C_BIAS, C_BOOT = 1.8, 2.2e-6, 0.1e-6
F_CROSS = 100e3                     # lesser of fSW/10 and 100 kHz


# ---------------------------------------------------------------- design
@dataclass
class Buck(Converter):
    PART, KEY, WHAT = "MAX20408", "max20408", "buck converter"

    vout: float = 1.0
    iout: float = 8.0
    vin: float = 5.0
    vin_tol: float = 0.05
    input_caps: list[str] = field(
        default_factory=lambda: ["GRM155R71C104KA88D", "GRM21BR71A475KE51L"] * 2 +
                                ["GRM21BR61A226ME44L"] * 2)
    output_caps: list[str] = field(
        default_factory=lambda: ["GRM32ER70J476KE20L"] * 4)
    inductor: str = "IHLP2020BZEKR47M01"
    boot_cap: str = "GRM155R71C104KA88D"
    bias_cap: str = "GRM188C71E225KE11D"
    r_case: str = "0402"            # for resistors given as values or picked
    # feedback divider: part number or value; None is picked
    rtop: str | float | None = None
    rbot: str | float | None = None
    vout_tol: float = 0.015         # allowed nominal setpoint error
    # EN: RC delay from VIN
    en_r: str = "ERJ2RKF1003X"
    en_cap: str = "GRM155R61C105KA12D"
    # PGOOD pull-up, to VIN unless pg_net/pg_rail say otherwise
    pg_r: str = "ERJ2RKF1002X"
    pg_rail: float | None = None
    pg_net: str | None = None
    mode: str = "fpwm"              # "fpwm" ties SYNC to BIAS, "skip" ties it to GND
    load_step: float | None = None         # A, for the droop estimate; default half of iout
    ambient: float = 25.0
    # net names, derived from the voltages when None
    vin_net: str | None = None
    vout_net: str | None = None
    # first reference designators
    ref_u: int = 9
    ref_l: int = 1
    ref_c: int = 155                # boot, outputs, inputs, BIAS, EN
    ref_r: int = 30                 # Rtop, Rbot, EN, PGOOD
    ref_pwr: int = 164
    strict: bool = False            # treat warnings as errors

    def check(self) -> None:
        self.check_ranges(VREF, VOUT_MAX, IOUT_MAX, VIN_MIN, VIN_MAX, self.vin_tol)
        if self.mode not in ("fpwm", "skip"):
            self.errors.append(f"mode={self.mode!r}: use 'fpwm' or 'skip'.")
        if (self.pg_net is None) != (self.pg_rail is None):
            self.errors.append("Set pg_net and pg_rail together (name and voltage of the PGOOD "
                     "pull-up rail).")
        self.stop_on_errors()

        self.fb = self.divider("Feedback divider", VREF, self.vout, self.vout_tol,
                               self.rtop, self.rbot, "10k")
        self.report_vout(VREF, VREF_TOL)
        if self.fb.bottom.ohms > RBOT_MAX:
            self.errors.append(f"Feedback divider: Rbot={self.fb.bottom}; the datasheet asks "
                               f"for less than 20k.")
        if self.vlo < UVLO_RISE_MAX:
            self.warnings.append(f"VIN can sit at {self.vlo:.2f} V but the UVLO may need "
                                 f"{UVLO_RISE_MAX} V to release; the part might not start.")
        self.check_on_time(FSW, T_ON_MIN)
        self.check_dropout(RDS_HS, DUTY_MAX)
        self.check_power_stage()
        self.check_control_pins()
        self.check_thermal(RDS_HS, RDS_LS, THETA_JA, TJ_MAX)

    def check_power_stage(self) -> None:
        ind, tag = self.coil, f"Inductor {self.coil}"
        ripple = self.check_inductor(FSW, I_LIM_MIN, I_LIM_MAX, "maximum")
        lo, hi = L_REC * (1 - L_SPAN), L_REC * (1 + L_SPAN)
        if not lo <= ind.henries <= hi:
            self.warnings.append(f"{tag}: outside {lo * 1e6:.3f}..{hi * 1e6:.3f} uH, the +/-50 % window "
                     f"around the recommended 0.47 uH.")
        if ind.irms < self.iout:
            self.errors.append(f"{tag}: rated {ind.irms:g} A DC for a {self.iout:g} A load.")
        self.report.append(f"Ripple {ripple.nominal:.2f} A ({100 * ripple.nominal / self.iout:.0f} % of load), peak {ripple.peak:.2f} A "
                 f"(limit {I_LIM_MIN:g} A min)")

        self.check_caps(2 * (SUP_HF + SUP_BULK), COUT_MIN)
        n_hf = sum(0.5 * SUP_HF < c.farads < 1e-6 for c in self.cin)
        n_bulk = sum(c.farads > 0.99 * SUP_BULK for c in self.cin)
        if n_hf < 2 or n_bulk < 2:
            self.errors.append(f"Input caps: the IC has SUP pins on two sides and each needs 100n plus "
                     f">= 4.7u; found {n_hf} x 100n-class and {n_bulk} x >= 4.7u.")
        ceff = self.check_output_ripple(ripple, FSW)
        d = self.vout / self.vin
        cin = sum(biased(c, self.vin) for c in self.cin)
        dvin = self.iout * d * (1 - d) / (cin * FSW)
        if dvin > 0.03 * self.vin:
            self.warnings.append(f"Input ripple is about {dvin * 1e3:.0f} mV, over 3 % of VIN; add input "
                     f"capacitance.")
        step = self.load_step or self.iout / 2
        droop = step / (2 * math.pi * F_CROSS * ceff)
        self.report.append(f"Droop ~{droop * 1e3:.0f} mV ({100 * droop / self.vout:.1f} %) for a "
                 f"{step:g} A load step; input ripple ~{dvin * 1e3:.0f} mV")
        if droop > 0.05 * self.vout:
            self.warnings.append(f"Load step of {step:g} A droops about {droop * 1e3:.0f} mV, over 5 % of "
                     f"VOUT; add output capacitance.")
        self.check_soft_start(T_SS, I_LIM_MIN)

    def check_control_pins(self) -> None:
        self.boot, self.bias, self.en_c = cap(self.boot_cap), cap(self.bias_cap), cap(self.en_cap)
        self.r_en, self.r_pg = resistor(self.en_r, self.r_case), resistor(self.pg_r, self.r_case)
        self.pull_rail = self.pg_net or self.in_rail
        v_pull = self.pg_rail or self.vhi
        self.check_cap_voltage("EN cap", self.en_c, self.vhi)
        self.check_cap_voltage("Boot cap", self.boot, V_BIAS)
        self.check_cap_voltage("BIAS cap", self.bias, V_BIAS)
        if not 0.99 <= self.boot.farads / C_BOOT <= 1.01:
            self.errors.append(f"Boot cap {self.boot}: the datasheet specifies 0.1 uF.")
        if self.bias.farads < 0.99 * C_BIAS:
            self.errors.append(f"BIAS cap {self.bias}: the datasheet specifies at least 2.2 uF.")
        rc = self.r_en.ohms * self.en_c.farads
        self.t_en = [1e3 * rc * math.log(self.vin / (self.vin - v)) for v in (EN_LOW, EN_HIGH)]
        self.report.append(f"EN delay {self.t_en[0]:.0f}..{self.t_en[1]:.0f} ms after {self.in_rail} "
                 f"(EN between {EN_LOW} and {EN_HIGH} V)")
        if v_pull > PG_ABS_MAX:
            self.errors.append(f"PGOOD is pulled up to {v_pull:.2f} V but the pin's absolute maximum is "
                     f"{PG_ABS_MAX:g} V. Set pg_net and pg_rail to a lower rail.")
        if v_pull / self.r_pg.ohms > PG_SINK:
            self.warnings.append(f"PGOOD pull-up draws {1e3 * v_pull / self.r_pg.ohms:.1f} mA; its low level is "
                     f"only specified at 1 mA. Use a larger resistor.")

    def library_symbol(self) -> Node:
        return drawing.library_symbol()

    def draw(self, sheet: Sheet) -> None:
        drawing.draw(self, sheet)


if __name__ == "__main__":
    main(Buck)
