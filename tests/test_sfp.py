"""SFP ports: connections, options, checks."""
import dataclasses
import re
from typing import Any

import pytest
from helpers import SFP
from netlist import nets

from kicad_blocks import DesignError, library_pins, main
from kicad_blocks.symbols import gigalib_symbol
from sfp_gen import CAGES, CONTROL, SfpPorts

CONTACTS = {"TX_FAULT": "2", "RX_LOS": "8", "MOD_ABS": "6", "SCL": "5", "SDA": "4", "TX_DISABLE": "3", "RS0": "7", "RS1": "9",
            "TD_P": "18", "TD_N": "19", "RD_P": "13", "RD_N": "12"}


def test_the_committed_example_is_up_to_date() -> None:
    example = SFP / "sfp_ports.kicad_sch"
    assert SfpPorts().schematic(example.stem) == example.read_text(encoding="utf-8")


def test_every_option_is_documented() -> None:
    docs = (SFP / "README.md").read_text(encoding="utf-8")
    names = {f.name for f in dataclasses.fields(SfpPorts)} | {"output", "paste", "gigalib"}
    assert {n for n in names if f"`--{n.replace('_', '-')}`" not in docs} == set()


@pytest.mark.parametrize("kind", CAGES)
@pytest.mark.parametrize("ports", (1, 2, 4))
def test_connections(ports: int, kind: str) -> None:
    found = nets(SfpPorts(ports=ports, kind=kind).schematic())
    ground = {f"J{ports + 1}.SH"}
    for i in range(ports):
        j, r, c, coil = f"J{i + 1}", 5 * i, 6 * i, 2 * i
        pulled = {name: {f"R{r + k + 1}.2"} for k, name in enumerate(CONTROL[:5])}
        for name, contact in CONTACTS.items():
            assert found[f"SFP{i + 1}.{name}"] == {f"{j}.{contact}"} | pulled.get(name, set())
        assert found[f"{j}_VCCT"] == {f"{j}.16", f"L{coil + 1}.2", f"C{c + 3}.1", f"C{c + 4}.1"}
        assert found[f"{j}_VCCR"] == {f"{j}.15", f"L{coil + 2}.2", f"C{c + 5}.1", f"C{c + 6}.1"}
        assert {f"L{coil + 1}.1", f"L{coil + 2}.1", f"C{c + 1}.1", f"C{c + 2}.1", f"R{r + 1}.1", f"R{r + 5}.1"} <= found["+3V3"]
        ground |= {f"{j}.{n}" for n in (1, 10, 11, 14, 17, 20)} | {f"C{c + k}.2" for k in range(1, 7)}
    assert found["GND"] == ground


def test_the_symbols_pins_are_where_the_wires_go() -> None:
    symbol: Any = gigalib_symbol(SfpPorts().j.symbol)
    pins = {p.number: (p.x, p.y) for p in library_pins(symbol)}
    assert len(pins) == 20 and pins["16"] == (-11.43, 15.24) and pins["15"] == (-11.43, 0)
    assert [pins[CONTACTS[n]] for n in CONTROL] == [(11.43, round(15.24 - 2.54 * i, 2)) for i in range(8)]


def test_tied_left_out_and_renamed_signals() -> None:
    d = SfpPorts(ports=2, bus="UP{n}", first_port=3, control=["FAULT", "-", "ABS", "SCL", "SDA", "GND", "GND", "-"], chassis_net="CHASSIS",
                 pull_net="+3V3_IO", ref_j=11)
    text = d.schematic()
    found = nets(text)
    assert found["UP3.FAULT"] == {"J11.2", "R1.2"} and found["UP4.ABS"] == {"J12.6", "R8.2"}
    assert found["J11_RX_LOS"] == {"J11.8", "R2.2"} and found["CHASSIS"] == {"J13.SH"}
    assert {"J11.3", "J11.7", "J12.3", "J12.7"} <= found["GND"] and "R1.1" in found["+3V3_IO"]
    assert text.count("(no_connect") == 2 and not any("J11.9" in pins for pins in found.values())
    assert re.search(r'\(bus_alias "SFP_CTL"\s*\(members "FAULT" "ABS" "SCL" "SDA"\)', text)


def test_both_buses_have_an_alias() -> None:
    text = SfpPorts().schematic()
    assert re.search(r'\(bus_alias "SFP_DATA"\s*\(members "TD_P" "TD_N" "RD_P" "RD_N"\)', text)
    assert re.search(r'\(bus_alias "SFP_CTL"\s*\(members "TX_FAULT" "RX_LOS" "MOD_ABS" "SCL" "SDA" "TX_DISABLE" "RS0" "RS1"\)', text)


