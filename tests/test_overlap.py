"""Nothing touches in the drawings: every design of test_drawing.py, and random variants of the templates that
are free of overlaps. Run `python tests/overlap.py` for many more."""
import pytest
from eegadc_gen import EegAdc
from eegadc_sheets import Analog, Digital
from fuzz import CHOICES, missing, variants
from overlap import overlaps
from test_drawing import DESIGNS

from kicad_blocks import Block, Sheet
from kicad_blocks.sexpr import dump


# Net class directives on the edge of the DQS box, and the title of the SFP box on a wire: left as they are
KNOWN = {"artix7_io_gen", "sfp_gen"}
# These still have overlaps with some options, mostly with long net names. Take one out when it is fixed.
NOT_YET = KNOWN | {"ap61300_gen", "max20408_gen", "tps51200_gen", "ddr3_gen", "rp2040_gen", "rp2350_gen",
                   "tps7a30_gen", "tps7a33_gen", "tps723_gen", "lm2991_gen"}

# EN's net name lies on the wire of the input capacitor
KNOWN_DESIGNS = {"tps7a30 bare"}


@pytest.mark.parametrize("name", [n for n, d in DESIGNS.items()
                                  if type(d).__module__ not in KNOWN and n not in KNOWN_DESIGNS])
def test_nothing_touches(name: str) -> None:
    assert overlaps(DESIGNS[name].schematic()) == []


@pytest.mark.parametrize("template", [t for t in CHOICES if t.__module__ not in NOT_YET], ids=lambda t: str(t.__module__))
def test_nothing_touches_with_random_options(template: type[Block]) -> None:
    found = {str(options): [p for text in block.files("x", "x").values() for p in overlaps(text)] for options, block in variants(template, 5, seed=1)}
    assert found and not any(found.values()), found


def test_every_option_is_tried_or_fixed() -> None:
    """Add a new option to CHOICES or FIXED in fuzz.py, and a new template to CHOICES."""
    assert missing() == []
    assert {type(d) for d in DESIGNS.values()} - {Analog, Digital} == set(CHOICES) - {EegAdc}      # these are sheets of the last one


def test_the_checker_finds_overlaps() -> None:
    def check(x: float, y: float) -> list[str]:
        s = Sheet("test", "test", "/", 1)
        s.label("LONG_NET_NAME", 0, 0)
        s.note("note", x, y)
        s.wire((0, 0), (20, 0))
        return overlaps(dump(["kicad_sch", *s.body(None)]))
    assert check(5, -5) == []
    assert check(5, -0.5)[0].startswith("text LONG_NET_NAME touches text note")
    assert check(18, 0.3)[0].startswith("text note touches wire")
