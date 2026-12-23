"""RP2040 and RP2350: connections, GPIO entries, checks."""
import dataclasses
import re
from pathlib import Path
from typing import Any

import pytest
from helpers import RP2040, RP2350

from kicad_blocks import DesignError, library_pins, main
from kicad_rp import Chip, Microcontroller
from kicad_rp.chip import chip_symbol
from kicad_rp.clock import usb_error
from kicad_rp.gpio import read_use
from kicad_rp.layout import gpio_rows
from rp2040_gen import RP2040 as RP2040_CHIP
from rp2040_gen import Rp2040
from rp2350_gen import Rp2350
from rp2350_pins import CHIPS

BOARD = ["0=UART_RX", "1=UART_TX", "4-11=DATA", "16-19=JTAG:TDI,TDO,TCK,TMS", "20=PROG"]


def flat(d: Microcontroller) -> str:
    return re.sub(r"\s+", " ", d.schematic())


def labels(d: Microcontroller, kind: str = "label") -> set[str]:
    return set(re.findall(rf'\({kind} "([^"]+)"', flat(d)))


def pin_nets(d: Microcontroller) -> dict[str, set[str]]:
    """"U1.20" -> the labels and power symbols it is wired to, and the other pins as "Y1.1"."""
    text = flat(d)
    groups: list[tuple[set[tuple[float, float]], set[str]]] = []
    wires = [((float(a), float(b)), (float(c), float(e))) for a, b, c, e in re.findall(
        r"\(wire \(pts \(xy (\S+) (\S+)\) \(xy (\S+) (\S+)\)", text)]
    items: Any = d._sheet("x", "").body(d.library_symbol())
    library = {str(s[1]): library_pins(s) for s in items[0][1:]}
    points: list[tuple[tuple[float, float], str]] = [
        ((float(x), float(y)), name) for name, x, y in re.findall(
            r'\((?:global_|hierarchical_)?label "([^"{\[]+)" (?:\(shape \w+\) )?\(at (\S+) (\S+) ', text)]
    for item in (i for i in items[1:] if i[0] == "symbol"):
        _, x, y, turn = item[2]
        ref = next(str(c[2]) for c in item if c[0] == "property" and str(c[1]) == "Reference")
        for p in library[str(item[1][1])]:
            dx, dy = {0: (p.x, -p.y), 90: (-p.y, -p.x), 180: (-p.x, p.y), 270: (p.y, p.x)}[int(turn)]
            name = str(item[1][1]).split(":")[1] if ref.startswith("#") else f"{ref}.{p.number}"
            points.append(((round(x + dx, 3), round(y + dy, 3)), name))
    for a, b in wires:
        touching = [g for g in groups if a in g[0] or b in g[0]]
        merged: tuple[set[tuple[float, float]], set[str]] = ({a, b}, set())
        for g in touching:
            merged[0].update(g[0])
            groups.remove(g)
        groups.append(merged)
    for at, name in points:
        for ends, names in groups:
            if at in ends or any(is_on(at, w) for w in wires if w[0] in ends):
                names.add(name)
    return {n: names for _, names in groups for n in names if "." in n and n[0] in "UXYRCJL" and n[1].isdigit()}


def is_on(p: tuple[float, float], wire: tuple[tuple[float, float], tuple[float, float]]) -> bool:
    (ax, ay), (bx, by) = wire
    return min(ax, bx) <= p[0] <= max(ax, bx) and min(ay, by) <= p[1] <= max(ay, by)


FAMILIES = pytest.mark.parametrize("cls, folder", [(Rp2040, RP2040), (Rp2350, RP2350)])


@FAMILIES
def test_the_committed_example_is_up_to_date(cls: type[Microcontroller], folder: Path) -> None:
    example = folder / f"{cls.KEY}_microcontroller.kicad_sch"
    assert cls().schematic(example.stem) == example.read_text(encoding="utf-8")


@FAMILIES
def test_every_option_is_documented(cls: type[Microcontroller], folder: Path) -> None:
    docs = (folder / "README.md").read_text(encoding="utf-8")
    names = {f.name for f in dataclasses.fields(cls)} | {"output", "paste", "gigalib"}
    assert {n for n in names if f"`--{n.replace('_', '-')}`" not in docs} == set()


@pytest.mark.parametrize("chip, pins, gpios", [(RP2040_CHIP, 57, 30), (CHIPS["RP2350A"], 61, 30), (CHIPS["RP2354A"], 61, 30),
                                               (CHIPS["RP2350B"], 81, 48), (CHIPS["RP2354B"], 81, 48)])
