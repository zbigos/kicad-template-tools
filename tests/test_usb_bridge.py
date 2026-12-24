"""FT232H: connections, power variants, modes, checks."""
import dataclasses
import re
from typing import Any

import pytest
from helpers import FT232H
from netlist import nets

from ft232h_gen import Ft232h
from kicad_blocks import DesignError, main

BUS: dict[str, Any] = {"power": "bus", "vbus_max": 5.5}


def test_the_committed_example_is_up_to_date() -> None:
    example = FT232H / "ft232h_bridge.kicad_sch"
    assert Ft232h().schematic(example.stem) == example.read_text(encoding="utf-8")


def test_every_option_is_documented() -> None:
    docs = (FT232H / "README.md").read_text(encoding="utf-8")
    names = {f.name for f in dataclasses.fields(Ft232h)} | {"output", "paste", "gigalib"}
    assert {n for n in names if f"`--{n.replace('_', '-')}`" not in docs} == set()


def test_every_net_of_the_default() -> None:
    """FTDI's figures 6.2 and 6.4, tables 3.2 to 3.6 for the pin numbers of the LQFP-48."""
    grounds = {f"U1.{n}" for n in (9, 10, 11, 22, 23, 35, 36, 41, 42, 47, 48)}
    data = {f"FT.D{i}": {f"U1.{13 + i}"} for i in range(8)}
    assert nets(Ft232h().schematic()) == {
        **data, "FT.RXF_N": {"U1.21"}, "FT.TXE_N": {"U1.25"}, "FT.RD_N": {"U1.26"}, "FT.WR_N": {"U1.27"}, "FT.SIWU_N": {"U1.28"},
        "FT.CLK": {"R5.2"}, "U1_CLK": {"U1.29", "R5.1"}, "FT.OE_N": {"U1.30"}, "U1_ACBUS7": {"U1.31", "R6.1"}, "PD.VBUS_GOOD": {"R6.2"},
        "+3V3": {"U1.40", "U1.39", "U1.12", "U1.24", "U1.46", "R1.1", "R3.1", "FB1.1", "FB2.1", "U2.6", *(f"C{i}.1" for i in (1, 2, 3, 4, 5, 8))},
        "U1_VPHY": {"U1.3", "FB1.2", "C6.1"}, "U1_VPLL": {"U1.8", "FB2.2", "C7.1"}, "U1_RESET_N": {"U1.34", "R1.2"},
        "USB_DP": {"U1.7"}, "USB_DN": {"U1.6"}, "U1_EECS": {"U1.45", "U2.5"}, "U1_EECLK": {"U1.44", "U2.4"},
        "U1_EEDATA": {"U1.43", "U2.3", "R2.2"}, "U1_EEDO": {"U2.1", "R2.1", "R3.2"},
        "U1_OSCI": {"U1.1", "Y1.1", "C9.1"}, "U1_OSCO": {"U1.2", "Y1.3", "C10.1"}, "U1_REF": {"U1.5", "R4.1"},
        "U1_VCCA": {"U1.37", "C11.1"}, "U1_VCORE": {"U1.38", "C12.1"},
        "GND": grounds | {"U1.4", "U2.2", "R4.2", "Y1.2", "Y1.4"} | {f"C{i}.2" for i in range(1, 13)}}


def test_5v_supply_makes_its_own_3v3() -> None:
    found = nets(Ft232h(power="5v").schematic())
    assert found["+5V"] == {"U1.40", "C6.1", "C7.1"}
    assert {"U1.39", "U1.12", "U1.24", "U1.46", "U2.6"} <= found["+3V3_USB"] and "+3V3" not in found


def test_bus_powered() -> None:
    found = nets(Ft232h(**BUS).schematic())
    assert found["VBUS"] == {"FB3.1"} and found["U1_VREGIN"] == {"U1.40", "FB3.2", "C6.1", "C7.1"}
    assert not any("U1.31" in pins for pins in found.values())      # ACBUS7 is open


def test_the_qfn_has_a_pad() -> None:
    assert {"U1.49", "U1.47"} <= nets(Ft232h(part="FT232HQ-REEL").schematic())["GND"]


