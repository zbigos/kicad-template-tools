"""The passive supply filters: the model against textbook results, the presets, the checks and the calculator."""
import json
import math
import re
import shlex
from dataclasses import replace
from pathlib import Path
from xml.etree import ElementTree

import pytest
from helpers import FILTER

import filter_calc
from filter_gen import RailFilter
from kicad_filter.model import Section, capacitor, coil, damping, gain_db, res, response, roots
from kicad_filter.parts import bead, choke, parse
from kicad_filter.plot import plot
from kicad_filter.presets import PRESETS
from filter_search.need import Need
from filter_search.pool import coils
from filter_search.find import find
from filter_search.topologies import TOPOLOGIES
from kicad_blocks import DesignError

U22 = "GRM21BR61A226ME44L"
UNDAMPED = f"L=IHLP2020BZEK1R0M01 C={U22}"


def test_rc_corner_and_slope() -> None:
    rc = [Section(res(10), (capacitor(1e-6),))]
    corner = 1 / (2 * math.pi * 10 * 1e-6)
    assert gain_db(res(0), rc, corner) == pytest.approx(-3.0103, abs=1e-3)
    assert gain_db(res(0), rc, 1000 * corner) == pytest.approx(-60, abs=0.01)
    assert damping(res(0), rc) == 1


def test_damping_of_a_series_rlc() -> None:
    for ohms, zeta in ((0.1, 0.1 / 2 * math.sqrt(10)), (0.4, 0.4 / 2 * math.sqrt(10)), (1.0, 1.0)):
        assert damping(res(0), [Section(coil(1e-6, ohms), (capacitor(1e-5),))]) == pytest.approx(zeta, abs=1e-6)


def test_optimum_rc_damping_is_erickson_s() -> None:
    """Peak output impedance R0 sqrt(2 (2 + n)) / n, at the optimum resistor."""
    henries, farads, n = 1e-6, 1e-5, 4
    r0 = math.sqrt(henries / farads)
    r = r0 * math.sqrt((2 + n) * (4 + 3 * n) / (2 * n ** 2 * (4 + n)))
    peaks = [max(response(res(0), [Section(coil(henries), (capacitor(farads), capacitor(n * farads, k * r)))]).zout) for k in (0.7, 1, 1.4)]
    assert peaks[1] == pytest.approx(r0 * math.sqrt(2 * (2 + n)) / n, rel=2e-3)
    assert peaks[1] < min(peaks[0], peaks[2])


def test_roots() -> None:
    found = sorted(roots((-6.0, 11.0, -6.0, 1.0)), key=abs)         # (s - 1)(s - 2)(s - 3)
    assert [round(r.real, 9) for r in found] == [1, 2, 3]


@pytest.mark.parametrize("name", PRESETS)
def test_presets_are_as_good_as_their_names(name: str) -> None:
    d = RailFilter(preset=name)
    assert d.warnings == []
    assert d.damping_factor >= PRESETS[name].damping
    assert d.attenuation[1] >= (70 if name.startswith("lc2") else 60 if name.startswith("rc2") else 30 if name.startswith("fb") else 40)
    assert f"`{name}`" in (FILTER / "README.md").read_text(encoding="utf-8")


def problems(stage: str, vin: float = 3.3, iout: float = 1, **options: float | str) -> str:
    with pytest.raises(ValueError) as e:
        RailFilter(stages=[stage], vin=vin, iout=iout, **options)  # type: ignore[arg-type]
    return str(e.value)


def test_errors() -> None:
    assert "Damping factor 0.0" in problems(UNDAMPED) and "Add RD and CD" in problems(UNDAMPED)
    assert "rated 7 A" in problems(UNDAMPED, iout=8, min_damping=0)
    assert "rated 10 V" in problems(UNDAMPED, vin=12, min_damping=0)
    assert "max_drop" in problems(f"R=1R C={U22}") and "dissipates" in problems(f"R=1R C={U22}")
    assert "atten asks" in problems(UNDAMPED, atten=90, min_damping=0)
    assert "can oscillate" in problems(UNDAMPED, load="switching", min_damping=0, iout=2)
    assert "RD and CD belong together" in problems(f"{UNDAMPED} RD=1R")
    assert "can't read 'X=1'" in problems("X=1")
    assert "needs C" in problems("R=1R")


