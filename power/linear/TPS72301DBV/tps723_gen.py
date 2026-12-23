#!/usr/bin/env python3
"""Generate a checked TPS72301 negative regulator as a KiCad 10 schematic.

    python3 tps723_gen.py                      # the example in this folder: -5V -> -3V3
    python3 tps723_gen.py --vout -2.5 -o neg_2v5.kicad_sch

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
# TI SLVS346E, March 2026. TPS72301DBVR may be the legacy or the new chip, so every
# limit here is the worse of the two.
LIMITS = Limits(
    value="TPS72301DBVR",
    footprint="TI_Packages:SOT-23-5_TI_DBV0005A",
    pins=Pinout(("2",), "3", ("5",), "4", ("1",)),
    vin=(2.7, 10.0),
    vout=(1.186, 10.0),
    iout=0.2,
    dropout=0.5,
    vref=1.186,
    vref_tol=0.03,
    i_fb=1e-6,
    rbot_max=118.6e3,
    i_divider=10e-6,
    cin=(0.47e-6, 2.2e-6),
    cout=(2.2e-6, 100e-6),
    theta_ja=206.9,
    tj_max=125.0,
    en_pin="EN",
    en_high_is_off=False,
    en_note="on above +1.5 V or below -1.5 V, off within +/-0.4 V; at most +5 V",
    cff_max=10e-9,
    tau_ff_max=50e-6,
)


@dataclass
class Tps723(NegativeLdo):
    PART, KEY = "TPS72301", "tps723"
    LIMITS = LIMITS

    BOTTOM = "36k"                  # Rtop + Rbot about 100k, as TI asks of the legacy chip
    input_caps: list[str] = field(default_factory=lambda: ["GRM188R61C105KA12D"])


if __name__ == "__main__":
    main(Tps723)
