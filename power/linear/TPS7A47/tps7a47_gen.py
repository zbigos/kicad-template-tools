#!/usr/bin/env python3
"""Generate a checked TPS7A47 linear regulator as a KiCad 10 schematic.

    python3 tps7a47_gen.py                                 # +5V -> +3V3
    python3 tps7a47_gen.py --vout 5 --vin 6.5 --iout 0.5 -o ldo_5v.kicad_sch

or, as a library:

    from tps7a47_gen import Ldo
    Ldo(vout=12, vin=15, iout=0.3, ref_u=7).write("ldo.kicad_sch")

The IC, R and C are gigalib part numbers; resistors can also be values (see README).

Invalid designs raise DesignError listing every problem found.
"""
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[3] / "common"), str(HERE.parents[1])]
from kicad_blocks import Cap, main  # noqa: E402
from kicad_ldo import NR_CAP, Adjustable, IcPart, Layout, WithEnable  # noqa: E402


# TI SBVS204G, May 2026
STEP, BASE, STRAP_MAX = 0.1, 1.4, 20.5
# In pin order; a pin tied to GND adds this many steps
STRAPS = {"6P4V2": 64, "6P4V1": 64, "3P2V": 32, "1P6V": 16, "0P8V": 8, "0P4V": 4, "0P2V": 2, "0P1V": 1}


@dataclass
class Ldo(Adjustable, WithEnable):
    PART, KEY = "TPS7A47", "tps7a47"

    RTH_JA = {"RGW": 32.5}
    VIN_MIN, VIN_MAX, IOUT_MAX = 3.0, 35.0, 1.0
    CIN_MIN, COUT_MIN, COUT_LEFT = 1e-6, 10e-6, 0.0
    CNR_MIN = 10e-9
    EN_HIGH, EN_LOW = 2.0, 0.4
    VREF, VOUT_MAX, R_DEFAULT = BASE, 34.0, "10k"
    I_DIVIDER_MIN, I_PIN = 5e-6, 350e-9

    package: str = "RGW"
    resistors: bool = False         # use a divider even if the pins can set vout
    nr_cap: str = "GRM155R61E105KA12D"
    input_caps: list[str] = field(default_factory=lambda: ["GRM21BR61E106KA73L"])
    output_caps: list[str] = field(default_factory=lambda: ["GRM21BR61E226ME44L"] * 2)

    def uses_divider(self) -> bool:
        steps = (self.vout - BASE) / STEP
        return (self.resistors or self.wants_adjustable() or not BASE - 1e-6 <= self.vout <= STRAP_MAX + 1e-6
                or abs(steps - round(steps)) > 1e-3)

    def choose(self) -> IcPart:
        """The TPS7A4700 can only be set by its pins."""
        self.straps: list[str] = []
        first = "TPS7A4701RGWR" if self.uses_divider() else "TPS7A4700RGWR"
        if self.part is None and self.package in ("RGW", "VQFN-20"):
            self.part = first
        return super().choose()

    def set_output(self) -> None:
        if self.uses_divider():
            if self.ic.part.mpn.startswith("TPS7A4700"):
                self.errors.append(f"{self.ic.part.mpn} has no FB pin: {BASE:g} to {STRAP_MAX:g} V in {STEP:g} V steps "
                                   f"only. Use a TPS7A4701 for a divider.")
            super().set_output()
            return
        steps = round((self.vout - BASE) / STEP)
        for name, weight in sorted(STRAPS.items(), key=lambda s: -s[1]):
            if steps >= weight:
                self.straps.append(name)
                steps -= weight
        added = "".join(f" + {STRAPS[n] * STEP:.1f}" for n in self.straps)
        self.notes.append(f"{self.out_rail} = {BASE}{added} V, set by the pins tied to GND")
        self.report.append(f"Pins tied to GND: {', '.join(self.straps) or 'none'}")

    def check_caps(self) -> None:
        super().check_caps()
        self.c_nr: Cap = self.caps("NR", [self.nr_cap])[0]
        self.check_cap_voltage("NR cap", self.c_nr, BASE if self.fb else self.vout)
        if self.c_nr.farads < 0.999 * self.CNR_MIN:
            self.errors.append(f"NR cap {self.c_nr}: the datasheet asks for at least {self.CNR_MIN * 1e9:g} nF.")

    def dropout(self, amps: float) -> float:
        return 0.45                 # at 1 A; the datasheet has no limits for less

    def specified_from(self) -> float:
        return self.vout + 1.0

    def ground_current(self) -> float:
        return 6.1e-3               # typical, at 1 A

    def grounded(self) -> list[str]:
        return [*self.straps, *super().grounded()]

    def left_open(self) -> list[str]:
        return [*(n for n in STRAPS if n not in self.straps), *super().left_open()]

    def draw_more(self, layout: Layout) -> None:
        """The noise reduction capacitor."""
        s = layout.sheet
        x, y = layout.pins["NR"][0]
        s.wire((x, y), (x - NR_CAP, y))
        s.cap_to_ground(self.c_nr, self.ref_c + len(self.cin) + len(self.cout), x - NR_CAP, y, y + 5.08)
        s.small_net(self.inner_net("NR"), x - NR_CAP + 0.635, y)


if __name__ == "__main__":
    main(Ldo)
