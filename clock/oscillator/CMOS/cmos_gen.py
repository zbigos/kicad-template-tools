#!/usr/bin/env python3
"""Generate a checked CMOS clock oscillator circuit as a KiCad 10 schematic.

    python3 cmos_gen.py                                         # ASE, 25 MHz, 3.3 V
    python3 cmos_gen.py --mpn ASEMB-12.000MHZ-LC-T --vdd 1.8 -o clock.kicad_sch

or, as a library:

    from cmos_gen import Clock
    Clock(mpn="ASDMB-25.000MHZ-LC-T", en_signal="CLK_EN").write("clock.kicad_sch")

Works with every CMOS oscillator in gigalib: ASE, ASD, ASDMB, ASEMB and ASFLMB.
Invalid designs raise DesignError listing every problem found.
"""
import sys
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[3] / "common"), str(HERE.parents[2])]
import cmos_drawing as drawing  # noqa: E402
from kicad_blocks import Sheet, fmt_ohms, main  # noqa: E402
from kicad_clock import Oscillator  # noqa: E402

RS_MAX = 100.0                      # above this it is a filter, not a termination


@dataclass
class Clock(Oscillator):
    PART, KEY, WHAT = "Abracon CMOS", "cmos", "oscillator circuit"
    OUTPUTS = ("CMOS",)

    mpn: str = "ASE-25.000MHZ-L-C-T"
    rs: str = "33R"                 # series termination at the output; "none" leaves it out

    def __post_init__(self) -> None:
        self.prepare()
        self.r_s = self.value(self.rs)
        if self.r_s and self.r_s.ohms > RS_MAX:
            self.warnings.append(f"Rs={fmt_ohms(self.r_s.ohms)} slows the edges; 22R to 47R is usual.")
        self.report.append(f"Output load: {self.osc.fields['Output load']}, counting the tracks and every input")
        self.finish()

    def summary(self) -> str:
        return self.lines(f"Rs={fmt_ohms(self.r_s.ohms) if self.r_s else 'none'}")

    def draw(self, sheet: Sheet) -> None:
        drawing.draw(self, sheet)


if __name__ == "__main__":
    main(Clock)
