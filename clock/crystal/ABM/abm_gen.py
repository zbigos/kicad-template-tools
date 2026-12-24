#!/usr/bin/env python3
"""Generate a checked crystal circuit (Pierce oscillator) as a KiCad 10 schematic.

    python3 abm_gen.py                                          # 12 MHz, 10 pF
    python3 abm_gen.py --mpn ABM8-25.000MHZ-B2-T --rs 220R -o xtal.kicad_sch

or, as a library:

    from abm_gen import Crystal
    Crystal(mpn="ABM8-25.000MHZ-B2-T", gm=10).write("xtal.kicad_sch")

Works with every crystal in gigalib. R and C are gigalib part numbers or values (see README).
Invalid designs raise DesignError listing every problem found.
"""
import math
import re
import sys
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[3] / "common"), str(HERE.parents[2])]
import abm_drawing as drawing  # noqa: E402
from kicad_blocks import (PORTS, Block, Cap, DesignError, Node, Resistor, Sheet, any_part, cap,  # noqa: E402
                          find_c0g, fmt_ohms, main, resistor, smallest_paper)
from kicad_blocks.parts import find_resistor  # noqa: E402
from kicad_blocks.symbols import gigalib_symbol  # noqa: E402
from kicad_blocks.values import E12, E24, nearest  # noqa: E402
from kicad_clock import short_mhz  # noqa: E402

# ---------------------------------------------------------------- design guide
# ST AN2867 Rev 25, October 2026. The crystal's own limits come from gigalib.
GAIN_MARGIN = 5.0                   # section 3.4: gm / gmcrit, at least
RF_MIN, RF_MAX = 100e3, 25e6        # sane range; table 3 has 470k to 25M, more at low frequency


def number(text: str) -> float:
    """The first number of a gigalib field: '100 uW max' -> 100"""
    m = re.match(r"[\d.]+", text)
    if not m:
        raise ValueError(f"no number in {text!r}")
    return float(m[0])


