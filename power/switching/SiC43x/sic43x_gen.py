#!/usr/bin/env python3
"""Generate a checked Vishay SiC431, SiC437 or SiC438 buck converter as a KiCad 10 schematic.

    python3 sic43x_gen.py                                   # +12V -> +3V3, 12 A
    python3 sic43x_gen.py --mpn SiC431BED-T1-GE3 --vout 1.2 --iout 20 --inductor IHLP5050EZEKR33M01 \\
        --cout 8xGRM32ER71A476KE15L

or, as a library:

    from sic43x_gen import Buck
    Buck(vout=5.0, iout=8).write("buck_5v.kicad_sch")

The regulator, R, L and C are gigalib parts; resistors can also be values (see README).

Invalid designs raise DesignError listing every problem found.
"""
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parents[3] / "common")]
import sic43x_drawing as drawing  # noqa: E402
from kicad_blocks import Node, Sheet, cap, library_part, main, resistor  # noqa: E402
from kicad_buck.checks import Ripple  # noqa: E402
from kicad_buck.microbuck import Microbuck  # noqa: E402

# ---------------------------------------------------------------- datasheets
# Vishay 74589, S18-0866 Rev. D (August 2018), SiC431.
# Vishay 75921, S20-0679 Rev. D (August 2020), SiC437 and SiC438.
VREF, VREF_TOL = 0.600, 0.01
VIN_MAX = {"431": 24.0, "437": 28.0, "438": 28.0}
VIN_MIN = {"A": 4.5, "B": 4.5, "C": 3.0, "D": 3.0}      # C and D need an external 5 V bias
IOUT_MAX = {"431": 24.0, "437": 12.0, "438": 8.0}
RDS = {"431": (0.006, 0.002), "437": (0.0101, 0.0039), "438": (0.0101, 0.0055)}     # typ, high and low side
# ILIMIT setting, % -> (RMODE2, typical valley current limit in A); +/-20 %
ILIMIT: dict[str, dict[int, tuple[str, float]]] = {
    "431": {30: ("51k", 9.6), 54: ("100k", 17.3), 78: ("200k", 24.8), 100: ("499k", 32.0)},
    "437": {30: ("51k", 5.4), 54: ("100k", 9.7), 78: ("200k", 14.0), 100: ("499k", 18.0)},
    "438": {30: ("51k", 3.6), 54: ("100k", 6.5), 78: ("200k", 9.3), 100: ("499k", 12.0)}}
ILIMIT_TOL = 0.20
FSW = {300: "51k", 500: "100k", 750: "200k", 1000: "499k"}      # kHz -> RMODE1
T_ON_TOL = 0.10                     # on-time accuracy, taken as the frequency's tolerance too
T_ON_MIN, T_ON_MAX = 65e-9, 2250e-9
T_OFF_MIN = 305e-9                  # max of the minimum off-time
T_SS = (3, 6)                       # ms, typ: MODE2's resistor to AGND or to VDD
VOUT_MAX, DUTY_MAX = 20.0, 0.9
EN_ON, EN_OFF = 1.6, 0.4            # guaranteed logic levels
PG_ABS_MAX, BIAS_MIN, BIAS_MAX = 6.0, 4.5, 5.5
THETA_JA, TJ_MAX = 16.0, 125.0
RFB_BOTTOM_MAX = 10e3
RIPPLE_MIN, RIPPLE_MAX = 0.25, 0.50     # of the part's rated current
VIN_RIPPLE = 0.5                    # V pp, the datasheet's starting point for CIN

MPNS = {f"SiC{model}{version}ED-T1-GE3": (model, version) for model in VIN_MAX for version in VIN_MIN}


