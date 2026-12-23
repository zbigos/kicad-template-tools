#!/usr/bin/env python3
"""Generate a checked TLV767 linear regulator as a KiCad 10 schematic.

    python3 tlv767_gen.py                                 # +5V -> +3V3
    python3 tlv767_gen.py --vout 1.2 --vin 3.3 --iout 0.3 -o ldo_1v2.kicad_sch

or, as a library:

    from tlv767_gen import Ldo
    Ldo(vout=1.2, vin=3.3, iout=0.3, ref_u=7).write("ldo.kicad_sch")

The IC, R and C are gigalib part numbers; resistors can also be values (see README).

Invalid designs raise DesignError listing every problem found.
"""
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[3] / "common"), str(HERE.parents[1])]
from kicad_blocks import main  # noqa: E402
from kicad_ldo import Adjustable, WithEnable  # noqa: E402


# TI SLVSE84D, July 2021
FIXED_MAX = 6.6                     # end of the fixed voltages the datasheet lists


@dataclass
class Ldo(Adjustable, WithEnable):
    PART, KEY = "TLV767", "tlv767"

    RTH_JA = {"DBV": 165.7, "DGN": 60.1, "DRV": 77.7}
    VIN_MIN, VIN_MAX, IOUT_MAX = 2.5, 16.0, 1.0
    IOUT_LOW_VIN, LOW_VIN = 0.8, 3.0            # the limit below this VIN
    CIN_MIN, COUT_MIN, COUT_MAX, COUT_LEFT = 1e-6, 1e-6, 220e-6, 0.5e-6
    ESR_MIN, ESR_MAX = 0.002, 0.5
    EN_HIGH, EN_LOW = 1.2, 0.4
    VREF, VOUT_MAX, R_DEFAULT = 0.8, 14.6, "47k"
    I_DIVIDER_MIN, I_PIN = 5e-6, 10e-9          # less needs a feed-forward capacitor

    package: str = "DRV"
    input_caps: list[str] = field(default_factory=lambda: ["GRM188R61E225KA12D"])
    output_caps: list[str] = field(default_factory=lambda: ["GRM188R61E225KA12D"])

    def check_ranges(self) -> None:
        super().check_ranges()
        if self.vin_low < self.LOW_VIN and (self.iout or 0) > self.IOUT_LOW_VIN:
            self.errors.append(f"IOUT={self.iout:g} A: with VIN below {self.LOW_VIN:g} V the TLV767 is limited to "
                               f"{self.IOUT_LOW_VIN:g} A.")
        if self.ic.volts and self.ic.volts > FIXED_MAX:
            self.warnings.append(f"{self.ic.part.mpn}: the datasheet's fixed voltages end at {FIXED_MAX:g} V. Ask TI "
                                 f"what this part number is, or use the adjustable version.")

    def dropout(self, amps: float) -> float:
        """At 1 A, or 800 mA with a low VIN; the datasheet has no limits for less. It gives none for DBV."""
        if self.vin_low < self.LOW_VIN:
            return 1.3
        return 1.4 if self.ic.code == "DRV" else 1.5

    def ground_current(self) -> float:
        return 1.5e-3               # typical, at 1 A


if __name__ == "__main__":
    main(Ldo)
