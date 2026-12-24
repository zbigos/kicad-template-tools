"""The TMUX1109 input multiplexer: what is connected to what, and what is rejected."""
from typing import Any

import pytest
from helpers import TMUX1109  # noqa: F401  (sets the import paths)
from netlist import nets

from ads1299_gen import Ads1299
from kicad_blocks import DesignError
from tmux1109_gen import InputMux

BIPOLAR: dict[str, Any] = {"vdd": 2.5, "vdd_net": "+2V5", "vss": -2.5, "vss_net": "-2V5", "logic": 1.8}
SOURCES = (2, 3, 4, 5, 11, 10, 9, 8)            # S1A to S4A, S1B to S4B: datasheet table 4-1, UQFN


def where(found: dict[str, set[str]], pin: str) -> str:
    return next((name for name, pins in found.items() if pin in pins), "")


def test_every_input_has_its_filter() -> None:
    found = nets(InputMux().schematic())
    for i in range(32):
        u, k = i // 8 + 1, i % 8
        source, node = f"EEG_IN.CH{i // 4 + 1}_{i % 4 + 1}", f"U{u}_S{k % 4 + 1}{'AB'[k // 4]}"
        assert len(found[source]) == 2 and len(found[node]) == 3        # diode and R; R, C and the chip
        assert f"U{u}.{SOURCES[k]}" in found[node]
        assert any(p.startswith(f"D{i + 1}.") for p in found[source])
        assert any(p.startswith(f"R{i + 1}.") for p in found[source]) and any(p.startswith(f"R{i + 1}.") for p in found[node])
        assert any(p.startswith(f"C{i + 1}.") for p in found[node])
        for part in ("C", "D"):
            assert any(p.startswith(f"{part}{i + 1}.") for p in found["GND"])


def test_chips() -> None:
    found = nets(InputMux().schematic())
    for u in range(1, 5):
        assert [where(found, f"U{u}.{p}") for p in (6, 7)] == [f"EEG.P{2 * u - 1}", f"EEG.P{2 * u}"]
        assert [where(found, f"U{u}.{p}") for p in (15, 14, 16, 12, 1, 13)] == [f"MUX{u}.A0", f"MUX{u}.A1", "+5VA", "+5VA", "GND", "GND"]
        assert len(found[f"MUX{u}.A0"]) == len(found[f"MUX{u}.A1"]) == 1        # no other chip


def test_shared_address() -> None:
    found = nets(InputMux(shared_address=True).schematic())
    assert found["MUX.A0"] == {f"U{u}.15" for u in range(1, 5)} and found["MUX.A1"] == {f"U{u}.14" for u in range(1, 5)}


def test_bipolar_with_enable() -> None:
    found = nets(InputMux(channels=2, first_channel=7, en="bus", **BIPOLAR).schematic())
    assert [where(found, f"U1.{p}") for p in (6, 7, 16, 12, 1, 13)] == ["EEG.P7", "EEG.P8", "MUX4.EN", "+2V5", "-2V5", "GND"]


def test_fits_the_adc() -> None:
    """The names of the outputs are those of the ADS1299 template's inputs."""
    adc = nets(Ads1299(n_pins="ref").schematic())
    assert {f"EEG.P{n}" for n in range(1, 9)} <= set(nets(InputMux().schematic())) & set(adc)


def test_settling() -> None:
    d = InputMux()
    assert not d.warnings and d.residue < 1e-6
    assert InputMux(r="4.99k").warnings                 # the filter of TI's evaluation board is too slow at 16 kSPS
    assert not InputMux(r="4.99k", data_rate=2000).warnings


BAD: list[dict[str, Any]] = [
    {"channels": 3}, {"channels": 4, "first_channel": 6}, {"vdd": 3.3}, {"vss": -2.5}, {"logic": 1.2}, {**BIPOLAR, "logic": 3.3},
    {"tvs": "PESD3V3V1BL"}, {"tvs": "PESD5V0S2BT"}, {"tvs": "PTVS6V0P1UP"}, {"c": "GRM155R71C104KA88D"}, {"data_rate": 100},
    {"electrodes": "EEG_IN"}, {"electrodes": "MUX2"}, {"en": "gnd"}, {"vdd_caps": []}]


@pytest.mark.parametrize("options", BAD)
def test_bad_designs_are_rejected(options: dict[str, Any]) -> None:
    with pytest.raises(DesignError):
        InputMux(**options)
