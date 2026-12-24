"""QSPI flash: part numbers, connections, checks."""
import dataclasses
import re
from typing import Any

import pytest
from helpers import QSPI_FLASH

from kicad_blocks import DesignError, library_pins, main
from kicad_blocks.parts import flash, gigalib
from kicad_blocks.symbols import gigalib_symbol
from qspi_flash_gen import QspiFlash


def test_the_committed_example_is_up_to_date() -> None:
    example = QSPI_FLASH / "qspi_flash.kicad_sch"
    assert QspiFlash().schematic(example.stem) == example.read_text(encoding="utf-8")


def test_every_option_is_documented() -> None:
    docs = (QSPI_FLASH / "README.md").read_text(encoding="utf-8")
    names = {f.name for f in dataclasses.fields(QspiFlash)} | {"output", "paste", "gigalib"}
    assert {n for n in names if f"`--{n.replace('_', '-')}`" not in docs} == set()


@pytest.mark.parametrize("mpn, mbit, supply, package", [
    ("W25Q16JVSNIQ", 16, (2.7, 3.6), "SOIC-8 150mil"), ("W25Q128JVPIQ", 128, (2.7, 3.6), "WSON-8 6x5"),
    ("GD25Q64ESIG", 64, (2.7, 3.6), "SOIC-8 208mil"), ("IS25LP064D-JBLE", 64, (2.3, 3.6), "SOIC-8 208mil"),
    ("MX25L12833FZ2I-10G", 128, (2.7, 3.6), "WSON-8 8x6")])
def test_part_numbers(mpn: str, mbit: int, supply: tuple[float, float], package: str) -> None:
    f = flash(mpn)
    assert (f.mbit, f.supply, f.fields["Package"]) == (mbit, supply, package)


def test_every_flash_in_gigalib_fits_the_drawing() -> None:
    """The wires are drawn to fixed rows, so all symbols need the same pins in the same places."""
    rows = {"1": 0, "6": 1, "5": 2, "2": 3, "3": 4, "7": 5, "8": 0, "9": 4, "4": 5}
    parts = gigalib().db.search(category="ic", filters={"Function": "QSPI NOR flash"}, limit=1000)["results"]
    assert len(parts) > 200
    seen = set()
    for row in parts:
        f = flash(row["mpn"])
        kind = (f.symbol.split(":")[0], f.fields["Pinout"])
        if kind in seen:
            continue
        seen.add(kind)
        symbol: Any = gigalib_symbol(f.symbol)
        pins = {p.number: (p.x, round(-p.y / 2.54, 3)) for p in library_pins(symbol)}
        assert pins == {n: (11.43 if n in "894" else -11.43, r) for n, r in rows.items() if n != "9" or "9:EP" in kind[1]}


@pytest.mark.parametrize("mpn, message", [
    ("W25Q16JV", "not in gigalib"), ("24LC256", "not in gigalib"), ("ERJ2RKF1002X", "is in gigalib as: resistor"),
    ("MX25L1606EM1I-12G", "has no quad mode")])
def test_other_part_numbers(mpn: str, message: str) -> None:
    with pytest.raises(ValueError, match=re.escape(message)):
        QspiFlash(part=mpn)


def test_connections() -> None:
    """Each named wire is on the row of its pin, in the order CS, CLK, IO0 to IO3 = pins 1, 6, 5, 2, 3, 7."""
    text = re.sub(r"\s+", " ", QspiFlash().schematic())
    rows = {name: float(y) for name, y in re.findall(r'\(label "RP_QSPI\.(\w+)" \(at \S+ (\S+) ', text)}
    top = float(re.findall(r'\(lib_id "Winbond_Flash:W25Q16JVSNIQ"\) \(at \S+ (\S+) 0\)', text)[0])
    pins = {int(n): top - float(y) for y, n in re.findall(
        r'\(pin \w+ line \(at -11\.43 (\S+) 0\) \(length 2\.54\) \(name "[^"]+" .{0,60}?\) \(number "(\d)"', text)}
    assert {n: round(pins[p], 2) for n, p in (("SS", 1), ("SCLK", 6), ("SD0", 5), ("SD1", 2), ("SD2", 3), ("SD3", 7))} == rows


def test_exposed_pad_and_pullup() -> None:
    d = QspiFlash(part="W25Q128JVPIQ", r_cs="10k")
    assert '(name "EP"' in d.schematic() and "ERJ2RKF1002X" in d.schematic() and "WSON-8 6x5" in d.summary()
    assert '(name "EP"' not in QspiFlash().schematic()
    assert "WARNING" not in d.summary() and QspiFlash(part="GD25LQ16EWIG", vdd=1.8, vdd_net="+1V8").has_pad


def test_the_bus_has_the_names_of_the_microcontrollers_and_the_fpga() -> None:
    from artix7_io_gen import Pins
    from rp2350_gen import Rp2350
    assert QspiFlash().bus_label() == Rp2350().flash()
    fpga = {g.net(w) for g in Pins().groups if g.alias == "FLASH" for w in g.wires}
    assert set(QspiFlash(bus="QSPI", signals=["CS_N", "CCLK", "DQ0", "DQ1", "DQ2", "DQ3"]).nets) == fpga


@pytest.mark.parametrize("options, message", [
    ({"vdd": 1.8}, "works from 2.7 to 3.6 V, not at 1.8 V"), ({"part": "GD25LQ16EWIG"}, "works from"),
    ({"vdd_caps": ["GRM1555C1H150JA01D"]}, "100 nF"),
    ({"signals": ["A", "B"]}, "six different names"), ({"signals": ["A"] * 6}, "six different names"),
    ({"bus": "Q SPI"}, "letters, digits"), ({"label": "bus"}, "label='bus'"), ({"r_cs": "27"}, "outside the sane")])
def test_wrong_options_are_refused(options: dict[str, Any], message: str) -> None:
    with pytest.raises(DesignError, match=re.escape(message)):
        QspiFlash(**options)


def test_command_line(tmp_path: Any, capsys: pytest.CaptureFixture[str]) -> None:
    main(QspiFlash, ["--part", "GD25Q16EWIG", "--footprint", "my:USON", "-o", str(tmp_path / "f.kicad_sch")])
    text = capsys.readouterr().out
    assert "GigaDevice GD25Q16EWIG, U2: 16 Mbit" in text and "Footprint my:USON" in text and "/WP and /HOLD" in text
