"""What the SiC45x generator accepts, picks, refuses and draws."""
import dataclasses

import pytest
from helpers import SIC45X

import sic45x_gen
from kicad_blocks import DesignError


def test_the_committed_example_is_up_to_date() -> None:
    example = SIC45X / "sic45x_buck.kicad_sch"
    assert sic45x_gen.Buck().schematic(example.stem) == example.read_text(encoding="utf-8")


def test_every_option_is_documented() -> None:
    docs = (SIC45X / "README.md").read_text(encoding="utf-8")
    names = {f.name for f in dataclasses.fields(sic45x_gen.Buck)} - {"input_caps", "output_caps"}
    flags = {f"--{n.replace('_', '-')}" for n in names | {"cin", "cout", "output", "paste", "gigalib"}}
    assert {flag for flag in flags if f"`{flag}`" not in docs} == set()


def test_setting_resistors() -> None:
    buck = sic45x_gen.Buck()
    assert (buck.r_vset.ohms, buck.r_rt.ohms, buck.r_addr.ohms) == (2320, 2870, 845)
    assert not buck.warnings
    other = sic45x_gen.Buck(vout=5.0, fsw=1500, address=0x1E, iout=8, inductor="IHLP4040DZEK1R5M01")
    assert (other.r_vset.ohms, other.r_rt.ohms, other.r_addr.ohms) == (8870, 11000, 11000)


def test_input_outside_the_default_limits_warns() -> None:
    assert any("VIN_ON" in w for w in sic45x_gen.Buck(vin=5.0).warnings)
    assert any("VIN_OV" in w for w in sic45x_gen.Buck(vin=18.0).warnings)


@pytest.mark.parametrize("options, message", [
    ({"mpn": "SiC452ED-T1-GE3"}, "use SiC450, SiC451, SiC453 or SiC454"),
    ({"vout": 1.1}, "vout=1.1"),
    ({"fsw": 640}, "fsw=640"),
    ({"address": 0x1F}, "address=31"),
    ({"iout": 16.0}, "delivers at most 15 A"),
    ({"vin": 24.0}, "the part needs"),
    ({"en_rbot": "1k"}, "EN divider"),
    ({"pg_net": "+12V", "pg_rail": 12.0}, "absolute maximum"),
])
def test_refusals(options: dict[str, object], message: str) -> None:
    with pytest.raises(DesignError, match=message):
        sic45x_gen.Buck(**options)          # type: ignore[arg-type]
