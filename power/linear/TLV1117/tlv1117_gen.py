#!/usr/bin/env python3
"""Generate a checked TLV1117 linear regulator as a KiCad 10 schematic.

    python3 tlv1117_gen.py                                 # +5V -> +3V3
    python3 tlv1117_gen.py --vout 1.8 --iout 0.2 -o ldo_1v8.kicad_sch

or, as a library:

    from tlv1117_gen import Ldo
    Ldo(vout=1.8, iout=0.2, ref_u=7).write("ldo.kicad_sch")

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


# TI SLVS561O, June 2025. TI ships an older and a newer chip under the same part numbers, so every
# limit here is the worse of the two.
@dataclass
class Ldo(Ldo1117):
    PART, KEY = "TLV1117", "tlv1117"

    RTH_JA = {"DCY": 104.3, "KVU": 67.2, "KTT": 27.5}               # fixed
    RTH_ADJUSTABLE = {"DCY": 104.3, "KVU": 50.9, "KTT": 27.5}
    VIN_FIXED = {1.5: 2.9, 1.8: 3.2, 2.5: 3.9, 3.3: 4.7, 5.0: 6.4}
    VIN_ADJUSTABLE, HEADROOM = 2.7, 1.4
    ESR_MIN, ESR_MAX, ESR_ADJUSTABLE = 0.2, 0.5, 10.0       # the newer fixed chip stops at 0.5 ohm
    I_PIN = 80e-6

    output_caps: list[str] = field(default_factory=lambda: ["EEEFN1V470P"])

    def check_ranges(self) -> None:
        fixed = self.ic.volts is not None
        self.rth_table = self.RTH_JA if fixed else self.RTH_ADJUSTABLE
        self.esr_max = self.ESR_MAX if fixed else self.ESR_ADJUSTABLE
        self.vin_min = self.VIN_FIXED[self.ic.volts] if self.ic.volts else self.VIN_ADJUSTABLE
        super().check_ranges()

    def specified_from(self) -> float:
        return {3.3: 4.75, 5.0: 6.5}.get(self.ic.volts or 0, self.vout + self.HEADROOM)


if __name__ == "__main__":
    main(Ldo)