@dataclass
class Buck(Microbuck):
    PART, KEY, WHAT = "SiC43x", "sic43x", "buck converter"

    mpn: str = "SiC437AED-T1-GE3"   # SiC431, 437 or 438; version A, B, C or D
    vout: float = 3.3
    iout: float = 12.0
    vin: float = 12.0
    vin_tol: float = 0.05
    fsw: float = 500                # kHz: 300, 500, 750 or 1000
    mode: str = "ccm"               # "ccm", or "skip" (ultrasonic on A and C, power save on B and D)
    ilimit: int | None = None       # %: 30, 54, 78 or 100; None is the lowest that carries the load
    soft_start: int = 6             # ms: 3 or 6
    input_caps: list[str] = field(
        default_factory=lambda: ["GRM31CD71H106KE11L"] * 3 + ["GRM155R71H104KE14D"])
    output_caps: list[str] = field(
        default_factory=lambda: ["GRM32ER71A476KE15L"] * 4)
    inductor: str = "IHLP4040DZEK1R5M01"
    vdd_cap: str = "GRM155Z71A105KE01D"
    vdrv_cap: str = "GRM188Z71C475KE21D"
    boot_cap: str = "GRM155R71H104KE14D"
    boot_r: str | float | None = None       # None: 1R on the SiC431, 2.2R on the others, as drawn by Vishay
    bias_net: str = "+5V"           # versions C and D: the rail that feeds VDD and VDRV
    bias_volts: float = 5.0
    r_case: str = "0402"
    rtop: str | float | None = None
    rbot: str | float | None = None
    vout_tol: float = 0.015
    ff_cap: str = "none"            # across rtop: "none" or a part number
    en_signal: str | None = None    # None: EN is tied to VIN
    en_signal_type: str = "local"
    pg_type: str = "local"
    pg_net: str | None = None
    pg_rail: float | None = None
    pg_r: str | float = "100k"
    ambient: float = 25.0
    vin_net: str | None = None
    vout_net: str | None = None
    ref_u: int = 1
    ref_l: int = 1
    ref_c: int = 1                  # boot, VDD, VDRV, output, input, feedforward
    ref_r: int = 1                  # feedback, MODE1, MODE2, boot, power-good
    ref_pwr: int = 310
    strict: bool = False

    def check(self) -> None:
        self.check_options()
        self.stop_on_errors()
        self.model, self.version = MPNS[self.mpn]
        self.external_bias = self.version in "CD"
        self.check_ranges(VREF, VOUT_MAX, IOUT_MAX[self.model], VIN_MIN[self.version],
                          VIN_MAX[self.model], self.vin_tol)
        self.stop_on_errors()

        self.ic = library_part(self.mpn, "ic")
        self.hertz = self.fsw * 1e3
        self.boot = cap(self.boot_cap)
        self.vdd, self.vdrv = cap(self.vdd_cap), cap(self.vdrv_cap)
        self.r_boot = resistor(self.boot_r if self.boot_r is not None else
                               "1R" if self.model == "431" else "2.2R", self.r_case)
        self.fb = self.divider("Feedback divider", VREF, self.vout, self.vout_tol, self.rtop, self.rbot, "10k")
        if self.fb.bottom.ohms > RFB_BOTTOM_MAX:
            self.errors.append(f"Feedback divider: Rbot={self.fb.bottom} is over 10k; VOUT drifts at no load.")
        self.report_vout(VREF, VREF_TOL)
        self.ff = None if self.ff_cap == "none" else cap(self.ff_cap)
        if self.ff:
            self.check_cap_voltage("Feedforward cap", self.ff, self.vout)
        self.check_timing()
        ripple = self.check_coil_and_limit()
        self.check_capacitors()
        self.check_output_ripple(ripple, self.hertz * (1 - T_ON_TOL))
        self.check_soft_start(self.soft_start * 1e-3, self.iout_limit)
        self.check_pins()
        self.check_thermal(*RDS[self.model], THETA_JA, TJ_MAX)

    def check_options(self) -> None:
        if self.mpn not in MPNS:
            self.errors.append(f"mpn={self.mpn!r}: use SiC431, SiC437 or SiC438, version A to D, "
                               f"such as SiC437AED-T1-GE3.")
        self.check_choices(("fsw", self.fsw, tuple(FSW)), ("mode", self.mode, ("ccm", "skip")),
                           ("ilimit", self.ilimit, (None, 30, 54, 78, 100)), ("soft_start", self.soft_start, T_SS))

    def check_timing(self) -> None:
        self.check_on_time(self.hertz * (1 + T_ON_TOL), T_ON_MIN)
        t_on = self.vout / (self.vlo * self.hertz * (1 - T_ON_TOL))
        if t_on > T_ON_MAX:
            self.errors.append(f"On-time at VIN={self.vlo:.2f} V is {t_on * 1e9:.0f} ns, over the "
                               f"{T_ON_MAX * 1e9:.0f} ns maximum; use a higher fsw.")
        duty = min(DUTY_MAX, 1 - T_OFF_MIN * self.hertz * (1 + T_ON_TOL))
        self.check_dropout(RDS[self.model][0], duty)

    def check_coil_and_limit(self) -> Ripple:
        rated, table = IOUT_MAX[self.model], ILIMIT[self.model]
        di = self.vout * (self.vhi - self.vout) / (self.vhi * self.coil.henries * self.hertz)
        low = self.vout * (self.vlo - self.vout) / (self.vlo * self.coil.henries * self.hertz)
        valley = self.iout - max(low, 0) / 2 * (1 - self.coil.tol)

        def margin(percent: int) -> float:
            return table[percent][1] * (1 - ILIMIT_TOL) - valley
        self.percent = self.ilimit or next((p for p in table if margin(p) >= 0), 100)
        resistor_value, typical = table[self.percent]
        if margin(self.percent) < 0:
            self.errors.append(f"Current limit: the valley current is {valley:.2f} A, the {self.percent} % setting "
                               f"guarantees {typical * (1 - ILIMIT_TOL):.2f} A. Raise ilimit or lower IOUT.")
        self.r_mode2 = resistor(resistor_value, self.r_case)
        self.r_mode1 = resistor(FSW[int(self.fsw)], self.r_case)
        trip = typical * (1 + ILIMIT_TOL)
        worst = di / (1 - self.coil.tol) / (1 - T_ON_TOL)
        self.iout_limit = round(typical * (1 - ILIMIT_TOL) + low / 2, 1)
        ripple = self.check_inductor(self.hertz, 1e9, trip + di, "highest", self.hertz * (1 - T_ON_TOL))
        if self.coil.irms < self.iout:
            self.errors.append(f"Inductor {self.coil}: rated {self.coil.irms:g} A DC for a {self.iout:g} A load.")
        frac = di / rated
        if frac > RIPPLE_MAX:
            self.errors.append(f"Ripple is {di:.2f} A, {100 * frac:.0f} % of {rated:g} A; the datasheet wants "
                               f"25..50 %. Use at least {self.coil.henries * frac / RIPPLE_MAX * 1e6:.2f} uH.")
        elif frac < RIPPLE_MIN:
            self.warnings.append(f"Ripple is only {di:.2f} A, {100 * frac:.0f} % of {rated:g} A, below the "
                                 f"25..50 % guideline.")
        self.report.append(f"{self.fsw:g} kHz, {self.mode}, soft-start {self.soft_start} ms, current limit "
                           f"{self.percent} % ({typical:g} A valley, +/-20 %)")
        self.report.append(f"Ripple {di:.2f} A ({100 * frac:.0f} % of {rated:g} A), peak {self.iout + worst / 2:.2f} A "
                           f"worst case")
        return ripple

    def check_capacitors(self) -> None:
        d = self.vout / self.vlo
        cin_min = self.iout * d * (1 - d) / (VIN_RIPPLE * self.hertz)
        self.check_caps(cin_min, 0)
        self.check_cap_voltage("Boot cap", self.boot, BIAS_MAX)
        self.check_cap_voltage("VDD cap", self.vdd, BIAS_MAX)
        self.check_cap_voltage("VDRV cap", self.vdrv, BIAS_MAX)

    def check_pins(self) -> None:
        if self.external_bias and not BIAS_MIN <= self.bias_volts <= BIAS_MAX:
            self.errors.append(f"Version {self.version}: VDD and VDRV need {BIAS_MIN}..{BIAS_MAX} V, "
                               f"not {self.bias_volts:g} V.")
        if self.external_bias and self.bias_net in (self.in_rail, self.out_rail):
            self.errors.append(f"bias_net={self.bias_net} is also the input or output rail.")
        self.check_enable_and_pg(EN_ON, EN_OFF, VIN_MAX[self.model], PG_ABS_MAX)

    def library_symbol(self) -> Node | None:
        return None                 # the regulator's symbol comes from gigalib

    def draw(self, sheet: Sheet) -> None:
        drawing.draw(self, sheet)


if __name__ == "__main__":
    main(Buck)