@pytest.mark.parametrize("mode, pins", [("uart", {"TXD": "13", "RXD": "14", "RTS_N": "15", "CTS_N": "16"}),
                                       ("mpsse", {"TCK": "13", "TDI": "14", "TDO": "15", "TMS": "16"})])
def test_other_modes(mode: str, pins: dict[str, str]) -> None:
    found = nets(Ft232h(mode=mode, bus="JT").schematic())
    assert {n: p for n, p in found.items() if n.startswith("JT.")} == {f"JT.{n}": {f"U1.{p}"} for n, p in pins.items()}


def test_own_signals_and_no_eeprom() -> None:
    d = Ft232h(mode="mpsse", eeprom="none", signals=["TCK", "TDI", "TDO", "TMS", "SRST_N", *["-"] * 13], reset_net="FT_RST_N", **BUS)
    found = nets(d.schematic())
    assert found["FT.SRST_N"] == {"U1.17"} and "U1.34" in found["FT_RST_N"] and not any(p.startswith("U2.") for s in found.values() for p in s)


def test_the_bus_has_an_alias() -> None:
    text = Ft232h().schematic()
    assert '(global_label "FT{FT_FIFO}"' in text
    assert re.search(r'\(bus_alias "FT_FIFO"\s*\(members "D\[0..7\]" "RXF_N" "TXE_N" "RD_N" "WR_N" "SIWU_N" "CLK" "OE_N"\)', text)
    assert '(global_label "FT{TXD RXD RTS_N CTS_N}"' in Ft232h(mode="uart", bus_alias="").schematic()


def test_the_note_tells_what_to_program() -> None:
    assert "245 FIFO, self powered, suspend on ACBUS7 low" in Ft232h().notes()[0]
    assert "bus powered" in Ft232h(**BUS).notes()[0]


@pytest.mark.parametrize("options, message", [
    ({"power": "bus"}, "the chip takes 5.5 V, VBUS can be 21 V"),
    ({"sense_net": "VBUS", "sense_type": "power", "r_sense": "39k"}, "puts 17.4 V on ACBUS7"),
    ({"sense_min": 1.8}, "2 V are needed"), ({"eeprom": "none"}, "the FIFO modes are set in the EEPROM"),
    ({"eeprom": "93LC56A-I/SN"}, "128 x 16 bits are needed"), ({"eeprom": "93C56B-I/SN"}, "works from 4.5"),
    ({"crystal": "ABM8-272-T3", "xtal_caps": ["GRM1555C1H101JA01D"] * 2}, "wants"), ({"crystal": "ASE-12.000MHZ-L-C-T"}, "is an oscillator"),
    ({"signals": ["A"]}, "give 18 names"), ({"signals": ["A"] * 15 + ["-"] * 3}, "different ones"),
    ({"signals": [*"ABCDEFGH", *["-"] * 7, "X", "-", "-"]}, "ACBUS7 tells the chip"), ({"bus": "F T"}, "letters, digits"),
    ({"label": "x"}, "label='x'"), ({"usb_nets": ["A"]}, "two names"), ({"cap_100n": "GRM155R61A104KA01D", "part": "TPS25730SRSMR"}, "not an FT232H"),
    ({"mode": "mpsse", "eeprom": "none", "strict": True}, "ignores ACBUS7")])
def test_wrong_options_are_refused(options: dict[str, Any], message: str) -> None:
    with pytest.raises(DesignError, match=re.escape(message)):
        Ft232h(**options)


def test_vbus_can_be_sensed_when_it_stays_at_5v() -> None:
    d = Ft232h(sense_net="VBUS", sense_type="power", r_sense="39k", vbus_max=5.5)
    assert nets(d.schematic())["VBUS"] == {"R6.2"}


def test_command_line(tmp_path: Any, capsys: pytest.CaptureFixture[str]) -> None:
    main(Ft232h, ["--power", "5v", "--mode", "uart", "-o", str(tmp_path / "x.kicad_sch")])
    assert "uart, powered from +5V, makes +3V3_USB" in capsys.readouterr().out