def test_a_capacitor_stands_in_front_of_a_coil() -> None:
    assert [c.mpn for c in RailFilter().cin] == ["GRM21BR61E226ME44L"]
    assert RailFilter(input_caps=["none"]).cin == [] and RailFilter(preset="rc-20ma").cin == []


def test_the_source_rings_with_the_input_capacitors() -> None:
    d = RailFilter(vin=5, preset="lc-1a-z0.7", input_caps=["GRM21BR60J107ME15L"], source_l=1e-6, source_r=0.01)
    assert d.damping_factor == RailFilter().damping_factor and d.front_damping < 0.1
    assert any("ring up to about" in w for w in d.warnings)
    assert RailFilter(source_l=1e-7).attenuation[0] > RailFilter().attenuation[0] + 10


def test_the_undamped_filter_peaks() -> None:
    d = RailFilter(stages=[UNDAMPED], vin=3.3, iout=1, min_damping=0)
    assert d.curve.peak[0] > 15 and d.undamped is None
    damped = RailFilter()
    assert damped.undamped and damped.undamped.peak[0] > damped.curve.peak[0] + 10


def test_beads_lose_inductance_with_current() -> None:
    b = bead("BLM21SP601SN1D")
    assert b.left(0) == 1 and 0.15 <= b.left(0.2 * b.amps) <= 0.30 and b.left(0.5 * b.amps) < 0.21      # AN-1368


def test_optimum_rl_damping_is_erickson_s() -> None:
    """Peak output impedance R0 sqrt(2 n (1 + 2 n)) with a coil of n L and its resistor across L."""
    henries, farads, n = 1e-6, 1e-5, 0.3
    r0 = math.sqrt(henries / farads)
    r = r0 * math.sqrt(n * (3 + 4 * n) * (1 + 2 * n) / (2 * (1 + 4 * n)))
    peaks = [max(response(res(0), [Section(coil(henries).beside(coil(n * henries, k * r)), (capacitor(farads),))]).zout) for k in (0.7, 1, 1.4)]
    assert peaks[1] == pytest.approx(r0 * math.sqrt(2 * n * (1 + 2 * n)), rel=3e-3)
    assert peaks[1] < min(peaks[0], peaks[2])


def test_the_notch_needs_its_resistor() -> None:
    d = RailFilter(preset="notch-1a")
    plain = RailFilter(stages=[re.sub("RN=\\S+ CN=\\S+ ", "", PRESETS["notch-1a"].stages[0])], vin=5, iout=1)
    assert d.attenuation[0] > d.attenuation[1] > plain.attenuation[1] + 5
    ringing = RailFilter(stages=[re.sub("RN=\\S+", "RN=0R01", PRESETS["notch-1a"].stages[0])], vin=5, iout=1)
    assert any("ESL" in w for w in ringing.warnings) and not d.warnings
    assert "RN and CN belong together" in problems(f"{UNDAMPED} CN={U22}")
    assert "LP is in series with RP" in problems(f"{UNDAMPED} LP=IHLP0806ABEZR47M5A")


def test_a_second_frequency() -> None:
    assert "atten2 asks" in problems(UNDAMPED, min_damping=0, freq2=3e7, atten2=90)
    assert "belong together" in problems(UNDAMPED, min_damping=0, freq2=3e7)
    need = Need(3.3, 0.3, 49.5, 2.2e6)
    assert find(need, "rc-rc") and not find(replace(need, freq2=3e7, atten2=50), "rc-rc")
    found = find(replace(need, freq2=3e7, atten2=50), "lc-rcd")
    assert found and found.design.attenuation_at(3e7)[1] >= 50 and "needed: \u221250 dB" in plot(found.design)