def test_tes_cages_fit_too() -> None:
    d = SfpPorts(kind="sfp+", ports=4, cage="2007132-1")
    assert "UE76-A20-3000T, cage J5 2007132-1 (TE Connectivity" in d.summary()


@pytest.mark.parametrize("kind, item", [("local", "label"), ("hierarchical", "hierarchical_label"), ("global", "global_label")])
def test_label_types(kind: str, item: str) -> None:
    assert f'({item} "SFP1{{SFP_CTL}}"' in SfpPorts(control_label=kind).schematic()
    assert f'({item} "SFP1{{SFP_DATA}}"' in SfpPorts(data_label=kind, control_label="local").schematic()


def test_two_inductors_per_port_of_choice() -> None:
    d = SfpPorts(ports=4, l_rx="IHLP2020CZEK3R3M11")
    text = d.schematic()
    assert len(set(re.findall(r'\(reference "(L\d+)"\)', text))) == 8
    assert text.count('(property "Value" "IHLP2020CZEK3R3M11"') == 4 + 1       # placed, and in the library
    assert SfpPorts(vcc_tol=4, l_tx="IHLP2020CZEK3R3M11", l_rx="IHLP2020CZEK3R3M11").warnings == []


@pytest.mark.parametrize("options, message", [
    ({"ports": 3}, "there are cages for 1, 2, 4 ports"), ({"cage": "2007263-1"}, "has 2 ports, not 1"),
    ({"kind": "sfp28"}, "use sfp, sfp+"), ({"kind": "sfp+", "connector": "UE75-A20-3000T"}, "is made for SFP, not for SFP+"),
    ({"kind": "sfp+", "cage": "U77-A1118-200T"}, "is made for SFP, not"), ({"data_alias": "SFP_CTL"}, "must be different"),
    ({"ref_cage": 1}, "J1 is already a connector"), ({"vcc_tol": 4}, "VCCT: IHLP1210BZEZ4R7M5Z"), ({"vcc_tol": 5}, "a module takes 3.46 V"),
    ({"tx_caps": ["GRM21BR61A226ME44L"]}, "tx_caps: a ceramic of 100 nF is missing"),
    ({"r_scl": "1k"}, "SCL: pull-up"), ({"r_rs0": "100k"}, "outside of 4.7k to 10k"),
    ({"control": ["GND", *CONTROL[1:]]}, "TX_FAULT can't be tied"), ({"control": ["A"]}, "give eight names"),
    ({"control": [*CONTROL[:5], "GND", "RS0", "RS1"], "r_tx_disable": "4.7k"}, "tied to GND and has a pull-up"),
    ({"data": ["A", "B"]}, "give four names"), ({"data": ["A", "A", "B", "C"]}, "must be different"),
    ({"ports": 2, "bus": "SFP"}, "all ports have the same nets"), ({"bus": "S FP"}, "letters, digits"),
    ({"data_label": "bus"}, "data_label='bus'"), ({"r_sda": "none", "strict": True}, "SDA has no pull-up here")])
def test_wrong_options_are_refused(options: dict[str, Any], message: str) -> None:
    with pytest.raises(DesignError, match=re.escape(message)):
        SfpPorts(**options)


@pytest.mark.parametrize("options, message", [
    ({"control": [*CONTROL[:5], "-", "RS0", "RS1"]}, "keeps the transmitter off"),
    ({"l_tx": "IHLP1212BZEZ1R0M1Z"}, "VCCT: the filter starts at"),
    ({"host_caps": ["GRM155R71C104KA88D"]}, "under 22 uF")])
def test_warnings(options: dict[str, Any], message: str) -> None:
    assert message in "\n".join(SfpPorts(**options).warnings)


def test_a_part_of_another_kind() -> None:
    with pytest.raises(ValueError, match="is in gigalib as: sfp_connector. Expected: sfp_cage"):
        SfpPorts(cage="UE75-A20-3000T")


def test_command_line(tmp_path: Any, capsys: pytest.CaptureFixture[str]) -> None:
    out, fragment = tmp_path / "s.kicad_sch", tmp_path / "s.txt"
    main(SfpPorts, ["--ports", "2", "--control", *CONTROL[:5], "GND", "-", "-", "--tx-caps", "2xGRM21BR61A226ME44L", "GRM155R71C104KA88D",
                    "-o", str(out), "--paste", str(fragment)])
    text = capsys.readouterr().out
    assert "J1 and J2 UE75-A20-3000T, cage J3 U77-A2114-200T" in text and "0.96 A" in text
    assert fragment.read_text(encoding="utf-8").startswith("(lib_symbols")
