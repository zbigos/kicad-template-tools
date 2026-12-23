"""The crystal. gigalib has none yet, so the values are here."""
from typing import NamedTuple

from kicad_blocks import Field, Node, Pin, lib_symbol, style

SYMBOL = "a7_board:Crystal_GND24"
STRAY = 3e-12           # F, of the board: Hardware design with RP2040, 2.3.1
LOAD_TOL = 0.1          # ASSUMPTION: the guide accepts 10.5 pF for a 10 pF crystal


class Crystal(NamedTuple):
    mpn: str
    footprint: str
    hertz: float
    load: float         # F
    esr: float          # ohm, max


# Hardware design with RP2040, Release 2, 2.3.1. The only crystal it recommends.
ABM8 = Crystal("ABM8-272-T3", "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm", 12e6, 10e-12, 50)


def symbol() -> Node:
    """Upright, the terminals 1 and 3 at the ends and the case on the left."""
    shapes: list[Node] = [["rectangle", ["start", -2.54, 1.905], ["end", 2.54, -1.905], *style(0.254, "background")],
                          ["rectangle", ["start", -1.524, 0.508], ["end", 1.524, -0.508], *style(0.254)]]
    for y in (1.016, -1.016):
        shapes += [["polyline", ["pts", ["xy", -1.524, y], ["xy", 1.524, y]], *style(0.3048)],
                   ["polyline", ["pts", ["xy", 0, y], ["xy", 0, 1.905 if y > 0 else -1.905]], *style()]]
    pins = [Pin("passive", (0, 3.81, 270), 1.905, "", "1"), Pin("passive", (0, -3.81, 90), 1.905, "", "3"),
            Pin("passive", (-5.08, 0, 0), 2.54, "", "2"), Pin("passive", (-5.08, 0, 0), 2.54, "", "4", hidden=True)]
    made = lib_symbol(SYMBOL, Field("Reference", "Y"), Field("Value", "Crystal_GND24", (0, -5.08, 0)), [],
                      [shapes], pins)
    assert isinstance(made, list)
    return [*made[:2], ["pin_numbers", ["hide", "yes"]], *made[2:]]
