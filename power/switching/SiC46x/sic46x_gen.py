#!/usr/bin/env python3
"""Generate a checked Vishay SiC448, SiC461..464 or SiC471..474 buck converter as a KiCad 10 schematic.

    python3 sic46x_gen.py                                   # +24V -> +5V, 6 A
    python3 sic46x_gen.py --mpn SiC471ED-T1-GE3 --iout 10 --inductor IHLP6767GZEK4R7M01

or, as a library:

    from sic46x_gen import Buck
    Buck(mode="ultrasonic").write("buck_5v.kicad_sch")

These parts regulate with ripple injected from outside (Rx, Cx, Cy) and an external compensation network.
Invalid designs raise DesignError listing every problem found.
"""
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parents[3] / "common")]
import sic46x_drawing as drawing  # noqa: E402
from kicad_blocks import E96, Cap, Resistor, Sheet, biased, cap, fmt_ohms, main, nearest, resistor  # noqa: E402
from kicad_blocks.parts import find_c0g  # noqa: E402
from kicad_blocks.values import E12  # noqa: E402
from kicad_buck.wide import Wide  # noqa: E402
from sic46x_loop import Stage  # noqa: E402

# ---------------------------------------------------------------- datasheets
# Vishay 77185, S22-0939 Rev. B (November 2022), SiC448.
# Vishay 65124, S25-1437 Rev. S (November 2025), SiC461..464.
# Vishay 75786, S25-1437 Rev. J (November 2025), SiC471..474.
MODELS = {"448": (45.0, 6.0), "461": (60.0, 10.0), "462": (60.0, 6.0), "463": (60.0, 4.0), "464": (60.0, 2.0),
          "471": (55.0, 12.0), "472": (55.0, 8.0), "473": (55.0, 5.0), "474": (55.0, 3.0)}    # VIN max, rated A
K_LIM = {"448": 420e3, "461": 780e3, "462": 480e3, "463": 240e3, "464": 240e3,
         "471": 900e3, "472": 600e3, "473": 300e3, "474": 300e3}     # valley A = K_LIM / Rilim
ILIM_TOL = 0.20
R_ILIM_MIN_47X = 30e3
T_ON_MIN, T_OFF_MIN = 110e-9, 310e-9
RAMP_MIN, RAMP_MAX = 0.1, 0.9       # V, injected ripple at the lowest and highest VIN
RX_WATTS = 0.025                    # the datasheet's figure for a 0603
RX_CASE = "0603"
MARGIN_MIN = 60                     # degrees, the datasheet's figure


