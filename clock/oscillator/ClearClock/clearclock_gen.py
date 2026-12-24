#!/usr/bin/env python3
"""Generate a checked LVPECL, LVDS or HCSL clock oscillator circuit as a KiCad 10 schematic.

    python3 clearclock_gen.py                                   # LVDS, 156.25 MHz, 3.3 V
    python3 clearclock_gen.py --mpn AX3PAF1-156.2500T -o lvpecl.kicad_sch
    python3 clearclock_gen.py --mpn AX3HAF1-100.0000T --coupling ac -o hcsl.kicad_sch

or, as a library:

    from clearclock_gen import DiffClock
    DiffClock(mpn="AX3PAF1-156.2500T", coupling="ac", receiver="complete").write("clock.kicad_sch")

The part number decides the output type, and that the circuit. Works with every differential
oscillator in gigalib. Invalid designs raise DesignError listing every problem found.
"""
import sys
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[3] / "common"), str(HERE.parents[2])]
import clearclock_drawing as drawing  # noqa: E402
from kicad_blocks import Resistor, Sheet, cap, fmt_ohms, main  # noqa: E402
from kicad_blocks.parts import find_resistor  # noqa: E402
from kicad_blocks.values import E96, nearest  # noqa: E402
from kicad_clock import Oscillator  # noqa: E402

# ---------------------------------------------------------------- terminations
# Abracon's test circuits: AK1B p. 9, AK2 p. 9, AK2A p. 8 and 9, AK3A p. 8, AK5 p. 6, AK7 p. 10, AX3 p. 12, AX5 p. 11, AX7 p. 10
Z0 = 50.0                           # ohm, each line
PECL_VTT = 2.0                      # LVPECL ends in 50 ohm to VDD - 2 V
RS_HCSL = {"AX5": "none", "AX7": "none"}    # their circuits have no series resistors; 33 ohm elsewhere
NEEDS_AC = ("AX5", "AX7")           # with LVDS at 1.8 V: AC coupling, receiver side biased to 1.3 V
VOCM = 1.3
# LVPECL needs a DC path when AC coupled. TI SCAA059C: 150 ohm at 3.3 V; Microchip (LVPECL
# application, single resistor termination): 84 ohm at 2.5 V
R_EMITTER = ((3.0, "150R"), (0.0, "84R5"))
MATCH = 0.05                        # a termination further off than this gets a warning


