"""The ADS1299 front end: what is connected to what, and what is rejected."""
from typing import Any

import pytest
from helpers import ROOT  # noqa: F401  (sets the import paths)
from netlist import nets

from ads1299_gen import Ads1299
from kicad_blocks import DesignError
from kicad_blocks.sexpr import parse

BIPOLAR: dict[str, Any] = {"avdd": 2.5, "avdd_net": "+2V5", "avss": -2.5, "avss_net": "-2V5"}


def where(found: dict[str, set[str]], pin: int) -> str:
    """The net on a pin of U1, or '' if it has none."""
    return next((name for name, pins in found.items() if f"U1.{pin}" in pins), "")


def test_default_wiring() -> None:
    found = nets(Ads1299().schematic())
    for pin in (19, 21, 22, 54, 56, 59):
        assert where(found, pin) == "+5VA"
    for pin in (20, 23, 32, 53, 57, 58, 31, 33, 41, 49, 51):
        assert where(found, pin) == "GND"
    for i, pin in enumerate((16, 14, 12, 10, 8, 6, 4, 2)):     # IN1P..IN8P, the N pin follows
        assert where(found, pin) == f"EEG.P{i + 1}"
        assert where(found, pin - 1) == f"EEG.N{i + 1}"
    assert where(found, 17) == ""
    assert [where(found, p) for p in (28, 30, 55, 26)] == [f"U1_VCAP{i}" for i in range(1, 5)]
    assert where(found, 24) == "U1_VREFP" and where(found, 25) == "GND"
    assert where(found, 61) == "U1_BIASINV" and where(found, 63) == "U1_BIASOUT"
    assert [where(found, p) for p in (39, 40, 34, 43, 47)] == [
        "ADS.CS_N", "ADS.SCLK", "ADS.DIN", "ADS.DOUT", "ADS.DRDY_N"]
    assert where(found, 38) == "ADS_CTL.START" and where(found, 37) == ""


@pytest.mark.parametrize("mode,n_net,srb1", [("ref", "EEG.REF", ""), ("avdd", "+5VA", "EEG.REF")])
def test_tied_n_pins(mode: str, n_net: str, srb1: str) -> None:
    found = nets(Ads1299(n_pins=mode).schematic())
    assert [where(found, p) for p in (16, 2)] == ["EEG.P1", "EEG.P8"]
    assert all(where(found, p) == n_net for p in (15, 13, 11, 9, 7, 5, 3, 1))
    assert where(found, 17) == srb1


def test_bipolar_external() -> None:
    d = Ads1299(n_pins="ref", clock="external", reference="external", channels=6, **BIPOLAR)
    found = nets(d.schematic())
    assert [where(found, p) for p in (1, 2, 3, 4)] == ["+2V5"] * 4      # channels 7 and 8 unused
    assert where(found, 5) == "EEG.REF" and where(found, 16) == "EEG.P1"
    assert where(found, 20) == "-2V5" and where(found, 25) == "-2V5" and where(found, 33) == "GND"
    assert where(found, 24) == "VREF4V5" and where(found, 37) == "ADS_CLK" and where(found, 17) == ""
    pull = {p.split(".")[0] for p in found["U1_CLKSEL"] if p.startswith("R")}
    assert pull and pull <= {p.split(".")[0] for p in found["GND"]}


def test_two_chips_share_clock_and_start_but_not_the_bus() -> None:
    a = nets(Ads1299(clock="output", bus="ADS_A").schematic())
    b = nets(Ads1299(clock="external", bus="ADS_B").schematic())
    for net in ("ADS_CLK", "ADS_CTL.START"):
        assert net in a and net in b
    assert where(a, 40) == "ADS_A.SCLK" and where(b, 40) == "ADS_B.SCLK"


BAD: list[dict[str, Any]] = [
    {"avdd": 3.3}, {"dvdd": 5.0}, {"avss": -2.5}, {"channels": 9}, {"part": "ADS1299-4PAG", "channels": 6},
    {"n_pins": "gnd"}, {"clock": "crystal"}, {"avdd_caps": ["GRM155R71C104KA88D"]}, {"part": "ADS1298"}, {"vcap1": "GRM155R61C105KA12D"}]


@pytest.mark.parametrize("options", BAD)
def test_bad_designs_are_rejected(options: dict[str, Any]) -> None:
    with pytest.raises(DesignError):
        Ads1299(**options)


@pytest.mark.parametrize("design", [Ads1299(), Ads1299(n_pins="ref", channels=3, **BIPOLAR)])
def test_no_junction_in_the_middle_of_a_wire(design: Ads1299) -> None:
    """KiCad only connects where wires end."""
    items: Any = parse(design.schematic())
    wires = [[(float(p[1]), float(p[2])) for p in i[1][1:]] for i in items if i[0] == "wire"]
    for x, y in ((float(i[1][1]), float(i[1][2])) for i in items if i[0] == "junction"):
        for (ax, ay), (bx, by) in wires:
            inside = (ax == bx == x and min(ay, by) < y < max(ay, by)) or (
                ay == by == y and min(ax, bx) < x < max(ax, bx))
            assert not inside, (x, y)
