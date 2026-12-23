#!/usr/bin/env python3
"""Generate a checked LM2991 negative regulator as a KiCad 10 schematic.

    python3 lm2991_gen.py                      # the example in this folder: -15V -> -12V
    python3 lm2991_gen.py --vout -2.5 -o neg_2v5.kicad_sch

R and C are gigalib part numbers; resistors can also be values (see README).
Invalid designs raise DesignError listing every problem found.
"""
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[3] / "common"), str(HERE.parents[1])]
from kicad_blocks import main  # noqa: E402
from kicad_negldo import Limits, NegativeLdo, Pinout  # noqa: E402

# ---------------------------------------------------------------- datasheet
# TI SNVS099I, October 2016. Dropout is the 1 A maximum over temperature; theta JA is
# the TO-263 package. FB is the pin the datasheet calls ADJ.
LIMITS = Limits(
    value="LM2991SX/NOPB",
    footprint="TI_Packages:TO-263-5_TI_KTT0005B",
    pins=Pinout(("3", "6"), "2", ("5",), "1", ("4",)),
    vin=(4.0, 26.0),
    vout=(3.0, 24.0),
    iout=1.0,
    dropout=1.0,
    vref=1.21,
    vref_tol=0.05,
    i_fb=100e-9,
    rbot_max=100e3,
    i_divider=10e-6,
    cin=(10e-6, 0.0),
    cout=(10e-6, 0.0),
    theta_ja=27.8,
    tj_max=125.0,
    en_pin="~{ON}/OFF",
    en_high_is_off=True,
    en_note="high (2.4 V to 5 V) turns it off, low (below 0.8 V) on",
    needs_esr=(0.025, 10.0),
)


@dataclass
class Lm2991(NegativeLdo):
    PART, KEY = "LM2991", "lm2991"
    LIMITS = LIMITS

    vin: float = -15.0
    vout: float = -12.0
    iout: float = 0.5
    input_caps: list[str] = field(default_factory=lambda: ["EEHZA1V470P"])
    output_caps: list[str] = field(default_factory=lambda: ["EEHZA1V470P"])


if __name__ == "__main__":
    main(Lm2991)
