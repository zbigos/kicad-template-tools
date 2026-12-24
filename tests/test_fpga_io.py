"""The pins of the Artix-7 from a pinout.csv: every signal on its ball, names, net classes, refused input."""
import csv
import dataclasses
import re
from pathlib import Path
from typing import Any

import pytest
from helpers import ARTIX7_IO

from artix7_gen import Supplies
from artix7_io_gen import EXAMPLE, Pins
from kicad_blocks import DesignError, main
from pinout import read_pinout

HEADER = "port,ball,bank,function,block,role,dir,iostandard"
Point = tuple[float, float]


def table(tmp_path: Path, *rows: str) -> str:
    """A pinout.csv from "port ball block role dir std"."""
    path = tmp_path / "pinout.csv"
    cells = [(r.split() + [""])[:6] for r in rows]
    path.write_text("\n".join([HEADER, *(f"{p},{ball},,,{b},{role},{d},{std}" for p, ball, b, role, d, std in cells)]))
    return str(path)


def flat(d: Pins) -> str:
    return re.sub(r"\s+", " ", d.schematic())


def ball_nets(d: Pins) -> dict[str, str]:
    """Ball -> net, "x" for a cross or "open", following the wires from the pin."""
    text = flat(d)
    root: dict[Point, Point] = {}

    def find(p: Point) -> Point:
        while root.setdefault(p, p) != p:
            p = root[p]
        return p
    for x1, y1, x2, y2 in re.findall(r"\(wire \(pts \(xy (\S+) (\S+)\) \(xy (\S+) (\S+)\)", text):
        root[find((float(x1), float(y1)))] = find((float(x2), float(y2)))
    names: dict[Point, str] = {}
    found = re.findall(r'\((?:global_|hierarchical_)?label "([^"{]+)" (?:\(shape \w+\) )?\(at (\S+) (\S+) ', text)
    found += [("x", x, y) for x, y in re.findall(r"\(no_connect \(at (\S+) (\S+)\)", text)]
    found += re.findall(r'\(lib_id "a7_board:([^"]+)"\) \(at (\S+) (\S+) 0\) \(unit 1\) .{0,220}?"#PWR', text)
    for name, x, y in found:
        assert names.setdefault(find((float(x), float(y))), name) == name, "two nets are shorted"
    out = {}
    for x, y, unit in re.findall(rf'\(lib_id "{re.escape(d.lib_id)}"\) \(at (\S+) (\S+) 0\) \(unit (\d+)\)', text):
        for p in d.split.pins:
            if p.unit == int(unit):
                out[p.number] = names.get(find((round(float(x) + p.x, 3), round(float(y) - p.y, 3))), "open")
    return out


def test_the_committed_example_is_up_to_date() -> None:
    example = ARTIX7_IO / "artix7_io_pins.kicad_sch"
    assert Pins().schematic(example.stem) == example.read_text(encoding="utf-8")


def test_every_option_is_documented() -> None:
    docs = (ARTIX7_IO / "README.md").read_text(encoding="utf-8")
    names = {f.name for f in dataclasses.fields(Pins)} | {"output", "paste", "gigalib"}
    assert {n for n in names if f"`--{n.replace('_', '-')}`" not in docs} == set()


@pytest.mark.parametrize("label", ["global", "local", "hierarchical"])
def test_every_ball_of_the_example(label: str) -> None:
    d = Pins(label=label)
    nets = ball_nets(d)
    signal = {w.ball: g.net(w) for g in d.groups for w in g.wires if d.pins[w.ball].name.startswith("IO_")}
    assert signal.keys() == {p.ball for p in read_pinout(EXAMPLE) if d.pins[p.ball].name.startswith("IO_")}
    assert {b: nets[b] for b in signal} == signal
    rest = {d.pins[b].name: net for b, net in nets.items() if b not in signal}
    assert {n for n, net in rest.items() if net == "VREF_0V675"} == {"IO_L6N_T0_VREF_35", "IO_L19N_T3_VREF_35"}
    assert all(net == "x" for n, net in rest.items() if n.startswith("IO_") and "VREF_35" not in n)
    assert {net for n, net in rest.items() if not n.startswith("IO_")} == {"open"}      # left as KiCad has them
    assert len(nets) == len(d.pins)                         # every ball but the supplies is placed


