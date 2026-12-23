"""The DDR3 template: ballout, DQ ranges, buses, refused input."""
import dataclasses
import re
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
from helpers import DDR3

from ddr3_drawing import BALL_OF
from ddr3_gen import Ddr3
from kicad_blocks import DesignError, main

C47N = "GCM155R71C473KA37D"
WIDE = ["0-7", "8-15", "16-23", "24-31"]


def labels(d: Ddr3, kind: str) -> Counter[str]:
    return Counter(re.findall(rf'\({kind} "([^"]+)"', d.schematic()))


def test_the_committed_example_is_up_to_date() -> None:
    example = DDR3 / "ddr3_memory.kicad_sch"
    assert Ddr3().schematic(example.stem) == example.read_text(encoding="utf-8")


def test_every_option_is_documented() -> None:
    docs = (DDR3 / "README.md").read_text(encoding="utf-8")
    names = {f.name for f in dataclasses.fields(Ddr3)} | {"output", "paste", "gigalib"}
    assert {n for n in names if f"`--{n.replace('_', '-')}`" not in docs} == set()


def test_ballout() -> None:
    assert len({ball for _, ball in BALL_OF}) == 78
    count = Counter(name for name, _ in BALL_OF)
    assert {n: c for n, c in count.items() if c > 1} == {"VDD": 9, "VDDQ": 4, "VSS": 12, "VSSQ": 5, "NC": 5}
    assert dict(BALL_OF)["ZQ"] == "H8" and dict(BALL_OF)["CK"] == "F7" and dict(BALL_OF)["DQ0"] == "B3"


@pytest.mark.parametrize("dq", [["8-15"], WIDE[:2], ["24-31", "0-7", "8-15"], WIDE])
def test_each_chip_takes_its_range(dq: list[str]) -> None:
    d = Ddr3(dq=dq, vref_caps=[C47N])
    text = d.schematic()
    assert len(set(re.findall(r'\(reference "(U\d+)"', text))) == len(dq)
    first = [int(r.split("-")[0]) for r in dq]
    data = [f"CH0_DQ{f + i}" for f in first for i in range(8)]
    strobes = [f"CH0_{n}" for f in first for n in (f"DQS{f // 8}_P", f"DQS{f // 8}_N", f"DM{f // 8}")]
    found = labels(d, "label")
    assert {n for n in found if re.match(r"CH0_D", n)} == {*data, *strobes}
    assert all(found[n] == 1 for n in data)
    assert all(found[f"CH0_A{i}"] == len(dq) for i in range(16))        # one per chip


@pytest.mark.parametrize("kind, item", [("local", "label"), ("hierarchical", "hierarchical_label"),
                                        ("global", "global_label")])
def test_address_bus_labels(kind: str, item: str) -> None:
    found = labels(Ddr3(address_type=kind, address_bits=15), item)
    assert found["CH0_A[0..14]"] == found["CH0_BA[0..2]"] == 2
    assert "CH0_A15" not in labels(Ddr3(address_bits=15), "label")


def test_vref_capacitance_is_checked() -> None:
    assert "400 nF" in Ddr3().warnings[0]
    assert Ddr3(vref_caps=[C47N] * 2).warnings == [] == Ddr3(dq=["0-7"]).warnings


@pytest.mark.parametrize("options, message", [
    ({"dq": [*WIDE, "32-39"]}, "for 1 to 4 chips"),
    ({"dq": ["0-15"]}, "takes one whole byte"),
    ({"dq": ["4-11"]}, "takes one whole byte"),
    ({"dq": ["0-7", "0-7"]}, "given twice"),
    ({"dq": ["a"]}, "DQ range 'a'"),
    ({"vdd": 1.2}, "use 1.35 V"),
    ({"address_bits": 17}, "use 14"),
    ({"address_type": "bus"}, "use local, hierarchical, global"),
    ({"zq": "10k"}, "240 Ohm"),
    ({"vref_net": "+1V35"}, "need different names"),
    ({"vdd_caps": []}, "at least one capacitor")])
def test_wrong_input_is_refused(options: dict[str, Any], message: str) -> None:
    with pytest.raises(DesignError, match=re.escape(message)):
        Ddr3(**options)


def test_command_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "d.kicad_sch"
    main(Ddr3, ["--dq", *WIDE, "--vref-caps", f"2x{C47N}", "--channel", "CH1", "-o", str(out)])
    assert "U5 DQ24-31" in capsys.readouterr().out
    assert "CH1_A[0..15]" in out.read_text(encoding="utf-8")
