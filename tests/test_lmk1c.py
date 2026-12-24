"""The LMK1C110x clock buffer."""
import pytest
from helpers import LMK1C  # noqa: F401  (sets the import paths)
from lmk1c_gen import Buffer
from netlist import nets

from kicad_blocks import DesignError


@pytest.mark.parametrize("mpn, pins", [("LMK1C1106PWR", (3, 14, 11, 13, 6, 9)),
                                       ("LMK1C1108PWR", (3, 16, 13, 15, 6, 11, 8, 9))])
def test_every_output_reaches_its_label(mpn: str, pins: tuple[int, ...]) -> None:
    names = [f"CLK{i}" for i in range(len(pins))]
    found = nets(Buffer(mpn=mpn, out=names).schematic())
    for pin, name in zip(pins, names):
        assert next(n for n, members in found.items() if f"U1.{pin}" in members) == name


def test_unused_outputs_stay_open() -> None:
    found = nets(Buffer(out=["-", "ONLY"]).schematic())
    assert not any("U1.3" in members for members in found.values())


def test_reports_all_problems() -> None:
    with pytest.raises(DesignError) as e:
        Buffer(vdd=5.0, out=["A", "A", "B", "C", "D", "E", "F"])
    text = " ".join(e.value.problems)
    for word in ("1.8, 2.5 or", "CLKIN", "7 entries", "shorted"):
        assert word in text