# ---------------------------------------------------------------- design
@dataclass
class Crystal(Block):
    PART, KEY, WHAT = "Abracon ABM", "abm", "crystal circuit"

    mpn: str = "ABM8-272-T3"
    c_stray: float = 3.0            # pF across the crystal: pins, pads and tracks of both sides
    c1: str | None = None           # at XIN; part number or value such as 15pF; None is picked
    c2: str | None = None           # at XOUT
    cl_tol: float = 0.10            # allowed error of the load capacitance
    rs: str = "0R"                  # limits the drive; "auto" is the reactance of C2, "none" leaves it out
    rf: str = "1M"                  # across the crystal; "none" if the chip has one
    gm: float | None = None         # mA/V, transconductance of the chip's oscillator, for the gain margin
    rc_case: str = "0402"           # case of R and C that are picked or given as values
    xin_net: str | None = None      # to the chip's oscillator input; default XIN_12M
    xout_net: str | None = None     # from the chip's oscillator output; default XOUT_12M
    net_type: str = "local"         # "local", "hierarchical" or "global"
    # first reference designators
    ref_y: int = 1
    ref_r: int = 1                  # Rs, Rf
    ref_c: int = 1                  # C1 at XIN, C2 at XOUT
    ref_pwr: int = 101
    strict: bool = False            # treat warnings as errors

    def __post_init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.report: list[str] = []
        self.xtal = any_part(self.mpn, "crystal")
        f = self.xtal.fields
        self.mhz, self.cl = number(f["Frequency"]), number(f["Load capacitance"])
        self.c0, self.drive = number(f["Shunt capacitance"]), number(f["Drive level"])
        self.esr = number(f["ESR max"]) if "ESR max" in f else None
        self.xin = self.xin_net or f"XIN_{short_mhz(self.mhz)}"
        self.xout = self.xout_net or f"XOUT_{short_mhz(self.mhz)}"
        self.check_nets()
        if not 0 <= self.c_stray < self.cl:
            self.errors.append(f"c_stray={self.c_stray:g} pF must be between 0 and the crystal's load "
                               f"capacitance of {self.cl:g} pF.")
        self.stop_on_errors()
        self.pick_caps()
        self.pick_resistors()
        self.check_load()
        self.check_start()
        if f["Mode"] != "fundamental":
            self.warnings.append(f"{self.xtal.mpn} is a {f['Mode']} crystal. In this circuit it can start at "
                                 f"about {self.mhz / 3:.4g} MHz instead. Only use it with a chip whose oscillator "
                                 f"has an overtone mode.")
        if self.strict:
            self.errors += self.warnings
        self.stop_on_errors()

    def stop_on_errors(self) -> None:
        if self.errors:
            raise DesignError(self.errors)

    def check_nets(self) -> None:
        if self.net_type not in PORTS:
            self.errors.append(f"net_type={self.net_type!r}: use {', '.join(PORTS)}.")
        if self.xin == self.xout:
            self.errors.append(f"Both sides of the crystal are called {self.xin}; it would be shorted.")

    def capacitor(self, spec: str) -> Cap:
        m = re.fullmatch(r"(\d+(?:\.\d+)?) ?pF?", spec)
        if not m:
            return cap(spec)
        found = find_c0g(float(m[1]) * 1e-12, self.rc_case)
        if not found:
            raise ValueError(f"gigalib has no C0G {self.rc_case} capacitor of {m[1]} pF.")
        return found

    def pick_caps(self) -> None:
        """Equal capacitors for the load the crystal wants: the usual value if it is close enough."""
        if self.c1 and self.c2:
            self.cap1, self.cap2 = self.capacitor(self.c1), self.capacitor(self.c2)
            return
        given = self.capacitor(self.c1 or self.c2 or "") if self.c1 or self.c2 else None
        ideal = 2 * (self.cl - self.c_stray)
        choices = [c for s in (E12, E24) if (c := find_c0g(nearest(s, ideal) * 1e-12, self.rc_case))]
        if not choices:
            raise DesignError([f"gigalib has no C0G {self.rc_case} capacitor near {ideal:.3g} pF."])
        close = [c for c in choices if abs(c.farads * 1e12 / 2 + self.c_stray - self.cl) <= 0.0501 * self.cl]
        picked = given or (close or choices[-1:])[0]
        self.cap1 = self.capacitor(self.c1) if self.c1 else picked
        self.cap2 = self.capacitor(self.c2) if self.c2 else picked

    def pick_resistors(self) -> None:
        self.limit = 1 / (2 * math.pi * self.mhz * 1e6 * self.cap2.farads)
        self.r_s: Resistor | None = None
        if self.rs == "auto":
            self.r_s = find_resistor(nearest(E12, self.limit), self.rc_case)
        elif self.rs != "none":
            self.r_s = resistor(self.rs, self.rc_case)
        self.r_f = None if self.rf == "none" else resistor(self.rf, self.rc_case)
        if self.r_f and not RF_MIN <= self.r_f.ohms <= RF_MAX:
            self.errors.append(f"Rf={fmt_ohms(self.r_f.ohms)} is outside the sane {fmt_ohms(RF_MIN)}.."
                               f"{fmt_ohms(RF_MAX)} range.")

    def check_load(self) -> None:
        a, b = self.cap1.farads * 1e12, self.cap2.farads * 1e12
        self.load = a * b / (a + b) + self.c_stray
        error = self.load / self.cl - 1
        self.report.append(f"Load: {a:.3g} pF and {b:.3g} pF with {self.c_stray:g} pF stray make {self.load:.1f} pF, "
                           f"the crystal wants {self.cl:g} pF")
        if abs(error) > self.cl_tol:
            self.errors.append(f"C1={a:.3g} pF and C2={b:.3g} pF load the crystal with {self.load:.1f} pF, wanted "
                               f"{self.cl:g} pF ({100 * error:+.0f} %, limit {100 * self.cl_tol:.0f} %). Use about "
                               f"{2 * (self.cl - self.c_stray):.3g} pF each.")
        for c in (self.cap1, self.cap2):
            if c.fields.get("Dielectric") != "C0G":
                self.warnings.append(f"{c} is not C0G; the frequency will move with voltage and temperature.")

    def check_start(self) -> None:
        """Gain margin and drive level, AN2867 sections 3.4 and 3.5."""
        w = 2 * math.pi * self.mhz * 1e6
        self.report.append(f"Rs: {fmt_ohms(nearest(E12, self.limit))} is the usual start (reactance of C2) if the "
                           f"crystal is driven too hard")
        if self.esr is None:
            self.warnings.append("gigalib has no ESR for this crystal: gain margin and drive level are not checked.")
            return
        series = self.esr + (self.r_s.ohms if self.r_s else 0)
        critical = 4 * series * w ** 2 * ((self.c0 + self.cl) * 1e-12) ** 2 * 1e3       # mA/V
        self.report.append(f"Start-up: the chip needs a gm of {GAIN_MARGIN * critical:.2g} mA/V or more for a gain "
                           f"margin of {GAIN_MARGIN:g} (gmcrit {critical:.2g} mA/V, ESR {self.esr:g} ohm"
                           + (f" + Rs {fmt_ohms(self.r_s.ohms)})" if self.r_s and self.r_s.ohms else ")"))
        if self.gm is not None:
            margin = self.gm / critical
            text = f"Gain margin is {margin:.1f} with gm={self.gm:g} mA/V"
            if margin < 1:
                self.errors.append(f"{text}: it will not start. Use a smaller Rs, or a crystal with less ESR or "
                                   f"load capacitance.")
            elif margin < GAIN_MARGIN:
                self.warnings.append(f"{text}, below the {GAIN_MARGIN:g} that AN2867 asks for.")
            else:
                self.report.append(text)
        total = self.cap1.farads + self.c_stray * 1e-12 / 2
        swing = math.sqrt(8 * self.drive * 1e-6 / self.esr) / (w * total)
        self.report.append(f"Drive: {self.drive:g} uW is reached at {swing:.2f} V peak to peak on {self.xin}. "
                           f"Measure it, and raise Rs if it is more")

    def inner_net(self) -> str:
        """Between Rs and the crystal."""
        return f"Y{self.ref_y}_DRIVE"

    def summary(self) -> str:
        rf = fmt_ohms(self.r_f.ohms) if self.r_f else "none"
        return "\n".join(
            [f"{self.xtal.mpn}: {self.mhz:g} MHz crystal, {self.xout} -> {self.xin}",
             f"  C1={self.cap1}  C2={self.cap2}",
             f"  Rs={fmt_ohms(self.r_s.ohms) if self.r_s else 'none'}  Rf={rf}",
             *(f"  {r}" for r in self.report), *(f"  WARNING: {w}" for w in self.warnings)])

    def seed(self, project: str) -> str:
        return f"{self.KEY}/{project}/Y{self.ref_y}"

    def paper(self, sheet: Sheet) -> str:
        return smallest_paper(sheet)

    def library_symbol(self) -> Node:
        return gigalib_symbol(self.xtal.symbol)

    def draw(self, sheet: Sheet) -> None:
        drawing.draw(self, sheet)


if __name__ == "__main__":
    main(Crystal)
