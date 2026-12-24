#!/usr/bin/env python3
"""Generate a TI SN74LVC244A octal buffer, also as a level shifter down to its supply, as a KiCad 10 schematic.

    python3 lvc244_gen.py                                                   # eight signals, 3.3 V to 2.5 V
    python3 lvc244_gen.py --signals A0 A1 EN --vcc 1.8 --out-bus CTRL_1V8

or, as a library:

    from lvc244_gen import OctalBuffer
    OctalBuffer(signals=["SCLK", "MOSI", "-", "CS_N"]).write("buffer.kicad_sch")

Invalid designs raise DesignError listing every problem found.

Limits: TI SN74LVC244A datasheet SCAS414AG (June 2026), section 5.3.
"""
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[3] / "common")]
import lvc244_drawing as drawing  # noqa: E402
from kicad_blocks import (PORTS, Block, DesignError, Node, Sheet, any_part, cap, gigalib_symbol, main,  # noqa: E402
                          rail_name, resistor, smallest_paper)
from kicad_blocks.signals import group  # noqa: E402

VCC = (1.65, 3.6)               # V
VIN_MAX = 5.5                   # V, at every supply
N100 = "GRM155R71C104KA88D"


def high_level(vcc: float) -> float:
    """VIH. Between 1.95 and 2.3 V, where the datasheet gives none, that of the next range."""
    return 0.65 * vcc if vcc <= 1.95 else 1.7 if vcc <= 2.7 else 2.0


@dataclass
class OctalBuffer(Block):
    PART, KEY, WHAT = "SN74LVC244A", "lvc244", "buffer"

    part: str = "SN74LVC244ARKSR"
    signals: list[str] = field(default_factory=lambda: [f"D{i}" for i in range(8)])
    #                                 1A1 to 1A4, then 2A1 to 2A4; "-" or left out: spare
    in_bus: str = "IO_3V3"          # IO_3V3.D0 and so on
    in_type: str = "global"         # "local", "hierarchical" or "global"
    vin: float = 3.3                # high level of the source
    out_bus: str = "IO_2V5"
    out_type: str = "global"
    vcc: float = 2.5                # also the high level of the outputs
    vcc_net: str | None = None      # from vcc when None
    oe_signal: str | None = None    # net that drives both enables, low is on; without it they are on GND
    oe_signal_type: str = "local"
    pull: str = "10k"               # from every input to GND, or "none"
    r_case: str = "0402"
    caps: list[str] = field(default_factory=lambda: [N100])
    ref_u: int = 1
    ref_r: int = 1
    ref_c: int = 1
    ref_pwr: int = 1
    strict: bool = False            # treat warnings as errors

    def __post_init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.chip = any_part(self.part, "logic")
        self.pins = {p.split(":")[1]: p.split(":")[0] for p in self.chip.fields["Pinout"].split()}
        self.rail = self.vcc_net or rail_name(self.vcc)
        self.nets = [None if n == "-" else n for n in self.signals] + [None] * (8 - len(self.signals))
        self.r_pull = None if self.pull == "none" else resistor(self.pull, self.r_case)
        self.c_vcc = [cap(c) for c in self.caps]
        self.check()
        if self.strict:
            self.errors += self.warnings
        if self.errors:
            raise DesignError(self.errors)

    def check(self) -> None:
        if not VCC[0] <= self.vcc <= VCC[1]:
            self.errors.append(f"vcc={self.vcc:g} V: the part runs from {VCC[0]:g} to {VCC[1]:g} V.")
        if not high_level(self.vcc) <= self.vin <= VIN_MAX:
            self.errors.append(f"vin={self.vin:g} V: the inputs need {high_level(self.vcc):.3g} to {VIN_MAX:g} V "
                               f"with VCC={self.vcc:g} V.")
        used = [n for n in self.nets if n]
        if not used or len(self.signals) > 8:
            self.errors.append(f"signals has {len(used)} names in {len(self.signals)} places; use 1 to 8.")
        for name in dict.fromkeys(n for n in used if used.count(n) > 1):
            self.errors.append(f"signals has {name} twice; the outputs would be shorted.")
        for name in (*used, self.in_bus, self.out_bus, self.oe_signal or "OE"):
            if not re.fullmatch(r"[A-Za-z_]\w*", name):
                self.errors.append(f"{name!r}: use letters, digits and underscores only.")
        if self.in_bus == self.out_bus:
            self.errors.append("in_bus and out_bus need different names; inputs and outputs would be shorted.")
        for option, kind in (("in_type", self.in_type), ("out_type", self.out_type), ("oe_signal_type", self.oe_signal_type)):
            if kind not in PORTS:
                self.errors.append(f"{option}={kind!r}: use {', '.join(PORTS)}.")
        for c in dict.fromkeys(self.c_vcc):
            if c.volts < 1.1 * self.vcc:
                self.errors.append(f"Cap {c}: rated {c.volts:g} V but sees {self.vcc:g} V.")
        if sum(c.farads for c in self.c_vcc) < 0.99e-7:
            self.errors.append("caps: use 100 nF or more.")
        if self.rail == "GND":
            self.errors.append("vcc_net='GND' would short VCC.")
        if not self.r_pull:
            self.warnings.append("No pull-down resistors: the inputs must never float, also not before the source has started.")

    # -- result
    def bus(self, name: str) -> str:
        return group(name, "", [n for n in self.nets if n])

    def summary(self) -> str:
        used = [n for n in self.nets if n]
        lines = [f"{self.part}, U{self.ref_u}: {len(used)} signals, {self.vin:g} V on {self.in_bus} to {self.vcc:g} V on {self.out_bus}",
                 f"  Signals: {', '.join(used)}",
                 f"  Supply {self.rail}, {self.vcc:g} V. The inputs are high from {high_level(self.vcc):.3g} V and take up to {VIN_MAX:g} V",
                 f"  Enable: {self.oe_signal}, low to run" if self.oe_signal else "  Enable: on GND, always on",
                 f"  Pull-downs: {self.pull}" + (" to GND, so every output is low until the source drives" if self.r_pull else "")]
        return "\n".join(lines + [f"  WARNING: {w}" for w in self.warnings])

    def library_symbol(self) -> Node | None:
        return gigalib_symbol(self.chip.symbol)

    def draw(self, sheet: Sheet) -> None:
        drawing.draw(self, sheet)

    def seed(self, project: str) -> str:
        return f"{self.KEY}/{project}/U{self.ref_u}"

    def paper(self, sheet: Sheet) -> str:
        return smallest_paper(sheet)


if __name__ == "__main__":
    main(OctalBuffer)
