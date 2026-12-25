"""What the AP63356 generator accepts, picks, refuses and draws."""
import dataclasses
import re

import pytest
from helpers import AP63356

import ap63356_gen
from kicad_blocks import DesignError

C_COMP = "GRM155R71H152KA01D"


def test_the_committed_example_is_up_to_date() -> None:
    example = AP63356 / "ap63356_buck.kicad_sch"
    assert ap63356_gen.Buck().schematic(example.stem) == example.read_text(encoding="utf-8")


def test_every_option_is_documented() -> None:
    docs = (AP63356 / "README.md").read_text(encoding="utf-8")
    names = {f.name for f in dataclasses.fields(ap63356_gen.Buck)} - {"input_caps", "output_caps"}
    flags = {f"--{n.replace('_', '-')}" for n in names | {"cin", "cout", "output", "paste", "gigalib"}}
    assert {flag for flag in flags if f"`{flag}`" not in docs} == set()


def test_defaults() -> None:
    buck = ap63356_gen.Buck()
    assert (buck.fb.top.ohms, buck.fb.bottom.ohms) == (158e3, 30e3)
    assert buck.ff is not None and buck.ff.farads == pytest.approx(47e-12)
    assert not buck.warnings


def test_the_pfm_part_differs_only_in_name_and_note() -> None:
    text = ap63356_gen.Buck(mpn="AP63357DV-7").schematic()
    assert "AP63357DV-7" in text and "PFM at light load" in text and "forced PWM" not in text


def test_uvlo_divider_follows_the_datasheet_equations() -> None:
    en = ap63356_gen.Buck(vin=24, vin_on=10, vin_off=8.8).en
    assert en is not None
    assert (en.top.ohms, en.bottom.ohms) == (84.5e3, 11.3e3)


@pytest.mark.parametrize("options, message", [
    ({"mpn": "AP63300"}, "use AP63356DV-7, AP63357DV-7"),
    ({"iout": 3.5}, "guaranteed 4.0 A current limit"),
    ({"vin": 32.0}, "the part needs"),
    ({"vin": 24.0, "vout": 1.2, "inductor": "IHLP2525CZEK2R2M01"}, "below the 120 ns minimum"),
    ({"vin": 24.0, "vin_tol": 0.08, "vout": 1.5, "iout": 1.0, "inductor": "IHLP2525CZEK3R3M01"}, "is 116 ns, below"),  # 500 kHz
    ({"iout": 3.35}, "Peak inductor current 4.04 A"),       # 400 kHz
    ({"r_comp": "42.2k"}, "Set r_comp and c_comp together"),
    ({"c_comp_hf": C_COMP}, "needs r_comp"),
    ({"vin_on": 10.0}, "Set vin_on and vin_off together"),
    ({"vin_on": 10.0, "vin_off": 9.5}, "must be below"),
    ({"vin_on": 13.0, "vin_off": 11.0}, "VIN can sit at"),
    ({"pg_net": "+12V", "pg_rail": 12.0}, "absolute maximum"),
])
def test_refusals(options: dict[str, object], message: str) -> None:
    with pytest.raises(DesignError, match=message):
        ap63356_gen.Buck(**options)         # type: ignore[arg-type]


def test_external_compensation_drops_the_feedforward_cap() -> None:
    buck = ap63356_gen.Buck(r_comp="42.2k", c_comp=C_COMP)
    assert buck.ff is None
    assert '(label "U1_CC_5V"' in buck.schematic()


def test_small_nets_carry_the_designator() -> None:
    text = ap63356_gen.Buck(vout=3.3, inductor="IHLP4040DZEK4R7M01", ref_u=7).schematic()
    assert {"U7_SW_3V3", "U7_FB_3V3", "U7_BST_3V3", "PG_3V3"} == set(re.findall(r'\(label "([^"]+)"', text))