def test_net_names() -> None:
    d = Pins()
    port = {p.ball: p.name for p in d.ports}
    net = {port[w.ball]: g.net(w) for g in d.groups for w in g.wires}
    assert {p: net[p] for p in ("ch0_dq[9]", "ch0_dqs_n[1]", "ch0_dm[0]", "ch0_addr[3]", "ch0_ba[2]", "ch0_ck_p[0]",
                                "ch0_cs_n[0]", "ch0_reset_n", "rx_p[3]", "tx_clk_n", "gtp_txp[1]", "gtp_refclk_p",
                                "qspi_cclk", "clk100", "sync_p", "uart_tx", "led[2]")} == {
        "ch0_dq[9]": "CH0.DQ9", "ch0_dqs_n[1]": "CH0.DQS1_N", "ch0_dm[0]": "CH0.DM0", "ch0_addr[3]": "CH0.A3",
        "ch0_ba[2]": "CH0.BA2", "ch0_ck_p[0]": "CH0.CK_P", "ch0_cs_n[0]": "CH0.CS_N", "ch0_reset_n": "CH0.RESET_N",
        "rx_p[3]": "RX.D3_P", "tx_clk_n": "TX.CLK_N", "gtp_txp[1]": "GTP.TX1_P", "gtp_refclk_p": "CLK.GTP_REFCLK_P",
        "qspi_cclk": "QSPI.CCLK", "clk100": "CLK.CLK100", "sync_p": "CLK.SYNC_P", "uart_tx": "UART_TX", "led[2]": "LED2"}


def test_every_wire_is_in_its_bus() -> None:
    """The members named by an alias are exactly the nets drawn, apart from what a pinout leaves out."""
    d = Pins()
    for g in d.groups:
        members = {f"{m[1]}{i}{m[4]}" for x in g.members if (m := re.fullmatch(r"(\w+)\[(\d+)\.\.(\d+)\](\w*)", x))
                   for i in range(int(m[2]), int(m[3]) + 1)} | {x for x in g.members if "[" not in x}
        assert not g.prefix or {w.net for w in g.wires} == members, g.title


def test_transceivers_and_configuration_are_as_kicad_draws_them() -> None:
    """Same distances between the pins as in KiCad's symbol; only MGTRREF comes from another unit."""
    d = Pins()
    for unit in (7, 8):
        pins = [p for p in d.split.pins if p.unit == unit and not p.name.startswith("MGTRREF")]
        assert {(d.pins[p.number].x, d.pins[p.number].y, d.pins[p.number].angle) for p in pins} == {
            (p.x, p.y, p.angle) for p in pins}
    assert "Unit 7: as KiCad draws it, wire GTP_TX (4), GTP_RX (4), CLK (2) yourself" in d.summary()


def test_net_classes_and_boxes() -> None:
    text = flat(Pins())
    classes = re.findall(r'\(property "Netclass" "([^"]+)"', text)
    count = {c: classes.count(c) for c in classes}
    assert count["DDR3_CH0_B1"] == 9 and count["DDR3_CH0_B1_DQS"] == 2 and count["DDR3_CH0_ADDR"] == 26
    assert count["DDR3_CH0_CK"] == count["RX_CLK"] == 2 and count["RX"] == 16
    assert count["CLK"] == 1 and count["CLK_DIFF"] == 2
    boxes = re.findall(r'\(text_box "([^"]+)"', text)
    assert {"DDR3_CH0_B0", "DDR3_CH0_ADDR", "RX", "BOARD", "CLK"} <= set(boxes)
    bare = Pins(no_netclasses=True).schematic()
    assert "netclass_flag" not in bare and bare.count("(text_box") == len(boxes)


def test_banks_on_sheets_of_their_own() -> None:
    whole, parts = ball_nets(Pins()), [ball_nets(Pins(banks=b)) for b in (["13", "14", "15"], ["16", "34"], ["35", "216", "0"])]
    assert whole == {ball: net for part in parts for ball, net in part.items()}


def test_options(tmp_path: Path) -> None:
    assert "(no_connect" not in Pins(open_unused=True).schematic()
    text = flat(Pins(labels=["CH0=local", "RX=hierarchical"]))
    assert '(label "CH0{DDR3_B0}"' in text and '(hierarchical_label "RX{LINK8}"' in text and '(global_label "TX{LINK8}"' in text
    assert "bus_alias" in text and "bus_alias" not in Pins(long_labels=True).schematic()
    d = Pins(names=["ch0=MEM"], clock_bus="OSC", internal_vref=["35"])
    assert ball_nets(d)["E3"] == "x" and "MEM.DQ0" in ball_nets(d).values() and "OSC.CLK100" in ball_nets(d).values()


