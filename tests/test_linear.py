"""The TPS51200 template: reference divider, nets, refused input."""
import dataclasses
import re
from pathlib import Path
from typing import Any

import pytest
from helpers import TPS51200

from kicad_blocks import DesignError, main
from tps51200_gen import Ldo

C10U = "GRM155R61A106ME11D"


def test_the_committed_example_is_up_to_date() -> None:
    example = TPS51200 / "tps51200_termination.kicad_sch"
    assert Ldo().schematic(example.stem) == example.read_text(encoding="utf-8")


def test_every_option_is_documented() -> None:
    docs = (TPS51200 / "README.md").read_text(encoding="utf-8")
    names = {f.name for f in dataclasses.fields(Ldo)} - {"input_caps", "output_caps"}
    flags = {f"--{n.replace('_', '-')}" for n in names | {"cin", "cout", "output", "paste", "gigalib"}}
    assert {flag for flag in flags if f"`{flag}`" not in docs} == set()


@pytest.mark.parametrize("vddq, rail, vref", [(1.8, "+0V9_VTT", "VREF_0V9"), (1.5, "+0V75_VTT", "VREF_0V75"),
                                              (1.35, "+0V675_VTT", "VREF_0V675"), (1.2, "+0V6_VTT", "VREF_0V6")])
def test_output_is_half_of_the_memory_supply(vddq: float, rail: str, vref: str) -> None:
    d = Ldo(vddq=vddq)
    assert (d.out_rail, d.refout, d.fb.gain) == (rail, vref, 2)


def test_divider_is_completed_or_checked() -> None:
    assert Ldo(rtop="4k99").fb.bottom.ohms == pytest.approx(4990)
    with pytest.raises(DesignError, match="gives 0.736 V, wanted 0.675 V"):
        Ldo(rbot="12k", rtop="10k")


def test_control_pins() -> None:
    tied = Ldo().schematic()
    assert "(no_connect" in tied and "EN follows +3V3" in tied
    text = Ldo(en_signal="VTT_EN", en_signal_type="global", pg=True, ref_u=8, refout_type="local").schematic()
    assert '(global_label "VTT_EN"' in text and "(no_connect" not in text
    assert set(re.findall(r'\(label "([^"]+)"', text)) == {"PG_0V675_VTT", "U8_REFIN_0V675_VTT", "VREF_0V675"}


@pytest.mark.parametrize("options, message", [
    ({"vin": 5}, "VIN=5 V .* the part needs 2.375..3.5 V"),
    ({"vddq": 0.9}, "VOUT=0.45 V is outside"),
    ({"vldoin": 1.1, "vldoin_tol": 0.05}, "VLDOIN=1.1 V"),
    ({"vout": 1.4}, "not below VDDQ"),
    ({"iout": 3.5}, "only guaranteed to reach 3 A"),
    ({"iout": 2}, "Tj reaches 151 C"),
    ({"output_caps": [C10U]}, "Output capacitance is 10 uF"),
    ({"refout_cap": "GRM155R61C105KA12D"}, "must stay below 0.47 uF"),
    ({"vldoin": 1.8, "vldoin_net": "+1V35"}, "used for 1.35 V and for 1.8 V"),
    ({"vout_net": "+3V3"}, "would be shorted"),
    ({"pg_net": "+1V8", "pg_rail": 1.8}, "need pg"),
    ({"pg": True, "pg_net": "+5V", "pg_rail": 5.0}, "pulled up to 5 V"),
    ({"refout_type": "sheet"}, "use power, local, hierarchical, global"),
    ({"refout_net": "+3V3"}, "VREF and a supply are both called")])
def test_wrong_input_is_refused(options: dict[str, Any], message: str) -> None:
    with pytest.raises(DesignError, match=message):
        Ldo(**options)


def test_small_input_bank_is_flagged() -> None:
    assert "recommends half" in Ldo(input_caps=[C10U]).warnings[0]


def test_command_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "v.kicad_sch"
    main(Ldo, ["--vddq", "1.2", "--cout", f"4x{C10U}", "--pg", "-o", str(out)])
    assert "+1V2 -> +0V6_VTT" in capsys.readouterr().out
    assert len(re.findall(r'\(reference "C\d+"\)', out.read_text(encoding="utf-8"))) == 9
