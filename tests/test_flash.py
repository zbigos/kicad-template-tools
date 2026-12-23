"""QSPI flash: part numbers, connections, checks."""
import dataclasses
import re
from typing import Any

import pytest
from helpers import QSPI_FLASH

from flash_parts import FAMILIES, Flash, read_part
from kicad_blocks import DesignError, main
from qspi_flash_gen import QspiFlash


def part(mpn: str) -> Flash:
    found = read_part(mpn)
    assert isinstance(found, Flash), found
    return found


def test_the_committed_example_is_up_to_date() -> None:
    example = QSPI_FLASH / "qspi_flash.kicad_sch"
    assert QspiFlash().schematic(example.stem) == example.read_text(encoding="utf-8")


def test_every_option_is_documented() -> None:
    docs = (QSPI_FLASH / "README.md").read_text(encoding="utf-8")
    names = {f.name for f in dataclasses.fields(QspiFlash)} | {"output", "paste", "gigalib"}
    assert {n for n in names if f"`--{n.replace('_', '-')}`" not in docs} == set()


@pytest.mark.parametrize("mpn, mbit, package, qe", [
    ("W25Q16JVSNIQ", 16, "SOIC-8 150 mil", True), ("W25Q16JVSSIM", 16, "SOIC-8 208 mil", False),
    ("W25Q128JVSIQ", 128, "SOIC-8 208 mil", True), ("W25Q128JVPIN", 128, "WSON-8 6x5 mm", True),
    ("W25Q32JVZEIQ TR", 32, "WSON-8 8x6 mm", True), ("W25Q256JVEIQ", 256, "WSON-8 8x6 mm", True),
    ("GD25Q64ESIGR", 64, "SOIC-8 208 mil", False), ("GD25Q128EYIG", 128, "WSON-8 8x6 mm", False),
    ("IS25LP016D-JNLE", 16, "SOIC-8 150 mil", None), ("IS25LP064D-JBLE", 64, "SOIC-8 208 mil", False),
    ("IS25LP128F-QKLA3", 128, "WSON-8 6x5 mm", True), ("MX25L3233FM1I-08Q", 32, "SOIC-8 150 mil", False),
    ("MX25L12833FZ2I-10G", 128, "WSON-8 8x6 mm", False)])
def test_part_numbers(mpn: str, mbit: int, package: str, qe: bool | None) -> None:
    f = part(mpn)
    assert (f.mbit, f.package.name, f.qe) == (mbit, package, qe)


def test_the_tables_are_consistent() -> None:
    for f in FAMILIES:
        assert {p for _, packages in f.sizes.values() for p in packages.split()} == set(f.packages)
        assert part(f.example).maker == f.maker


@pytest.mark.parametrize("mpn, message", [
    ("W25Q16JV", "not a complete part number"), ("W25Q80DVSNIG", "not a complete part number"), ("24LC256", "Examples: W25Q16JVSNIQ"),
    ("W25Q64JVSNIQ", "doesn't list package SN for this size"), ("GD25Q128ETIG", "only S, Q, W, Y")])
def test_unknown_part_numbers(mpn: str, message: str) -> None:
    with pytest.raises(DesignError, match=re.escape(message)):
        QspiFlash(part=mpn)


def test_connections() -> None:
    """Each named wire is on the row of its pin, in the order CS, CLK, IO0 to IO3 = pins 1, 6, 5, 2, 3, 7."""
    text = re.sub(r"\s+", " ", QspiFlash().schematic())
    rows = {name: float(y) for name, y in re.findall(r'\(label "RP_QSPI\.(\w+)" \(at \S+ (\S+) ', text)}
    top = float(re.findall(r'\(lib_id "a7_board:QSPI_Flash_8"\) \(at \S+ (\S+) 0\)', text)[0])
    pins = {int(n): top - float(y) for y, n in re.findall(
        r'\(pin \w+ line \(at -11\.43 (\S+) 0\) \(length 2\.54\) \(name "[^"]+" .{0,60}?\) \(number "(\d)"', text)}
    assert {n: round(pins[p], 2) for n, p in (("SS", 1), ("SCLK", 6), ("SD0", 5), ("SD1", 2), ("SD2", 3), ("SD3", 7))} == rows


def test_exposed_pad_and_pullup() -> None:
    d = QspiFlash(part="W25Q128JVPIQ", r_cs="10k")
    assert 'QSPI_Flash_8_EP"' in d.schematic() and "ERJ2RKF1002X" in d.schematic() and "WSON-8 6x5 mm" in d.summary()
    assert "_EP" not in QspiFlash().schematic() and "Reference" in QspiFlash().schematic()


def test_the_bus_has_the_names_of_the_microcontrollers_and_the_fpga() -> None:
    from artix7_io_gen import Pins
    from rp2350_gen import Rp2350
    assert QspiFlash().bus_label() == Rp2350().flash()
    fpga = {g.net(w) for g in Pins().groups if g.alias == "FLASH" for w in g.wires}
    assert set(QspiFlash(bus="QSPI", signals=["CS_N", "CCLK", "DQ0", "DQ1", "DQ2", "DQ3"]).nets) == fpga


@pytest.mark.parametrize("options, message", [
    ({"vdd": 1.8}, "works from 2.7 to 3.6 V, not at 1.8 V"), ({"part": "GD25Q16EEIG"}, "KiCad has no footprint for USON-8 2x3 mm"),
    ({"part": "GD25Q16EWIG", "strict": True}, "compare it with the datasheet"), ({"vdd_caps": ["GRM1555C1H150JA01D"]}, "100 nF"),
    ({"signals": ["A", "B"]}, "six different names"), ({"signals": ["A"] * 6}, "six different names"),
    ({"bus": "Q SPI"}, "letters, digits"), ({"label": "bus"}, "label='bus'"), ({"r_cs": "27"}, "outside the sane")])
def test_wrong_options_are_refused(options: dict[str, Any], message: str) -> None:
    with pytest.raises(DesignError, match=re.escape(message)):
        QspiFlash(**options)


def test_command_line(tmp_path: Any, capsys: pytest.CaptureFixture[str]) -> None:
    main(QspiFlash, ["--part", "GD25Q16EEIG", "--footprint", "my:USON", "-o", str(tmp_path / "f.kicad_sch")])
    text = capsys.readouterr().out
    assert "GigaDevice GD25Q16EEIG, U2: 16 Mbit" in text and "Footprint my:USON" in text and "/WP and /HOLD" in text
