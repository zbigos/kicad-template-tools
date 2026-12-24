#!/usr/bin/env python3
"""Generate a checked LM3480 linear regulator as a KiCad 10 schematic.

    python3 lm3480_gen.py                                 # +12V -> +5V
    python3 lm3480_gen.py --vin 24 --iout 0.01 -o ldo_5v.kicad_sch

or, as a library:

    from lm3480_gen import Ldo
    Ldo(vin=24, iout=0.01, ref_u=7).write("ldo.kicad_sch")

The IC, R and C are gigalib part numbers; resistors can also be values (see README).

Invalid designs raise DesignError listing every problem found.
"""
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[3] / "common"), str(HERE.parents[1])]
from kicad_blocks import main  # noqa: E402
from kicad_ldo import LinearRegulator  # noqa: E402


# TI SNVS011H, September 2015
@dataclass
class Ldo(LinearRegulator):
    PART, KEY = "LM3480", "lm3480"

    RTH_JA = {"DBZ": 269.6}
    VIN_MAX, IOUT_MAX = 30.0, 0.1
    CIN_MIN, COUT_MIN = 0.1e-6, 0.1e-6

    vout: float = 5.0
    vin: float = 12.0
    package: str = "DBZ"
    input_caps: list[str] = field(default_factory=lambda: ["GRM155R61H105KE05D"])
    output_caps: list[str] = field(default_factory=lambda: ["GRM155R61H105KE05D"])

    def dropout(self, amps: float) -> float:
        return 1.0 if amps <= 0.01 else 1.2

    def specified_from(self) -> float:
        return self.vout + 1.5

    def ground_current(self) -> float:
        return 4e-3                 # max, without load


if __name__ == "__main__":
    main(Ldo)
