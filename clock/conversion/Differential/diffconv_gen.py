#!/usr/bin/env python3
"""Generate the passive circuit that connects a differential clock of one standard to a receiver of
another, as a KiCad 10 schematic. It is always AC coupled.

    python3 diffconv_gen.py                                     # HCSL -> LVDS
    python3 diffconv_gen.py --source lvpecl --sink hcsl --vcc 3.3 -o conv.kicad_sch
    python3 diffconv_gen.py --source lvds --sink lvds --receiver complete   # to MGTREFCLK: capacitors only

or, as a library:

    from diffconv_gen import DiffConverter
    DiffConverter(source="lvpecl", sink="lvds", in_net="CK", out_net="FPGA_CK").write("conv.kicad_sch")

Three questions decide the circuit: what drives it (source), what receives it (sink), and what the
receiver already has inside (receiver). Invalid designs raise DesignError listing every problem found.
"""
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[3] / "common"), str(HERE.parents[2])]
import diffconv_drawing as drawing  # noqa: E402
from kicad_blocks import (PORTS, Block, DesignError, Divider, Node, Resistor, Sheet, cap, fmt_ohms,  # noqa: E402
                          main, rail_name, resistor, smallest_paper)
from kicad_blocks.parts import find_resistor  # noqa: E402
from kicad_blocks.values import E24, E96, nearest  # noqa: E402

# ---------------------------------------------------------------- the standards
# TI SNAA377 (2025), TI SCAA059C (2007), and Microchip "Differential Clock Translation"
Z0 = 50.0                           # ohm, each line
R_EMITTER = ((3.0, "150R"), (0.0, "84R5"))      # LVPECL to GND: TI, all circuits, at 3.3 V; Microchip at 2.5 V
R_BIAS = 13e3                       # top of the LVDS bias divider, SNAA377 figure 3-26
MATCH = 0.05                        # a termination further off than this gets a warning


class Standard(NamedTuple):
    swing: float                    # V, typical, each line; Microchip table 1
    least: float                    # V, smallest differential input a receiver is guaranteed to accept


STANDARDS = {
    "lvpecl": Standard(0.80, 0.31),             # SCAA059C table 2
    "lvds": Standard(0.35, 0.20),               # SCAA059C table 2; the LVDS standard says 0.1
    "hcsl": Standard(0.70, 0.15),               # PCI Express reference clock: +/-150 mV
    "lphcsl": Standard(0.70, 0.15),
    "cml": Standard(0.40, 0.40)}                # SCAA059C table 2
SOURCES = tuple(STANDARDS)
SINKS = ("lvpecl", "lvds", "hcsl", "cml")
RECEIVERS = ("bare", "biased", "complete")


def common_mode(sink: str, vcc: float) -> float:
    """What the receiver wants to see behind the capacitors."""
    return {"lvpecl": vcc - 1.3, "lvds": 1.2, "hcsl": 0.35, "cml": vcc}[sink]


