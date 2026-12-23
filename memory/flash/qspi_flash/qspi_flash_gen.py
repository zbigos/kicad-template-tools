#!/usr/bin/env python3
"""Generate a quad SPI flash with its capacitor as a KiCad 10 schematic, from its part number.

    python3 qspi_flash_gen.py                               # for the RP2040 and RP2350
    python3 qspi_flash_gen.py --part W25Q128JVPIQ --ref-u 7 -o flash.kicad_sch
    python3 qspi_flash_gen.py --bus QSPI --signals CS_N CCLK DQ0 DQ1 DQ2 DQ3 --label global     # Artix-7

or, as a library:

    from qspi_flash_gen import QspiFlash
    QspiFlash(part="W25Q128JVPIQ", ref_u=7).write("flash.kicad_sch")

Size, supply range, package and footprint follow from the part number. Capacitors and resistors are
gigalib part numbers. Invalid designs raise DesignError listing every problem found.
"""
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[3] / "common")]
import flash_drawing as drawing  # noqa: E402
from flash_parts import read_part  # noqa: E402
from kicad_blocks import (PORTS, Block, DesignError, Node, Resistor, Sheet, cap, main, resistor,  # noqa: E402
                          smallest_paper)
from kicad_blocks.signals import group  # noqa: E402

C_VCC = 100e-9          # F: Macronix MX25L6433F, Rev. 1.9, "generally around 0.1uF". The others give no value


@dataclass
class QspiFlash(Block):
    PART, KEY, WHAT = "QSPI flash", "qspi", "flash"

    part: str = "W25Q16JVSNIQ"
    bus: str = "RP_QSPI"            # name of the bus, and of the net class
    signals: list[str] = field(default_factory=lambda: ["SS", "SCLK", "SD0", "SD1", "SD2", "SD3"])    # CS, CLK, IO0 to IO3
    label: str = "local"            # "local", "hierarchical" or "global"
    vdd: float = 3.3
    vdd_net: str = "+3V3"
    vdd_caps: list[str] = field(default_factory=lambda: ["GRM155R71C104KA88D"])
    r_cs: str | None = None         # pull-up of CS; none by default
    footprint: str | None = None    # from the part number when None
    no_netclasses: bool = False     # leave out the directives; the box stays
    ref_u: int = 2
    ref_r: int = 1                  # pull-up of CS
    ref_c: int = 1
    ref_pwr: int = 1
    strict: bool = False            # treat warnings as errors

    def __post_init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        flash = read_part(self.part)
        if isinstance(flash, str):
            raise DesignError([flash])
        self.flash = flash
        self.check_part()
        self.check_names()
        self.c_vcc = [cap(c) for c in self.vdd_caps]
        self.r_pullup: Resistor | None = resistor(self.r_cs, "0402") if self.r_cs else None
        self.check_parts()
        if self.strict:
            self.errors += self.warnings
        if self.errors:
            raise DesignError(self.errors)
        self.nets = [f"{self.bus}.{n}" for n in self.signals]

    # -- checks
    def check_part(self) -> None:
        low, high = self.flash.volts
        if not low <= self.vdd <= high:
            self.errors.append(f"{self.part} works from {low:g} to {high:g} V, not at {self.vdd:g} V.")
        package = self.flash.package
        if not self.footprint:
            if not package.footprint:
                self.errors.append(f"{self.part}: KiCad has no footprint for {package.name}. Give one with `footprint`.")
            elif package.unsure:
                self.warnings.append(f"Footprint {package.footprint}: {package.unsure}.")

    def check_names(self) -> None:
        if len(self.signals) != 6 or len(set(self.signals)) < len(self.signals):
            self.errors.append("signals: give six different names, for CS, CLK and IO0 to IO3.")
        for name in (self.bus, *self.signals):
            if not re.fullmatch(r"[A-Za-z_]\w*", name):
                self.errors.append(f"{name!r}: use letters, digits and underscores only.")
        if self.label not in PORTS:
            self.errors.append(f"label={self.label!r}: use {', '.join(PORTS)}.")

    def check_parts(self) -> None:
        if not any(c.farads >= 0.99 * C_VCC for c in self.c_vcc):
            self.errors.append("vdd_caps: the flash needs at least one capacitor of 100 nF.")
        for c in dict.fromkeys(self.c_vcc):
            if c.volts < 1.1 * self.vdd:
                self.errors.append(f"Cap {c}: rated {c.volts:g} V but sees {self.vdd:g} V.")
        if self.r_pullup and not 1e3 <= self.r_pullup.ohms <= 100e3:
            self.errors.append(f"CS pull-up {self.r_pullup} is outside the sane 1k..100k range.")

    # -- result
    def bus_label(self) -> str:
        """Short enough to do without an alias."""
        chip_select, clock, *data = self.signals
        stem = data[0][:-1]
        if data == [f"{stem}{i}" for i in range(4)]:
            data = [f"{stem}[0..3]"]
        return group(self.bus, "", [chip_select, clock, *data])

    def summary(self) -> str:
        f = self.flash
        qe = {True: "set at the factory", None: "not in the datasheet; assume that software has to set it",
              False: "not set at the factory: until software sets it, IO2 and IO3 are /WP and /HOLD"}[f.qe]
        lines = [f"{f.maker} {f.mpn}, U{self.ref_u}: {f.mbit} Mbit, {f.volts[0]:g} to {f.volts[1]:g} V, {f.package.name}",
                 f"  Footprint {self.footprint or f.package.footprint}",
                 f"  Quad enable bit: {qe}",
                 f"  Bus {self.bus_label()} ({self.label}); its nets are {', '.join(self.nets)}"]
        if not self.no_netclasses:
            lines.append(f"  Net classes: {self.bus}")
        return "\n".join(lines + [f"  WARNING: {w}" for w in self.warnings])

    # -- drawing
    def library_symbol(self) -> Node:
        return drawing.symbol(self.flash.package.pad)

    def draw(self, sheet: Sheet) -> None:
        drawing.draw(self, sheet)

    def seed(self, project: str) -> str:
        return f"{self.KEY}/{project}/U{self.ref_u}"

    def paper(self, sheet: Sheet) -> str:
        return smallest_paper(sheet)


if __name__ == "__main__":
    main(QspiFlash)
