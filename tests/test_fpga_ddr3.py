"""The FPGA side of DDR3: sorted pins, byte group rules, net classes, and one FPGA from two templates."""
import dataclasses
import re
from pathlib import Path
from typing import Any

import pytest
from helpers import ARTIX7_DDR3

from artix7_ddr3_gen import PINOUT, DataBanks, byte_group
from artix7_gen import Supplies
from artix7_part import stock_symbol
from artix7_symbol import bank_of
from kicad_blocks import DesignError, library_pins, main
from kicad_blocks.signals import byte_signals

PINS = PINOUT.split()


def swap(*changes: str) -> list[str]:
    """The default pinout with some signals on other balls."""
    new = dict(c.split("=") for c in changes)
    return [f"{s}={new.get(s, ball)}" for s, ball in (p.split("=") for p in PINS)]


def pinout(device: str, package: str, groups: list[tuple[int, str]]) -> list[str]:
    """A valid pinout with one byte per byte group."""
    pins = library_pins(stock_symbol(device, package, None))
    out = []
    for lane, group in enumerate(groups):
        own = [p for p in pins if bank_of(p.name) and byte_group(p.name) == group and "VREF" not in p.name]
        dqs = sorted((p for p in own if "_DQS" in p.name), key=lambda p: "N_T" in p.name)
        names = byte_signals(lane)
        others = [p for p in own if p not in dqs]
        out += [f"{n}={p.number}" for n, p in zip([*names[:8], names[10], *names[8:10]], [*others[:9], *dqs])]
    return out


def ball_nets(d: DataBanks) -> dict[str, str]:
    """Ball -> name of the wire on it, for the signals."""
    text = re.sub(r"\s+", " ", d.schematic())
    labels = {(float(x), float(y)): n for n, x, y in re.findall(r'\(label "([^"{]+)" \(at (\S+) (\S+) ', text)}
    ends: dict[tuple[float, float], tuple[float, float]] = {}
    for x1, y1, x2, y2 in re.findall(r"\(wire \(pts \(xy (\S+) (\S+)\) \(xy (\S+) (\S+)\)", text):
        ends[float(x1), float(y1)] = float(x2), float(y2)
    out = {}
    for x, y, unit in re.findall(rf'\(lib_id "{re.escape(d.lib_id)}"\) \(at (\S+) (\S+) 0\) \(unit (\d+)\)', text):
        for p in d.split.pins:
            end = ends.get((round(float(x) + p.x, 3), round(float(y) - p.y, 3)))
            if p.unit == int(unit) and end in labels:
                out[p.number] = labels[end]
    return out


def test_the_committed_example_is_up_to_date() -> None:
    example = ARTIX7_DDR3 / "artix7_ddr3_data.kicad_sch"
    assert DataBanks().schematic(example.stem) == example.read_text(encoding="utf-8")


def test_every_option_is_documented() -> None:
    docs = (ARTIX7_DDR3 / "README.md").read_text(encoding="utf-8")
    names = {f.name for f in dataclasses.fields(DataBanks)} | {"output", "paste", "gigalib"}
    assert {n for n in names if f"`--{n.replace('_', '-')}`" not in docs} == set()


@pytest.mark.parametrize("device, package, groups", [
    ("XC7A100T", "FGG484", [(35, "T3"), (35, "T0")]),
    ("XC7A100T", "FGG484", [(35, "T0"), (35, "T1"), (35, "T2"), (35, "T3")]),
    ("XC7A100T", "FGG484", [(34, "T0"), (34, "T1"), (34, "T3"), (35, "T0")]),
    ("XC7A35T", "CSG324", [(34, "T1")]),
    ("XC7A200T", "FFG1156", [(32, "T0"), (33, "T1"), (34, "T2")])])
def test_every_signal_is_on_its_ball(device: str, package: str, groups: list[tuple[int, str]]) -> None:
    pins = pinout(device, package, groups)
    d = DataBanks(part=f"{device}-2{package}I", pins=pins)
    assert ball_nets(d) == {ball: f"CH0.{signal}" for signal, ball in (p.split("=") for p in pins)}
    assert sorted((p.number, p.name) for p in d.split.pins) == sorted((p.number, p.name) for p in library_pins(d.stock))
    spots = [(p.unit, p.x, p.y) for p in d.split.pins if p.unit < d.split.units[-1]]
    assert len(set(spots)) == len(spots)                    # no pin on top of another


def test_net_classes() -> None:
    text = re.sub(r"\s+", " ", DataBanks().schematic())
    classes = re.findall(r'\(property "Netclass" "([^"]+)"', text)
    assert {c: classes.count(c) for c in classes} == {
        "DDR3_CH0_B0": 9, "DDR3_CH0_B0_DQS": 2, "DDR3_CH0_B1": 9, "DDR3_CH0_B1_DQS": 2}
    assert re.findall(r'\(text_box "([^"]+)"', text) == ["DDR3_CH0_B0", "DDR3_CH0_B1"]
    bare = DataBanks(netclass="").schematic()
    assert "netclass_flag" not in bare and "text_box" not in bare


def test_unused_pins() -> None:
    assert DataBanks().schematic().count("(no_connect") == 50 - 22 - 2
    assert "(no_connect" not in DataBanks(open_unused=True).schematic()


def test_units_are_numbered_as_in_the_supply_template() -> None:
    """The supply unit of one and the data banks of the other make one FPGA."""
    supply, data = Supplies(), DataBanks()
    assert supply.split.banks == data.split.banks == {13: 1, 14: 2, 15: 3, 16: 4, 34: 5, 35: 6}
    for unit in supply.split.units:
        assert ({p.number for p in supply.split.pins if p.unit == unit}
                == {p.number for p in data.split.pins if p.unit == unit})


@pytest.mark.parametrize("options, message", [
    ({"pins": swap("DQ0=ZZ9")}, "has no ball ZZ9"),
    ({"pins": swap("DQ0=A2")}, "that ball is GND, not an I/O"),
    ({"pins": swap("DQ0=P1")}, "Ball P1 is given to DQ0 and DQ1"),
    ({"pins": [*PINS, "DQ0=N4"]}, "DQ0 is given twice"),
    ({"pins": PINS[1:]}, "Byte 0 has no ball for DQ0"),
    ({"pins": [*PINS, "CK=H4"]}, "cannot read pin 'CK=H4'"),
    ({"pins": swap("DQ0=K1")}, "DQ0 (IO_L7P_T1_AD6P_35) not in the byte group of DQS0_P, T3 of bank 35"),
    ({"pins": swap("DQ0=F4")}, "DQ0 (IO_0_35) not in the byte group"),
    ({"pins": swap("DQS0_P=P4", "DQS0_N=P5")}, "needs the P pin of a DQS pair"),
    ({"pins": swap("DQ0=N3")}, "needed for VREF_0V675"),
    ({"vref_cap": "GRM155R61C105KA12D"}, "0.022 to 0.47 uF per pin"),
    ({"dq_type": "bus"}, "use local, hierarchical, global"),
    ({"channel": "CH 0"}, "letters, digits and underscores")])
def test_wrong_input_is_refused(options: dict[str, Any], message: str) -> None:
    with pytest.raises(DesignError, match=re.escape(message)):
        DataBanks(**options)


def test_command_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "d.kicad_sch"
    main(DataBanks, ["--channel", "CH1", "--dq-type", "global", "-o", str(out)])
    assert "Bank 35, unit 6: DQ0-7 in T3 as CH1{DDR3_B0}" in capsys.readouterr().out
    assert '(global_label "CH1{DDR3_B1}"' in out.read_text(encoding="utf-8")
