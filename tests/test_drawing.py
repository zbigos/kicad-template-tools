"""Drawing rules from CONTRIBUTING.md, checked on every template with its options in use."""
from typing import Any

import pytest
from helpers import ROOT  # noqa: F401  (sets the import paths)

import ap61300_gen
import lm1117_gen
import lm3480_gen
import max20408_gen
import tlv767_gen
import tlv1117_gen
import tps7a20_gen
import tps7a47_gen
from artix7_gen import Supplies
from ddr3_gen import Ddr3
from kicad_blocks import Block
from kicad_blocks.sexpr import parse
from tps51200_gen import Ldo

DESIGNS: dict[str, Block] = {
    "ap61300": ap61300_gen.Buck(), "ap61300 net": ap61300_gen.Buck(en_signal="PG_1V0"),
    "max20408": max20408_gen.Buck(), "max20408 pull-up": max20408_gen.Buck(pg_net="+3V3", pg_rail=3.3),
    "tps51200": Ldo(), "tps51200 pgood": Ldo(pg=True),
    "tps51200 rails": Ldo(vldoin=1.5, pg=True, pg_net="+1V8", pg_rail=1.8, en_signal="S3_N"),
    "lm1117": lm1117_gen.Ldo(), "lm3480": lm3480_gen.Ldo(iout=0.03), "tlv1117": tlv1117_gen.Ldo(vout=2.0),
    "tlv767": tlv767_gen.Ldo(package="DGN", iout=0.4, vin=6), "tlv767 net": tlv767_gen.Ldo(vout=2.0, en_signal="EN"),
    "tps7a20": tps7a20_gen.Ldo(package="DQN"), "tps7a47": tps7a47_gen.Ldo(),
    "tps7a47 divider": tps7a47_gen.Ldo(resistors=True, en_signal="EN", en_signal_type="global"),
    "ddr3": Ddr3(), "ddr3 x32": Ddr3(dq=["0-7", "8-15", "16-23", "24-31"], address_type="hierarchical"),
    "ddr3 small": Ddr3(dq=["8-15"], vdd_caps=["GRM155R61C105KA12D"], vref_caps=["GRM155R71C104KA88D"]),
    "artix7": Supplies(), "artix7 gtp": Supplies(mgtavcc_net="+1V0_MGT", mgtavtt_net="+1V2_MGT", extra=1.0),
    "artix7 battery": Supplies(vccbatt_net="+1V8_BATT")}


@pytest.mark.parametrize("name", DESIGNS)
def test_power_symbols_keep_their_distance(name: str) -> None:
    """Each hangs on the end of one wire, with no junction or part there."""
    def point(at: Any) -> tuple[float, float]:
        return round(float(at[1]), 3), round(float(at[2]), 3)
    items: Any = parse(DESIGNS[name].schematic())
    ends: list[tuple[float, float]] = []
    junctions, power = set(), []
    for item in items:
        if item[0] == "wire":
            ends += [point(p) for p in item[1][1:]]
        elif item[0] == "junction":
            junctions.add(point(item[1]))
        elif item[0] == "symbol" and str(item[1][1]).startswith("a7_board:") and "#PWR" in str(item):
            power.append((str(item[1][1]), point(item[2])))
    assert power
    assert [(net, at) for net, at in power if ends.count(at) != 1 or at in junctions] == []
