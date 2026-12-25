"""What the SiC46x and SiC466 generators accept, pick, refuse and draw."""
import dataclasses

import pytest
from helpers import SIC46X, SIC466

import sic46x_gen
import sic466_gen
from kicad_blocks import DesignError
from sic46x_loop import Stage

BOTH = [(sic46x_gen.Buck, SIC46X, "sic46x"), (sic466_gen.Buck, SIC466, "sic466")]


@pytest.mark.parametrize("cls, folder, key", BOTH)
def test_the_committed_example_is_up_to_date(cls: type, folder: object, key: str) -> None:
    example = SIC46X.parent / folder / f"{key}_buck.kicad_sch"      # type: ignore[operator]
    assert cls().schematic(example.stem) == example.read_text(encoding="utf-8")


@pytest.mark.parametrize("cls, folder, key", BOTH)
def test_every_option_is_documented(cls: type, folder: object, key: str) -> None:
    docs = (SIC46X.parent / folder / "README.md").read_text(encoding="utf-8")     # type: ignore[operator]
    names = {f.name for f in dataclasses.fields(cls)} - {"input_caps", "output_caps"}
    flags = {f"--{n.replace('_', '-')}" for n in names | {"cin", "cout", "output", "paste", "gigalib"}}
    assert {flag for flag in flags if f"`{flag}`" not in docs} == set()


def test_defaults() -> None:
    buck = sic46x_gen.Buck()
    assert (buck.fb.top.ohms, buck.fb.bottom.ohms) == (52.3e3, 10e3)
    assert (buck.r_fsw.ohms, buck.r_mode.ohms, buck.r_boot.ohms) == (52.3e3, 301e3, 3.3)
    inside = sic466_gen.Buck()
    assert inside.percent == 75 and not inside.warnings


def test_ultrasonic_ties_the_pin_to_vdd() -> None:
    assert sic46x_gen.Buck(mode="ultrasonic").schematic().count('"U1_VDD_5V"') == 2
    assert sic46x_gen.Buck().schematic().count('"U1_VDD_5V"') == 1


@pytest.mark.parametrize("percent, labels", [(50, 0), (75, 0), (100, 2)])
def test_ilimit_strap(percent: int, labels: int) -> None:
    text = sic466_gen.Buck(ilimit=percent, iout=3, inductor="IHLP5050EZEK8R2M01").schematic()
    assert text.count('"U1_VDD_5V"') == max(labels, 1)


@pytest.mark.parametrize("cls, options, message", [
    (sic46x_gen.Buck, {"mpn": "SiC467ED-T1-GE3"}, "use one of SiC448"),
    (sic46x_gen.Buck, {"iout": 7.0}, "delivers at most 6 A"),
    (sic46x_gen.Buck, {"vin": 60.0}, "the part needs"),
    (sic46x_gen.Buck, {"ocp": 4.0}, "Current limit"),
    (sic46x_gen.Buck, {"rx": "100k"}, "Injected ripple"),
    (sic46x_gen.Buck, {"fsw": 3000}, "outside 100..2000"),
    (sic46x_gen.Buck, {"pg_net": "+12V", "pg_rail": 12.0}, "absolute maximum"),
    (sic466_gen.Buck, {"mpn": "SiC462ED-T1-GE3"}, "use one of SiC466"),
    (sic466_gen.Buck, {"fsw": 150}, "below 200"),
    (sic466_gen.Buck, {"vin": 48.0, "vout": 24.0}, "outside the SiC466 range"),
    (sic466_gen.Buck, {"ilimit": 50}, "Current limit"),
    (sic466_gen.Buck, {"inductor": "IHLP4040DZEKR36M01"}, "Use at least"),
])
def test_refusals(cls: type, options: dict[str, object], message: str) -> None:
    with pytest.raises(DesignError, match=message):
        cls(**options)


def test_the_loop_model_gives_about_what_vishays_example_has() -> None:
    """65124 and 77185, the typical application: 5 V, 4.7 uH, 2 x 64 uF, 500 kHz, built with 232k and 470 pF."""
    stage = Stage(5.0, 500e3, 4.7e-6, 128e-6, 8660, 1.8e-9, 2.2e-9, 0.16)
    r_comp = stage.r_comp(50e3, 24.0, 5.0 / 6.0)
    assert r_comp == pytest.approx(232e3, rel=0.1)
    assert stage.c_comp(232e3) == pytest.approx(470e-12, rel=0.15)
    crossover, margin = stage.margin(24.0, 5.0 / 6.0, 232e3, 470e-12)
    assert 40e3 < crossover < 50e3 and margin > 60


def test_compensation_is_calculated_unless_given() -> None:
    buck = sic46x_gen.Buck()
    assert buck.margin > 60 and not buck.warnings
    assert sic46x_gen.Buck(crossover=80).r_comp.ohms > buck.r_comp.ohms
    given = sic46x_gen.Buck(rcomp="232k", ccomp="GCM1555C2A471JE02D")
    assert (given.r_comp.ohms, round(given.c_comp.farads * 1e12)) == (232000, 470)
    with pytest.raises(DesignError, match="Crossover"):
        sic46x_gen.Buck(crossover=150)
