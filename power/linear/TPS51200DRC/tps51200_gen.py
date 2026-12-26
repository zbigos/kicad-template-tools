#!/usr/bin/env python3
"""Generate a checked TPS51200DRC DDR termination regulator as a KiCad 10 schematic.

    python3 tps51200_gen.py                                     # DDR3L: +1V35 -> +0V675_VTT
    python3 tps51200_gen.py --vddq 1.2 -o vtt_ddr4.kicad_sch

or, as a library:

    from tps51200_gen import Ldo
    Ldo(vddq=1.5, refout_net="CH0_VREF").write("vtt.kicad_sch")

The IC, R and C are gigalib parts; R and C are given as part numbers; resistors can also be values (see README).

Invalid designs raise DesignError listing every problem found.
"""
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[3] / "common")]
import tps51200_drawing as drawing  # noqa: E402
from kicad_blocks import (PORTS, Cap, Node, Regulator, Sheet, biased, cap, library_part,  # noqa: E402
                          main, rail_name, resistor)

# ---------------------------------------------------------------- datasheet
# TI SLUS812E, September 2025
VIN_MIN, VIN_MAX = 2.375, 3.5
VLDOIN_MIN, VLDOIN_MAX = 1.1, 3.5
REFIN_MIN, REFIN_MAX = 0.5, 1.8
I_REFIN = 1e-6                      # input current
VO_TOL, I_VO_TOL = 0.025, 2.0       # VO against REFOUT, up to this current either way
REFOUT_TOL = 0.012                  # REFOUT against REFIN, up to 1 mA
IOUT_MAX = 3.0                      # guaranteed source limit; the sink limit is 3.5 A
HEADROOM = 0.6                      # VLDOIN - VO, smallest of the typical applications
THETA_JA, TJ_MAX = 84.6, 125.0
CVIN_MIN, CLDOIN_MIN, COUT_MIN = 1e-6, 10e-6, 20e-6
CREFOUT, CREFOUT_MAX = 0.1e-6, 0.47e-6      # at the pin; in total with the caps at the memory
PG_MAX, RPG_MIN, RPG_MAX = 3.5, 1e3, 100e3


