#!/usr/bin/env python3
"""Generate the passive circuit that connects an LVCMOS clock to an input it doesn't fit directly, as a
KiCad 10 schematic.

    python3 lvcmos_gen.py                                       # 3.3 V LVCMOS -> differential input
    python3 lvcmos_gen.py --sink crystal --out-net XIN -o xin.kicad_sch
    python3 lvcmos_gen.py --sink lvcmos --vcc 1.8 -o to_1v8.kicad_sch

or, as a library:

    from lvcmos_gen import FromLvcmos
    FromLvcmos(sink="lvcmos", vcc=1.8, in_net="MCO", out_net="MCO_1V8").write("to_1v8.kicad_sch")

`sink` decides the circuit: differential, crystal or lvcmos (of a lower voltage).
Invalid designs raise DesignError listing every problem found.
"""
import sys
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[3] / "common"), str(HERE.parents[2])]
import lvcmos_drawing as drawing  # noqa: E402
from kicad_blocks import (PORTS, Block, Cap, DesignError, Node, Resistor, Sheet, cap, fmt_ohms,  # noqa: E402
                          main, rail_name, resistor, smallest_paper)
from kicad_blocks.parts import find_resistor  # noqa: E402
from kicad_blocks.values import E24, E96, nearest  # noqa: E402

# ---------------------------------------------------------------- circuits
# differential: Renesas (IDT) AN-836 rev. A. crystal: AN-837 rev. A, figure 1.
# lvcmos: Renesas "Quick Guide - Output Terminations" (2017), figure 3
Z0 = 50.0                           # ohm, the line
R_OUT = 7.0                         # ohm, a typical LVCMOS clock driver in the quick guide
MATCH = 0.10                        # a line driven or terminated further off than this gets a warning
SINKS = ("differential", "crystal", "lvcmos")


