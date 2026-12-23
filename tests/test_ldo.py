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
import tps7a47_gen
from kicad_blocks import DesignError, main
from kicad_blocks.sexpr import parse
from kicad_ldo import LinearRegulator
from kicad_ldo.choice import series
from kicad_ldo.symbol import pin_list, places

TEMPLATES: list[type[LinearRegulator]] = [lm1117_gen.Ldo, lm3480_gen.Ldo, tlv1117_gen.Ldo, tlv767_gen.Ldo,
                                          tps7a20_gen.Ldo, tps7a47_gen.Ldo]
C50V = "GRM21BR61H106KE43L"
Point = tuple[float, float]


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
    (tps7a47_gen.Ldo, {}, "TPS7A4700RGWR"), (tps7a47_gen.Ldo, {"vout": 3.35}, "TPS7A4701RGWR"),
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


def test_voltage_pins() -> None:
    assert tps7a47_gen.Ldo().straps == ["1P6V", "0P2V", "0P1V"]
    # the datasheet's table 6-2
    for volts, pins in ((1.4, 0), (5, 2), (12, 4), (15, 3), (18, 5), (20.5, 8)):
        d = tps7a47_gen.Ldo(vout=volts, vin=24, vin_net="VIN", input_caps=[C50V], output_caps=[C50V] * 2)
        assert len(d.straps) == pins and d.fb is None
        assert 1.4 + sum(tps7a47_gen.STRAPS[p] for p in d.straps) / 10 == pytest.approx(volts)


def test_the_reference_of_an_adj_pin_is_across_the_upper_resistor() -> None:
    fb = lm1117_gen.Ldo(vout=9, vin=12).fb
    assert fb and (fb.top.ohms, fb.bottom.ohms) == (120, 750)
    with pytest.raises(DesignError, match="Rbot=.*Rtop=.* gives 2.500 V, wanted 9.000 V .* use Rbot="):
        lm1117_gen.Ldo(vout=9, vin=12, rtop="120R", rbot="120R")


@pytest.mark.parametrize("name", [t.PART for t in TEMPLATES])
def test_symbols_have_every_pin_once(name: str) -> None:
    for ic in series(name):
        _, pins = places(ic.part)
        assert [(number, pin) for number, pin, *_ in pins] == pin_list(ic.part)
        shown = [(x, y) for _, _, x, y, stacked in pins if not stacked]
        assert len(set(shown)) == len(shown)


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
    (tlv1117_gen.Ldo, {"output_caps": ["EEEFK1E100R"]}, "gives no ESR"),
    (lm1117_gen.Ldo, {"vout": 13, "vin": 14.2, "vin_tol": 0}, "Dropout"),
    (lm1117_gen.Ldo, {"vout": 11, "vin": 14}, "rated 100 mW"),
    (lm3480_gen.Ldo, {"iout": 0.1}, "Tj to 2"),
    (tps7a47_gen.Ldo, {"part": "TPS7A4700RGWR", "resistors": True}, "no FB pin"),
    (tps7a47_gen.Ldo, {"nr_cap": "GRM033R61E102KA01D"}, "at least 10 nF"),
    (tps7a47_gen.Ldo, {"vout_net": "+5V"}, "would be shorted"),
    (tps7a47_gen.Ldo, {"en_signal": "EN", "en_signal_type": "sheet"}, "use local, hierarchical, global")])
def test_wrong_input_is_refused(make: Callable[..., LinearRegulator], options: dict[str, Any], message: str) -> None:
    with pytest.raises(DesignError, match=message):
        make(**options)


def grounded_and_powered(d: LinearRegulator) -> tuple[set[str], set[str]]:
    """The IC's pins on GND and on the output rail, by following the wires."""
    items: Any = parse(d.schematic())

    def at(node: Any) -> Point:
        return round(float(node[1]), 2), round(float(node[2]), 2)
    wires = [(at(w[1][1]), at(w[1][2])) for w in items if w[0] == "wire"]

    def on(p: Point, w: tuple[Point, Point]) -> bool:
        (ax, ay), (bx, by) = w
        return min(ax, bx) <= p[0] <= max(ax, bx) and min(ay, by) <= p[1] <= max(ay, by)

    def reach(net: str) -> list[tuple[Point, Point]]:
        found: list[tuple[Point, Point]] = []
        todo = [at(s[2]) for s in items if s[0] == "symbol" and s[1][1] == f"a7_board:{net}"]
        while todo:
            p = todo.pop()
            # a wire that ends on another one connects; a crossing does not
            new = [w for w in wires if w not in found and (p in w or on(p, w))]
            found += new
            todo += [end for w in new for end in w]
            todo += [end for w in new for v in wires for end in v if v not in found and on(end, w)]
        return found
    ic = next(s for s in items if s[0] == "symbol" and str(d.ic.part.mpn) in str(s[1]).replace("_", "/"))
    x, y = at(ic[2])
    _, pins = places(d.ic.part)
    out = []
    for net in ("GND", d.out_rail):
        net_wires = reach(net)
        out.append({n for _, n, px, py, _ in pins
                    if any(on((round(x + px, 2), round(y + py, 2)), w) for w in net_wires)})
    return out[0], out[1]


@pytest.mark.parametrize("make, options, ground, output", [
    (tps7a47_gen.Ldo, {"output_caps": [C50V] * 5}, {"GND", "EP", "1P6V", "0P2V", "0P1V"}, {"OUT", "SENSE/FB"}),
    (tps7a47_gen.Ldo, {"resistors": True, "en_signal": "EN"}, {"GND", "EP"}, {"OUT"}),
    (tlv767_gen.Ldo, {"package": "DGN", "vin": 6}, {"GND", "EP"}, {"OUT", "SNS"}),
    (tlv767_gen.Ldo, {"vout": 2.0}, {"GND", "EP"}, {"OUT"}), (lm1117_gen.Ldo, {}, {"GND"}, {"OUT"}),
    (lm1117_gen.Ldo, {"vout": 2.0}, set(), {"OUT"})])
def test_wiring(make: Callable[..., LinearRegulator], options: dict[str, Any], ground: set[str],
                output: set[str]) -> None:
    assert grounded_and_powered(make(**options)) == (ground, output)


def test_command_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "v.kicad_sch"
    main(tlv767_gen.Ldo, ["--vout", "9", "--vin", "12", "--iout", "0.1", "--cout", f"3x{C50V}", "-o", str(out)])
    assert "TLV76701DRVR: +12V -> +9V @ 0.1 A" in capsys.readouterr().out
    text = out.read_text(encoding="utf-8")
    assert len(re.findall(r'\(reference "C\d+"\)', text)) == 4 and '"U1_FB_9V"' in text
    assert (LINEAR / "ldo_thermal.png").exists()