@dataclass
class Buck(Wide):
    PART, KEY, WHAT = "SiC46x", "sic46x", "buck converter"

    mpn: str = "SiC462ED-T1-GE3"    # SiC448, 461..464 or 471..474
    mode: str = "ccm"               # "ccm", "skip" or "ultrasonic" (power save above 20 kHz)
    ocp: float | None = None        # A DC where the current limit acts; None: 1.3 * iout
    ilim_r: str | float | None = None   # None: from ocp
    rx: str | float | None = None   # ripple injection; None: from vin, vout, fsw and cx
    cx: str = "GCM155R72A182KA37D"
    cy: str = "GCM155R72A222KA37D"
    rcomp: str | float | None = None    # None: from the crossover frequency
    ccomp: str | None = None        # None: zero at a fifth of the LC pole
    crossover: float | None = None  # kHz; None: fsw / 10, as Vishay's calculator

    def check(self) -> None:
        self.check_choices(("mode", self.mode, ("ccm", "skip", "ultrasonic")))
        self.stop_on_errors()
        self.check_common(MODELS, T_OFF_MIN, T_ON_MIN, vout_max=55.2)
        self.check_limit()
        self.check_ripple_network()
        self.check_compensation()

    def check_limit(self) -> None:
        k = self.k_lim = K_LIM[self.model]
        di = self.vout * (self.vin - self.vout) / (self.vin * self.coil.henries * self.hertz)
        ocp = self.ocp if self.ocp is not None else min(1.3 * self.iout, 2 * self.rated)
        if ocp > 2 * self.rated:
            self.warnings.append(f"ocp={ocp:g} A is over twice the rated {self.rated:g} A.")
        if ocp <= di / 2:
            self.errors.append(f"ocp={ocp:g} A is below half the ripple current.")
            self.stop_on_errors()
        self.r_ilim = (resistor(self.ilim_r, self.r_case) if self.ilim_r is not None else
                       self.resistor_for(k / (ocp - di / 2)))
        typical = k / self.r_ilim.ohms
        if self.model.startswith("47") and not R_ILIM_MIN_47X <= self.r_ilim.ohms <= k:
            self.errors.append(f"Rilim={self.r_ilim} is outside {fmt_ohms(R_ILIM_MIN_47X)}..{fmt_ohms(k)}.")
        _, valley = self.check_coil(typical * (1 + ILIM_TOL), "highest", typical * (1 - ILIM_TOL))
        if typical * (1 - ILIM_TOL) < valley:
            self.errors.append(f"Current limit: the valley current is {valley:.2f} A, Rilim={self.r_ilim} "
                               f"guarantees {typical * (1 - ILIM_TOL):.2f} A. Raise ocp.")
        self.report.append(f"Current limit: {typical:.1f} A valley +/-20 % (Rilim {fmt_ohms(self.r_ilim.ohms)})")

    def check_ripple_network(self) -> None:
        self.c_x, self.c_y = cap(self.cx), cap(self.cy)
        self.check_cap_voltage("Cx", self.c_x, self.vhi)
        self.check_cap_voltage("Cy", self.c_y, self.vout)

        def volts(vin: float) -> float:             # ramp times Rx
            return (vin - self.vout) * self.vout / (vin * self.hertz * self.c_x.farads)
        if self.rx is not None:
            self.r_x = resistor(self.rx, RX_CASE)
        else:
            target = min(0.8, max(0.45, 0.2 * volts(self.vhi) / volts(self.vlo)))
            self.r_x = resistor(nearest(E96, volts(self.vhi) / target), RX_CASE)
        low, high = volts(self.vlo) / self.r_x.ohms, volts(self.vhi) / self.r_x.ohms
        if low < RAMP_MIN or high > RAMP_MAX:
            self.errors.append(f"Injected ripple is {low * 1e3:.0f}..{high * 1e3:.0f} mV over the VIN range; "
                               f"the datasheet wants {RAMP_MIN * 1e3:.0f}..{RAMP_MAX * 1e3:.0f} mV. "
                               f"Change rx or cx.")
        watts = self.vout * (self.vhi - self.vout) / self.r_x.ohms
        if watts > RX_WATTS:
            self.warnings.append(f"Rx dissipates {watts * 1e3:.0f} mW, over the {RX_WATTS * 1e3:.0f} mW the "
                                 f"datasheet quotes for a 0603; check its rating and temperature.")
        self.report.append(f"Ripple injection: Rx {fmt_ohms(self.r_x.ohms)}, {low * 1e3:.0f}..{high * 1e3:.0f} mV, "
                           f"{watts * 1e3:.0f} mW in Rx")

    def check_compensation(self) -> None:
        stage = Stage(self.vout, self.hertz, self.coil.henries, sum(biased(c, self.vout) for c in self.cout),
                      self.r_x.ohms, self.c_x.farads, self.c_y.farads,
                      self.fb.bottom.ohms / (self.fb.top.ohms + self.fb.bottom.ohms))
        target = self.crossover * 1e3 if self.crossover else self.hertz / 10
        if not stage.resonance() < target <= self.hertz / 5:
            self.errors.append(f"Crossover {target / 1e3:.0f} kHz must be above the LC resonance "
                               f"({stage.resonance() / 1e3:.1f} kHz) and at most fsw/5.")
            self.stop_on_errors()
        load = self.vout / self.iout
        self.r_comp = (resistor(self.rcomp, self.r_case) if self.rcomp is not None else
                       self.resistor_for(stage.r_comp(target, self.vin, load)))
        if self.ccomp is not None:
            self.c_comp = cap(self.ccomp)
        else:
            ideal = stage.c_comp(self.r_comp.ohms)
            found = find_c0g(nearest(E12, ideal), self.r_case)
            if found is None:
                self.errors.append(f"No C0G capacitor near {ideal * 1e12:.0f} pF in gigalib; set ccomp.")
                self.stop_on_errors()
            assert found
            self.c_comp = found
        self.check_cap_voltage("Ccomp", self.c_comp, 5.25)
        corners = [stage.margin(vin, ohms, self.r_comp.ohms, self.c_comp.farads)
                   for vin in (self.vlo, self.vhi) for ohms in (load, 10 * load)]
        worst = min(pm for _, pm in corners)
        low, high = min(f for f, _ in corners), max(f for f, _ in corners)
        if worst <= 0:
            self.errors.append("The loop is unstable in Vishay's model; change rcomp, ccomp or the output filter.")
        elif worst < MARGIN_MIN:
            self.warnings.append(f"Phase margin is {worst:.0f} degrees; the datasheet wants over {MARGIN_MIN}.")
        self.margin = worst
        self.report.append(f"Compensation: {fmt_ohms(self.r_comp.ohms)}, {self.c_comp.farads * 1e12:.0f} pF; "
                           f"crossover {low / 1e3:.0f}..{high / 1e3:.0f} kHz, phase margin {worst:.0f} degrees or "
                           f"more (Vishay's model, no ESR; not a measured loop)")

    def left_parts(self) -> list[tuple[str, int, Cap | Resistor | None]]:
        return [("VDRV", 12, self.vdrv), ("VDD", 11, self.vdd), ("SS", 9, self.ss), ("ILIM", 8, self.r_ilim),
                ("FSW", 7, self.r_fsw), ("MODE", 5, self.r_mode)]

    def draw(self, sheet: Sheet) -> None:
        drawing.draw(self, sheet)


if __name__ == "__main__":
    main(Buck)
