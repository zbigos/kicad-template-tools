"""The ADS1299 with its two mux boards: what the five sheets connect, and that copies of them stay apart."""
from pathlib import Path
from typing import Any

import pytest
from helpers import ROOT  # noqa: F401  (sets the import paths)
from netlist import nets

from eegadc_gen import EegAdc
from kicad_blocks import DesignError
from kicad_blocks.sexpr import parse


def of(items: Any, kind: str) -> list[Any]:
    return [i for i in items if isinstance(i, list) and i[0] == kind]


@pytest.fixture(scope="module")
def sheets() -> dict[str, str]:
    return EegAdc().files("adc", "adc")


def test_the_halves_make_a_whole_chip(sheets: dict[str, str]) -> None:
    a, b = nets(sheets["adc_analog.kicad_sch"]), nets(sheets["adc_digital.kicad_sch"])
    one, two = ({p for pins in found.values() for p in pins if p.startswith("U1.")} for found in (a, b))
    assert not one & two and one | two == {f"U1.{p}" for p in range(1, 65)} - {"U1.17", "U1.18", "U1.27", "U1.29", "U1.64"}    # SRB1, SRB2, not connected
    assert {f"U1.{p}" for p in (19, 21, 22, 54, 56, 59)} <= a["+2V5_ADC"] and {f"U1.{p}" for p in (20, 23, 32, 53, 57, 58)} <= a["-2V5_ADC"]
    assert {"U1.48", "U1.50"} <= b["+3V3_ADC"]
    assert a["EEG_REF"] == {f"U1.{p}" for p in range(1, 16, 2)}
    assert [a[f"EEG_{n}"] for n in ("BIASIN", "BIASINV", "BIASREF", "BIASOUT")] == [{"U1.62"}, {"U1.61"}, {"U1.60"}, {"U1.63"}]
    for found, rails in ((a, ("+2V5", "-2V5")), (b, ("+3V3",))):
        for rail in rails:                                      # nothing but the filter is in front of the filter
            assert {p[0] for p in found[rail]} == {"C", "L"} and len(found[rail]) == 2


def test_each_box_has_the_labels_of_its_sheet(sheets: dict[str, str]) -> None:
    """KiCad joins buses between sheets only by equal names."""
    top: Any = parse(sheets["adc.kicad_sch"])
    assert len(of(top, "sheet")) == 4
    for box in of(top, "sheet"):
        file = next(str(p[2]) for p in of(box, "property") if p[1] == "Sheetfile")
        inside = {str(i[1]) for i in of(parse(sheets[file]), "hierarchical_label")}
        assert {str(p[1]) for p in of(box, "pin")} == inside
    outside = {str(i[1]) for i in of(top, "hierarchical_label")}
    pins = [str(p[1]) for box in of(top, "sheet") for p in of(box, "pin")]
    assert {n for n in pins if pins.count(n) == 2} == {"EEG{P[1..4]}", "EEG{P[5..8]}"}      # from the muxes to the chip
    assert outside == {n for n in pins if pins.count(n) == 1}


def test_the_boxes_are_wired(sheets: dict[str, str]) -> None:
    """The two EEG buses lead from a pin to the one of the same name."""
    top: Any = parse(sheets["adc.kicad_sch"])
    ends = [[tuple(map(float, p[1:3])) for p in b[1][1:]] for b in of(top, "bus")]
    for name in ("EEG{P[1..4]}", "EEG{P[5..8]}"):
        start, goal = (tuple(map(float, of(p, "at")[0][1:3])) for box in of(top, "sheet") for p in of(box, "pin") if p[1] == name)
        seen = {start}
        while more := {q for e in ends for q in e if seen & set(e)} - seen:
            seen |= more
        assert goal in seen and len(seen) <= 6


def test_copies_stay_apart(sheets: dict[str, str]) -> None:
    """The sheet is made to be used several times: only the supplies are global."""
    power: dict[str, str] = {}
    for text in sheets.values():
        items: Any = parse(text)
        assert not of(items, "global_label")
        power |= {str(s[1]).split(":")[1]: str(of(s, "power")[0][1]) for s in of(items, "lib_symbols")[0][1:] if of(s, "power")}
    assert {n for n, kind in power.items() if kind == "global"} == {"GND", "+2V5", "-2V5", "+3V3"}
    assert {n for n, kind in power.items() if kind == "local"} == {
        "+2V5_ADC", "-2V5_ADC", "+3V3_ADC", "+2V5_CH1_4", "-2V5_CH1_4", "+2V5_CH5_8", "-2V5_CH5_8"}


def test_designators_are_unique(sheets: dict[str, str]) -> None:
    refs = [str(p[2]) for text in sheets.values() for s in of(parse(text), "symbol") for p in of(s, "property") if p[1] == "Reference"]
    assert sorted(r for r in refs if refs.count(r) > 1) == ["U1", "U1"]         # its two halves


@pytest.mark.parametrize("options", [{}, {"vdd_caps": ["GRM188R61E106KA73D", "GRM155R61C105KA12D", "GRM155R71C104KA88D"]}, {"ref_u": 101, "ref_c": 201}])
def test_all_sheets_are_a4(options: dict[str, Any]) -> None:
    assert all('(paper "A4")' in text for text in EegAdc(**options).files("adc", "adc").values())


def test_write_makes_all_files(tmp_path: Path) -> None:
    EegAdc().write(tmp_path / "front.kicad_sch")
    assert {p.name for p in tmp_path.iterdir()} == {f"front{n}.kicad_sch" for n in ("", "_mux_1_4", "_mux_5_8", "_analog", "_digital")}


@pytest.mark.parametrize("options", [{"control": "EEG"}, {"clk_net": "A B"}, {"dvdd": 5.0}, {"dvdd": 1.5}, {"avdd_caps": ["GRM155R71C104KA88D"]},
                                     {"tvs": "PESD5V0S2BT"}, {"vdd_caps": []}, {"stages": ["L=IHLP1008ABEZ2R2M5A C=GRM21BR61E226ME44L"]}])
def test_bad_designs_are_rejected(options: dict[str, Any]) -> None:
    with pytest.raises(DesignError):
        EegAdc(**options)
