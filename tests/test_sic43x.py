"""What the SiC43x generator accepts, picks, refuses and draws."""
import dataclasses
import re

import pytest
from helpers import SIC43X

import sic43x_gen
from kicad_blocks import DesignError


def test_the_committed_example_is_up_to_date() -> None:
    example = SIC43X / "sic43x_buck.kicad_sch"
    assert sic43x_gen.Buck().schematic(example.stem) == example.read_text(encoding="utf-8")


def test_every_option_is_documented() -> None:
    docs = (SIC43X / "README.md").read_text(encoding="utf-8")
    names = {f.name for f in dataclasses.fields(sic43x_gen.Buck)} - {"input_caps", "output_caps"}
    flags = {f"--{n.replace('_', '-')}" for n in names | {"cin", "cout", "output", "paste", "gigalib"}}
    assert {flag for flag in flags if f"`{flag}`" not in docs} == set()


def test_defaults() -> None:
    buck = sic43x_gen.Buck()
    assert (buck.fb.top.ohms, buck.fb.bottom.ohms) == (45.3e3, 10e3)
    assert (buck.r_mode1.ohms, buck.r_mode2.ohms, buck.percent) == (100e3, 200e3, 78)
    assert buck.r_boot.ohms == 2.2 and not buck.warnings


@pytest.mark.parametrize("fsw, ohms", [(300, 51e3), (500, 100e3), (750, 200e3), (1000, 499e3)])
def test_mode1_resistor_sets_the_frequency(fsw: int, ohms: float) -> None:
    assert sic43x_gen.Buck(fsw=fsw, iout=8).r_mode1.ohms == ohms


def test_versions_c_and_d_take_an_outside_bias() -> None:
    internal = sic43x_gen.Buck().schematic()
    external = sic43x_gen.Buck(mpn="SiC437CED-T1-GE3").schematic()
    assert "U1_VDD_3V3" in internal and '"+5V"' not in internal
    assert "U1_VDD_3V3" not in external and '"+5V"' in external


def test_small_nets_carry_the_designator() -> None:
    text = sic43x_gen.Buck(ref_u=7).schematic()
    inner = ("SW", "FB", "BOOT", "BR", "PH", "VDD", "VDRV", "MODE1", "MODE2")
    assert {f"U7_{n}_3V3" for n in inner} | {"PG_3V3"} == set(re.findall(r'\(label "([^"]+)"', text))


@pytest.mark.parametrize("options, message", [
    ({"mpn": "SiC461ED-T1-GE3"}, "use SiC431, SiC437 or SiC438"),
    ({"iout": 13.0}, "delivers at most 12 A"),
    ({"vin": 28.0}, "the part needs"),
    ({"fsw": 600}, "use 300, 500, 750, 1000"),
    ({"ilimit": 30}, "Current limit"),
    ({"vin": 24.0, "vout": 1.0, "fsw": 1000}, "below the 65 ns minimum"),
    ({"vin": 5.0, "vout": 4.6, "iout": 3.0}, "Dropout"),
    ({"mpn": "SiC437CED-T1-GE3", "bias_volts": 3.3}, "need 4.5..5.5 V"),
    ({"inductor": "IHLP4040DZEKR36M01"}, "Use at least"),
    ({"rbot": "20k"}, "over 10k"),
    ({"pg_net": "+12V", "pg_rail": 12.0}, "absolute maximum"),
    ({"input_caps": ["GRM155R71H104KE14D"]}, "Input capacitance"),
])
def test_refusals(options: dict[str, object], message: str) -> None:
    with pytest.raises(DesignError, match=message):
        sic43x_gen.Buck(**options)          # type: ignore[arg-type]
