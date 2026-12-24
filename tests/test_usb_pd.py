"""TPS25730S: connections, resistor straps, checks."""
import dataclasses
import re
from typing import Any

import pytest
from helpers import USB_PD
from netlist import nets

from kicad_blocks import DesignError, main
from tps25730_gen import CURRENTS, DECODE, MAX_CODE, SIGNALS, VOLTS, PdSink


def test_the_committed_example_is_up_to_date() -> None:
    example = USB_PD / "tps25730_sink.kicad_sch"
    assert PdSink().schematic(example.stem) == example.read_text(encoding="utf-8")


def test_every_option_is_documented() -> None:
    docs = (USB_PD / "README.md").read_text(encoding="utf-8")
    names = {f.name for f in dataclasses.fields(PdSink)} | {"output", "paste", "gigalib"}
    assert {n for n in names if f"`--{n.replace('_', '-')}`" not in docs} == set()


def test_the_power_path() -> None:
    """VBUS - Q1 source, both drains together, Q2 source - output: the body diodes point at each other."""
    found = nets(PdSink().schematic())
    assert {"Q1.1", "Q1.2", "Q1.3"} <= found["VBUS"] and {"Q2.1", "Q2.2", "Q2.3"} <= found["+20V"]
    assert any({"Q1.5", "Q2.5"} <= pins for pins in found.values())
    gates = {next(n for n, pins in found.items() if f"Q{i}.4" in pins) for i in (1, 2)}
    assert len(gates) == 2 and all(len(found[g]) == 2 for g in gates)


@pytest.mark.parametrize("vmax", MAX_CODE)
def test_the_straps_decode_to_what_was_asked(vmax: int) -> None:
    for (op, most) in CURRENTS:
        d = PdSink(vmax=vmax, vmin=5, i_op=op, i_max=most)
        for code, pair in zip(d.codes, d.straps):
            ratio = pair.bottom.ohms / (pair.top.ohms + pair.bottom.ohms)
            assert DECODE[code][0] <= ratio <= DECODE[code][2]
        assert VOLTS[d.codes[0]] == 5 and d.codes[1] == MAX_CODE[vmax] and CURRENTS[op, most] == d.codes[2:]


def test_only_the_chosen_signals_are_in_the_bus() -> None:
    d = PdSink(signals=["CAP_MIS", "SINK_EN_N"], bus="PWR")
    found = nets(d.schematic())
    assert {n: p for n, p in found.items() if n.startswith("PWR.")} == {"PWR.SINK_EN_N": {"U1.18"}, "PWR.CAP_MIS": {"U1.6"}}
    assert '(global_label "PWR{USB_PD}"' in d.schematic()
    assert re.search(r'\(bus_alias "USB_PD"\s*\(members "SINK_EN_N" "CAP_MIS"\)', d.schematic())
    assert '(global_label "PD{SINK_EN_N CAP_MIS}"' in PdSink(signals=["SINK_EN_N", "CAP_MIS"], bus_alias="").schematic()
    assert {"U1.8", "U1.9"} <= found["GND"] and {"U1.1", "U1.17"} <= found["U1_LDO_3V3"]
    assert "(bus" not in PdSink().schematic()


def test_all_signals() -> None:
    found = nets(PdSink(signals=[*SIGNALS]).schematic())
    pins = {"SINK_EN_N": "18", "CAP_MIS": "6", "DBG_ACC": "10", "PLUG_EVENT": "31", "PLUG_FLIP": "13", "FAULT_IN_N": "17", "SCL": "9", "SDA": "8"}
    assert {n: found[f"PD.{n}"] for n in pins} == {n: {f"U1.{p}"} for n, p in pins.items()}
    assert "U1.1" in found["PD.VBUS_GOOD"] and "U1_LDO_3V3" not in found


def test_vin_3v3_has_a_supply_unless_vbus_good_needs_it_open() -> None:
    assert "U1.32" in nets(PdSink().schematic())["+3V3"]
    for d in (PdSink(signals=["VBUS_GOOD"]), PdSink(vin_3v3_net="none")):
        assert {p[:3] for p in nets(d.schematic())["U1_VIN_3V3"]} == {"U1.", "C7."}


def test_it_fits_the_bridge() -> None:
    """The name of the FT232H template's input."""
    from ft232h_gen import Ft232h
    assert Ft232h().sense in nets(PdSink(signals=["VBUS_GOOD"]).schematic())


@pytest.mark.parametrize("options, message", [
    ({"vmax": 28}, "use 9, 12, 15, 20"), ({"vmin": 20, "vmax": 15}, "not above vmax"), ({"i_op": 4.0, "i_max": 3.0}, "i_op 0 to i_max"),
    ({"cc": ["A"]}, "cc: give two different names"), ({"signals": ["SCL"]}, "SCL and SDA go together"), ({"signals": ["X"]}, "X is not one of"), ({"bus": "P D"}, "letters, digits"),
    ({"signals": ["VBUS_GOOD"], "vin_3v3_net": "+3V3"}, "Leave out vin_3v3_net"), ({"cc_type": "x"}, "cc_type='x'"),
    ({"vbus_caps": ["GRM155R71C104KA88D"]}, "TI asks for 25 V"), ({"c_downstream": 90.0}, "USB PD allows 100 uF"),
    ({"cc_cap": "GRM155R71C104KA88D"}, "use 200 to 480 pF"), ({"strict": True}, "TVS2200")])
def test_wrong_options_are_refused(options: dict[str, Any], message: str) -> None:
    with pytest.raises(DesignError, match=re.escape(message)):
        PdSink(**options)


def test_the_missing_protection_is_a_warning() -> None:
    assert "TVS2200" in PdSink().warnings[0] and PdSink(protected=True).warnings == []


def test_command_line(tmp_path: Any, capsys: pytest.CaptureFixture[str]) -> None:
    main(PdSink, ["--i-op", "3", "--i-max", "3", "-o", str(tmp_path / "x.kicad_sch")])
    assert "needs 3 A, takes up to 3 A" in capsys.readouterr().out
