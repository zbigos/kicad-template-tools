"""The clock templates: crystals, CMOS and differential oscillators."""
import dataclasses
import re
from pathlib import Path
from typing import Any

import pytest
from helpers import CLEARCLOCK, CMOS, CRYSTAL

from abm_gen import Crystal
from clearclock_gen import DiffClock
from cmos_gen import Clock
from diffconv_gen import DiffConverter
from kicad_blocks import Block, DesignError, main
from kicad_blocks.parts import gigalib

LVPECL, HCSL, LVDS_1V8 = "AX3PAF1-156.2500T", "AX3HAF1-100.0000T", "AX5DCF1-156.2500"
EXAMPLES: dict[Path, Block] = {
    CRYSTAL / "abm_crystal.kicad_sch": Crystal(), CMOS / "cmos_oscillator.kicad_sch": Clock(),
    CLEARCLOCK / "clearclock_lvds.kicad_sch": DiffClock(),
    CLEARCLOCK / "clearclock_lvpecl.kicad_sch": DiffClock(mpn=LVPECL),
    CLEARCLOCK / "clearclock_hcsl.kicad_sch": DiffClock(mpn=HCSL),
    CLEARCLOCK / "clearclock_lvds_ac.kicad_sch": DiffClock(mpn=LVDS_1V8, bias_net="+1V3", bias_volts=1.3),
    CLEARCLOCK / "clearclock_lvpecl_ac.kicad_sch": DiffClock(mpn=LVPECL, coupling="ac", receiver="complete")}


def nets(block: Block) -> set[str]:
    return set(re.findall(r'\((?:global_|hierarchical_)?label "([^"]+)"', block.schematic()))


def resistors(block: Block) -> list[str]:
    """What is written next to them, in the order of their designators."""
    found = re.findall(r'"Reference" "R(\d+)".*?"Spec" "([^"]+)"', block.schematic(), re.S)
    return [value for _, value in sorted(found, key=lambda f: int(f[0]))]


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.stem)
def test_the_committed_examples_are_up_to_date(path: Path) -> None:
    assert EXAMPLES[path].schematic(path.stem) == path.read_text(encoding="utf-8")


@pytest.mark.parametrize("cls, folder", [(Crystal, CRYSTAL), (Clock, CMOS), (DiffClock, CLEARCLOCK)])
def test_every_option_is_documented(cls: type[Any], folder: Path) -> None:
    docs = (folder / "README.md").read_text(encoding="utf-8")
    names = {f.name for f in dataclasses.fields(cls)} - {"input_caps"}
    flags = {f"--{n.replace('_', '-')}" for n in names | {"output", "paste", "gigalib"}}
    assert {flag for flag in flags if f"`{flag}`" not in docs} == set()


def test_every_part_in_gigalib_has_a_circuit() -> None:
    """All of them, without any other option. An overtone crystal and 1.8 V LVDS give a warning."""
    done = {"crystal": 0, "oscillator": 0}
    for folder in ("crystals", "oscillators"):
        for library in (gigalib().root / "parts" / folder).glob("*/symbols/*.kicad_sym"):
            for mpn in re.findall(r'\n\t\(symbol "([^"]+)"\n\t\t\(extends', library.read_text(encoding="utf-8")):
                row = gigalib().db.get(mpn)
                assert row
                cls = Crystal if folder == "crystals" else Clock if row["fields"]["Output"] == "CMOS" else DiffClock
                cls(mpn=mpn).schematic()
                done[row["category"]] += 1
    assert done["crystal"] > 200 and done["oscillator"] > 600


# ---------------------------------------------------------------- crystal
@pytest.mark.parametrize("mpn, stray, picked", [("ABM8-272-T3", 3, 15), ("ABM8-12.000MHZ-B2-T", 3, 30),
                                                ("ABM8-12.000MHZ-B2-T", 5, 27)])
def test_load_capacitors_are_picked(mpn: str, stray: float, picked: float) -> None:
    d = Crystal(mpn=mpn, c_stray=stray)
    assert (d.cap1.farads, d.cap2.farads) == pytest.approx((picked * 1e-12, picked * 1e-12))
    assert abs(d.load / d.cl - 1) <= 0.0501


def test_crystal_resistors_are_options() -> None:
    assert resistors(Crystal()) == ["0R", "1M"]
    assert resistors(Crystal(rs="auto", rf="470k")) == ["820R", "470k"]
    assert resistors(Crystal(rs="none", rf="none")) == []
    assert nets(Crystal(ref_y=3)) == {"XIN_12M", "XOUT_12M", "Y3_DRIVE"}


def test_gain_margin() -> None:
    assert "Gain margin is 10.4" in Crystal(gm=2).summary()             # 4 x 50 ohm x (2 pi 12 MHz x 13 pF)^2
    assert "below the 5 that" in Crystal(gm=0.5).warnings[0]
    with pytest.raises(DesignError, match="will not start"):
        Crystal(gm=2, rs="1k")


