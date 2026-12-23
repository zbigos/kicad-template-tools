"""What the generators accept, pick, refuse and draw. Needs gigalib (see README.md)."""
import dataclasses
import re
from pathlib import Path

import pytest
from helpers import AP61300, MAX20408

import ap61300_gen
import max20408_gen
from kicad_blocks import DesignError, main
from kicad_buck import Converter

C22U, C100N = "GRM21BR61A226ME44L", "GRM155R71C104KA88D"
CONVERTERS: list[type[Converter]] = [ap61300_gen.Buck, max20408_gen.Buck]


@pytest.mark.parametrize("make, example", [(ap61300_gen.Buck, AP61300 / "ap61300_buck.kicad_sch"),
                                           (max20408_gen.Buck, MAX20408 / "max20408_buck.kicad_sch")])
def test_the_committed_examples_are_up_to_date(make: type[Converter], example: Path) -> None:
    assert make().schematic(example.stem) == example.read_text(encoding="utf-8")


@pytest.mark.parametrize("make", CONVERTERS)
def test_every_option_is_documented(make: type[Converter]) -> None:
    folder = AP61300 if make is ap61300_gen.Buck else MAX20408
    docs = (folder / "README.md").read_text(encoding="utf-8")
    assert dataclasses.is_dataclass(make)
    names = {f.name for f in dataclasses.fields(make)} - {"input_caps", "output_caps"}
    flags = {f"--{n.replace('_', '-')}" for n in names | {"cin", "cout", "output", "paste", "gigalib"}}
    assert {flag for flag in flags if f"`{flag}`" not in docs} == set()


@pytest.mark.parametrize("rtop, rbot", [(None, None), ("453k", None), (None, "100k"),
                                        ("ERJ2RKF4533X", 100e3)])
def test_divider_is_completed(rtop: str | None, rbot: str | float | None) -> None:
    fb = ap61300_gen.Buck(rtop=rtop, rbot=rbot).fb
    assert (fb.top.mpn, fb.bottom.mpn) == ("ERJ2RKF4533X", "ERJ2RKF1003X")


def test_wrong_divider_is_refused() -> None:
    with pytest.raises(DesignError, match="gives 2.865 V, wanted 3.300 V"):
        ap61300_gen.Buck(rtop="453k", rbot="120k")


def test_all_problems_are_reported_at_once() -> None:
    with pytest.raises(DesignError) as e:
        max20408_gen.Buck(vin=12)
    assert len(e.value.problems) == 4       # on-time, two capacitor ratings, PGOOD


def test_unknown_part_names_close_ones() -> None:
    with pytest.raises(ValueError, match="IHLP2020BZERR22M01 is not in gigalib.*IHLP2020BZEKR22M01"):
        max20408_gen.Buck(inductor="IHLP2020BZERR22M01")


def test_capacitor_count_follows_the_list() -> None:
    text = ap61300_gen.Buck(input_caps=[C22U] * 2 + [C100N], output_caps=[C22U] * 4).schematic()
    assert len(re.findall(r'\(reference "C\d+"\)', text)) == 7


@pytest.mark.parametrize("kind, item", [("local", "label"), ("hierarchical", "hierarchical_label"),
                                        ("global", "global_label")])
def test_enable_from_a_net(kind: str, item: str) -> None:
    text = ap61300_gen.Buck(en_signal="PG_1V0", en_signal_type=kind).schematic()
    assert f'({item} "PG_1V0"' in text
    assert '"+1V35"' not in text and "R42" not in text
    assert "U12 on at PG_1V0 > 0.91 V" in text


def test_enable_signal_excludes_the_divider() -> None:
    with pytest.raises(DesignError, match="replaces the enable divider"):
        ap61300_gen.Buck(en_signal="PG_1V0", en_rbot="10k")
    with pytest.raises(DesignError, match="use local, hierarchical, global"):
        ap61300_gen.Buck(en_signal="PG_1V0", en_signal_type="sheet")


def test_note_follows_the_values() -> None:
    text = ap61300_gen.Buck(vout=1.8, en_rail=3.3, ref_u=5).schematic()
    assert r'EN_1V8 = +3V3 x 10/32.6: \nU5 on at +3V3 > 2.97 V (90 %)' in text


def test_small_nets_carry_the_designator() -> None:
    text = max20408_gen.Buck(vout=1.8, iout=6, ref_u=21).schematic()
    assert {"U21_SW_1V8", "U21_FB_1V8", "U21_BST_1V8", "U21_BIAS_1V8", "EN_1V8", "PG_1V8"} == set(re.findall(r'\(label "([^"]+)"', text))


def test_command_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out, fragment = tmp_path / "b.kicad_sch", tmp_path / "b.txt"
    main(max20408_gen.Buck, ["--pg-net", "+3V3", "--pg-rail", "3.3", "--load-step", "2",
                             "--cout", "5xGRM32ER70J476KE20L", "-o", str(out), "--paste", str(fragment)])
    assert out.read_text(encoding="utf-8").startswith("(kicad_sch")
    assert fragment.read_text(encoding="utf-8").startswith("(lib_symbols")
    assert "2 A load step" in capsys.readouterr().out
    with pytest.raises(SystemExit, match="error: invalid design"):
        main(max20408_gen.Buck, ["--iout", "9", "-o", str(tmp_path / "none.kicad_sch")])
    assert not (tmp_path / "none.kicad_sch").exists()