# ---------------------------------------------------------------- design
@dataclass
class DiffClock(Oscillator):
    PART, KEY, WHAT = "Abracon ClearClock", "clearclock", "lvds oscillator circuit"
    OUTPUTS = ("LVPECL", "LVDS", "HCSL")

    mpn: str = "AX3DAF1-156.2500T"
    coupling: str | None = None     # "dc", "ac" or "open"; default: dc, ac where Abracon asks for it
    receiver: str = "bare"          # "complete": it terminates and biases itself (LVDS, AC coupled LVPECL)
    # resistors: part number or value; None is picked for the output type and supply
    r_top: str | None = None        # LVPECL: to VDD
    r_bot: str | None = None        # LVPECL: to GND
    r_emitter: str | None = None    # LVPECL, AC coupled: to GND, before the capacitors
    r_series: str | None = None     # HCSL: at the oscillator; "none" leaves them out
    r_shunt: str = "49R9"           # HCSL: to GND
    r_diff: str = "100R"            # between the lines
    r_bias: str = "49R9"            # from each line to the bias rail
    coupling_cap: str = "GRM155R71C104KA88D"
    # a rail that biases the receiver side of the capacitors, or VTT of a DC coupled LVPECL
    bias_net: str | None = None
    bias_volts: float | None = None
    net_class: str = "DIFF_100R"    # "none" leaves out the directives and the box

    def __post_init__(self) -> None:
        self.prepare()
        series = self.osc.fields["Series"]
        self.needs_ac = self.output == "LVDS" and series in NEEDS_AC and self.volts < 2.0
        self.ac = (self.coupling or ("ac" if self.needs_ac else "dc")) == "ac"
        self.check_choices()
        self.finish()
        self.pair: tuple[Resistor, Resistor] | None = None      # Thevenin: top, bottom
        self.shunt: Resistor | None = None                      # to GND, one per line
        self.bias: Resistor | None = None                       # to the bias rail, one per line
        self.across: Resistor | None = None                     # between the lines
        self.series: Resistor | None = None                     # in each line
        self.c_couple = cap(self.coupling_cap) if self.ac else None
        self.notes: list[str] = []
        if self.bias_net:
            self.bias = resistor_pair(self.value(self.r_bias), "r_bias")
            self.match("Bias", self.bias.ohms)
        if self.coupling == "open":
            self.report.append("Outputs left bare. Add clock/conversion/Differential with "
                               f"--source {self.output.lower()} --in-net {self.out}")
            self.notes.append("Not terminated: needs a converter")
        else:
            {"LVPECL": self.lvpecl, "LVDS": self.lvds, "HCSL": self.hcsl}[self.output]()
        if self.ac:
            self.check_ac()
        self.finish()

    def check_choices(self) -> None:
        if self.coupling not in (None, "dc", "ac", "open"):
            self.errors.append(f"coupling={self.coupling!r}: use dc, ac or open.")
        if self.coupling == "open" and (self.bias_net or self.receiver != "bare"):
            self.errors.append("coupling=open draws nothing at the outputs: leave out bias_net and receiver.")
        if self.receiver not in ("bare", "complete"):
            self.errors.append(f"receiver={self.receiver!r}: use bare or complete.")
        if self.needs_ac and self.coupling == "dc":
            self.errors.append(f"{self.osc.mpn}: Abracon asks for AC coupling with LVDS at 1.8 V.")
        if (self.bias_net is None) != (self.bias_volts is None):
            self.errors.append("Set bias_net and bias_volts together (name and voltage of the bias rail).")
        if self.bias_net in (self.rail, self.out, "GND"):
            self.errors.append(f"{self.bias_net} is the name of two different nets; they would be shorted.")
        if self.receiver == "complete":
            if self.output == "HCSL" or (self.output == "LVPECL" and not self.ac):
                self.errors.append(f"{self.output}{'' if self.ac else ', DC coupled,'} needs its resistors to GND, whatever "
                                   f"the receiver has inside. Leave receiver out.")
            if self.bias_net:
                self.errors.append("A receiver with its own termination needs no bias resistors: use bias_net or "
                                   "receiver=complete, not both.")
        if self.bias_net and self.output == "HCSL":
            self.errors.append("HCSL already ends in its resistors to GND; bias resistors would load it twice.")
        if self.bias_net and self.output == "LVDS" and not self.ac:
            self.errors.append("DC coupled LVDS sets its own common mode; bias_net needs coupling=ac.")

    def match(self, what: str, ohms: float, wanted: float = Z0) -> None:
        if abs(ohms / wanted - 1) > MATCH:
            self.warnings.append(f"{what}: {ohms:.1f} ohm on a {wanted:g} ohm line.")

    # -- one per output type
    def lvpecl(self) -> None:
        vtt = self.volts - PECL_VTT
        if self.ac:
            emitter = self.r_emitter or next(r for least, r in R_EMITTER if self.volts >= least)
            self.shunt = resistor_pair(self.value(emitter), "r_emitter")
            self.report.append(f"LVPECL, AC coupled: {fmt_ohms(self.shunt.ohms)} to GND carry the output current")
            if not self.bias and self.receiver == "bare":
                self.across = resistor_pair(self.value(self.r_diff), "r_diff")
                self.match("Termination", self.across.ohms, 2 * Z0)
            return
        if self.bias:
            assert self.bias_volts is not None
            if abs(self.bias_volts - vtt) > 0.1:
                self.errors.append(f"DC coupled LVPECL ends at VDD - 2 V = {vtt:.2f} V, but {self.bias_net} is "
                                   f"{self.bias_volts:g} V.")
            self.report.append(f"LVPECL: {fmt_ohms(self.bias.ohms)} to {self.bias_net}, {self.bias_volts:g} V")
            return
        top, bottom = Z0 * self.volts / vtt, Z0 * self.volts / PECL_VTT
        self.pair = (resistor_pair(self.pick(self.r_top, top), "r_top"),
                     resistor_pair(self.pick(self.r_bot, bottom), "r_bot"))
        a, b = (r.ohms for r in self.pair)
        at, z = self.volts * b / (a + b), a * b / (a + b)
        self.report.append(f"LVPECL: {fmt_ohms(a)} and {fmt_ohms(b)} are {z:.1f} ohm to {at:.2f} V, wanted 50 ohm to "
                           f"VDD - 2 V = {vtt:.2f} V")
        self.notes.append(f"{z:.1f} ohm to {at:.2f} V (VDD - 2 V)")
        self.match("Termination", z)
        if abs(at - vtt) > 0.1:
            self.warnings.append(f"The termination voltage is {at:.2f} V, wanted {vtt:.2f} V.")

    def lvds(self) -> None:
        if not self.bias and self.receiver == "bare":
            self.across = resistor_pair(self.value(self.r_diff), "r_diff")
            self.match("Termination", self.across.ohms, 2 * Z0)
        ends = (f"{fmt_ohms(self.bias.ohms)} from each line to {self.bias_net}" if self.bias else
                f"{fmt_ohms(self.across.ohms)} between the lines" if self.across else "inside the receiver")
        self.report.append(f"LVDS{', AC coupled' if self.ac else ''}: terminated {'by ' if self.across or self.bias else ''}{ends}")
        if self.needs_ac and not self.bias:
            self.warnings.append(f"Abracon's circuit for this part biases the receiver side to {VOCM} V. Set bias_net and "
                                 f"bias_volts, unless the receiver biases itself.")

    def hcsl(self) -> None:
        given = self.r_series or RS_HCSL.get(self.osc.fields["Series"], "33R")
        self.series = self.value(given)
        self.shunt = resistor_pair(self.value(self.r_shunt), "r_shunt")
        self.match("Termination", self.shunt.ohms)
        self.report.append(f"HCSL: {fmt_ohms(self.shunt.ohms)} to GND on each line"
                           + (f", {fmt_ohms(self.series.ohms)} in series at the oscillator" if self.series else ""))

    def check_ac(self) -> None:
        assert self.c_couple
        self.report.append(f"Coupling capacitors: {self.c_couple}")
        if self.bias:
            self.report.append(f"Receiver side biased to {self.bias_volts:g} V by {self.bias_net}")
        else:
            self.report.append("The receiver has to set its own common mode voltage behind the capacitors")
            self.notes.append("The receiver must bias itself")

    def pick(self, spec: str | None, ideal: float) -> Resistor | None:
        """A given resistor, or the E96 one closest to `ideal`."""
        return self.value(spec) if spec else find_resistor(nearest(E96, ideal), self.r_case)

    def summary(self) -> str:
        return self.lines(f"Nets {self.out}_P and {self.out}_N")

    def draw(self, sheet: Sheet) -> None:
        drawing.draw(self, sheet)


def resistor_pair(r: Resistor | None, option: str) -> Resistor:
    """The resistor used on both lines. This circuit does not work without it."""
    if r is None:
        raise ValueError(f"{option}: this circuit needs the resistor; give a part number or a value.")
    return r


if __name__ == "__main__":
    main(DiffClock)
