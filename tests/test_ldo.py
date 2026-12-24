"""The LDO templates: part numbers, thermal estimate, wiring, refused input."""
import dataclasses
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from helpers import LDOS, LINEAR

import lm1117_gen
import lm3480_gen
import tlv767_gen
import tlv1117_gen
import tps7a20_gen
from kicad_blocks import DesignError, main
from kicad_ldo import LinearRegulator
from netlist import nets

TEMPLATES: list[type[LinearRegulator]] = [lm1117_gen.Ldo, lm3480_gen.Ldo, tlv1117_gen.Ldo, tlv767_gen.Ldo,
                                          tps7a20_gen.Ldo]
C50V = "GRM21BR61H106KE43L"


@pytest.mark.parametrize("make, folder", list(zip(TEMPLATES, LDOS)), ids=lambda x: getattr(x, "PART", ""))
def test_example_and_documentation(make: type[LinearRegulator], folder: Path) -> None:
    example = folder / f"{make.KEY}_linear.kicad_sch"
    assert make().schematic(example.stem) == example.read_text(encoding="utf-8")
    docs = (folder / "README.md").read_text(encoding="utf-8")
    names = {f.name for f in dataclasses.fields(make)} - {"input_caps", "output_caps"}
    flags = {f"--{n.replace('_', '-')}" for n in names | {"cin", "cout", "output", "paste", "gigalib"}}
    assert {flag for flag in flags if f"`{flag}`" not in docs} == set()


@pytest.mark.parametrize("make, options, mpn", [
    (tps7a20_gen.Ldo, {}, "TPS7A2033PDBVR"), (tps7a20_gen.Ldo, {"package": "X2SON-4", "vout": 1.8}, "TPS7A2018PDQNR"),
    (tlv767_gen.Ldo, {}, "TLV76733DRVR"), (tlv767_gen.Ldo, {"rbot": "10k"}, "TLV76701DRVR"),
    (lm1117_gen.Ldo, {"package": "NDP"}, "LM1117IDTX-3.3/NOPB"),
    (tlv1117_gen.Ldo, {"part": "TLV1117-33CDCYR"}, "TLV1117-33CDCYR")])
def test_part_number_follows_voltage_and_package(make: Callable[..., LinearRegulator], options: dict[str, Any],
                                                 mpn: str) -> None:
    assert make(**options).ic.part.mpn == mpn


def test_thermal_estimate_needs_a_current() -> None:
    assert "RthJA" not in tps7a20_gen.Ldo().schematic()
    d = tps7a20_gen.Ldo(iout=0.2)
    watts = (5.25 - 3.3) * 0.2 + 5.25 * 0.002
    assert d.notes[-3:] == [
        "Loss at 0.2 A: (5.25 - 3.3) V x 0.2 A + 5.25 V x 2 mA = 0.401 W",
        f"RthJA needed: below {100 / watts:.3g} C/W for Tj 125 C at 25 C ambient",
        f"RthJA SOT-23-5: 187.1 C/W (datasheet), Tj {25 + watts * 187.1:.0f} C"]
    assert r"= 0.401 W\nRthJA needed" in d.schematic()
    assert "RthJA SOT-23-5: 60 C/W (given), Tj 49 C" in tps7a20_gen.Ldo(iout=0.2, rth_ja=60).summary()


def test_the_reference_of_an_adj_pin_is_across_the_upper_resistor() -> None:
    fb = lm1117_gen.Ldo(vout=9, vin=12).fb
    assert fb and (fb.top.ohms, fb.bottom.ohms) == (120, 750)
    with pytest.raises(DesignError, match="Rbot=.*Rtop=.* gives 2.500 V, wanted 9.000 V .* use Rbot="):
        lm1117_gen.Ldo(vout=9, vin=12, rtop="120R", rbot="120R")


@pytest.mark.parametrize("make, options, message", [
    (tps7a20_gen.Ldo, {"vin": 12}, "needs 1.6..6 V"), (tps7a20_gen.Ldo, {"vout": 3.4}, "no 3.4 V TPS7A20 in DBV"),
    (tps7a20_gen.Ldo, {"iout": 0.3, "vout": 1.8}, "Tj to .* RthJA would have to be below"),
    (tps7a20_gen.Ldo, {"package": "SOIC"}, "comes in DBV"),
    (tps7a20_gen.Ldo, {"part": "TLV76733DRVR"}, "not a TPS7A20"),
    (tps7a20_gen.Ldo, {"part": "TPS7A2018PDBVR"}, "makes 1.8 V, not 3.3 V"),
    (tps7a20_gen.Ldo, {"output_caps": ["GRM155R71C104KA88D"]}, "is 0.1 uF; the datasheet asks for 1 uF"),
    (tps7a20_gen.Ldo, {"output_caps": ["EEEFN1E330R"]}, "with a suitable ESR"),
    (tlv767_gen.Ldo, {"vout": 3.6}, "Dropout"), (tlv767_gen.Ldo, {"vout": 2, "rbot": "330k"}, "at least 5 uA"),
    (tlv767_gen.Ldo, {"vin": 3, "vout": 0.8, "iout": 0.9}, "limited to 0.8 A"),
    (tlv1117_gen.Ldo, {"output_caps": [C50V]}, "with a suitable ESR"),
    (tlv1117_gen.Ldo, {"output_caps": ["EEEFN1E330R"]}, "0.2 to 0.5 ohm"),
    (lm1117_gen.Ldo, {"vout": 13, "vin": 14.2, "vin_tol": 0}, "Dropout"),
    (lm1117_gen.Ldo, {"vout": 11, "vin": 14}, "rated 100 mW"),
    (lm3480_gen.Ldo, {"iout": 0.1}, "Tj to 2")])
def test_wrong_input_is_refused(make: Callable[..., LinearRegulator], options: dict[str, Any], message: str) -> None:
    with pytest.raises(DesignError, match=message):
        make(**options)


@pytest.mark.parametrize("make, options, ground, output", [
    (tlv767_gen.Ldo, {"package": "DGN", "vin": 6}, {"4", "6", "9"}, {"1", "2"}),
    (tlv767_gen.Ldo, {"vout": 2.0}, {"3", "5", "7"}, {"1"}), (lm1117_gen.Ldo, {}, {"1"}, {"2", "4"}),
    (lm1117_gen.Ldo, {"vout": 2.0}, set(), {"2", "4"})])
def test_wiring(make: Callable[..., LinearRegulator], options: dict[str, Any], ground: set[str],
                output: set[str]) -> None:
    d = make(**options)
    found = nets(d.schematic())

    def ic_pins(net: str) -> set[str]:
        return {pin.split(".")[1] for pin in found[net] if pin.startswith(f"U{d.ref_u}.")}
    assert (ic_pins("GND"), ic_pins(d.out_rail)) == (ground, output)


def test_command_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "v.kicad_sch"
    main(tlv767_gen.Ldo, ["--vout", "9", "--vin", "12", "--iout", "0.1", "--cout", f"3x{C50V}", "-o", str(out)])
    assert "TLV76701DRVR: +12V -> +9V @ 0.1 A" in capsys.readouterr().out
    text = out.read_text(encoding="utf-8")
    assert len(re.findall(r'\(reference "C\d+"\)', text)) == 4 and '"U1_FB_9V"' in text
