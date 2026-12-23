#!/usr/bin/env python3
"""Generate one to four DDR3 x8 chips on one channel as a KiCad 10 schematic.

    python3 ddr3_gen.py                                     # 16 bits: DQ0-7 and DQ8-15
    python3 ddr3_gen.py --dq 0-7 8-15 16-23 24-31 --bus-type hierarchical -o ddr3_x32.kicad_sch

or, as a library:

    from ddr3_gen import Ddr3
    Ddr3(dq=["8-15"], channel="CH1", ref_u=7).write("ddr3.kicad_sch")

All chips share the clock, address and control nets. Each has its own DQ byte. R and C are
gigalib part numbers. Invalid designs raise DesignError listing every problem found.
"""
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[3] / "common")]
import ddr3_drawing as drawing  # noqa: E402
from kicad_blocks import (PORTS, Block, Cap, DesignError, Node, Sheet, cap, main,  # noqa: E402
                          rail_name, resistor, smallest_paper)

# ---------------------------------------------------------------- datasheet
# Micron 4Gb x4, x8, x16 DDR3L SDRAM, Rev. H 4/13
VDD = (1.35, 1.5)                   # V, nominal: 1.283 to 1.45 V, or 1.5 V +/-0.075 V
ZQ, ZQ_TOL = 240.0, 0.01
ADDRESS_BITS = (14, 15, 16)         # 1 Gb, 2 Gb, 4 and 8 Gb
CHIPS_MAX = 4
# TI SLUS812E: capacitors on the TPS51200's REFOUT stay below 0.47 uF; 0.1 uF sits at the regulator
VREF_ROOM = 0.47e-6 - 0.1e-6