# ---------------------------------------------------------------- design
@dataclass
class Ldo(Regulator):
    PART, KEY, WHAT = "TPS51200", "tps51200", "termination regulator"

    vddq: float = 1.35              # memory supply; the divider makes the reference from it
    vout: float | None = None       # default: half of vddq
    iout: float = 1.0               # peak, source or sink
    vin: float = 3.3                # supplies the control circuit only
    vin_tol: float = 0.05
    vldoin: float | None = None     # supplies the output; default: vddq
    vldoin_tol: float = 0.05
    vin_cap: str = "GRM155R61C105KA12D"
    input_caps: list[str] = field(default_factory=lambda: ["GRM155R61A106ME11D"] * 2)
    output_caps: list[str] = field(default_factory=lambda: ["GRM155R61A106ME11D"] * 3)
    refin_cap: str = "GRM155R71C104KA88D"
    refout_cap: str = "GRM155R71C104KA88D"
    # reference divider: part number or value; None is picked
    rtop: str | float | None = None
    rbot: str | float | None = None
    vout_tol: float = 0.01          # allowed nominal error of the divider
    r_case: str = "0402"            # for resistors given as values or picked
    # EN is tied to VIN unless a net drives it
    en_signal: str | None = None
    en_signal_type: str = "local"   # "local", "hierarchical" or "global"
    # PGOOD is left open unless pg is set
    pg: bool = False
    pg_name: str = "VTT_PGOOD"
    pg_r: str = "ERJ2RKF1002X"
    pg_rail: float | None = None    # pull-up rail; default: VIN
    pg_net: str | None = None
    ambient: float = 25.0
    # net names, derived from the voltages when None
    vddq_net: str | None = None
    vin_net: str | None = None
    vldoin_net: str | None = None
    vout_net: str | None = None
    refout_net: str | None = None
    refout_type: str = "power"      # or a label: "local", "hierarchical", "global"
    # first reference designators
    ref_u: int = 5
    ref_r: int = 17                 # Rtop, Rbot, PGOOD
    ref_c: int = 125                # REFIN, VIN, VLDOIN, outputs, REFOUT
    ref_pwr: int = 92
    strict: bool = False            # treat warnings as errors

    def __post_init__(self) -> None:
        self.errors, self.warnings, self.report = [], [], []
        self.vtt = self.vddq / 2 if self.vout is None else self.vout
        self.v_ldoin = self.vddq if self.vldoin is None else self.vldoin
        self.ic = library_part("TPS51200DRCR", "vtt_regulator")
        self.name_nets()
        self.check_ranges()
        self.stop_on_errors()
        self.fb = self.divider("Reference divider", self.vtt, self.vddq, self.vout_tol,
                               self.rtop, self.rbot, "10k", fixed_top=True)
        self.check_reference()
        self.check_caps()
        self.check_pgood()
        self.check_thermal()
        if self.strict:
            self.errors += self.warnings
        self.stop_on_errors()

    def name_nets(self) -> None:
        self.vddq_rail = self.vddq_net or rail_name(self.vddq)
        self.in_rail = self.vin_net or rail_name(self.vin)
        same = self.v_ldoin == self.vddq
        self.ldoin_rail = self.vldoin_net or (self.vddq_rail if same else rail_name(self.v_ldoin))
        self.out_rail = self.vout_net or rail_name(self.vtt) + "_VTT"
        self.refout = self.refout_net or "VREF_" + rail_name(self.vtt).lstrip("+")

    def check_ranges(self) -> None:
        for what, volts, tol, low, high in (
                ("VIN", self.vin, self.vin_tol, VIN_MIN, VIN_MAX),
                ("VLDOIN", self.v_ldoin, self.vldoin_tol, VLDOIN_MIN, VLDOIN_MAX)):
            if volts * (1 - tol) < low or volts * (1 + tol) > high:
                self.errors.append(f"{what}={volts:g} V +/-{100 * tol:g} % spans {volts * (1 - tol):.2f}.."
                                   f"{volts * (1 + tol):.2f} V; the part needs {low}..{high} V.")
        if not REFIN_MIN <= self.vtt <= REFIN_MAX:
            self.errors.append(f"VOUT={self.vtt:g} V is outside the {self.PART} range "
                               f"({REFIN_MIN}..{REFIN_MAX} V).")
        if self.vtt >= self.vddq:
            self.errors.append(f"VOUT={self.vtt:g} V is not below VDDQ={self.vddq:g} V, which it is "
                               f"divided from.")
        headroom = self.v_ldoin - self.vtt
        if headroom <= 0:
            self.errors.append(f"VLDOIN={self.v_ldoin:g} V is not above VOUT={self.vtt:g} V; "
                               f"this is a linear regulator.")
        elif headroom < HEADROOM - 1e-9:
            self.warnings.append(f"VLDOIN is only {headroom:.2f} V above VOUT. Check the dropout curve in "
                                 f"the datasheet; its typical applications have {HEADROOM} V or more.")
        if not 0 < self.iout <= IOUT_MAX:
            self.errors.append(f"IOUT={self.iout:g} A: the {self.PART} is only guaranteed to reach "
                               f"{IOUT_MAX:g} A.")
        elif self.iout > I_VO_TOL:
            self.warnings.append(f"The output tolerance is only specified up to {I_VO_TOL:g} A, not "
                                 f"{self.iout:g} A.")
        volts_of: dict[str, float] = {}
        for net, volts in ((self.vddq_rail, self.vddq), (self.in_rail, self.vin),
                           (self.ldoin_rail, self.v_ldoin)):
            if volts_of.setdefault(net, volts) != volts:
                self.errors.append(f"{net} is used for {volts_of[net]:g} V and for {volts:g} V.")
        if self.out_rail in volts_of:
            self.errors.append(f"The output and an input are both called {self.out_rail}; "
                               f"they would be shorted.")
        if self.refout in (*volts_of, self.out_rail):
            self.errors.append(f"VREF and a supply are both called {self.refout}; they would be shorted.")
        for option, kind, allowed in (("en_signal_type", self.en_signal_type, [*PORTS]),
                                      ("refout_type", self.refout_type, ["power", *PORTS])):
            if kind not in allowed:
                self.errors.append(f"{option}={kind!r}: use {', '.join(allowed)}.")
        if not self.input_caps or not self.output_caps:
            self.errors.append("input_caps and output_caps each need at least one part.")

    def check_reference(self) -> None:
        top, bottom = self.fb
        nominal = self.vddq / self.fb.gain
        source = top.ohms * bottom.ohms / (top.ohms + bottom.ohms)
        spread = nominal * (1 - 1 / self.fb.gain) * (top.tol + bottom.tol) + source * I_REFIN
        self.report.append(f"REFIN {nominal:.3f} V +/-{spread * 1e3:.0f} mV (resistor tolerance and input "
                           f"current); REFOUT follows within {REFOUT_TOL * 1e3:g} mV")
        self.report.append(f"VTT within {VO_TOL * 1e3:g} mV of REFOUT up to {I_VO_TOL:g} A, source or sink")
        if spread > VO_TOL:
            self.warnings.append(f"The divider alone can move VTT by {spread * 1e3:.0f} mV. Use smaller "
                                 f"resistors.")

    def check_caps(self) -> None:
        self.c_vin, self.c_refin, self.c_refout = map(cap, (self.vin_cap, self.refin_cap, self.refout_cap))
        self.cin, self.cout = [cap(c) for c in self.input_caps], [cap(c) for c in self.output_caps]
        v_ldoin = self.v_ldoin * (1 + self.vldoin_tol)
        for what, caps, volts, least in (
                ("VIN", [self.c_vin], self.vin * (1 + self.vin_tol), CVIN_MIN),
                ("VLDOIN", self.cin, v_ldoin, CLDOIN_MIN), ("Output", self.cout, self.vtt, COUT_MIN),
                ("REFIN", [self.c_refin], self.vtt, 0.0), ("REFOUT", [self.c_refout], self.vtt, CREFOUT)):
            for c in dict.fromkeys(caps):
                self.check_cap_voltage(f"{what} cap", c, volts)
            if total(caps) < 0.999 * least:
                self.errors.append(f"{what} capacitance is {total(caps) * 1e6:.3g} uF nominal; the "
                                   f"datasheet asks for at least {least * 1e6:g} uF.")
        left = sum(biased(c, self.vtt) for c in self.cout)
        if left < COUT_MIN <= total(self.cout):
            self.warnings.append(f"About {left * 1e6:.0f} uF of the output capacitance is left under bias, "
                                 f"below the {COUT_MIN * 1e6:g} uF the datasheet asks for.")
        if total(self.cin) < 0.499 * total(self.cout):
            self.warnings.append(f"VLDOIN has {total(self.cin) * 1e6:.0f} uF; the datasheet recommends half "
                                 f"of the output capacitance ({total(self.cout) * 1e6:.0f} uF).")
        room = CREFOUT_MAX - self.c_refout.farads
        if room <= 0:
            self.errors.append(f"REFOUT cap {self.c_refout}: the total on REFOUT must stay below "
                               f"{CREFOUT_MAX * 1e6:g} uF.")
        self.report.append(f"REFOUT: the capacitors at the memory on {self.refout} must stay below "
                           f"{room * 1e9:.0f} nF in total")

    def check_pgood(self) -> None:
        if not self.pg:
            if self.pg_net or self.pg_rail is not None:
                self.errors.append("pg_net and pg_rail need pg, which brings PGOOD out.")
            return
        if (self.pg_net is None) != (self.pg_rail is None):
            self.errors.append("Set pg_net and pg_rail together (name and voltage of the PGOOD "
                               "pull-up rail).")
        self.r_pg = resistor(self.pg_r, self.r_case)
        self.pull_rail = self.pg_net or self.in_rail
        if (self.pg_rail or 0) > PG_MAX:
            self.errors.append(f"PGOOD is pulled up to {self.pg_rail:g} V; the limit is {PG_MAX} V.")
        if not RPG_MIN <= self.r_pg.ohms <= RPG_MAX:
            self.errors.append(f"PGOOD pull-up {self.r_pg}: the datasheet asks for 1k to 100k.")

    def check_thermal(self) -> None:
        source = (self.v_ldoin * (1 + self.vldoin_tol) - self.vtt) * self.iout
        watts = max(source, self.vtt * self.iout)
        tj = self.ambient + watts * THETA_JA
        self.report.append(f"IC loss {watts:.2f} W at a steady {self.iout:g} A, Tj {tj:.0f} C at "
                           f"{self.ambient:g} C ambient ({THETA_JA} C/W)")
        if tj > TJ_MAX:
            self.errors.append(f"Thermal: Tj reaches {tj:.0f} C (limit {TJ_MAX:g} C). Reduce IOUT, "
                               f"VLDOIN or ambient.")
        elif tj > TJ_MAX - 25:
            self.warnings.append(f"Thermal: Tj is {tj:.0f} C at {self.iout:g} A, limit {TJ_MAX:g} C. "
                                 f"Copper area matters.")

    def summary(self) -> str:
        return "\n".join(
            [f"{self.PART}: {self.ldoin_rail} -> {self.out_rail} @ +/-{self.iout:g} A, "
             f"reference {self.refout}",
             f"  Divider  Rtop={self.fb.top}  Rbot={self.fb.bottom}",
             *(f"  {r}" for r in self.report),
             *(f"  WARNING: {w}" for w in self.warnings)])

    def library_symbol(self) -> Node | None:
        return None                     # gigalib's, embedded like those of the other parts

    def draw(self, sheet: Sheet) -> None:
        drawing.draw(self, sheet)


def total(caps: list[Cap]) -> float:
    return sum(c.farads for c in caps)


if __name__ == "__main__":
    main(Ldo)