# ---------------------------------------------------------------- oscillators
def test_enable_is_wired_or_driven() -> None:
    assert "wired to +3V3: always on" in Clock().summary()
    assert "wired to GND: always on" in DiffClock(mpn="AX7DAF2-322.265625T").summary()
    d = Clock(en_signal="CLK_EN", ref_x=4)
    assert nets(d) == {"CLK_EN", "X4_OUT", "CLK_25M"}


@pytest.mark.parametrize("options, values", [
    ({}, ["100R"]), ({"receiver": "complete"}, []),
    ({"mpn": LVPECL}, ["127R", "82.5R"] * 2), ({"mpn": "AX3PBF1-125.0000"}, ["249R", "61.9R"] * 2),
    ({"mpn": LVPECL, "bias_net": "VTT", "bias_volts": 1.3}, ["49.9R"] * 2),
    ({"mpn": LVPECL, "coupling": "ac"}, ["150R"] * 2 + ["100R"]),
    ({"mpn": "AX3PBF1-125.0000", "coupling": "ac", "receiver": "complete"}, ["84.5R"] * 2),
    ({"mpn": HCSL}, ["33R"] * 2 + ["49.9R"] * 2), ({"mpn": HCSL, "r_series": "none"}, ["49.9R"] * 2),
    ({"mpn": LVDS_1V8, "bias_net": "+1V3", "bias_volts": 1.3}, ["49.9R"] * 2)])
def test_termination(options: dict[str, Any], values: list[str]) -> None:
    assert resistors(DiffClock(**options)) == values


def test_an_open_oscillator_feeds_a_converter() -> None:
    """The nets between the two blocks have the same names."""
    osc = DiffClock(mpn=LVPECL, coupling="open", out_net="OSC")
    conv = DiffConverter(source="lvpecl", sink="hcsl", in_net="OSC", ref_r=10)
    assert resistors(osc) == [] and "--source lvpecl --in-net OSC" in osc.summary()
    assert nets(osc) == {"OSC_P", "OSC_N"} and nets(osc) < nets(conv)


def test_net_names_follow_the_coupling() -> None:
    assert nets(DiffClock(mpn=HCSL)) == {f"{n}_{s}" for n in ("X1_OUT", "CLK_100M") for s in "PN"}
    assert nets(DiffClock(mpn=HCSL, coupling="ac")) == {f"{n}_{s}" for n in ("X1_OUT", "X1_LINE", "CLK_100M") for s in "PN"}
    assert "netclass_flag" not in DiffClock(net_class="none").schematic()


@pytest.mark.parametrize("cls, options, message", [
    (Crystal, {"c1": "33pF", "c2": "33pF"}, r"with 19.5 pF, wanted 10 pF .* Use about 14 pF each"),
    (Crystal, {"c_stray": 12}, "must be between 0 and"),
    (Crystal, {"rf": "10k"}, "outside the sane"),
    (Crystal, {"xin_net": "A", "xout_net": "A"}, "would be shorted"),
    (Clock, {"mpn": "AX3DAF1-156.2500T"}, "has a LVDS output"),
    (Clock, {"vdd": 2.5}, "needs 3.135..3.465 V"),
    (Clock, {"en_signal": "CLK_25M"}, "would be shorted"),
    (Clock, {"input_caps": ["GRM1555C1H150JA01D"]}, "bypass capacitor of 10 nF"),
    (DiffClock, {"mpn": "ASE-25.000MHZ-L-C-T"}, "has a CMOS output"),
    (DiffClock, {"mpn": LVDS_1V8, "coupling": "dc"}, "asks for AC coupling"),
    (DiffClock, {"mpn": HCSL, "bias_net": "+1V2", "bias_volts": 1.2}, "load it twice"),
    (DiffClock, {"mpn": LVPECL, "receiver": "complete"}, "needs its resistors to GND"),
    (DiffClock, {"mpn": LVPECL, "bias_net": "VTT", "bias_volts": 1.8}, "ends at VDD - 2 V = 1.30 V"),
    (DiffClock, {"bias_net": "+1V2"}, "bias_net and bias_volts together"),
    (DiffClock, {"coupling": "none"}, "use dc, ac or open")])
def test_wrong_input_is_refused(cls: type[Any], options: dict[str, Any], message: str) -> None:
    with pytest.raises(DesignError, match=message):
        cls(**options)


def test_command_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "c.kicad_sch"
    main(DiffClock, ["--mpn", HCSL, "--coupling", "ac", "--out-net", "PCIE_REFCLK", "-o", str(out)])
    assert "PCIE_REFCLK_P" in capsys.readouterr().out
    assert '"PCIE_REFCLK_N"' in out.read_text(encoding="utf-8")
