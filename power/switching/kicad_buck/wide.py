"""Base of the 45..60 V microBUCK templates (SiC448, SiC46x, SiC47x): one pinout family with two control loops.

The numbers below are the same in Vishay 77185 Rev. B, 65124 Rev. S, 75786 Rev. J, 76044 Rev. J and 77113 Rev. I."""
from dataclasses import dataclass, field

from kicad_blocks import E96, Cap, Node, Resistor, Sheet, cap, fmt_ohms, library_part, nearest, resistor

from .checks import Ripple
from .microbuck import Microbuck

VREF, VREF_TOL = 0.8, 0.01
VIN_MIN = 5.0                       # below it VCIN needs a supply of its own
T_ON_TOL = 0.10
T_ON_MAX = 8000e-9
ISS = 5e-6                          # soft-start current, typ
VSS = 0.8                           # soft-start ramp that brings VOUT to regulation
FSW_MIN, FSW_MAX = 100.0, 2000.0    # kHz
K_FSW = 190e-12                     # Rfsw = VOUT / (fsw * K_FSW)
RFB_BOTTOM_MAX = 10e3
RIPPLE_MIN, RIPPLE_MAX = 0.25, 0.50     # of the part's rated current
VIN_RIPPLE = 0.5                    # V pp
BIAS_MAX = 5.65                     # V, highest VDRV
PG_MAX = 5.05                       # pull up to 5 V at most
EN_ON, EN_OFF = 1.5, 1.0            # guaranteed levels, the widest of the five datasheets
MODE_R = {"skip": "2k", "ccm": "301k", "ultrasonic": "2k"}


