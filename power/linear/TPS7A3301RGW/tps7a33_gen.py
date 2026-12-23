#!/usr/bin/env python3
"""Generate a checked TPS7A3301 negative regulator as a KiCad 10 schematic.

    python3 tps7a33_gen.py                      # the example in this folder: -15V -> -12V
    python3 tps7a33_gen.py --vout -2.5 -o neg_2v5.kicad_sch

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
# TI SBVS169D, April 2015. Dropout is the 1 A maximum; theta JA is the RGW package.
LIMITS = Limits(
    value="TPS7A3301RGWR",
    footprint="TI_Packages:VQFN-20-5x5_TI_RGW0020A",
    pins=Pinout(("15", "16"), "13", ("1", "20"), "3", ("7", "21"), nr="14",
                nc=("2", "4", "5", "6", "8", "9", "10", "11", "12", "17", "18", "19")),
    vin=(3.0, 35.0),
    vout=(1.18, 33.2),
    iout=1.0,
    dropout=0.8,
    vref=1.175,
    vref_tol=0.025,
    i_fb=100e-9,
    rbot_max=240e3,
    i_divider=5e-6,
    cin=(10e-6, 47e-6),
    cout=(10e-6, 47e-6),
    theta_ja=33.7,
    tj_max=125.0,
    en_pin="EN",
    en_high_is_off=False,
    en_note="on above +2 V or below -2 V, off within +/-0.4 V; at most +10 V",
    nr_max=1e-6,
    t_ss=1.2e6,
    cff_max=10e-9,
)


@dataclass
class Tps7a33(NegativeLdo):
    PART, KEY = "TPS7A3301", "tps7a33"
    LIMITS = LIMITS

    vin: float = -15.0
    vout: float = -12.0
    iout: float = 0.5
    input_caps: list[str] = field(default_factory=lambda: ["GRM31CD71H106KE11L", "GRM31CD71H106KE11L"])
    output_caps: list[str] = field(default_factory=lambda: ["GRM31CD71H106KE11L", "GRM31CD71H106KE11L"])
    nr_cap: str = "GRM155R71C104KA88D"
    ff_cap: str = "GRM155R71E103KA01D"


if __name__ == "__main__":
    main(Tps7a33)
