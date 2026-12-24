"""USB-C receptacle: connections, protection, checks."""
import dataclasses
import re
from typing import Any

import pytest
from helpers import USB_C
from netlist import nets

from ft232h_gen import Ft232h
from kicad_blocks import DesignError, main
from tps25730_gen import PdSink
from usb_c_gen import UsbC

GROUNDS = {"J1.A1", "J1.A12", "J1.B1", "J1.B12"}


def test_the_committed_example_is_up_to_date() -> None:
    example = USB_C / "usb_c_receptacle.kicad_sch"
    assert UsbC().schematic(example.stem) == example.read_text(encoding="utf-8")


def test_every_option_is_documented() -> None:
    docs = (USB_C / "README.md").read_text(encoding="utf-8")
    names = {f.name for f in dataclasses.fields(UsbC)} | {"output", "paste", "gigalib"}
    assert {n for n in names if f"`--{n.replace('_', '-')}`" not in docs} == set()


def test_every_net_of_the_default() -> None:
    assert nets(UsbC().schematic()) == {
        "VBUS": {"J1.A4", "J1.A9", "J1.B4", "J1.B9", "D1.1"}, "GND": GROUNDS | {"J1.SH", "D1.2", "D2.3", "D3.3"},
        "USB_CC1": {"J1.A5", "D3.1"}, "USB_CC2": {"J1.B5", "D3.2"},
        "USB_DP": {"J1.A6", "J1.B6", "D2.1"}, "USB_DN": {"J1.A7", "J1.B7", "D2.2"}}


def test_5v_without_a_controller() -> None:
    found = nets(UsbC(vbus_max=5.5, tvs="PTVS6V0P1UP", rd="5k1", shield_net="CHASSIS").schematic())
    assert found["USB_CC1"] == {"J1.A5", "D3.1", "R1.1"} and found["USB_CC2"] == {"J1.B5", "D3.2", "R2.1"}
    assert {"R1.2", "R2.2"} <= found["GND"] and found["CHASSIS"] == {"J1.SH"}


def test_it_fits_the_other_blocks() -> None:
    port, pd, bridge = (nets(b.schematic()) for b in (UsbC(), PdSink(), Ft232h()))
    assert {"VBUS", "USB_CC1", "USB_CC2"} <= port.keys() & pd.keys() and {"USB_DP", "USB_DN"} <= port.keys() & bridge.keys()


@pytest.mark.parametrize("options, message", [
    ({"tvs": "PTVS6V0P1UP"}, "VBUS can be 21 V"), ({"tvs": "SMBJ26A"}, "The PD controller stands 28 V"), ({"tvs": "SMBJ22CA"}, "use a unidirectional one"),
    ({"cc_esd": "PESD5V0X2UT"}, "a bad plug puts VBUS on CC"), ({"usb_esd": "PESD24VS2UT"}, "at most 2 pF"), ({"cc_esd": "PESD24VS1UB"}, "use a pair"),
    ({"rd": "10k"}, "USB-C asks for 5.1k"), ({"cc": ["A"]}, "cc: give two different names"), ({"usb_nets": ["A", "A"]}, "usb_nets: give two"),
    ({"cc_type": "x"}, "cc_type='x'"), ({"usb_class": "A B"}, "letters, digits"), ({"vbus_max": 50.0}, "rated 48 V"), ({"strict": True}, "Schottky")])
def test_wrong_options_are_refused(options: dict[str, Any], message: str) -> None:
    with pytest.raises(DesignError, match=re.escape(message)):
        UsbC(**options)


def test_missing_diodes_are_warnings() -> None:
    text = "\n".join(UsbC(tvs="none", cc_esd="none", usb_esd="none").warnings)
    assert all(m in text for m in ("no TVS", "cc_esd", "usb_esd", "Schottky"))


def test_command_line(tmp_path: Any, capsys: pytest.CaptureFixture[str]) -> None:
    main(UsbC, ["--ref-j", "3", "-o", str(tmp_path / "x.kicad_sch")])
    assert "J3: VBUS up to 21 V" in capsys.readouterr().out