def test_a_common_mode_choke() -> None:
    d = RailFilter(preset="cm-12v-2a")
    assert d.choke and d.drop > RailFilter(preset="cm-12v-2a", cm_choke="none").drop
    assert "GND on both sides" in problems(UNDAMPED, min_damping=0, cm_choke="744273501", gnd_in_net="GND")
    assert "rated 5 A" in problems(UNDAMPED, iout=5.5, min_damping=0, cm_choke="744273501")
    assert "not made for 105 C" in problems(UNDAMPED, ambient=105, min_damping=0, cm_choke="ACM7060-701-2PL-TL01")
    v = choke("ACM70V-701-2PL-TL00")
    assert [v.amps(t) for t in (25, 85, 86, 125, 126)] == [5.5, 5.5, 4.8, 4.0, 0]


def test_the_leakage_of_the_choke_is_damped() -> None:
    """The input capacitor is in front of the choke, so its leakage adds to L and shows in the damping factor."""
    stage = "L=IHLP1008ABEZ2R2M5A C=GRM21BR61E226ME44L RD=0R39 CD=3xGRM21BR61E226ME44L"
    d = RailFilter(stages=[stage], vin=12, iout=2, cm_choke="744273501")
    assert d.choke and d.choke.leakage == pytest.approx(570e-9)
    section = d.chain[0].section(12, 2, False)
    longer = Section(coil(570e-9, 0.011).plus(section.series), section.shunt)
    assert d.damping_factor == pytest.approx(damping(res(0), [longer])) and d.curve.peak[0] < 2


def test_every_step_of_inductance_is_tried() -> None:
    """A smaller part of more inductance must not hide the others."""
    found = coils(0.1, 1.5)
    assert len(found) > 12 and len({round(6 * math.log10(c.henries)) for c in found}) == len(found)


def test_a_stage_reads_back() -> None:
    text = f"R=0R1 L=IHLP2020BZEK1R0M01 RP=1R LP=IHLP0806ABEZR47M5A RN=1R CN={U22} C=2x{U22},EEHZA1V470P RD=0R47 CD={U22}"
    stage = parse(text, "0603")
    assert parse(stage.text(), "0603") == stage and len(stage.caps) == 3


def test_the_plot_is_saved(tmp_path: Path) -> None:
    d = RailFilter(preset="lc-3a-z1.0", load="switching")
    out = d.write(tmp_path / "f.kicad_sch")
    root = ElementTree.fromstring(out.with_suffix(".svg").read_text(encoding="utf-8"))
    assert len(root.findall("{http://www.w3.org/2000/svg}polyline")) == 4          # two curves in two panels
    assert "damping factor 1.00" in plot(d)
    RailFilter(no_plot=True).write(tmp_path / "g.kicad_sch")
    assert not (tmp_path / "g.svg").exists()


@pytest.mark.parametrize("topology", TOPOLOGIES)
def test_every_topology_finds_something(topology: str) -> None:
    """At a small current, where each of them can work."""
    found = find(Need(3.3, 0.1, 30, 1e6, damping=0 if topology == "lc" else 0.7), topology)
    assert found and found.design.attenuation[1] >= 30


def test_the_calculator(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    filter_calc.main(["--vin", "5", "--iout", "1", "--ripple-in", "50m", "--ripple-out", "500u", "--freq", "500k", "--topology", "lc-rcd", "rc", "--json"])
    best = json.loads(capsys.readouterr().out)[0]
    assert best["attenuation_worst_db"] >= 40 and best["damping_factor"] >= 0.7
    words = shlex.split(best["command"])
    first = words.index("--stages") + 1
    again = RailFilter(stages=words[first:first + len(best["stages"])], vin=5, iout=1)
    assert round(again.damping_factor, 3) == best["damping_factor"]
    filter_calc.main(["--vin", "3.3", "--iout", "0.1", "--topology", "rc", "--vout-net", "+3V3A", "-o", str(tmp_path / "a.kicad_sch")])
    assert re.search(r"Best: rc", capsys.readouterr().out) and (tmp_path / "a.svg").exists()
    with pytest.raises(SystemExit, match="Loosen one"):
        filter_calc.main(["--vin", "1", "--iout", "10", "--atten", "60", "--topology", "rc"])
    with pytest.raises(DesignError):
        RailFilter(preset="nothing")