@dataclass
class Wide(Microbuck):
    """The options all these parts have. Subclasses set the defaults that differ."""

    mpn: str = ""
    vout: float = 5.0
    iout: float = 6.0
    vin: float = 24.0
    vin_tol: float = 0.1
    fsw: float = 500                # kHz, 100..2000
    mode: str = "ccm"               # "ccm" or "skip" (power save)
    ss_cap: str = "GCM155R71C333KA37D"
    input_caps: list[str] = field(
        default_factory=lambda: ["GCM32DC72A475KE02L"] * 2 + ["GRM188R72A104KA35D"])
    output_caps: list[str] = field(
        default_factory=lambda: ["GRM32EC81C476KE15L"] * 3 + ["GRM188R72A104KA35D"])
    inductor: str = "IHLP5050EZEK4R7M01"
    vcin_r: str | float = "0R"      # from VIN to VCIN; Vishay's schematics fit 0R
    vcin_cap: str = "GRM188R72A104KA35D"    # at the VCIN pin
    vdd_cap: str = "GRM155Z71A105KE01D"
    vdrv_cap: str = "GRM188Z71C475KE21D"
    boot_cap: str = "GRM155R71H104KE14D"
    boot_r: str | float | None = None       # None: 4.7R on the parts that need it, else 3.3R
    fsw_r: str | float | None = None        # None: from vout and fsw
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
    vin_net: str | None = None
    vout_net: str | None = None
    ref_u: int = 1
    ref_l: int = 1
    ref_c: int = 1                  # boot, VDD, VDRV, soft-start, output, input, then the others
    ref_r: int = 1                  # feedback, MODE, fSW, boot, then the others
    ref_pwr: int = 310
    strict: bool = False


    def resistor_for(self, ohms: float) -> Resistor:
        return resistor(nearest(E96, ohms), self.r_case)

    def check_common(self, models: dict[str, tuple[float, float]], off_min: float, on_min: float,
                     vout_max: float) -> None:
        """models: name -> (highest VIN, rated current). Sets self.model and the parts all have."""
        names = {f"SiC{m}ED-T1-GE3": m for m in models}
        if self.mpn not in names:
            self.errors.append(f"mpn={self.mpn!r}: use one of {', '.join(names)}.")
        if not FSW_MIN <= self.fsw <= FSW_MAX:
            self.errors.append(f"fsw={self.fsw:g} kHz is outside {FSW_MIN:g}..{FSW_MAX:g} kHz.")
        self.stop_on_errors()
        self.model = names[self.mpn]
        self.vin_max, self.rated = models[self.model]
        self.check_ranges(VREF, min(vout_max, 0.92 * self.vlo), self.rated, VIN_MIN, self.vin_max, self.vin_tol)
        self.stop_on_errors()

        self.ic = library_part(self.mpn, "ic")
        self.hertz = self.fsw * 1e3
        self.boot, self.ss = cap(self.boot_cap), cap(self.ss_cap)
        self.vdd, self.vdrv = cap(self.vdd_cap), cap(self.vdrv_cap)
        small = self.model in ("463", "464", "468", "469", "473", "474", "478", "479")
        self.r_boot = resistor(self.boot_r if self.boot_r is not None else
                               "4.7R" if small else "3.3R", self.r_case)
        self.r_mode = resistor(MODE_R[self.mode], self.r_case)
        self.r_vcin, self.vcin = resistor(self.vcin_r, self.r_case), cap(self.vcin_cap)
        self.check_cap_voltage("VCIN cap", self.vcin, self.vhi)
        self.r_fsw = (resistor(self.fsw_r, self.r_case) if self.fsw_r is not None else
                      self.resistor_for(self.vout / (self.hertz * K_FSW)))
        self.fb = self.divider("Feedback divider", VREF, self.vout, self.vout_tol, self.rtop, self.rbot, "10k")
        if self.fb.bottom.ohms > RFB_BOTTOM_MAX:
            self.errors.append(f"Feedback divider: Rbot={self.fb.bottom} is over 10k; VOUT drifts at no load.")
        self.report_vout(VREF, VREF_TOL)
        self.ff = None if self.ff_cap == "none" else cap(self.ff_cap)
        if self.ff:
            self.check_cap_voltage("Feedforward cap", self.ff, self.vout)

        actual = self.vout / (self.r_fsw.ohms * K_FSW)
        if abs(actual / self.hertz - 1) > 0.05:
            self.warnings.append(f"Rfsw={self.r_fsw} sets {actual / 1e3:.0f} kHz, not {self.fsw:g} kHz.")
        self.check_on_time(self.hertz * (1 + T_ON_TOL), on_min)
        t_on = self.vout / (self.vlo * self.hertz * (1 - T_ON_TOL))
        if t_on > T_ON_MAX:
            self.errors.append(f"On-time at VIN={self.vlo:.2f} V is over {T_ON_MAX * 1e9:.0f} ns; raise fsw.")
        self.check_dropout(0, min(0.92, 1 - off_min * self.hertz * (1 + T_ON_TOL)))

        d = self.vout / self.vlo
        self.check_caps(self.iout * d * (1 - d) / (VIN_RIPPLE * self.hertz), 0)
        for what, c, volts in (("Boot cap", self.boot, BIAS_MAX), ("VDD cap", self.vdd, BIAS_MAX),
                               ("VDRV cap", self.vdrv, BIAS_MAX), ("Soft-start cap", self.ss, BIAS_MAX)):
            self.check_cap_voltage(what, c, volts)
        self.check_enable_and_pg(EN_ON, EN_OFF, self.vin_max, PG_MAX)

    def check_coil(self, limit_high: float, which: str, valley_guaranteed: float) -> tuple[float, float]:
        """The inductor against the valley current limit. Returns the highest ripple and the valley current."""
        di = self.vout * (self.vhi - self.vout) / (self.vhi * self.coil.henries * self.hertz)
        low = max(self.vout * (self.vlo - self.vout) / (self.vlo * self.coil.henries * self.hertz), 0)
        valley = self.iout - low / 2 * (1 - self.coil.tol)
        ripple: Ripple = self.check_inductor(self.hertz, 1e9, limit_high + di, which, self.hertz * (1 - T_ON_TOL))
        if self.coil.irms < self.iout:
            self.errors.append(f"Inductor {self.coil}: rated {self.coil.irms:g} A DC for a {self.iout:g} A load.")
        frac = di / self.rated
        if frac > RIPPLE_MAX:
            self.errors.append(f"Ripple is {di:.2f} A, {100 * frac:.0f} % of {self.rated:g} A; the datasheet wants "
                               f"25..50 %. Use at least {self.coil.henries * frac / RIPPLE_MAX * 1e6:.2f} uH.")
        elif frac < RIPPLE_MIN:
            self.warnings.append(f"Ripple is only {di:.2f} A, {100 * frac:.0f} % of {self.rated:g} A, below the "
                                 f"25..50 % guideline.")
        t_ss = self.ss.farads * VSS / ISS
        self.check_output_ripple(ripple, self.hertz * (1 - T_ON_TOL))
        self.check_soft_start(t_ss, round(valley_guaranteed + low / 2, 1))
        self.report.append(f"{self.fsw:g} kHz (Rfsw {fmt_ohms(self.r_fsw.ohms)}), {self.mode}, "
                           f"soft-start {t_ss * 1e3:.1f} ms")
        self.report.append(f"Ripple {di:.2f} A ({100 * frac:.0f} % of {self.rated:g} A), peak {ripple.peak:.2f} A "
                           f"worst case")
        self.report.append("IC losses and temperature: not checked (the datasheet gives no RDS(on))")
        return di, valley

    def left_parts(self) -> list[tuple[str, int, Cap | Resistor | None]]:
        """(pin, row, part to ground) of the pins on the left, the one nearest the IC first."""
        raise NotImplementedError

    def library_symbol(self) -> Node | None:
        return None                 # the regulator's symbol comes from gigalib

    def draw(self, sheet: Sheet) -> None:
        raise NotImplementedError