def test_a_signal_on_the_other_vref_pin_means_internal_vref(tmp_path: Path) -> None:
    d = Pins(pinout=table(tmp_path, "m_dq[0] C2 m dq inout SSTL135", "vin E3 io gpio in LVCMOS15"))
    nets = ball_nets(d)
    assert nets["E3"] == "VIN" and nets["N3"] == "x" and not d.vref


def test_two_quads_can_share_one_unit(tmp_path: Path) -> None:
    d = Pins(part="XC7A100T-2FGG676I", pinout=table(tmp_path, "led U25 io gpio out"), banks=["213"])
    assert d.split.banks[213] == d.split.banks[216] and d.kept == [d.split.banks[213]]


def test_single_ended_link_without_clock(tmp_path: Path) -> None:
    d = Pins(pinout=table(tmp_path, *(f"adc[{i}] {b} adc data in LVCMOS25" for i, b in enumerate(("G17", "G18", "H20")))))
    assert d.groups[0].bus() == "ADC{LINK3_SE_NOCLK}" and d.groups[0].members == ["D0", "D1", "D2"]


def test_units_are_numbered_as_in_the_supply_template() -> None:
    """The supply unit of one and the others from here make one FPGA."""
    supply, pins = Supplies(), Pins()
    assert supply.split.banks == pins.split.banks == {13: 1, 14: 2, 15: 3, 16: 4, 34: 5, 35: 6, 216: 7, 0: 8}
    for unit in supply.split.units:
        assert ({p.number for p in supply.split.pins if p.unit == unit}
                == {p.number for p in pins.split.pins if p.unit == unit})


@pytest.mark.parametrize("rows, message", [
    (["led ZZ9 io gpio out"], "has no ball ZZ9. Is --part"),
    (["led A2 io gpio out"], "ball A2 is GND, a supply pin"),
    (["led Y21 io gpio out", "led P20 io gpio out"], "port led is listed twice"),
    (["led Y21 io gpio out", "tx Y21 io gpio out"], "ball Y21 is listed twice"),
    (["led Y21 a gpio out", "LED P20 b gpio out"], "Net LED is on several pins"),
    (["m_dq[0] C2 m dq inout SSTL135", "m_foo D2 m dq inout SSTL135"], "m_foo: not a DDR3 signal"),
    (["m_dq[0] C2 m dq inout SSTL135", "m_cs_n[1] T1 m addr out SSTL135"], "only one rank"),
    (["a C2 a gpio in SSTL135", "b D2 b gpio in SSTL15"], "need VREF_0V675 and others that need VREF_0V75")])
def test_wrong_pinouts_are_refused(tmp_path: Path, rows: list[str], message: str) -> None:
    with pytest.raises(DesignError, match=re.escape(message)):
        Pins(pinout=table(tmp_path, *rows))


def test_incomplete_pinouts_are_refused(tmp_path: Path) -> None:
    path = tmp_path / "p.csv"
    path.write_text("port,ball\nled,Y21\n")
    with pytest.raises(DesignError, match="Missing: block, role, dir, iostandard"):
        Pins(pinout=str(path))
    path.write_text(HEADER + "\nled,Y21,,,,,,\n")
    with pytest.raises(DesignError, match="no block or role"):
        Pins(pinout=str(path))


@pytest.mark.parametrize("options, message", [
    ({"names": ["ddr=CH0"]}, "the pinout has no block ddr"), ({"names": ["ch0"]}, "cannot read 'ch0'"),
    ({"labels": ["ABC=local"]}, "there is no ABC; use CH0"), ({"label": "bus"}, "label type bus"),
    ({"banks": ["33"]}, "banks: XC7A100T-2FGG484I has no bank 33"), ({"internal_vref": ["x"]}, "has no bank x"),
    ({"vref_cap": "GRM155R61C105KA12D"}, "0.022 to 0.47 uF per pin"), ({"part": "XC7K325T-2FFG900C"}, "not an Artix-7")])
def test_wrong_options_are_refused(options: dict[str, Any], message: str) -> None:
    with pytest.raises(DesignError, match=re.escape(message)):
        Pins(**options)


def test_command_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "d.kicad_sch"
    main(Pins, ["--pinout", str(EXAMPLE), "--names", "ch0=CH1", "--banks", "35", "-o", str(out)])
    text = capsys.readouterr().out
    assert "Unit 6, bank 35: DDR3_CH1_B0 (11), DDR3_CH1_B1 (11); VREF_0V675 with 2x 47nF" in text and "Unit 5" not in text
    with open(EXAMPLE, newline="") as f:
        assert len(list(csv.DictReader(f))) == 112
