#!/usr/bin/env python3
"""Generate a checked TPS7A20 linear regulator as a KiCad 10 schematic.

    python3 tps7a20_gen.py                                 # +5V -> +3V3
    python3 tps7a20_gen.py --vout 1.8 --vin 3.3 --iout 0.2 -o ldo_1v8.kicad_sch

or, as a library:

    from tps7a20_gen import Ldo
    Ldo(vout=1.8, vin=3.3, iout=0.2, ref_u=7).write("ldo.kicad_sch")

The IC, R and C are gigalib part numbers; resistors can also be values (see README).

Invalid designs raise DesignError listing every problem found.
"""
import sys
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[3] / "common"), str(HERE.parents[1])]
from kicad_blocks import main  # noqa: E402
from kicad_ldo import WithEnable  # noqa: E402


# TI SBVS338H, July 2024
@dataclass
class Ldo(WithEnable):
    PART, KEY = "TPS7A20", "tps7a20"

    RTH_JA = {"DBV": 187.1, "DQN": 166.1, "YCJ": 199.6, "YCK": 201.4}
    VIN_MIN, VIN_MAX, IOUT_MAX = 1.6, 6.0, 0.3
    CIN_MIN, COUT_MIN, COUT_MAX, COUT_LEFT = 1e-6, 1e-6, 200e-6, 0.47e-6
    ESR_MAX = 0.1
    EN_HIGH, EN_LOW = 0.9, 0.3

    package: str = "DBV"

    def dropout(self, amps: float) -> float:
        """At 300 mA; the datasheet has no limits for less."""
        small = self.ic.code == "DBV"
        for below, volts in ((1.0, 0.69), (1.2, 0.49), (1.5, 0.355), (2.5, 0.205 if small else 0.2)):
            if self.vout < below:
                return volts
        return 0.145 if small else 0.14

    def specified_from(self) -> float:
        return self.vout + (0.5 if self.vout < 1.85 and self.ic.code != "DBV" else 0.3)

    def ground_current(self) -> float:
        return 2e-3                 # typical, at 300 mA


if __name__ == "__main__":
    main(Ldo)
