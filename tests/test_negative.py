"""The negative regulator templates: what is connected to what, the calculations, refused input."""
import dataclasses
from typing import Any

import pytest
from helpers import LINEAR, NEGATIVE
from netlist import nets

from kicad_blocks import DesignError
from kicad_negldo import NegativeLdo, neg_rail
from lm2991_gen import Lm2991
from tps723_gen import Tps723
from tps7a30_gen import Tps7a30
from tps7a33_gen import Tps7a33

TEMPLATES: dict[str, type[NegativeLdo]] = {"TPS7A3001DGN": Tps7a30, "TPS7A3301RGW": Tps7a33,
                                           "TPS72301DBV": Tps723, "LM2991S": Lm2991}
C10U = "GRM21BR61E106KA73L"


@pytest.mark.parametrize("name", TEMPLATES)
def test_the_committed_example_is_up_to_date(name: str) -> None:
    design = TEMPLATES[name]()
    example = LINEAR / name / f"{design.KEY}_regulator.kicad_sch"
    assert design.schematic(example.stem) == example.read_text(encoding="utf-8")


@pytest.mark.parametrize("folder", NEGATIVE, ids=lambda f: f.name)
def test_every_option_is_documented(folder: Any) -> None:
    docs = (folder / "README.md").read_text(encoding="utf-8")
    names = {f.name for f in dataclasses.fields(TEMPLATES[folder.name])} - {"input_caps", "output_caps"}
    flags = {f"--{n.replace('_', '-')}" for n in names | {"cin", "cout", "output", "paste", "gigalib"}}
    assert {flag for flag in flags if f"`{flag}`" not in docs} == set()


def test_tps7a30_connections() -> None:
    assert nets(Tps7a30().schematic()) == {
        "-5V": {"C125.1", "U5.8", "U5.5"}, "-3V3": {"U5.1", "R17.1", "C127.1", "C128.1"},
        "U5_FB_N3V3": {"U5.2", "R17.2", "R18.1", "C127.2"}, "U5_NR_N3V3": {"U5.6", "C126.1"},
        "GND": {"U5.4", "U5.9", "C125.2", "C126.2", "R18.2", "C128.2"}}


def test_tps7a33_stacks_its_double_pins() -> None:
    found = nets(Tps7a33().schematic())
    assert {"U5.15", "U5.16", "U5.13"} <= found["-15V"]
    assert {"U5.1", "U5.20"} <= found["-12V"]
    assert {"U5.7", "U5.21"} <= found["GND"]


def test_lm2991_tab_is_on_the_input_and_tantalum_plus_on_ground() -> None:
    found = nets(Lm2991().schematic())
    assert found["U5_FB_N12V"] == {"U5.1", "R17.2", "R18.1"}
    assert found["-15V"] == {"C125.2", "U5.3", "U5.6"}
    assert found["-12V"] == {"U5.5", "R17.1", "C126.2"}
    assert found["GND"] == {"U5.2", "U5.4", "C125.1", "R18.2", "C126.1"}


def test_tps723_connections() -> None:
    assert nets(Tps723().schematic()) == {
        "-5V": {"C125.1", "U5.2", "U5.3"}, "-3V3": {"U5.5", "R17.1", "C126.1"},
        "U5_FB_N3V3": {"U5.4", "R17.2", "R18.1"}, "GND": {"U5.1", "C125.2", "R18.2", "C126.2"}}


def test_a_signal_drives_enable() -> None:
    found = nets(Tps7a30(en_signal="NEG_EN").schematic())
    assert found["NEG_EN"] == {"U5.5"} and "U5.5" not in found["-5V"]


@pytest.mark.parametrize("design, rtop, volts", [(Tps7a30(), 18e3, 3.301), (Tps723(), 64.9e3, 3.324),
                                                 (Tps7a33(), 93.1e3, 12.114), (Lm2991(), 88.7e3, 11.943),
                                                 (Tps7a30(vin=-8, vout=-5), 32.4e3, 5.0)])
def test_divider(design: NegativeLdo, rtop: float, volts: float) -> None:
    assert design.fb.top.ohms == pytest.approx(rtop)
    assert design.LIMITS.vref * design.fb.gain == pytest.approx(volts, abs=2e-3)


def test_start_up_and_thermal_figures() -> None:
    assert "Start-up about 9 ms" in Tps7a30().summary()
    assert "Start-up about 120 ms" in Tps7a33().summary()
    assert "IC loss 1.88 W at 0.5 A, Tj 88 C" in Tps7a33().summary()


@pytest.mark.parametrize("name, theta", [("TPS7A3001DGN", "63.4"), ("LM2991S", "27.8")])
def test_the_drawing_notes_the_dissipation(name: str, theta: str) -> None:
    text = TEMPLATES[name](vin=-15, vout=-12, iout=0.1).schematic()
    assert "P = (Vin - Vout) x Iout = (15 V - 12 V) x 0.1 A = 0.30 W" in text
    assert f"dT = P x theta JA = 0.30 W x {theta} C/W" in text


def test_rail_names() -> None:
    assert [neg_rail(v) for v in (-3.3, -5, -12, -1.2)] == ["-3V3", "-5V", "-12V", "-1V2"]


@pytest.mark.parametrize("template, options, message", [
    (Tps7a30, {"vout": 3.3}, "must both be negative"),
    (Tps7a30, {"vin": -3.6}, "Headroom is 0.12 V"),
    (Tps7a30, {"iout": 0.3}, "rated for 0.2 A"),
    (Tps7a30, {"vin": -40, "vout": -5}, "the part needs -3..-35 V"),
    (Tps723, {"vin": -12}, "the part needs -2.7..-10 V"),
    (Tps723, {"rbot": "150k"}, "at most 118.6k"),
    (Tps7a33, {"iout": 1.0}, "Tj reaches"),
    (Tps7a33, {"input_caps": [C10U], "output_caps": ["GRM188R61C105KA12D"]}, "Output capacitance is 1 uF"),
    (Lm2991, {"output_caps": [C10U]}, "need ESR to be stable"),
    (Lm2991, {"nr_cap": "GRM155R71C104KA88D"}, "no use for a NR capacitor"),
    (Tps7a30, {"vout_net": "-5V"}, "need different names")])
def test_wrong_input_is_refused(template: type[NegativeLdo], options: dict[str, Any], message: str) -> None:
    with pytest.raises(DesignError, match=message):
        template(**options)
