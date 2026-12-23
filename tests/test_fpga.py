"""The Artix-7 template: grouping of the pins, capacitor counts, refused input."""
import dataclasses
import re
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
from helpers import ARTIX7

from artix7_drawing import groups
from artix7_gen import Supplies
from artix7_part import LIBRARY, library_text
from kicad_blocks import DesignError, library_pins, library_symbol, main
from kicad_blocks.sexpr import parse

TEXT = library_text(ARTIX7 / "symbols")
SYMBOLS = sorted(set(re.findall(r'\(symbol "(XC7A\d+T-[A-Z]+\d+)"', TEXT)))
Point = tuple[float, float]


def supplies(symbol: str, **options: Any) -> Supplies:
    """Any device, with the last bank on a rail of its own."""
    device, package = symbol.split("-")
    pins = library_pins(library_symbol(TEXT, f"{LIBRARY}:{symbol}"))
    banks = sorted({int(p.name[5:]) for p in pins if p.name.startswith("VCCO_")})
    vcco = [f"{','.join(map(str, banks[:-1]))}=3.3", f"{banks[-1]}=1.35"]
    return Supplies(part=f"{device}-2{package}I", vcco=vcco, **options)


def ball_nets(d: Supplies) -> dict[str, str]:
    """Ball -> rail, following the wires. Only counts wires that meet end to end, so a junction
    in the middle of a wire would show up as an open pin."""
    root: dict[Point, Point] = {}

    def find(p: Point) -> Point:
        while root.setdefault(p, p) != p:
            p = root[p]
        return p

    def at(x: float, y: float) -> Point:
        return round(x, 3), round(y, 3)
    rails: list[tuple[Point, str]] = []
    placed: dict[int, Point] = {}
    items: Any = parse(d.schematic())
    for item in items:
        if item[0] == "wire":
            a, b = (find(at(float(p[1]), float(p[2]))) for p in item[1][1:])
            root[a] = b
        elif item[0] == "symbol":
            part = {c[0]: c for c in item[1:] if isinstance(c, list)}
            place = at(float(part["at"][1]), float(part["at"][2]))
            lib = str(part["lib_id"][1])
            if lib == d.lib_id:
                placed[int(part["unit"][1])] = place
            elif lib.startswith("a7_board:"):
                rails.append((place, lib.split(":")[1]))
    names: dict[Point, str] = {}
    for place, net in rails:
        assert names.setdefault(find(place), net) == net, "two rails are shorted"
    return {p.number: names.get(find(at(placed[p.unit][0] + p.x, placed[p.unit][1] - p.y)), "open")
            for p in d.split.pins if p.unit in placed}


@pytest.mark.parametrize("symbol", SYMBOLS)
def test_every_supply_ball_is_on_its_rail(symbol: str) -> None:
    d = supplies(symbol, io_units=True)
    assert ball_nets(d) == {p.number: d.net_of(p.name) or "open" for p in d.pins}


@pytest.mark.parametrize("symbol", SYMBOLS)
def test_moving_the_supply_pins_loses_no_ball(symbol: str) -> None:
    d = supplies(symbol)
    assert sorted((p.number, p.name) for p in d.split.pins) == sorted((p.number, p.name) for p in d.pins)
    last = d.split.units[-1]
    assert {p.number for p in d.split.pins if p.unit == last} == {p.number for p in d.pins if d.net_of(p.name)}


def test_the_committed_example_is_up_to_date() -> None:
    example = ARTIX7 / "artix7_power.kicad_sch"
    assert Supplies().schematic(example.stem) == example.read_text(encoding="utf-8")


def test_every_option_is_documented() -> None:
    docs = (ARTIX7 / "README.md").read_text(encoding="utf-8")
    names = {f.name for f in dataclasses.fields(Supplies)} | {"output", "paste", "gigalib"}
    assert {n for n in names if f"`--{n.replace('_', '-')}`" not in docs} == set()


def counts(d: Supplies) -> dict[str, dict[str, int]]:
    return {net: dict(Counter(c.fields["Capacitance"] for c in r.caps)) for net, r in d.rails.items()}


def test_default_counts() -> None:
    assert counts(Supplies()) == {
        "+1V0": {"330uF": 1, "100uF": 1, "4.7uF": 6, "470nF": 10},
        "+1V8": {"47uF": 1, "4.7uF": 3, "470nF": 5},
        "+3V3": {"47uF": 2, "4.7uF": 8, "470nF": 16},
        "+1V35": {"47uF": 1, "4.7uF": 4, "470nF": 8}}


def test_extra_capacitors_round_up() -> None:
    assert counts(Supplies(extra=0.25))["+1V8"] == {"47uF": 2, "4.7uF": 4, "470nF": 7}


