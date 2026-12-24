#!/usr/bin/env python3
"""Generate a checked LM1117 linear regulator as a KiCad 10 schematic.

    python3 lm1117_gen.py                                 # +5V -> +3V3
    python3 lm1117_gen.py --vout 9 --vin 12 --iout 0.2 -o ldo_9v.kicad_sch

or, as a library:

    from lm1117_gen import Ldo
    Ldo(vout=9, vin=12, iout=0.2, ref_u=7).write("ldo.kicad_sch")

The IC, R and C are gigalib part numbers; resistors can also be values (see README).

Invalid designs raise DesignError listing every problem found.
"""
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[3] / "common"), str(HERE.parents[1])]
from kicad_blocks import main  # noqa: E402
from kicad_ldo import Ldo1117  # noqa: E402


# TI SNOS412Q, January 2023
@dataclass
class Ldo(Ldo1117):
    PART, KEY = "LM1117", "lm1117"

    RTH_JA = {"DCY": 61.6, "NDP": 45.1, "KTT": 41.3}
    HEADROOM = 1.4
    ESR_MIN, ESR_MAX = 0.3, 22.0
    I_PIN = 60e-6

    output_caps: list[str] = field(default_factory=lambda: ["EEEFN1E330R"])

    def specified_from(self) -> float:
        return {3.3: 4.75, 5.0: 6.5}.get(self.ic.volts or 0, self.vout + self.HEADROOM)


if __name__ == "__main__":
    main(Ldo)