@dataclass
class Ddr3(Block):
    PART, KEY, WHAT = "DDR3 x8", "ddr3", "memory channel"

    dq: list[str] = field(default_factory=lambda: ["0-7", "8-15"])      # one range per chip
    part: str = "MT41K512M8DA-107:P (4Gb x8 DDR3L)"
    channel: str = "CH0"            # start of every signal name
    address_bits: int = 16
    # labels: "local", "hierarchical" or "global"
    bus_type: str = "global"        # the bus of address, clock and control
    dq_type: str = "local"          # the bus of DQ, DQS and DM, one per chip
    bus_alias: str = "DDR3"         # short name for the members of a bus; "" writes them out in the label
    vdd: float = 1.35
    vdd_net: str | None = None
    vref_net: str | None = None
    # per chip
    vdd_caps: list[str] = field(
        default_factory=lambda: ["GRM155R61C105KA12D"] * 4 + ["GRM155R71C104KA88D"] * 8)
    vref_caps: list[str] = field(default_factory=lambda: ["GRM155R71C104KA88D"] * 2)
    zq: str = "ERJ2RKF2400X"
    footprint: str = "libs:FBGA-78_8.0x10.5mm_Layout2x3x13_P0.8mm_NSMD0.33mm"
    # first reference designators; chips count up from ref_u
    ref_u: int = 2
    ref_r: int = 1
    ref_c: int = 1                  # chip by chip: VREF, then VDD
    ref_pwr: int = 1
    strict: bool = False            # treat warnings as errors

    def __post_init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.rail = self.vdd_net or rail_name(self.vdd)
        self.vref = self.vref_net or "VREF_" + rail_name(self.vdd / 2).lstrip("+")
        self.lanes = self.read_dq()
        self.check_options()
        self.check_parts()
        if self.strict:
            self.errors += self.warnings
        if self.errors:
            raise DesignError(self.errors)

    def read_dq(self) -> list[int]:
        """["0-7", "8-15"] -> byte lanes [0, 1]"""
        lanes: list[int] = []
        if not 1 <= len(self.dq) <= CHIPS_MAX:
            self.errors.append(f"{len(self.dq)} DQ ranges: give one per chip, for 1 to {CHIPS_MAX} chips.")
        for text in self.dq:
            m = re.fullmatch(r"(\d+)-(\d+)", text)
            first, last = (int(m[1]), int(m[2])) if m else (0, 0)
            if last - first != 7 or first % 8:
                self.errors.append(f"DQ range {text!r}: an x8 chip takes one whole byte, such as 0-7 or 8-15, "
                                   f"because each byte has its own DQS and DM.")
            elif first // 8 in lanes:
                self.errors.append(f"DQ range {text} is given twice.")
            lanes.append(first // 8)
        return lanes

    def check_options(self) -> None:
        if self.vdd not in VDD:
            self.errors.append(f"VDD={self.vdd:g} V: use 1.35 V (DDR3L) or 1.5 V.")
        if self.address_bits not in ADDRESS_BITS:
            self.errors.append(f"address_bits={self.address_bits}: use 14 (1 Gb), 15 (2 Gb) or 16 (4 and 8 Gb).")
        for name in ("bus_type", "dq_type"):
            if getattr(self, name) not in PORTS:
                self.errors.append(f"{name}={getattr(self, name)!r}: use {', '.join(PORTS)}.")
        if len({self.rail, self.vref, "GND"}) < 3:
            self.errors.append(f"VDD ({self.rail}), VREF ({self.vref}) and GND need different names.")
        for name, pattern in (("channel", r"\w+"), ("bus_alias", r"\w*")):
            if not re.fullmatch(pattern, getattr(self, name)):
                self.errors.append(f"{name}={getattr(self, name)!r}: use letters, digits and underscores only.")

    def check_parts(self) -> None:
        self.c_vdd, self.c_vref = [cap(c) for c in self.vdd_caps], [cap(c) for c in self.vref_caps]
        self.r_zq = resistor(self.zq, "0402")
        if abs(self.r_zq.ohms - ZQ) > 0.5 or self.r_zq.tol > ZQ_TOL:
            self.errors.append(f"ZQ resistor {self.r_zq}: the datasheet specifies 240 Ohm; use a 1 % part.")
        for what, caps, volts in (("VDD", self.c_vdd, self.vdd), ("VREF", self.c_vref, self.vdd / 2)):
            if not caps:
                self.errors.append(f"{what} needs at least one capacitor per chip.")
            for c in dict.fromkeys(caps):
                if c.volts < 1.1 * volts:
                    self.errors.append(f"{what} cap {c}: rated {c.volts:g} V but sees {volts:g} V.")
        self.vref_total = len(self.dq) * sum(c.farads for c in self.c_vref)
        if self.vref_total >= VREF_ROOM:
            self.warnings.append(f"{self.vref} has {self.vref_total * 1e9:.0f} nF at the chips. A TPS51200 allows "
                                 f"less than {VREF_ROOM * 1e9:.0f} nF there. Use smaller vref_caps with it.")

    def member(self, name: str) -> str:
        """A net in the bus, as KiCad names it."""
        return f"{self.channel}.{name}"

    def bus_members(self) -> list[str]:
        """Address, clock and control. An alias serves chips of every size, so it has all of A."""
        top = max(ADDRESS_BITS) if self.bus_alias else self.address_bits
        return [f"A[0..{top - 1}]", "BA[0..2]", *drawing.CONTROL.values()]

    def dq_members(self, lane: int) -> list[str]:
        return [f"DQ[{8 * lane}..{8 * lane + 7}]", f"DQS{lane}_P", f"DQS{lane}_N", f"DM{lane}"]

    def buses(self) -> dict[str, list[str]]:
        """Alias -> members: the shared bus, then the one of each chip."""
        return {self.bus_alias: self.bus_members(),
                **{f"{self.bus_alias}_B{lane}": self.dq_members(lane) for lane in self.lanes}}

    def bus(self, lane: int | None = None) -> str:
        """The label of the shared bus or of a byte's, a KiCad group: CH0{DDR3} or CH0{A[0..15] BA[0..2] ...}"""
        members = self.bus_members() if lane is None else self.dq_members(lane)
        alias = self.bus_alias + ("" if lane is None else f"_B{lane}")
        return f"{self.channel}{{{alias if self.bus_alias else ' '.join(members)}}}"

    def summary(self) -> str:
        def count(caps: list[Cap]) -> str:
            return ", ".join(f"{n}x {v}" for v, n in Counter(c.fields["Capacitance"] for c in caps).items())
        chips = [f"U{self.ref_u + i} DQ{8 * lane}-{8 * lane + 7}" for i, lane in enumerate(self.lanes)]
        lines = [f"{self.PART}, {self.part}: {', '.join(chips)}",
                 f"  Shared   {self.bus()} ({self.bus_type}); its nets are {self.member('A0')} and so on",
                 f"  Per chip {', '.join(self.bus(lane) for lane in self.lanes)} ({self.dq_type})",
                 *(["  Aliases  After pasting, add them under Schematic Setup > Bus Alias Definitions, once per "
                    "project:", *(f"           {name} = {' '.join(m)}" for name, m in self.buses().items())]
                   if self.bus_alias else []),
                 f"  Per chip {self.rail}: {count(self.c_vdd)}; {self.vref}: {count(self.c_vref)}; "
                 f"ZQ {self.r_zq.mpn}",
                 "  Not included: termination of clock, address and control to VTT after the last chip"]
        return "\n".join(lines + [f"  WARNING: {w}" for w in self.warnings])

    # -- drawing
    def library_symbol(self) -> Node:
        return drawing.library_symbol()

    def draw(self, sheet: Sheet) -> None:
        drawing.draw(self, sheet)

    def seed(self, project: str) -> str:
        return f"{self.KEY}/{project}/{self.channel}/U{self.ref_u}"

    def paper(self, sheet: Sheet) -> str:
        return smallest_paper(sheet)


if __name__ == "__main__":
    main(Ddr3)