# ---------------------------------------------------------------- design
@dataclass
class DiffConverter(Block):
    PART, KEY, WHAT = "clock", "diffconv", "hcsl_lvds converter between differential standards"

    source: str = "hcsl"            # what drives the lines: lvpecl, lvds, hcsl, lphcsl, cml
    sink: str = "lvds"              # what receives them: lvpecl, lvds, hcsl, cml
    receiver: str = "bare"          # "bare": no resistors inside; "biased": sets its own common mode;
    #                                 "complete": also has the termination inside
    vcc: float = 3.3                # supply of the receiver
    vcc_net: str | None = None
    vcc_source: float | None = None     # supply of the driver, for LVPECL and CML; default: vcc
    vcc_source_net: str | None = None
    # resistors: part number or value; None is worked out, "none" leaves an optional one out
    r_series: str | None = None     # at the driver, HCSL and LP-HCSL; default 33R
    r_load: str | None = None       # at the driver, to GND: LVPECL 150R or 84R5, HCSL 49R9
    r_pullup: str = "none"          # at a CML driver without its own: 49R9
    r_atten: str | None = None      # in series, brings the LVPECL swing down to what the receiver expects
    r_diff: str = "100R"            # between the lines
    r_top: str | None = None        # at the receiver, to its supply
    r_bot: str | None = None        # at the receiver, to GND
    coupling_cap: str = "GRM155R71C104KA88D"
    rc_case: str = "0402"
    in_net: str = "CLK_IN"          # becomes CLK_IN_P and CLK_IN_N
    in_type: str = "local"          # "local", "hierarchical" or "global"
    out_net: str = "CLK_OUT"
    out_type: str = "local"
    net_class: str = "DIFF_100R"    # "none" leaves out the directives and the box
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
        self.v_source = self.vcc_source or self.vcc
        self.rail = self.vcc_net or rail_name(self.vcc)
        self.source_rail = self.vcc_source_net or (self.rail if self.v_source == self.vcc else rail_name(self.v_source))
        self.check_choices()
        self.stop_on_errors()
        self.c = cap(self.coupling_cap)
        self.at_driver()
        self.at_receiver()
        self.check_swing()
        if self.strict:
            self.errors += self.warnings
        self.stop_on_errors()

    def stop_on_errors(self) -> None:
        if self.errors:
            raise DesignError(self.errors)

    def check_choices(self) -> None:
        for option, value, allowed in (("source", self.source, SOURCES), ("sink", self.sink, SINKS),
                                       ("receiver", self.receiver, RECEIVERS),
                                       ("in_type", self.in_type, tuple(PORTS)), ("out_type", self.out_type, tuple(PORTS))):
            if value not in allowed:
                self.errors.append(f"{option}={value!r}: use {', '.join(allowed)}.")
        if self.in_net == self.out_net:
            self.errors.append(f"Input and output are both called {self.in_net}; the circuit would be shorted.")
        for what, name, volts in (("sink", self.sink, self.vcc), ("source", self.source, self.v_source)):
            if name == "lvpecl" and volts < 2.3:
                self.errors.append(f"{what}=lvpecl at {volts:g} V: LVPECL needs 2.5 or 3.3 V.")
        if self.receiver == "bare" and self.sink == "lvds" and self.vcc < 1.5:
            self.errors.append(f"vcc={self.vcc:g} V is too low to bias an LVDS receiver to 1.2 V.")
        if self.rail == self.source_rail and self.v_source != self.vcc:
            self.errors.append(f"{self.rail} is used for {self.vcc:g} V and for {self.v_source:g} V.")

    def value(self, spec: str) -> Resistor | None:
        return None if spec == "none" else resistor(spec, self.rc_case)

    def needed(self, spec: str, option: str) -> Resistor:
        r = self.value(spec)
        if r is None:
            raise DesignError([f"{option}: this circuit needs the resistor; give a part number or a value."])
        return r

    # -- before the capacitors
    def at_driver(self) -> None:
        """What the driver needs: a DC path for LVPECL and HCSL, pull-ups for some CML."""
        self.r_s = self.r_g = self.r_up = self.r_a = None
        if self.source in ("hcsl", "lphcsl"):
            self.r_s = self.value(self.r_series or "33R")
        if self.source == "hcsl":
            self.r_g = self.needed(self.r_load or "49R9", "r_load")
        if self.source == "lvpecl":
            self.r_g = self.needed(self.r_load or next(r for least, r in R_EMITTER if self.v_source >= least), "r_load")
        if self.source == "cml":
            self.r_up = self.value(self.r_pullup)
            if not self.r_up:
                self.report.append("The CML driver is taken to have its own 50 ohm pull-ups. If not, set r_pullup=49R9")
        if self.source == "lvpecl":
            ideal = Z0 * (STANDARDS["lvpecl"].swing / STANDARDS[self.sink].swing - 1)
            if self.r_atten:
                self.r_a = self.value(self.r_atten)
            elif ideal > 1:
                self.r_a = find_resistor(nearest(E24, ideal), self.rc_case)
        elif self.r_atten:
            self.r_a = self.value(self.r_atten)

    # -- behind the capacitors
    def at_receiver(self) -> None:
        """Termination and common mode, as far as the receiver doesn't have them."""
        self.r_x: Resistor | None = None
        self.divider: Divider | None = None
        self.pull: Resistor | None = None
        vcm = common_mode(self.sink, self.vcc)
        # LVDS drivers want their 100 ohm on their own side of the capacitors (TI LMK00301, section 9.3)
        self.x_first = self.source == "lvds"
        if self.receiver != "complete" and (self.sink == "lvds" or self.receiver == "biased"):
            self.r_x = self.needed(self.r_diff, "r_diff")
            self.match(self.r_x.ohms / 2)
        if self.receiver == "complete":
            self.report.append("Receiver: terminates and biases itself, nothing but the capacitors in front of it")
            self.notes.append("Termination and bias are inside the receiver")
        elif self.receiver == "biased":
            self.report.append(f"Receiver: biases itself, terminated by {fmt_ohms(self.r_diff_ohms)}")
            self.notes.append("The receiver must bias itself")
        elif self.sink == "cml":
            self.pull = self.needed(self.r_top or "49R9", "r_top")
            self.match(self.pull.ohms)
            self.report.append(f"Receiver: {fmt_ohms(self.pull.ohms)} from each line to {self.rail}")
        else:
            self.divider = self.bias_divider(vcm)

    @property
    def r_diff_ohms(self) -> float:
        return self.r_x.ohms if self.r_x else 0.0

    def bias_divider(self, vcm: float) -> Divider:
        """To vcm. For LVPECL and HCSL it is the 50 ohm termination too; for LVDS that is r_diff."""
        up, down = self.vcc / vcm, self.vcc / (self.vcc - vcm)
        if self.sink == "lvds":
            top = self.needed(self.r_top or "13k", "r_top")
            low = top.ohms * vcm / (self.vcc - vcm)
            bottom = resistor(self.r_bot, self.rc_case) if self.r_bot else find_resistor(nearest(E24, low), self.rc_case)
        else:
            top = self.needed(self.r_top, "r_top") if self.r_top else self.picked(Z0 * up)
            bottom = resistor(self.r_bot, self.rc_case) if self.r_bot else self.picked(Z0 * down)
        assert bottom
        d = Divider(top, bottom)
        got = self.vcc / d.gain
        self.report.append(f"Receiver: {fmt_ohms(top.ohms)} to {self.rail} and {fmt_ohms(bottom.ohms)} to GND bias each line to "
                           f"{got:.2f} V" + (f", {fmt_ohms(self.r_diff_ohms)} between the lines" if self.r_x else ""))
        self.notes.append(f"Common mode {got:.2f} V")
        if self.sink != "lvds":
            self.match(top.ohms * bottom.ohms / (top.ohms + bottom.ohms))
        if abs(got - vcm) > 0.1:
            self.warnings.append(f"The common mode is {got:.2f} V, {self.sink.upper()} wants {vcm:.2f} V.")
        return d

    def picked(self, ohms: float) -> Resistor:
        r = find_resistor(nearest(E96, ohms), self.rc_case)
        if not r:
            raise DesignError([f"gigalib has no 1 % {self.rc_case} resistor near {fmt_ohms(ohms)}."])
        return r

    def match(self, ohms: float) -> None:
        if abs(ohms / Z0 - 1) > MATCH:
            self.warnings.append(f"The lines end in {ohms:.1f} ohm each, wanted {Z0:g} ohm.")

    def check_swing(self) -> None:
        """Typical swing of each line at the receiver, which is the differential amplitude too."""
        swing = STANDARDS[self.source].swing
        ra = self.r_a.ohms if self.r_a else 0.0
        if self.source == "hcsl" and self.r_g:          # a current source: every load to ground lowers it
            load = 1 / (1 / self.r_g.ohms + 1 / (ra + Z0))
            swing *= load / Z0
        elif self.source == "lphcsl":                   # matched in series: the termination halves it
            swing /= 2
        at_receiver = swing * Z0 / (Z0 + ra)
        least = STANDARDS[self.sink].least
        self.report.append(f"Swing at the receiver: about {1000 * at_receiver:.0f} mV on each line (typical); "
                           f"{self.sink.upper()} is typically {1000 * STANDARDS[self.sink].swing:.0f} mV")
        if at_receiver < 0.95 * least:
            self.warnings.append(f"About {1000 * at_receiver:.0f} mV reach the receiver; {self.sink.upper()} inputs are "
                                 f"only sure to work from {1000 * least:.0f} mV. Check its datasheet.")
        elif at_receiver > 1.5 * STANDARDS[self.sink].swing:
            self.warnings.append(f"About {1000 * at_receiver:.0f} mV reach the receiver, much more than {self.sink.upper()} "
                                 f"usually has. Check its largest input, or set r_atten.")

    def summary(self) -> str:
        parts = (("Rs", self.r_s), ("to GND", self.r_g), ("pull-up", self.r_up), ("attenuator", self.r_a))
        driver = ", ".join(f"{name} {fmt_ohms(r.ohms)}" for name, r in parts if r) or "nothing"
        return "\n".join([f"{self.source.upper()} -> {self.sink.upper()}, {self.in_net} -> {self.out_net}",
                          f"  Driver: {driver}", f"  Coupling capacitors: {self.c}",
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
    main(DiffConverter)
