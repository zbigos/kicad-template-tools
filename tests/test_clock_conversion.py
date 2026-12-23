"""The converters: between differential standards, and from LVCMOS."""
import dataclasses
import itertools
from pathlib import Path
from typing import Any

import pytest
from helpers import DIFFERENTIAL, LVCMOS
from test_clock import nets, resistors

from diffconv_gen import RECEIVERS, SINKS, SOURCES, DiffConverter
from kicad_blocks import Block, DesignError
from lvcmos_gen import FromLvcmos

EXAMPLES: dict[Path, Block] = {
    DIFFERENTIAL / "diffconv_hcsl_lvds.kicad_sch": DiffConverter(),
    DIFFERENTIAL / "diffconv_lvpecl_lvds.kicad_sch": DiffConverter(source="lvpecl"),
    DIFFERENTIAL / "diffconv_lvds_lvpecl.kicad_sch": DiffConverter(source="lvds", sink="lvpecl"),
    DIFFERENTIAL / "diffconv_lvds_hcsl.kicad_sch": DiffConverter(source="lvds", sink="hcsl"),
    DIFFERENTIAL / "diffconv_lvpecl_cml.kicad_sch": DiffConverter(source="lvpecl", sink="cml"),
    DIFFERENTIAL / "diffconv_lvpecl_complete.kicad_sch": DiffConverter(source="lvpecl", receiver="complete"),
    LVCMOS / "lvcmos_differential.kicad_sch": FromLvcmos(),
    LVCMOS / "lvcmos_crystal.kicad_sch": FromLvcmos(sink="crystal"),
    LVCMOS / "lvcmos_lvcmos.kicad_sch": FromLvcmos(sink="lvcmos", vcc=1.8)}


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.stem)
def test_the_committed_examples_are_up_to_date(path: Path) -> None:
    assert EXAMPLES[path].schematic(path.stem) == path.read_text(encoding="utf-8")


@pytest.mark.parametrize("cls, folder", [(DiffConverter, DIFFERENTIAL), (FromLvcmos, LVCMOS)])
def test_every_option_is_documented(cls: type[Any], folder: Path) -> None:
    docs = (folder / "README.md").read_text(encoding="utf-8")
    flags = {f"--{f.name.replace('_', '-')}" for f in dataclasses.fields(cls)} | {"--output", "--paste", "--gigalib"}
    assert {flag for flag in flags if f"`{flag}`" not in docs} == set()


@pytest.mark.parametrize("source, sink, receiver", [*itertools.product(SOURCES, SINKS, RECEIVERS)])
def test_every_combination_works(source: str, sink: str, receiver: str) -> None:
    """At 3.3 V, with nothing else given. Only a low swing into CML or LVPECL may be flagged."""
    d = DiffConverter(source=source, sink=sink, receiver=receiver)
    assert d.schematic()
    assert all("reach the receiver" in w for w in d.warnings)
    assert not d.warnings or sink == "cml"


# Resistors from left to right, P before N; vendor circuits, rounded to the values gigalib has
@pytest.mark.parametrize("options, values", [
    ({}, ["33R"] * 2 + ["49.9R"] * 2 + ["13k", "7.5k"] * 2 + ["100R"]),                 # SNAA377 figure 3-26
    ({"source": "lvds", "sink": "lvpecl"}, ["82.5R", "127R"] * 2),                      # SNAA377 figure 3-11
    ({"source": "lvds", "sink": "hcsl"}, ["475R", "56.2R"] * 2),                        # SNAA377 figure 3-12
    ({"source": "lvds", "receiver": "biased"}, ["100R"]),                               # SNAA377 figure 3-14
    ({"source": "lvds", "receiver": "complete"}, []),                                   # SNAA377 figure 3-15
    ({"source": "lvpecl", "sink": "lvpecl"}, ["150R"] * 2 + ["82.5R", "127R"] * 2),     # SCAA059C figure 3
    ({"source": "lvpecl", "sink": "cml"}, ["150R"] * 2 + ["51R"] * 2 + ["49.9R"] * 2),  # Microchip figure 5
    ({"source": "lvpecl", "sink": "hcsl", "r_atten": "none"}, ["150R"] * 2 + ["475R", "56.2R"] * 2),
    ({"source": "lphcsl", "receiver": "complete", "r_series": "27R"}, ["27R"] * 2),
    ({"source": "cml", "receiver": "complete", "r_pullup": "49R9"}, ["49.9R"] * 2)])
def test_differential_circuits(options: dict[str, Any], values: list[str]) -> None:
    assert resistors(DiffConverter(**options)) == values


def test_supplies_can_differ() -> None:
    d = DiffConverter(source="cml", sink="lvpecl", r_pullup="49R9", vcc_source=1.8, vcc=2.5)
    text = d.schematic()
    assert '"a7_board:+1V8"' in text and '"a7_board:+2V5"' in text
    assert "bias each line to 1.19 V" in d.summary()


def test_net_names() -> None:
    d = DiffConverter(source="lvpecl", in_net="OSC", out_net="REF")
    assert nets(d) == {f"{n}_{s}" for n in ("OSC", "REF_A", "REF") for s in "PN"}
    assert nets(FromLvcmos(in_net="MCO", out_net="REF")) == {"MCO", "REF_P", "REF_N"}


@pytest.mark.parametrize("options, values", [
    ({}, ["43R", "100R", "100R", "1k", "1k"]), ({"sink": "crystal"}, ["43R", "100R", "100R"]),
    ({"sink": "lvcmos", "vcc": 1.8}, ["34.8R", "49.9R"]),
    ({"sink": "lvcmos", "vcc": 1.8, "r_bot": "1k"}, ["820R", "1k"]),
    ({"vcc_source": 2.5, "vcc": 3.3}, ["43R", "100R", "100R", "1k", "787R"])])
def test_lvcmos_circuits(options: dict[str, Any], values: list[str]) -> None:
    assert resistors(FromLvcmos(**options)) == values


@pytest.mark.parametrize("cls, options, message", [
    (DiffConverter, {"source": "lvcmos"}, "use lvpecl, lvds, hcsl, lphcsl, cml"),
    (DiffConverter, {"receiver": "internal"}, "use bare, biased, complete"),
    (DiffConverter, {"sink": "lvpecl", "vcc": 1.8}, "LVPECL needs 2.5 or 3.3 V"),
    (DiffConverter, {"in_net": "CLK_OUT"}, "would be shorted"),
    (DiffConverter, {"r_diff": "none"}, "r_diff: this circuit needs the resistor"),
    (FromLvcmos, {"sink": "lvds"}, "use differential, crystal, lvcmos"),
    (FromLvcmos, {"sink": "lvcmos", "vcc": 3.3}, "can only lower the voltage"),
    (FromLvcmos, {"sink": "lvcmos", "vcc": 1.8, "r_series": "10R"}, "wanted 1.8 V .* Use Rs=34.8R"),
    (FromLvcmos, {"r_out": 60}, "r_out=60 ohm must be between")])
def test_wrong_input_is_refused(cls: type[Any], options: dict[str, Any], message: str) -> None:
    with pytest.raises(DesignError, match=message):
        cls(**options)


def test_doubtful_circuits_are_flagged() -> None:
    assert "above the receiver's supply" in FromLvcmos(vcc=1.8).warnings[0]
    assert "much more than LVDS" in DiffConverter(source="lvpecl", r_atten="none").warnings[0]