@dataclass
class FromLvcmos(Block):
    PART, KEY, WHAT = "clock", "lvcmos", "differential input circuit for an LVCMOS clock"

    sink: str = "differential"      # what it drives: differential, crystal or lvcmos
    vcc_source: float = 3.3         # supply of the driver
    vcc: float = 3.3                # supply of the receiver
    vcc_net: str | None = None
    r_out: float = R_OUT            # ohm, output resistance of the driver; from its datasheet if it has it
    # resistors: part number or value; None is worked out
    r_series: str | None = None     # at the driver
    r_top: str | None = None        # differential, crystal: termination to the receiver's supply; 100R
    r_bot: str | None = None        # termination to GND; 100R, or 49R9 for lvcmos
    r_ref_top: str = "1k"           # differential: reference for the N input
    r_ref_bot: str | None = None
    cap: str = "GRM155R71C104KA88D" # differential: on the reference; crystal: coupling
    vout_tol: float = 0.05          # lvcmos: allowed error of the high level
    rc_case: str = "0402"
    in_net: str = "CLK_IN"
    in_type: str = "local"          # "local", "hierarchical" or "global"
    out_net: str = "CLK_OUT"        # differential: becomes CLK_OUT_P and CLK_OUT_N
    out_type: str = "local"
    # first reference designators
    ref_r: int = 1
    ref_c: int = 1
    ref_pwr: int = 101
    strict: bool = False            # treat warnings as errors

    def __post_init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.report: list[str] = []
        self.notes: list[str] = []
        self.rail = self.vcc_net or rail_name(self.vcc)
        self.check_choices()
        self.stop_on_errors()
        self.r_t: Resistor | None = None            # termination to the supply
        self.r_reft: Resistor | None = None         # reference of the N input
        self.r_refb: Resistor | None = None
        self.c: Cap | None = None
        if self.sink == "lvcmos":
            self.to_lvcmos()
        else:
            self.terminated()
        if self.strict:
            self.errors += self.warnings
        self.stop_on_errors()

    def stop_on_errors(self) -> None:
        if self.errors:
            raise DesignError(self.errors)

    def check_choices(self) -> None:
        for option, value, allowed in (("sink", self.sink, SINKS), ("in_type", self.in_type, tuple(PORTS)),
                                       ("out_type", self.out_type, tuple(PORTS))):
            if value not in allowed:
                self.errors.append(f"{option}={value!r}: use {', '.join(allowed)}.")
        if self.in_net in (self.out_net, self.rail, "GND") or self.out_net in (self.rail, "GND"):
            self.errors.append("Input, output and supply need different names; they would be shorted.")
        if self.sink == "lvcmos" and self.vcc >= self.vcc_source:
            self.errors.append(f"{self.vcc_source:g} V to {self.vcc:g} V: resistors can only lower the voltage. Use a level "
                               f"translator, or connect the two directly if they are equal.")
        if not 0 <= self.r_out < Z0:
            self.errors.append(f"r_out={self.r_out:g} ohm must be between 0 and {Z0:g} ohm.")

    def value(self, spec: str | None, ideal: float) -> Resistor:
        """The given resistor, or the E24 or E96 one closest to `ideal`."""
        if spec:
            return resistor(spec, self.rc_case)
        for series in (E24, E96):
            wanted = nearest(series, ideal)
            found = find_resistor(wanted, self.rc_case)
            if found and abs(wanted / ideal - 1) <= 0.02:
                return found
        if not found:
            raise DesignError([f"gigalib has no 1 % {self.rc_case} resistor near {fmt_ohms(ideal)}."])
        return found

    def terminated(self) -> None:
        """Into 100 ohm to the supply and 100 ohm to GND: half the swing, around half the supply."""
        self.r_s = self.value(self.r_series, Z0 - self.r_out)
        self.r_t, self.r_b = self.value(self.r_top, 2 * Z0), self.value(self.r_bot, 2 * Z0)
        self.c = cap(self.cap)
        source = self.r_out + self.r_s.ohms
        if abs(source / Z0 - 1) > MATCH:
            self.warnings.append(f"The driver's {self.r_out:g} ohm and Rs make {source:.0f} ohm on a {Z0:g} ohm line.")
        a, b = self.r_t.ohms, self.r_b.ohms
        z = a * b / (a + b)
        if abs(z / Z0 - 1) > MATCH:
            self.warnings.append(f"The line ends in {z:.0f} ohm, wanted {Z0:g} ohm.")
        swing = self.vcc_source * z / (z + source)
        middle = (self.vcc * b / (a + b) * source + self.vcc_source / 2 * z) / (z + source)
        self.report.append(f"Swing at the receiver: {swing:.2f} V peak to peak, half of what the driver makes")
        if self.sink == "crystal":
            self.report.append("Leave the XOUT pin of the receiver open")
            self.notes.append("Leave XOUT open")
            return
        if middle + swing / 2 > self.vcc + 0.01:
            self.warnings.append(f"P reaches {middle + swing / 2:.2f} V, above the receiver's supply of {self.vcc:g} V. A larger "
                                 f"r_series lowers it.")
        top = resistor(self.r_ref_top, self.rc_case)
        self.r_reft = top
        self.r_refb = self.value(self.r_ref_bot, top.ohms * middle / (self.vcc - middle))
        reference = self.vcc * self.r_refb.ohms / (top.ohms + self.r_refb.ohms)
        self.report.append(f"P swings around {middle:.2f} V, N sits at {reference:.2f} V")
        self.notes.append(f"N at {reference:.2f} V, the middle of P")
        if abs(reference - middle) > 0.05 * swing:
            self.warnings.append(f"The reference of {reference:.2f} V is off the middle of the clock, {middle:.2f} V: the duty "
                                 f"cycle will shift.")

    def to_lvcmos(self) -> None:
        """Rs and a resistor to GND at the receiver divide the high level."""
        self.r_b = self.value(self.r_bot, 49.9)
        ideal = self.r_b.ohms * (self.vcc_source / self.vcc - 1) - self.r_out
        if self.r_series is None and ideal < 1:
            raise DesignError([f"{self.vcc_source:g} V to {self.vcc:g} V needs less than 1 ohm in series with a driver of "
                               f"{self.r_out:g} ohm. Use a larger r_bot."])
        self.r_s = self.value(self.r_series, ideal)
        total = self.r_out + self.r_s.ohms + self.r_b.ohms
        high, amps = self.vcc_source * self.r_b.ohms / total, self.vcc_source / total
        self.report.append(f"High level at the receiver: {high:.2f} V for a {self.vcc:g} V input")
        self.report.append(f"The driver supplies {1000 * amps:.0f} mA while high; check that it can. A larger r_bot needs less, "
                           f"but only suits short tracks")
        self.notes.append(f"High level {high:.2f} V, {1000 * amps:.0f} mA")
        if abs(high / self.vcc - 1) > self.vout_tol:
            self.errors.append(f"Rs={fmt_ohms(self.r_s.ohms)} and {fmt_ohms(self.r_b.ohms)} give a high level of {high:.2f} V, "
                               f"wanted {self.vcc:g} V (limit {100 * self.vout_tol:g} %). Use Rs={fmt_ohms(nearest(E96, max(ideal, 1)))}.")

    def summary(self) -> str:
        load = [r for r in (self.r_t, self.r_b) if r]
        return "\n".join([f"LVCMOS {self.vcc_source:g} V -> {self.sink} input at {self.vcc:g} V, {self.in_net} -> {self.out_net}",
                          f"  Rs={fmt_ohms(self.r_s.ohms)} at the driver, " + " and ".join(fmt_ohms(r.ohms) for r in load)
                          + " at the receiver",
                          *(f"  {r}" for r in self.report), *(f"  WARNING: {w}" for w in self.warnings)])

    def seed(self, project: str) -> str:
        return f"{self.KEY}/{project}/{self.out_net}/R{self.ref_r}"

    def paper(self, sheet: Sheet) -> str:
        return smallest_paper(sheet)

    def library_symbol(self) -> Node | None:
        return None

    def draw(self, sheet: Sheet) -> None:
        drawing.draw(self, sheet)


if __name__ == "__main__":
    main(FromLvcmos)
