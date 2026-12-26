"""The generic connector: what each pin gets, and what is refused."""
import re

import pytest
from conn_gen import Conn

from kicad_blocks import DesignError
from kicad_blocks.sexpr import dump


def problems(**options: object) -> str:
    with pytest.raises(DesignError) as error:
        Conn(**options)        # type: ignore[arg-type]
    return "\n".join(error.value.problems)


def test_default_parts_and_buses() -> None:
    d = Conn()
    assert [p.mpn for p in d.nets[1].parts.values()][1:] == ["BLM18SP221SN1D", "GRM155R71C104KA88D"]
    assert d.nets[1].parts["tvs"].mpn == "PTVS5V0P1UP"      # the lowest standoff 5 % above 3.3 V
    assert d.bus_name("SPI") == "SPI{SCK MOSI MISO CS_N}"
    assert 'SPI{SCK MOSI MISO CS_N}' in d.schematic()


def test_a_vector_bus_from_a_range() -> None:
    d = Conn(size="1x05", pins=["1-4=D[4..7]", "5=GND"])
    assert d.bus_name("D") == "D[4..7]"
    assert [n.name for _, n in d.buses()["D"]] == ["D4", "D5", "D6", "D7"]


@pytest.mark.parametrize("shell, pin, library", [("none", None, "Connector_Generic:"), ("shield", "SH", "_Shielded:"),
                                                 ("mp", "MP", "_MountingPin:")])
def test_the_symbol_variants(shell: str, pin: str | None, library: str) -> None:
    text = dump(Conn(shell=shell).library_symbol())
    assert library in text
    assert (f'"{pin}"' in text) if pin else ('"SH"' not in text and '"MP"' not in text)


def test_shell_through_rc() -> None:
    text = Conn(shell="shield", shell_rc=True).schematic()
    assert "GRM31BR73A472KW01L" in text and "J1_SHELL" in text


@pytest.mark.parametrize("pins, expected", [
    (["11=A"], "pins 1 to 10"),
    (["1=A", "1=B"], "listed twice"),
    (["1=+5V:esd"], "not for a power pin"),
    (["1=A:tvs"], "not for a signal pin"),
    (["1=GND:esd"], "take no parts"),
    (["1-3=A"], "a signal is on one pin"),
    (["1-3=D[0..3]"], "3 pins and 4 members"),
    (["1=+5V:fb", "2=+5V"], "give them the same parts"),
    (["1=D[0]", "2=D[2]"], "without gaps"),
    (["1=+12V:fb,i=5"], "is rated"),
    (["1=+12V:tvs=PTVS5V0P1UP"], "stands 5 V"),
    (["1=VBUS:cap"], "say the voltage"),
    (["1=A:frobnicate"], "unknown frobnicate"),
    (["1=A:r=33R,fb"], "one series part"),
])
def test_refused(pins: list[str], expected: str) -> None:
    assert expected in problems(pins=pins)


@pytest.mark.parametrize("mpn, packages", [("PESD5V0L4UF", 2), ("PESD12VL2BT", 3), ("PUSB3AB4", 2),
                                           ("PRTR5V0U4D", 2), ("NUP1301", 5)])
def test_arrays_share_packages(mpn: str, packages: int) -> None:
    pins = [f"{i}={name}:esd={mpn}" for i, name in enumerate("ABCDE", 1)]
    d = Conn(size="1x06", pins=[*pins, "6=GND"])
    placed = re.findall(rf'\(lib_id "[^"]*:{mpn}"\)', d.schematic())
    assert len(placed) == packages
    assert any("stay unused" in w for w in d.warnings) == (packages * d.array_use()[(1, mpn)][1] > 5)


@pytest.mark.parametrize("mpn", ["IP4234CZ6", "MMBZ12VDL", "PESD5V0X1BT"])
def test_arrays_without_a_common_ground_are_refused(mpn: str) -> None:
    assert "array with a common GND" in problems(pins=[f"1=A:esd={mpn}"])


def test_rail_to_rail_needs_a_high_enough_rail() -> None:
    assert "under the pin" in problems(pins=["1=A:esd=PRTR5V0U4D,v=5"], pull_rail="+3V3")


def test_all_problems_at_once() -> None:
    found = problems(pins=["11=A", "1=GND:esd"])
    assert "pins 1 to 10" in found and "take no parts" in found


def test_warnings() -> None:
    d = Conn(pins=["1=A"])
    assert any("no pin is GND" in w for w in d.warnings)
    assert any("ESD" in w for w in d.warnings)
    with pytest.raises(DesignError):
        Conn(pins=["1=A"], strict=True)