def test_symbol_has_every_pin_once(chip: Chip, pins: int, gpios: int) -> None:
    drawn = library_pins(chip_symbol(chip, gpio_rows(chip, [])))
    assert sorted(int(p.number) for p in drawn) == list(range(1, pins + 1))
    assert len(chip.gpios) == gpios and all(chip.numbers.values())
    assert len({(p.x, p.y) for p in drawn}) == len(chip.numbers) == len(chip.left) + 6 + gpios


def test_rp2350_pins_that_the_guide_shows() -> None:
    """Hardware design with RP2350, Figure 3 and 2.2.1."""
    a, b = CHIPS["RP2350A"].numbers, CHIPS["RP2350B"].numbers
    assert [a[n] for n in ("VREG_AVDD", "VREG_PGND", "VREG_LX", "VREG_VIN", "VREG_FB")] == [(46,), (47,), (48,), (49,), (50,)]
    assert (a["USB_OTP_VDD"], a["QSPI_IOVDD"], b["USB_OTP_VDD"], b["QSPI_IOVDD"]) == ((53,), (54,), (68,), (69,))
    assert (a["DVDD"], b["DVDD"], a["GPIO29_ADC3"], b["GPIO47_ADC7"]) == ((6, 23, 39), (10, 32, 51), (43,), (58,))


def test_core_regulator() -> None:
    nets = pin_nets(Rp2350())
    assert nets["U1.48"] == {"U1.48", "U1_LX", "L1.2"}                      # the dot is at the output
    assert nets["L1.1"] == {"L1.1", "U1_1V1", "U1.50", "U1.6", "U1.23", "U1.39", "C11.1", "C12.1", "C13.1", "C14.1"}
    assert nets["U1.46"] == {"U1.46", "U1_AVDD", "R5.2", "C15.1"} and "R5.1" in nets
    assert nets["U1.47"] == {"U1.47", "U1.61", "GND"}
    assert nets["U1.49"] == {"+3V3"} | {f"U1.{n}" for n in (1, 11, 20, 30, 38, 45, 54, 53, 44, 49)} | {
        f"C{n}.1" for n in range(1, 11)}
    assert nets["U1.21"] == {"U1.21", "U1_XIN", "Y1.1", "C16.1"} and nets["U1.22"] == {"U1.22", "U1_XOUT", "R2.1"}


def test_big_package() -> None:
    d = Rp2350(part="RP2354B", gpio=["32-47=DATA", "0=UART_TX"], ref_u=3)
    nets = pin_nets(d)
    assert nets["U3.40"] == {"U3.40", "DATA0"} and nets["U3.58"] == {"U3.58", "DATA15"} and nets["U3.77"] == {"U3.77", "UART_TX"}
    assert len(d.c_vdd) == 11 and "2 MB of flash are inside" in d.summary()


def test_crystal_resistor_is_in_series() -> None:
    nets = pin_nets(Rp2040())
    assert nets["U1.20"] == {"U1.20", "U1_XIN", "Y1.1", "C13.1"}
    assert nets["U1.21"] == {"U1.21", "U1_XOUT", "R2.1"}
    assert nets["R2.2"] == {"R2.2", "U1_XTAL", "Y1.3", "C14.1"}
    assert nets["Y1.2"] == {"Y1.2", "GND"} and nets["Y1.4"] == {"Y1.4", "GND"}


def test_connections() -> None:
    nets = pin_nets(Rp2040())
    supply = {f"U1.{n}" for n in (1, 10, 22, 33, 42, 49, 48, 43, 44)}
    assert supply | {"+3V3"} | {f"C{n}.1" for n in range(1, 10)} == nets["U1.1"]
    assert nets["U1.45"] == {"U1.45", "U1.23", "U1.50", "U1_1V1", "C10.1", "C11.1", "C12.1"}
    assert nets["U1.26"] == {"U1.26", "RP_RUN", "R1.2"} and nets["R1.1"] == {"R1.1", "+3V3"}
    assert nets["U1.19"] == {"U1.19", "U1.57", "GND"}
    assert nets["U1.47"] == {"U1.47", "R3.1", "U1_USB_DP"} and nets["R3.2"] == {"R3.2", "USB_DP"}
    assert nets["U1.24"] == {"U1.24", "J1.1", "U1_SWCLK"} and nets["J1.2"] == {"J1.2", "GND"}