def test_rails_can_be_shared_and_split() -> None:
    d = Supplies(vcco=["0,13,14,15,16=1.8", "34=1.5@+1V5_A", "35=1.5@+1V5_B"], vccbram_net="+1V0_BRAM")
    assert list(d.rails) == ["+1V0", "+1V0_BRAM", "+1V8", "+1V5_A", "+1V5_B"]
    assert d.rails["+1V8"].supplies == ["VCCAUX", "VCCO 0, 13, 14, 15, 16"]
    assert d.cfgbvs == "GND"


def test_gtp_supplies() -> None:
    assert Supplies().rref == "to GND"
    d = supplies("XC7A200T-FBG676", mgtavcc_net="+1V0_MGT", mgtavtt_net="+1V2_MGT")      # two groups
    assert counts(d)["+1V0_MGT"] == counts(d)["+1V2_MGT"] == {"4.7uF": 2, "100nF": 4}
    assert "GND" not in {d.net_of(p.name) for p in d.pins if p.name.startswith("MGTAV")}
    assert "shares +1V0" in Supplies(mgtavcc_net="+1V0", mgtavtt_net="+1V2").warnings[0]


def test_long_rails_continue_on_the_next_line() -> None:
    d = supplies("XC7A200T-FBG676", extra=1.0, io_units=True)
    rows = {g.net: [len(row) for row in g.rows] for g in groups(d)}
    assert rows["+1V0"] == [24, 26, 12] and sum(rows["+1V0"]) == len(d.rails["+1V0"].caps)
    assert set(ball_nets(d).values()) == {*d.rails, "GND", "open"}
    refs = re.findall(r'\(reference "C(\d+)"\)', d.schematic())
    assert sorted(map(int, refs)) == list(range(1, sum(map(sum, rows.values())) + 1))


@pytest.mark.parametrize("options, message", [
    ({"part": "XC7K325T-2FFG900C"}, "not an Artix-7"),
    ({"part": "XC7A25T-1CSG325C"}, "KiCad has no symbol XC7A25T-CSG325"),
    ({"vcco": ["0,13,14=3.3"]}, "No VCCO given for bank 15, 16, 34, 35"),
    ({"vcco": ["0,13,14,15,16,34,35,36=3.3"]}, "has no bank 36"),
    ({"vcco": ["0,13,14,15,16,34=3.3", "34,35=1.35"]}, "bank 34 is given twice"),
    ({"vcco": ["0,13,14,15,16,34,35=3.0"]}, "VCCO_0=3 V: use one of"),
    ({"vcco": ["0,13,14,15,16=3.3", "34,35=1.35@+3V3"]}, "used for 3.3 V and for 1.35 V"),
    ({"mgtavcc_net": "+1V0_MGT"}, "together, or neither"),
    ({"cap_330u": "6TPE100MPB"}, "at least 330 uF"),
    ({"cap_47u": "4TPE330M", "vcco": ["0,13,14,15,16,34,35=3.3"], "cap_4u7": "4TPE330M",
      "vccaux": 5}, "rated 4 V, but [+]5V is 5 V")])
def test_wrong_input_is_refused(options: dict[str, Any], message: str) -> None:
    with pytest.raises(DesignError, match=message):
        Supplies(**options)


def test_configuration_banks_must_match() -> None:
    d = Supplies(vcco=["0,13,16=3.3", "14,15,34,35=1.8"])
    assert "bank 14 and 15" in d.warnings[0]


def test_only_the_supply_unit_is_placed_by_default() -> None:
    assert set(ball_nets(Supplies()).values()) == {"+1V0", "+1V8", "+3V3", "+1V35", "GND"}


def test_symbols_from_a_kicad_installation(tmp_path: Path) -> None:
    """KiCad 10 keeps one file per symbol in a folder."""
    folder = tmp_path / f"{LIBRARY}.kicad_symdir"
    folder.mkdir()
    (folder / "all.kicad_sym").write_text(TEXT, encoding="utf-8")
    assert Supplies(symbol_lib=str(tmp_path)).schematic() == Supplies().schematic()
    with pytest.raises(FileNotFoundError):
        Supplies(symbol_lib=str(tmp_path / "nowhere"))


def test_command_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "f.kicad_sch"
    main(Supplies, ["--part", "XC7A35T-1CPG236C", "--vcco", "0,14,16=3.3", "34,35=1.8", "-o", str(out)])
    assert "XC7A35T-CPG236" in out.read_text(encoding="utf-8")
    assert "VCCAUX + VCCO 34, 35" in capsys.readouterr().out
