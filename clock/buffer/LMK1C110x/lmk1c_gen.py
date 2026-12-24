#!/usr/bin/env python3
"""Generate a TI LMK1C110x LVCMOS clock fan-out buffer (1:6 or 1:8) as a KiCad 10 schematic.

    python3 lmk1c_gen.py                                  # 2.048 MHz to four ADS1299 and an FPGA
    python3 lmk1c_gen.py --mpn LMK1C1108PWR --out CLK_A CLK_B - CLK_D --rs 22R

or, as a library:

    from lmk1c_gen import Buffer
    Buffer(out=["ADS_CLK1", "FPGA_CLK"]).write("buffer.kicad_sch")

Invalid designs raise DesignError listing every problem found.

Limits: TI LMK1C1106/1108 datasheet SNAS814A (January 2022), sections 6.3 and 6.5.
"""
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[3] / "common")]
import lmk1c_drawing as drawing  # noqa: E402
from kicad_blocks import (PORTS, Block, DesignError, Node, Sheet, any_part, cap, gigalib_symbol, main,  # noqa: E402
                          rail_name, resistor, smallest_paper)

SUPPLIES = (1.8, 2.5, 3.3)      # V, each +/-5 % (section 6.3)
SUPPLY_TOL = 0.05
CLKIN_MAX = 3.6                 # V, at every supply
CLKIN_HIGH = 0.7                # x VDD
FMAX = {1.8: 200, 2.5: 200, 3.3: 250}           # MHz

U1, N100 = "GRM155R61C105KA12D", "GRM155R71C104KA88D"


@dataclass
class Buffer(Block):
    PART, KEY, WHAT = "LMK1C110x", "lmk1c", "clock buffer"

    mpn: str = "LMK1C1106PWR"
    vdd: float = 3.3                # also the swing of every output
    vdd_tol: float = 0.03
    vdd_net: str | None = None      # rail name, from vdd when None
    in_net: str = "CLK_2M048"       # the clock to copy
    in_type: str = "local"          # "local", "hierarchical" or "global"
    vin: float | None = None        # swing of the clock source; VDD when None
    out: list[str] = field(default_factory=lambda: ["ADS_CLK1", "ADS_CLK2", "ADS_CLK3", "ADS_CLK4", "FPGA_CLK"])
    #                                 one name for each output from Y0 up; "-" or left out: not connected
    out_type: str = "global"
    rs: str = "none"                # series resistor at every output in use; the output itself is 50 ohm
    en_signal: str | None = None    # net that drives 1G; without it 1G is pulled up
    en_signal_type: str = "local"
    caps: list[str] = field(default_factory=lambda: [U1, N100, N100, N100])     # one 100 nF for each VDD pin
    r_case: str = "0402"
    ref_u: int = 1
    ref_r: int = 1
    ref_c: int = 1
    ref_pwr: int = 1
    strict: bool = False            # treat warnings as errors

    def __post_init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.chip = any_part(self.mpn, "clock_buffer")
        self.size = int(self.chip.fields["Outputs"])
        self.pins = {name: num for num, name in (p.split(":") for p in self.chip.fields["Pinout"].split())
                     if name not in ("VDD", "GND")}
        self.rail = self.vdd_net or rail_name(self.vdd)
        self.source = self.vdd if self.vin is None else self.vin
        self.outputs = [None if n == "-" else n for n in self.out]
        self.r_s = None if self.rs == "none" else resistor(self.rs, self.r_case)
        self.r_up = resistor("10k", self.r_case)
        self.bypass = [cap(c) for c in self.caps]
        self.check()
        if self.strict:
            self.errors += self.warnings
        if self.errors:
            raise DesignError(self.errors)

    def check(self) -> None:
        nominal = next((v for v in SUPPLIES if v * (1 - SUPPLY_TOL) - 1e-9 <= self.vdd * (1 - self.vdd_tol)
                        and self.vdd * (1 + self.vdd_tol) <= v * (1 + SUPPLY_TOL) + 1e-9), None)
        if nominal is None:
            self.errors.append(f"VDD={self.vdd:g} V +/-{100 * self.vdd_tol:g} %: the part runs from 1.8, 2.5 or "
                               "3.3 V, each +/-5 %.")
        if not CLKIN_HIGH * self.vdd <= self.source <= CLKIN_MAX:
            self.errors.append(f"vin={self.source:g} V: CLKIN needs {CLKIN_HIGH * self.vdd:.2f} to {CLKIN_MAX:g} V "
                               f"with VDD={self.vdd:g} V.")
        if not any(self.outputs):
            self.errors.append("out: name at least one output.")
        if len(self.outputs) > self.size:
            self.errors.append(f"out has {len(self.outputs)} entries; {self.chip.mpn} has {self.size} outputs.")
        for c in dict.fromkeys(self.bypass):
            if c.volts < self.vdd * (1 + self.vdd_tol):
                self.errors.append(f"Cap {c}: rated {c.volts:g} V but sees {self.vdd:g} V.")
        if sum(c.farads for c in self.bypass) < 0.999 * 0.3e-6:
            self.errors.append("caps: TI asks for 100 nF at each of the three VDD pins.")
        for option, kind in (("in_type", self.in_type), ("out_type", self.out_type),
                             ("en_signal_type", self.en_signal_type)):
            if kind not in PORTS:
                self.errors.append(f"{option}={kind!r}: use {', '.join(PORTS)}.")
        names = [n for n in (self.rail, "GND", self.in_net, self.en_signal, *self.outputs) if n]
        for name in dict.fromkeys(n for n in names if names.count(n) > 1):
            self.errors.append(f"{name} is the name of two different nets; they would be shorted.")
        for net in (self.in_net, self.en_signal, *self.outputs):
            if net and not re.fullmatch(r"[A-Za-z_]\w*", net):
                self.errors.append(f"{net!r}: use letters, digits and underscores only.")

    def summary(self) -> str:
        used = [(i, n) for i, n in enumerate(self.outputs) if n]
        nominal = min(SUPPLIES, key=lambda v: abs(v - self.vdd))
        lines = [f"{self.chip.mpn}, U{self.ref_u}: {self.in_net} -> {len(used)} of {self.size} outputs",
                 f"  Supply {self.rail}, {self.vdd:g} V. Input up to {FMAX[nominal]} MHz from a {self.source:g} V source",
                 "  Outputs: " + ", ".join(f"Y{i} {n}" for i, n in used),
                 f"  Every output swings {self.vdd:g} V: the receiver's supply (DVDD, VCCO) must match",
                 f"  Enable: {self.en_signal}, high to run" if self.en_signal else "  Enable: pulled up, always on",
                 f"  Series resistors: {self.rs}. Output impedance 50 ohm typical at 3.3 V"]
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
    main(Buffer)
