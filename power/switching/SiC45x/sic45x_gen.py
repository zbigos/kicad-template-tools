#!/usr/bin/env python3
"""Generate a checked Vishay SiC450, SiC451, SiC453 or SiC454 PMBus buck as a KiCad 10 schematic.

    python3 sic45x_gen.py                                   # +12V -> +1V0, 15 A
    python3 sic45x_gen.py --mpn SiC450ED-T1-GE3 --iout 35 --inductor IHLP5050FDEKR15M01 --cout 12xGRM32EC81C476KE15L

or, as a library:

    from sic45x_gen import Buck
    Buck(vout=3.3, iout=10, inductor="IHLP4040DZEK1R0M01").write("buck_3v3.kicad_sch")

The output voltage, frequency and PMBus address are set by resistors, so the part also runs without a host.
Invalid designs raise DesignError listing every problem found.
"""
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parents[3] / "common")]
import sic45x_drawing as drawing  # noqa: E402
from kicad_blocks import E96, Node, Sheet, cap, library_part, main, nearest, resistor  # noqa: E402
from kicad_buck.microbuck import Microbuck  # noqa: E402

# ---------------------------------------------------------------- datasheets
# Vishay 77863, S23-1166 Rev. D (December 2023), SiC450, SiC451 and SiC453.
# Vishay 63042, S23-1165 Rev. C (December 2023), SiC454.
# name -> rated A, default valley current limit (typical) in A
MODELS = {"450": (40.0, 56.0), "451": (25.0, 35.0), "453": (15.0, 21.0), "454": (12.0, 17.0)}
IOUT_451_LOW = 30.0                 # the SiC451 below 2.5 V out
VIN_MIN, VIN_MAX = 4.5, 20.0
VIN_ON, VIN_OFF, VIN_OVP = 10.0, 9.0, 15.0      # defaults, changed over PMBus
RES = ("845R", "1.3k", "1.78k", "2.32k", "2.87k", "3.48k", "4.12k", "4.75k", "5.49k", "6.19k", "6.98k",
       "7.87k", "8.87k", "10k", "11k")
# VSET, RT and ADDR resistors come from the same list, in the order of the datasheet's tables.
VSET = dict(zip((0.6, 0.9, 0.95, 1.0, 1.05, 1.2, 1.25, 1.5, 1.8, 2.1, 2.5, 3.3, 5.0, 12.0),
                (*RES[:12], "8.87k", "11k")))
FSW = dict(zip((300, 400, 500, 550, 600, 650, 700, 750, 800, 850, 900, 950, 1000, 1250, 1500), RES))
ADDRESS = 0x10                      # default base address; ADDR's resistor adds 0..14
T_ON_MIN, T_OFF_MIN, T_ON_TOL = 50e-9, 250e-9, 0.10
T_SS = 5e-3                         # default
EN_ON, EN_OFF, EN_MAX = 2.0, 0.8, 5.0
BIAS_MAX, PG_MAX = 5.5, 5.05
RIPPLE_MIN, RIPPLE_MAX = 0.25, 0.50     # of the rated current; a general guideline, not Vishay's
VIN_RIPPLE = 0.5