def test_gpios() -> None:
    d = Rp2040(gpio=BOARD, labels=["JTAG=local", "PROG=hierarchical"])
    nets = pin_nets(d)
    assert nets["U1.2"] == {"U1.2", "UART_RX"} and nets["U1.6"] == {"U1.6", "DATA0"}
    assert nets["U1.14"] == {"U1.14", "DATA7"} and nets["U1.28"] == {"U1.28", "JTAG.TDO"}
    assert labels(d, "global_label") == {"UART_RX", "UART_TX", "DATA[0..7]", "RP_RUN", "USB_DP", "USB_DN"}
    assert "JTAG{TDI TDO TCK TMS}" in labels(d) and labels(d, "hierarchical_label") == {"PROG"}
    assert flat(d).count("(no_connect") == 30 - 15


def test_options() -> None:
    d = Rp2040(run_tied=True, no_usb=True, no_swd_header=True, name="MCU", qspi_type="global", no_netclasses=True)
    nets = pin_nets(d)
    assert "+3V3" in nets["U1.26"] and nets["U1.24"] == {"U1.24", "MCU_SWCLK"} and "U1.47" not in nets
    assert labels(d, "global_label") == {"MCU_QSPI{SS SCLK SD[0..3]}", "MCU_SWCLK", "MCU_SWDIO"}
    assert "netclass_flag" not in flat(d) and "SWD_1x03" not in flat(d)


@pytest.mark.parametrize("text, message", [
    ("30=A", "GPIO0 to GPIO29"), ("5-3=A", "GPIO0 to GPIO29"), ("A=5", "write 20=NET"), ("3", "write 20=NET"),
    ("0-3=A:X,Y", "4 pins but 2 names"), ("0-1=A:X,X", "given twice")])
def test_wrong_gpio_entries(text: str, message: str) -> None:
    found = read_use(text, 30)
    assert isinstance(found, str) and message in found


@pytest.mark.parametrize("options, message", [
    ({"gpio": ["0-3=A", "3=B"]}, "GPIO3 is used by A and B"), ({"gpio": ["0=A", "1=A"]}, "Net A is on several pins"),
    ({"gpio": ["0=USB_DP"]}, "Net USB_DP is on several pins"), ({"labels": ["X=local"]}, "no GPIO is used for X"),
    ({"labels": ["X"]}, "use NAME=type"), ({"label": "bus"}, "label type bus"), ({"usb_type": "bus"}, "usb_type='bus'"),
    ({"name": "R P"}, "name='R P'"), ({"usb_nets": ["A"]}, "give two names"),
    ({"vreg_out_cap": "GRM155R71C104KA88D"}, "the core regulator needs 1 uF"),
    ({"r_usb": "1k"}, "the datasheet specifies 27 Ohm"), ({"r_xtal": "10k"}, "guide specifies 1 kOhm"),
    ({"xtal_caps": ["GRM155R71C104KA88D"] * 2}, "needs a load of 10 pF"), ({"xtal_caps": ["GRM1555C1H150JA01D"]}, "give two"),
    ({"core_net": "+3V3"}, "+3V3 is on several pins"),
    ({"clock": "ABM8-16.000MHZ-B2-T"}, "takes 5 to 15 MHz from a crystal"), ({"clock": "ASFLMB-60.000MHZ-LC-T"}, "takes 5 to 50 MHz"),
    ({"clock": "ASD1-12.000MHZ-EC-T"}, "works from 2.85 to 3.15 V"), ({"clock": "ABM8-13.000MHZ-B2-T", "strict": True}, "only works with 12 MHz"),
    ({"r_run": "27"}, "outside the sane"), ({"vdd_caps": ["GRM155R71C104KA88D"], "strict": True}, "1 capacitors")])
def test_wrong_options_are_refused(options: dict[str, Any], message: str) -> None:
    with pytest.raises(DesignError, match=re.escape(message)):
        Rp2040(**options)


@pytest.mark.parametrize("options, message", [
    ({"part": "RP2350C"}, "use RP2350A, RP2350B, RP2354A, RP2354B"), ({"gpio": ["30=A"]}, "GPIO0 to GPIO29"),
    ({"vreg_in_cap": "GRM155R61C105KA12D"}, "asks for 4.7 uF or more"), ({"vreg_out_cap": "GRM155R61C105KA12D"}, "+/-20 %"),
    ({"inductor": "IHTH0750IZEB470M51"}, "asks for 3.3 uH +/-20 %"), ({"inductor": "IHTH0750IZEB470M51", "strict": True}, "no polarity mark"),
    ({"avdd_cap": "GRM155R61C105KA12D"}, "the filter needs 4.7 uF"), ({"r_avdd": "10k"}, "guide specifies 33 Ohm"),
    ({"dvdd_caps": ["GRM155R71C104KA88D"] * 3, "strict": True}, "has no 4.7 uF"),
    ({"dvdd_caps": ["GRM155R61A475MEAAD"], "strict": True}, "1 capacitors of 100 nF or more for 3 pins")])
