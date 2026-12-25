"""The inverting AP63356: its formulas, its wiring and what it refuses."""
import dataclasses

import pytest
from helpers import AP63356_INV

import ap63356_inv_gen
from kicad_blocks import DesignError


def test_the_committed_example_is_up_to_date() -> None:
    example = AP63356_INV / "ap63356_inv_supply.kicad_sch"
    assert ap63356_inv_gen.Inverter().schematic(example.stem) == example.read_text(encoding="utf-8")


def test_every_option_is_documented() -> None:
    docs = (AP63356_INV / "README.md").read_text(encoding="utf-8")
    names = {f.name for f in dataclasses.fields(ap63356_inv_gen.Inverter)} - {"input_caps", "output_caps"}
    flags = {f"--{n.replace('_', '-')}" for n in names | {"cin", "cout", "output", "paste", "gigalib"}}
    assert {flag for flag in flags if f"`{flag}`" not in docs} == set()


@pytest.mark.parametrize("vin, duty, on_time, average, ripple, peak", [
    (11.4, 0.305, 678e-9, 0.144, 0.77, 0.53), (16, 0.238, 529e-9, 0.131, 0.85, 0.55),
    (21, 0.192, 427e-9, 0.124, 0.90, 0.57)])
def test_formulas(vin: float, duty: float, on_time: float, average: float, ripple: float, peak: float) -> None:
    d = ap63356_inv_gen.Inverter()
    assert d.duty(vin) == pytest.approx(duty, abs=5e-4)
    assert d.duty(vin) / 450e3 == pytest.approx(on_time, abs=1e-9)
    assert d.coil_average(vin) == pytest.approx(average, abs=6e-4)
    assert d.coil_ripple(vin) == pytest.approx(ripple, abs=6e-3)
    assert d.coil_average(vin) + d.coil_ripple(vin) / 2 == pytest.approx(peak, abs=6e-3)


def test_peak_is_taken_at_the_lowest_frequency() -> None:
    d = ap63356_inv_gen.Inverter()
    peak = d.coil_average(d.vhi) + d.coil_ripple(d.vhi) * 450 / 400 / 0.8 / 2       # 400 kHz, 20 % less inductance
    assert any(f"peak {peak:.2f} A" in line for line in d.report)


def test_uvlo_off_threshold_allows_for_the_negative_rail() -> None:
    d = ap63356_inv_gen.Inverter(vin_on=10, vin_off=4)
    assert d.en is not None
    on = 1.18 + d.en.top.ohms * (1.18 / d.en.bottom.ohms - 1.5e-6)
    off = 1.08 + d.en.top.ohms * (1.08 / d.en.bottom.ohms - 5.5e-6) - 5        # NEG is at -5 V by then
    assert on == pytest.approx(10, abs=0.5)
    assert off == pytest.approx(4, abs=0.5)


@pytest.mark.parametrize("options, message", [
    ({"vout": 5.0}, "must be negative"),
    ({"vin": 24.0, "vin_tol": 0.2}, "VIN \\+ \\|VOUT\\|"),
    ({"vin": 4.0, "vin_tol": 0.1}, "sees VIN alone"),
    ({"vin": 26.0, "vin_tol": 0.0, "vout": -1.0}, "below the 120 ns minimum"),
    ({"iout": 3.0}, "current limit"),
    ({"input_caps": ["GRM155R71H104KE14D"]}, "at least 10 uF"),
    ({"vin_on": 10.0, "vin_off": 8.0}, "below"),
])
def test_refusals(options: dict[str, object], message: str) -> None:
    with pytest.raises(DesignError, match=message):
        ap63356_inv_gen.Inverter(**options)         # type: ignore[arg-type]


def test_no_clamp_warns() -> None:
    assert any("No clamp" in w for w in ap63356_inv_gen.Inverter(clamp="none").warnings)
