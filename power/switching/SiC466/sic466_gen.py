#!/usr/bin/env python3
"""Generate a checked Vishay SiC466..469 or SiC476..479 buck converter as a KiCad 10 schematic.

    python3 sic466_gen.py                                   # +24V -> +5V, 6 A
    python3 sic466_gen.py --mpn SiC476ED-T1-GE3 --iout 10 --inductor IHLP6767GZEK4R7M01

or, as a library:

    from sic466_gen import Buck
    Buck(vout=12.0, vin=48.0, inductor="IHLP5050EZEK150M01").write("buck_12v.kicad_sch")

These parts generate their ripple and compensate the loop inside.
Invalid designs raise DesignError listing every problem found.
"""
import sys
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parents[3] / "common")]
import sic466_drawing as drawing  # noqa: E402
from kicad_blocks import Cap, Resistor, Sheet, main  # noqa: E402
from kicad_buck.wide import Wide  # noqa: E402

# ---------------------------------------------------------------- datasheets
# Vishay 76044, S25-1437 Rev. J (November 2025), SiC466..469.
# Vishay 77113, S25-1437 Rev. I (November 2025), SiC476..479.
MODELS = {"466": (60.0, 10.0), "467": (60.0, 6.0), "468": (60.0, 4.0), "469": (60.0, 2.0),
          "476": (55.0, 12.0), "477": (55.0, 8.0), "478": (55.0, 5.0), "479": (55.0, 3.0)}    # VIN max, rated A
# Valley current limit in A, TYPICAL only, at ILIMIT to VDD, floating, to AGND.
_VALLEY = ((13.0, 9.75, 6.5), (10.0, 7.5, 5.0), (6.0, 4.2, 3.0), (4.0, 3.0, 2.0))
VALLEY = {model: dict(zip((100, 75, 50), _VALLEY[i % 4])) for i, model in enumerate(MODELS)}
# The datasheets give no tolerance; +/-20 % is what the SiC46x datasheets (65124) give for their limit.
ILIM_TOL = 0.20
T_ON_MIN, T_OFF_MIN = 100e-9, 250e-9        # off-time: typical only
VOUT_MAX = 15.0
FSW_MIN = 200                       # kHz


@dataclass
class Buck(Wide):
    PART, KEY, WHAT = "SiC466", "sic466", "buck converter"

    mpn: str = "SiC467ED-T1-GE3"    # SiC466..469 or 476..479
    ilimit: int | None = None       # %: 50, 75 or 100; None is the lowest that carries the load

    def check(self) -> None:
        self.check_choices(("mode", self.mode, ("ccm", "skip")), ("ilimit", self.ilimit, (None, 50, 75, 100)))
        if self.fsw < FSW_MIN:
            self.errors.append(f"fsw={self.fsw:g} kHz is below {FSW_MIN} kHz.")
        self.stop_on_errors()
        self.check_common(MODELS, T_OFF_MIN, T_ON_MIN, VOUT_MAX)
        self.check_limit()

    def check_limit(self) -> None:
        table = VALLEY[self.model]
        low = max(self.vout * (self.vlo - self.vout) / (self.vlo * self.coil.henries * self.hertz), 0)
        need = self.iout - low / 2 * (1 - self.coil.tol)
        self.percent = self.ilimit or next((p for p in (50, 75) if table[p] * (1 - ILIM_TOL) >= need), 100)
        typical = table[self.percent]
        _, valley = self.check_coil(typical * (1 + ILIM_TOL), "highest", typical * (1 - ILIM_TOL))
        if typical < valley:
            self.errors.append(f"Current limit: the valley current is {valley:.2f} A, the {self.percent} % setting "
                               f"limits at {typical:g} A. Raise ilimit or lower IOUT.")
        elif typical * (1 - ILIM_TOL) < valley:
            self.warnings.append(f"Current limit: {typical:g} A typical at {self.percent} % leaves less than "
                                 f"20 % over the {valley:.2f} A valley current.")
        self.report.append(f"Current limit: {self.percent} %, {typical:g} A valley (typical; the datasheet "
                           f"gives no tolerance)")

    def left_parts(self) -> list[tuple[str, int, Cap | Resistor | None]]:
        ilim: list[tuple[str, int, Cap | Resistor | None]] = [("ILIM", 7, None)] if self.percent == 50 else []
        return [("VDRV", 11, self.vdrv), ("VDD", 10, self.vdd), ("SS", 8, self.ss), *ilim,
                ("FSW", 6, self.r_fsw), ("MODE", 5, self.r_mode)]

    def draw(self, sheet: Sheet) -> None:
        drawing.draw(self, sheet)


if __name__ == "__main__":
    main(Buck)