@dataclass
class Buck(Microbuck):
    PART, KEY, WHAT = "SiC45x", "sic45x", "buck converter"

    mpn: str = "SiC453ED-T1-GE3"    # SiC450, 451, 453 or 454
    vout: float = 1.0               # one of the VSET table
    iout: float = 15.0
    vin: float = 12.0
    vin_tol: float = 0.05
    fsw: int = 600                  # kHz, one of the RT table
    address: int = 0x10             # PMBus, 0x10..0x1E
    input_caps: list[str] = field(
        default_factory=lambda: ["GCJ32EC71E226KE02L"] * 3 + ["GRM155R71H104KE14D"])
    output_caps: list[str] = field(
        default_factory=lambda: ["GRM32EC81C476KE15L"] * 5)
    inductor: str = "IHLP4040DZEKR36M01"
    vin_cap: str = "GRM155R71H104KE14D"     # at the VIN pin, which feeds the internal LDO
    vdd_cap: str = "GRM155Z71A105KE01D"
    pvcc_cap: str = "GRM188Z71C475KE21D"
    boot_cap: str = "GRM155R71H104KE14D"
    boot_r: str | float = "0R"      # in series with the boot capacitor
    r_case: str = "0402"
    en_rtop: str | float = "100k"   # EN divider from VIN
    en_rbot: str | float | None = None      # None: about 3.3 V on EN
    en_signal: str | None = None    # EN from a net instead of the divider
    en_signal_type: str = "local"
    bus: str = "PMB"                # the PMBus lines leave as this group bus
    bus_alias: str = "PMBUS"
    bus_type: str = "local"
    pg_type: str = "local"
    pg_net: str | None = None
    pg_rail: float | None = None
    pg_r: str | float = "10k"
    vin_net: str | None = None
    vout_net: str | None = None
    ref_u: int = 1
    ref_l: int = 1
    ref_c: int = 1                  # boot, VDD, PVCC, output, input
    ref_r: int = 1                  # VSET, RT, ADDR, boot, EN divider, power-good
    ref_pwr: int = 310
    strict: bool = False
    ff_cap: str = "none"            # there is no outside divider

    def check(self) -> None:
        if self.mpn not in {f"SiC{m}ED-T1-GE3" for m in MODELS}:
            self.errors.append(f"mpn={self.mpn!r}: use SiC450, SiC451, SiC453 or SiC454, then ED-T1-GE3.")
        self.check_choices(("vout", self.vout, tuple(VSET)), ("fsw", self.fsw, tuple(FSW)),
                           ("address", self.address, tuple(range(ADDRESS, ADDRESS + 15))),
                           ("bus_type", self.bus_type, ("local", "hierarchical", "global")),
                           ("ff_cap", self.ff_cap, ("none",)))
        self.stop_on_errors()
        self.model = self.mpn[3:6]
        rated, self.limit = MODELS[self.model]
        most = IOUT_451_LOW if self.model == "451" and self.vout < 2.5 else rated
        self.check_ranges(0.3, 12.0, most, VIN_MIN, VIN_MAX, self.vin_tol)
        self.stop_on_errors()
        if self.vlo <= VIN_ON:
            self.warnings.append(f"VIN can be {self.vlo:.2f} V: by default the part starts above {VIN_ON:g} V and "
                                 f"stops below {VIN_OFF:g} V. Lower VIN_ON and VIN_OFF over PMBus.")
        if self.vhi >= VIN_OVP:
            self.warnings.append(f"VIN can be {self.vhi:.2f} V: by default the input over-voltage protection trips "
                                 f"at {VIN_OVP:g} V. Raise VIN_OV_FAULT_LIMIT over PMBus.")

        self.ic = library_part(self.mpn, "ic")
        self.hertz = self.fsw * 1e3
        self.boot, self.vdd, self.pvcc = cap(self.boot_cap), cap(self.vdd_cap), cap(self.pvcc_cap)
        self.r_boot = resistor(self.boot_r, self.r_case)
        self.vin_pin = cap(self.vin_cap)
        self.check_cap_voltage("VIN cap", self.vin_pin, self.vhi)
        self.r_vset = resistor(VSET[self.vout], self.r_case)
        self.r_rt = resistor(FSW[self.fsw], self.r_case)
        self.r_addr = resistor(RES[self.address - ADDRESS], self.r_case)
        self.ff = None
        self.report.append(f"VOUT {self.vout:g} V from VSET, {self.fsw} kHz, PMBus address 0x{self.address:02X}, "
                           f"soft-start {T_SS * 1e3:g} ms")
        self.check_on_time(self.hertz * (1 + T_ON_TOL), T_ON_MIN)
        self.check_dropout(0, 1 - T_OFF_MIN * self.hertz * (1 + T_ON_TOL))
        self.check_power(rated)
        self.check_enable()

    def check_power(self, rated: float) -> None:
        h = self.coil.henries * self.hertz
        di = self.vout * (self.vhi - self.vout) / (self.vhi * h)
        low = self.vout * (self.vlo - self.vout) / (self.vlo * h)
        valley = self.iout - low / 2 * (1 - self.coil.tol)
        ripple = self.check_inductor(self.hertz, 1e9, self.limit + di, "default", self.hertz * (1 - T_ON_TOL))
        if self.coil.irms < self.iout:
            self.errors.append(f"Inductor {self.coil}: rated {self.coil.irms:g} A DC for a {self.iout:g} A load.")
        if not RIPPLE_MIN <= di / rated <= RIPPLE_MAX:
            self.warnings.append(f"Ripple is {di:.2f} A, {100 * di / rated:.0f} % of {rated:g} A; 25..50 % is usual.")
        if valley > self.limit:
            self.errors.append(f"Current limit: the valley current is {valley:.2f} A, over the default "
                               f"{self.limit:g} A.")
        elif valley > 0.8 * self.limit:
            self.warnings.append(f"Current limit: {self.limit:g} A typical leaves less than 20 % over the "
                                 f"{valley:.2f} A valley current.")
        d = self.vout / self.vlo
        self.check_caps(self.iout * d * (1 - d) / (VIN_RIPPLE * self.hertz), 0)
        for what, c in (("Boot cap", self.boot), ("VDD cap", self.vdd), ("PVCC cap", self.pvcc)):
            self.check_cap_voltage(what, c, BIAS_MAX)
        self.check_output_ripple(ripple, self.hertz * (1 - T_ON_TOL))
        self.check_soft_start(T_SS, round(self.limit + low / 2, 1))
        self.report.append(f"Ripple {di:.2f} A ({100 * di / rated:.0f} % of {rated:g} A), peak {ripple.peak:.2f} A; "
                           f"current limit {self.limit:g} A valley (default, typical)")
        self.report.append("IC losses and temperature: not checked (the datasheet gives no RDS(on))")

    def check_enable(self) -> None:
        if not self.en_signal:
            self.r_top = resistor(self.en_rtop, self.r_case)
            ideal = self.r_top.ohms * 3.3 / max(self.vin - 3.3, 0.5)
            self.r_bot = resistor(self.en_rbot if self.en_rbot is not None else nearest(E96, ideal), self.r_case)
            ratio = self.r_bot.ohms / (self.r_top.ohms + self.r_bot.ohms)
            low, high = self.vlo * ratio, self.vhi * ratio
            if low < EN_ON or high > EN_MAX:
                self.errors.append(f"EN divider gives {low:.2f}..{high:.2f} V; it needs {EN_ON}..{EN_MAX} V.")
        self.check_enable_and_pg(EN_ON, EN_OFF, EN_MAX, PG_MAX)
        if not self.en_signal:                  # the shared text says EN is tied to VIN
            self.report = [r for r in self.report if not r.startswith("EN ")]
            self.report.append(f"EN from VIN through a divider: {low:.2f}..{high:.2f} V")

    def summary(self) -> str:
        return "\n".join(
            [f"{self.PART}: {self.in_rail} -> {self.out_rail} @ {self.iout:g} A", f"  L   {self.coil}",
             *(f"  {r}" for r in self.report), *(f"  WARNING: {w}" for w in self.warnings)])

    def library_symbol(self) -> Node | None:
        return None                 # the regulator's symbol comes from gigalib

    def draw(self, sheet: Sheet) -> None:
        drawing.draw(self, sheet)


if __name__ == "__main__":
    main(Buck)
