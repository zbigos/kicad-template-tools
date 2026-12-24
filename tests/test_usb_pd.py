"""TPS25730S: connections, resistor straps, checks."""
import dataclasses
import re
from typing import Any

import pytest
from helpers import USB_PD
from netlist import nets

from kicad_blocks import DesignError, main
from tps25730_gen import CURRENTS, DECODE, MAX_CODE, VOLTS, PdSink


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


def test_signals_come_out() -> None:
    found = nets(PdSink(sink_en="ON_N", cap_mis="MIS", vbus_good="VBUS_GOOD", i2c=["SCL", "SDA"], fault_in="OFF_N").schematic())
    assert all(len([p for p in found[n] if p.startswith("U1.")]) == 1 for n in ("ON_N", "MIS", "VBUS_GOOD", "SCL", "SDA", "OFF_N"))


def test_it_fits_the_bridge() -> None:
    """The names of the FT232H template's inputs."""
    from ft232h_gen import Ft232h
    assert Ft232h().sense == "VBUS_GOOD" and "VBUS_GOOD" in nets(PdSink(vbus_good="VBUS_GOOD").schematic())


@pytest.mark.parametrize("options, message", [
    ({"vmax": 28}, "use 9, 12, 15, 20"), ({"vmin": 20, "vmax": 15}, "not above vmax"), ({"i_op": 4.0, "i_max": 3.0}, "i_op 0 to i_max"),
    ({"cc": ["A"]}, "cc: give two names"), ({"i2c": ["A"]}, "i2c: give two names"), ({"sink_en": "A", "cap_mis": "A"}, "must be different"),
    ({"vbus_good": "G", "vin_3v3_net": "+3V3"}, "Leave out vin_3v3_net"), ({"cc_type": "x"}, "cc_type='x'"),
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