def test_wrong_rp2350_options_are_refused(options: dict[str, Any], message: str) -> None:
    with pytest.raises(DesignError, match=re.escape(message)):
        Rp2350(**options)


def test_external_core_supply() -> None:
    """RP2040 datasheet 2.9.7.2; RP2350 datasheet 6.3.7, Figure 24."""
    d = Rp2040(core_net="+1V1")
    nets = pin_nets(d)
    assert "U1.45" not in nets and nets["U1.23"] == {"U1.23", "U1.50", "+1V1", "C10.1", "C11.1"}
    assert "+3V3" in nets["U1.44"] and nets["Y1.1"] == {"Y1.1", "U1.20", "U1_XIN", "C12.1"}
    e = Rp2350(core_net="+1V1")
    nets = pin_nets(e)
    assert "U1.48" not in nets and nets["U1.50"] == {"U1.50", "GND"} and nets["U1.47"] == {"U1.47", "U1.61", "GND"}
    assert nets["U1.6"] == {"U1.6", "U1.23", "U1.39", "+1V1", "C11.1", "C12.1", "C13.1"}
    assert {"U1.46", "U1.49", "+3V3"} <= nets["U1.1"] and not {"L1.1", "R5.1"} & set(nets)
    assert "inductor" not in e.summary() and "until software turns it off" in e.summary()


@pytest.mark.parametrize("d", [Rp2040(clock="ASE-12.000MHZ-L-C-T"), Rp2350(clock="ASEMB-12.000MHZ-LC-T")])
def test_oscillator(d: Microcontroller) -> None:
    nets, chip = pin_nets(d), d.chip.numbers
    c = f"C{d.first_clock_cap}"
    assert nets["X1.3"] == {"X1.3", f"U1.{chip['XIN'][0]}", "U1_XIN"} and f"U1.{chip['XOUT'][0]}" not in nets
    assert nets["X1.4"] == {"X1.4", "X1.1", "+3V3", f"{c}.1"} and nets["X1.2"] == {"X1.2", "GND"}
    assert nets["R2.2"] == {"R2.2", "USB_DP"} and not d.warnings            # no resistor for a crystal


@pytest.mark.parametrize("mpn, caps", [("ABM8-272-T3", "GRM1555C1H150JA01D"), ("ABM8-12.000MHZ-B2-T", "GCM1555C1H300JA16D"),
                                       ("ABM10-166-12.000MHZ-T3", "GRM1555C1H100JA01D")])
def test_load_capacitors_follow_the_crystal(mpn: str, caps: str) -> None:
    d = Rp2040(clock=mpn)
    assert [c.mpn for c in d.c_clock] == [caps] * 2
    assert any("only recommends the ABM8-272-T3" in w for w in d.warnings) == (mpn != "ABM8-272-T3")


def test_frequencies() -> None:
    """25 MHz: 25 / 5 x 192 / 20 = 48. 26 MHz can't be exact, because 13 is not a factor of any divider."""
    assert usb_error(12e6) == usb_error(25e6) == 0 < usb_error(26e6) < 2.5e-3
    d = Rp2350(clock="ABM8-25.000MHZ-B2-T")
    assert any("BOOTSEL_PLL_CFG" in w for w in d.warnings) and not any("ppm" in w for w in d.warnings)
    assert not any("MHz" in w for w in Rp2350(clock="ASE-26.000MHZ-LR", no_usb=True).warnings)


@pytest.mark.parametrize("mpn, message", [("AK2DAF1-156.2500T", "A CMOS output is needed"), ("ERJ2RKF1002X", "is in gigalib as: resistor"),
                                          ("ABM8-114.285MHZ-T", "crystal for its 3rd overtone")])
def test_parts_that_are_no_clock(mpn: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        Rp2040(clock=mpn)


def test_command_line(tmp_path: Any, capsys: pytest.CaptureFixture[str]) -> None:
    main(Rp2040, ["--gpio", *BOARD, "--ref-u", "6", "-o", str(tmp_path / "a.kicad_sch"), "--paste", str(tmp_path / "a.txt")])
    text = capsys.readouterr().out
    assert "GPIO16-19: JTAG{TDI TDO TCK TMS} (global)" in text and "10.5 pF load, wants 10 pF" in text
    assert "bus_alias" not in (tmp_path / "a.txt").read_text()
