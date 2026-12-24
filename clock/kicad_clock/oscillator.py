"""Base class of the oscillator templates. Everything about the part is read from gigalib."""
import re
from dataclasses import dataclass, field
from typing import ClassVar

from kicad_blocks import (PORTS, Block, DesignError, Node, Resistor, Sheet, any_cap, any_part, rail_name,
                          resistor, smallest_paper)
from kicad_blocks.symbols import gigalib_symbol

from .labels import short_mhz

# Abracon datasheets: 0.01 uF on the MEMS parts (ASDMB, ASEMB, ASFLMB rev. I, page 7), 0.1 uF in the
# test circuits of the ClearClock parts, plus 10 uF on AX5 (rev. A, page 11) and AX7 (rev. C, page 10)
BYPASS_MIN = 0.01e-6


@dataclass
class Oscillator(Block):
    """Subclasses set OUTPUTS, add their options and call prepare() first."""
    OUTPUTS: ClassVar[tuple[str, ...]] = ("CMOS",)             # values of gigalib's Output field that the template can wire

    mpn: str = ""
    vdd: float | None = None        # default: the part's nominal supply, the highest one if it has several
    vdd_tol: float = 0.03
    vdd_net: str | None = None      # rail name, derived from vdd when None
    input_caps: list[str] = field(default_factory=lambda: ["GRM155R71C104KA88D"])
    # the enable pin is wired to its active level unless a net drives it
    en_signal: str | None = None
    en_signal_type: str = "local"   # "local", "hierarchical" or "global"
    out_net: str | None = None      # default CLK_25M, or CLK_156M25_P and _N
    out_type: str = "local"
    r_case: str = "0402"            # case of resistors given as values or picked
    # first reference designators
    ref_x: int = 1
    ref_r: int = 1
    ref_c: int = 1
    ref_pwr: int = 101
    strict: bool = False            # treat warnings as errors

    def prepare(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.report: list[str] = []
        self.osc = any_part(self.mpn, "oscillator")
        f = self.osc.fields
        self.output = f["Output"]
        if self.output not in self.OUTPUTS:
            raise DesignError([f"{self.osc.mpn} has a {self.output} output. This template is for "
                               f"{', '.join(self.OUTPUTS)}."])
        self.mhz = float(f["Frequency"].split()[0])
        self.pins = dict(p.split(":") for p in f["Pinout"].split())     # number -> name
        self.enable = next(n for n in self.pins.values() if n in ("EN", "OE", "~{OE}"))
        self.volts = self.vdd or max(map(float, re.findall(r"[\d.]+", f["Supply voltage"])))
        self.rail = self.vdd_net or rail_name(self.volts)
        self.out = self.out_net or f"CLK_{short_mhz(self.mhz)}"
        self.bypass = [any_cap(c) for c in self.input_caps]
        self.check_supply()
        self.check_names()

    def check_supply(self) -> None:
        f = self.osc.fields
        low, high = map(float, re.findall(r"[\d.]+", f["Supply voltage range"]))
        least, most = self.volts * (1 - self.vdd_tol), self.volts * (1 + self.vdd_tol)
        if least < low - 1e-9 or most > high + 1e-9:
            self.errors.append(f"VDD={self.volts:g} V +/-{100 * self.vdd_tol:g} % spans {least:.3f}..{most:.3f} V; "
                               f"{self.osc.mpn} needs {low:g}..{high:g} V.")
        for c in dict.fromkeys(self.bypass):
            if c.volts < most:
                self.errors.append(f"Bypass cap {c}: rated {c.volts:g} V but sees {most:.2f} V.")
        if sum(c.farads for c in self.bypass) < 0.999 * BYPASS_MIN:
            self.errors.append(f"Abracon asks for a bypass capacitor of {BYPASS_MIN * 1e9:g} nF or more.")
        self.report.append(f"Supply {self.rail}, {self.volts:g} V, at most {f['Supply current max']}")

    def check_names(self) -> None:
        for option, kind in (("en_signal_type", self.en_signal_type), ("out_type", self.out_type)):
            if kind not in PORTS:
                self.errors.append(f"{option}={kind!r}: use {', '.join(PORTS)}.")
        names = [n for n in (self.rail, "GND", self.out, self.en_signal) if n]
        for name in dict.fromkeys(n for n in names if names.count(n) > 1):
            self.errors.append(f"{name} is the name of two different nets; they would be shorted.")
        level = "low" if self.active_low else "high"
        self.report.append(f"Enable: {self.en_signal}, {level} to run" if self.en_signal else
                           f"Enable is wired to {'GND' if self.active_low else self.rail}: always on")

    @property
    def active_low(self) -> bool:
        return self.enable == "~{OE}"

    def value(self, spec: str) -> Resistor | None:
        """A resistor option: a part number, a value, or 'none'."""
        return None if spec == "none" else resistor(spec, self.r_case)

    def finish(self) -> None:
        if self.strict:
            self.errors += self.warnings
        if self.errors:
            raise DesignError(self.errors)

    def inner_net(self, name: str) -> str:
        """A net that never leaves the block, e.g. X1_OUT."""
        return f"X{self.ref_x}_{name}"

    def lines(self, *more: str) -> str:
        """The summary, with `more` below the title."""
        f = self.osc.fields
        return "\n".join([f"{self.osc.mpn}: {self.mhz:g} MHz {self.output}, {f['Stability']}, {self.rail} -> {self.out}",
                          *(f"  {t}" for t in (*more, *self.report)), *(f"  WARNING: {w}" for w in self.warnings)])

    def seed(self, project: str) -> str:
        return f"{self.KEY}/{project}/X{self.ref_x}"

    def paper(self, sheet: Sheet) -> str:
        return smallest_paper(sheet)

    def library_symbol(self) -> Node:
        return gigalib_symbol(self.osc.symbol)

