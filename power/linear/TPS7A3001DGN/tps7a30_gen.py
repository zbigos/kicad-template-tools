#!/usr/bin/env python3
"""Generate a checked TPS7A3001 negative regulator as a KiCad 10 schematic.

    python3 tps7a30_gen.py                      # the example in this folder: -5V -> -3V3
    python3 tps7a30_gen.py --vout -2.5 -o neg_2v5.kicad_sch

R and C are gigalib part numbers; resistors can also be values (see README).
Invalid designs raise DesignError listing every problem found.
"""
import sys
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[3] / "common"), str(HERE.parents[1])]
from kicad_blocks import main  # noqa: E402
from kicad_negldo import Limits, NegativeLdo, Pinout  # noqa: E402

# ---------------------------------------------------------------- datasheet
# TI SBVS125D, June 2015. Dropout is the 200 mA maximum; theta JA is the DGN package.
LIMITS = Limits(
    value="TPS7A3001DGNR",
    footprint="TI_Packages:HVSSOP-8-PowerPAD_TI_DGN0008D",
    pins=Pinout(("8",), "5", ("1",), "2", ("4", "9"), nr="6", nc=("3", "7")),
    vin=(3.0, 35.0),
    vout=(1.18, 33.0),
    iout=0.2,
    dropout=0.6,
    vref=1.179,
    vref_tol=0.025,
    i_fb=100e-9,
    rbot_max=237e3,
    i_divider=5e-6,
    cin=(2.2e-6, 10e-6),
    cout=(2.2e-6, 10e-6),
    theta_ja=63.4,
    tj_max=125.0,
    en_pin="EN",
    en_high_is_off=False,
    en_note="on above +2 V or below -2 V, off within +/-0.4 V",
    nr_max=10e-9,
    t_ss=0.9e6,
    cff_max=10e-9,
)


@dataclass
class Tps7a30(NegativeLdo):
    PART, KEY = "TPS7A3001", "tps7a30"
    LIMITS = LIMITS

    nr_cap: str = "GRM155R71E103KA01D"
    ff_cap: str = "GRM155R71E103KA01D"


if __name__ == "__main__":
    main(Tps7a30)
