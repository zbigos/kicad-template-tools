"""The SN74LVC244A buffer, and the mux board that uses it."""
from typing import Any

import pytest
from helpers import LVC244  # noqa: F401  (sets the import paths)
from netlist import nets

from ads1299_gen import Ads1299
from kicad_blocks import DesignError
from lvc244_gen import OctalBuffer
from splitmux_gen import SplitMux

# Datasheet table 4-1: inputs and outputs in the order 1A1 to 1A4, 2A1 to 2A4
LEADED = (2, 4, 6, 8, 11, 13, 15, 17), (18, 16, 14, 12, 9, 7, 5, 3), (1, 19), 20, 10
RWP = (1, 3, 5, 7, 10, 12, 14, 16), (17, 15, 13, 11, 8, 6, 4, 2), (20, 18), 19, 9
MUX_IN = (2, 3, 4, 5, 11, 10, 9, 8)


def where(found: dict[str, set[str]], pin: str) -> str:
    return next((name for name, pins in found.items() if pin in pins), "")


@pytest.mark.parametrize("part, table", [("SN74LVC244APWR", LEADED), ("SN74LVC244ARKSR", LEADED), ("SN74LVC244ARWPR", RWP)])
def test_buffer(part: str, table: tuple[Any, ...]) -> None:
    found = nets(OctalBuffer(part=part).schematic())
    ins, outs, enables, vcc, gnd = table
    for i, (a, y) in enumerate(zip(ins, outs)):
        assert where(found, f"U1.{a}") == f"IO_3V3.D{i}" and where(found, f"U1.{y}") == f"IO_2V5.D{i}"
        assert len(found[f"IO_3V3.D{i}"]) == 2                  # with its pull-down
    assert {where(found, f"U1.{p}") for p in (*enables, gnd)} == {"GND"} and where(found, f"U1.{vcc}") == "+2V5"


def test_spare_inputs_do_not_float() -> None:
    found = nets(OctalBuffer(signals=["A", "-", "B"], oe_signal="OFF", pull="none").schematic())
    assert [where(found, f"U1.{p}") for p in LEADED[0]] == ["IO_3V3.A", "GND", "IO_3V3.B"] + ["GND"] * 5
    assert [where(found, f"U1.{p}") for p in (1, 19)] == ["OFF", "OFF"] and where(found, "U1.16") == ""


@pytest.mark.parametrize("options", [{"vcc": 5.0}, {"vin": 1.5}, {"vin": 6.0}, {"signals": []}, {"signals": ["A", "A"]}, {"signals": ["A B"]},
                                     {"signals": [f"S{i}" for i in range(9)]}, {"out_bus": "IO_3V3"}, {"caps": []}, {"part": "TMUX1109RSVR"}])
def test_bad_buffers_are_rejected(options: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        OctalBuffer(**options)


def test_board() -> None:
    """Every control line goes through the buffer, every input through its filter, both rails through theirs."""
    found = nets(SplitMux().schematic())
    for i, (a, y) in enumerate(zip(LEADED[0], LEADED[1])):
        if i % 4 == 3:
            assert where(found, f"U1.{a}") == "GND" and where(found, f"U1.{y}") == ""
            continue
        signal = f"MUX{i // 4 + 1}_{('A0', 'A1', 'EN')[i % 4]}"
        assert where(found, f"U1.{a}") == f"CTRL_3V3.{signal}"
        assert found[f"U1_{signal}_2V5"] == {f"U1.{y}", f"U{i // 4 + 2}.{(15, 14, 16)[i % 4]}"}
    for i in range(16):
        u, k = i // 8 + 2, i % 8
        assert len(found[f"EEG_IN.CH{i // 4 + 1}_{i % 4 + 1}"]) == 2 and f"U{u}.{MUX_IN[k]}" in found[f"U{u}_S{k % 4 + 1}{'AB'[k // 4]}"]
    assert [where(found, p) for p in ("U2.6", "U2.7", "U3.6", "U3.7")] == ["EEG.P1", "EEG.P2", "EEG.P3", "EEG.P4"]
    for u in (2, 3):
        assert [where(found, f"U{u}.{p}") for p in (12, 1, 13)] == ["+2V5_CH1_4", "-2V5_CH1_4", "GND"]
    assert where(found, "U1.20") == "+2V5"                      # in front of the filter
    for rail in ("+2V5", "-2V5"):
        assert not any(p.startswith(("U2", "U3")) for p in found[rail]) and any(p.startswith("L") for p in found[rail])


@pytest.mark.parametrize("options", [{}, {"vdd_caps": ["GRM188R61E106KA73D", "GRM155R61C105KA12D", "GRM155R71C104KA88D"]},
                                     {"first_channel": 5, "ref_u": 4, "ref_d": 17, "ref_r": 40, "ref_c": 60, "ref_l": 5}])
def test_board_fits_a4(options: dict[str, Any]) -> None:
    assert '(paper "A4")' in SplitMux(**options).schematic()


def test_two_boards_fill_an_adc() -> None:
    second: dict[str, Any] = {"first_channel": 5, "ref_u": 4, "ref_d": 17, "ref_r": 40, "ref_c": 60, "ref_l": 5}
    a, b = nets(SplitMux().schematic()), nets(SplitMux(**second).schematic())
    adc = nets(Ads1299(n_pins="ref", avdd=2.5, avdd_net="+2V5", avss=-2.5, avss_net="-2V5").schematic())
    assert {n for n in (*a, *b) if n.startswith("EEG.")} == {n for n in adc if n.startswith("EEG.P")}
    assert set(a) & set(b) == {"+2V5", "-2V5", "GND"}           # nothing else is joined
    assert not {p for pins in a.values() for p in pins} & {p for pins in b.values() for p in pins}


def test_capacitors_at_the_muxes() -> None:
    """Their number and size are free, and the damping of the filters is checked with them."""
    ten, n100 = "GRM188R61E106KA73D", "GRM155R71C104KA88D"
    d = SplitMux(vdd_caps=[ten, n100, n100], vss_caps=[n100])
    found = nets(d.schematic())
    caps = {rail: sum(p.startswith("C") for p in found[rail]) for rail in ("+2V5_CH1_4", "-2V5_CH1_4")}
    assert caps["+2V5_CH1_4"] - caps["-2V5_CH1_4"] == 4
    assert d.filters[0].damping_factor != d.filters[1].damping_factor


BAD: list[dict[str, Any]] = [
    {"first_channel": 6}, {"logic": 1.5}, {"pos_out": "+2V5"}, {"neg_out": "GND"}, {"control": "EEG"}, {"tvs": "PESD5V0S2BT"},
    {"vdd_caps": []}, {"stages": ["L=IHLP1008ABEZ2R2M5A C=GRM21BR61E226ME44L"]}]


@pytest.mark.parametrize("options", BAD)
def test_bad_boards_are_rejected(options: dict[str, Any]) -> None:
    with pytest.raises(DesignError):
        SplitMux(**options)
