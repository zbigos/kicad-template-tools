"""What every LDO template has: options, part, ranges, dropout, capacitors, thermal."""
from abc import abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import ClassVar

from kicad_blocks import (PORTS, Cap, DesignError, Divider, Node, Regulator, Sheet, any_cap, biased,
                          rail_name)

from . import drawing, symbol
from .choice import IcPart, named, pick

CERAMIC_ESR = 0.005         # ohm, an ASSUMPTION; gigalib has no ESR for ceramics


@dataclass
class LinearRegulator(Regulator):
    """Subclasses fill in the datasheet's limits, dropout() and ground_current()."""
    WHAT = "linear regulator"

    RTH_JA: ClassVar[dict[str, float]]          # C/W, by package code
    VIN_MIN: ClassVar[float] = 0
    VIN_MAX: ClassVar[float]
    IOUT_MAX: ClassVar[float]
    TJ_MAX: ClassVar[float] = 125
    CIN_MIN: ClassVar[float]                    # nominal
    COUT_MIN: ClassVar[float]
    COUT_MAX: ClassVar[float] = 1
    COUT_LEFT: ClassVar[float] = 0              # what must be left under bias, for stability
    ESR_MIN: ClassVar[float] = 0                # of the output capacitors
    ESR_MAX: ClassVar[float] = 1e3

    vout: float = 3.3
    iout: float | None = None       # adds the thermal estimate to the drawing
    vin: float = 5.0
    vin_tol: float = 0.05
    part: str | None = None         # gigalib part number; default: picked for vout and package
    package: str = ""
    input_caps: list[str] = field(default_factory=lambda: ["GRM155R61C105KA12D"])
    output_caps: list[str] = field(default_factory=lambda: ["GRM155R61C105KA12D"])
    r_case: str = "0402"            # for resistors given as values or picked
    ambient: float = 25.0
    rth_ja: float | None = None     # of your board; default: the datasheet's
    vin_net: str | None = None
    vout_net: str | None = None
    ref_u: int = 1
    ref_c: int = 1                  # inputs, then outputs
    ref_pwr: int = 1
    strict: bool = False            # treat warnings as errors

    def __post_init__(self) -> None:
        self.errors, self.warnings, self.report = [], [], []
        self.notes: list[str] = []
        # some parts have different limits for different versions
        self.rth_table, self.esr_max, self.vin_min = self.RTH_JA, self.ESR_MAX, self.VIN_MIN
        self.fb: Divider | None = None
        self.first_r = 0                # designator of Rtop
        self.in_rail = self.vin_net or rail_name(self.vin)
        self.out_rail = self.vout_net or rail_name(self.vout)
        self.vin_low, self.vin_high = self.vin * (1 - self.vin_tol), self.vin * (1 + self.vin_tol)
        self.ic = self.choose()
        self.check_ranges()
        self.stop_on_errors()
        self.set_output()
        self.check_headroom()
        self.check_caps()
        self.check_enable()
        self.check_thermal()
        if self.strict:
            self.errors += self.warnings
        self.stop_on_errors()

    # -- for the subclasses
    @abstractmethod
    def dropout(self, amps: float) -> float:
        """Maximum over temperature, V."""

    @abstractmethod
    def ground_current(self) -> float:
        """What the IC itself draws from VIN at the rated current, A."""

    def specified_from(self) -> float:
        """The VIN from which the datasheet guarantees the output voltage."""
        return 0

    def wants_adjustable(self) -> bool:
        return False

    def set_output(self) -> None:
        """Set self.fb if the part needs a divider."""
        if self.ic.volts != self.vout:
            self.errors.append(f"{self.ic.part.mpn} makes {self.ic.volts:g} V, not {self.vout:g} V.")

    def enable(self) -> tuple[str, str] | None:
        """The net that drives EN and its label type; None if EN is tied to VIN or missing."""
        return None

    def check_enable(self) -> None:
        pass

    def grounded(self) -> list[str]:
        """Pins on the right that are tied to GND."""
        return ["GND", "EP"]

    def left_open(self) -> list[str]:
        return ["NC", "DNC"]

    def draw_more(self, layout: "drawing.Layout") -> None:
        """Whatever only this part has."""

    # -- checks
    def choose(self) -> IcPart:
        if self.part is None:
            return pick(self.PART, self.package, self.vout, self.wants_adjustable())
        return named(self.PART, self.part)

    def check_ranges(self) -> None:
        if self.vin_low < self.vin_min or self.vin_high > self.VIN_MAX:
            self.errors.append(f"VIN={self.vin:g} V +/-{100 * self.vin_tol:g} % spans {self.vin_low:.2f}.."
                               f"{self.vin_high:.2f} V; the {self.PART} needs {self.vin_min:g}.."
                               f"{self.VIN_MAX:g} V.")
        if self.iout is not None and not 0 < self.iout <= self.IOUT_MAX:
            self.errors.append(f"IOUT={self.iout:g} A is outside the {self.PART} range "
                               f"(up to {self.IOUT_MAX:g} A).")
        if self.vin_low <= self.vout:
            self.errors.append(f"VIN falls to {self.vin_low:.2f} V, which is not above VOUT={self.vout:g} V.")
        if self.in_rail == self.out_rail:
            self.errors.append(f"Input and output are both called {self.in_rail}; they would be shorted.")
        if self.rth_ja is not None and self.rth_ja <= 0:
            self.errors.append("rth_ja must be above 0 C/W.")
        if not self.input_caps or not self.output_caps:
            self.errors.append("input_caps and output_caps each need at least one part.")
        if self.ambient < self.ic.coldest:
            self.errors.append(f"{self.ic.part.mpn} is specified from {self.ic.coldest:g} C, but ambient is "
                               f"{self.ambient:g} C.")
        signal = self.enable()
        if signal and signal[1] not in PORTS:
            self.errors.append(f"en_signal_type={signal[1]!r}: use {', '.join(PORTS)}.")

    def check_headroom(self) -> None:
        amps = self.IOUT_MAX if self.iout is None else self.iout
        room, needed = self.vin_low - self.vout, self.dropout(amps)
        self.report.append(f"Headroom {room:.2f} V at the lowest VIN, dropout up to {needed:.2f} V at {amps:g} A")
        if room < needed - 1e-9:
            hint = " Give iout if the load needs less." if self.iout is None else ""
            self.errors.append(f"Dropout: VIN falls to {self.vin_low:.2f} V, but {self.vout:g} V at {amps:g} A "
                               f"can need {self.vout + needed:.2f} V.{hint}")
        elif self.vin_low < self.specified_from() - 1e-9:
            self.warnings.append(f"The output tolerance is only specified from VIN={self.specified_from():.2f} V; "
                                 f"it falls to {self.vin_low:.2f} V.")

    def caps(self, what: str, mpns: Sequence[str]) -> list[Cap]:
        out = []
        for mpn in mpns:
            try:
                out.append(any_cap(mpn))
            except KeyError:
                raise DesignError([f"{what} cap {mpn}: gigalib gives no ESR for it, so it can't be checked. "
                                   f"Pick one that has it."]) from None
        return out

    def check_caps(self) -> None:
        self.cin, self.cout = self.caps("Input", self.input_caps), self.caps("Output", self.output_caps)
        for what, caps, volts in (("Input", self.cin, self.vin_high), ("Output", self.cout, self.vout)):
            for c in dict.fromkeys(caps):
                if c.esr is None:
                    self.check_cap_voltage(f"{what} cap", c, volts)
                elif c.volts < volts:
                    self.errors.append(f"{what} cap {c}: rated {c.volts:g} V but sees {volts:.2f} V.")
        if total(self.cin) < 0.999 * self.CIN_MIN:
            self.errors.append(f"Input capacitance is {total(self.cin) * 1e6:.3g} uF; the datasheet asks for "
                               f"{self.CIN_MIN * 1e6:g} uF.")
        good = [c for c in self.cout if self.ESR_MIN <= esr(c) <= self.esr_max]
        for c in dict.fromkeys(c for c in self.cout if c not in good):
            text = (f"Output cap {c}: ESR {'is close to 0' if c.esr is None else f'{c.esr:g} ohm'}; the datasheet "
                    f"asks for {self.ESR_MIN:g} to {self.esr_max:g} ohm.")
            self.warnings.append(text + " Next to the others it may make the output ring.")
        if total(good) < 0.999 * self.COUT_MIN:
            self.errors.append(f"Output capacitance with a suitable ESR ({self.ESR_MIN:g} to {self.esr_max:g} ohm) "
                               f"is {total(good) * 1e6:.3g} uF; the datasheet asks for {self.COUT_MIN * 1e6:g} uF.")
        elif (kept := sum(left(c, self.vout) for c in good)) < self.COUT_LEFT:
            self.errors.append(f"About {kept * 1e6:.2g} uF of the output capacitance is left under bias; "
                               f"the datasheet asks for {self.COUT_LEFT * 1e6:g} uF.")
        if total(self.cout) > 1.001 * self.COUT_MAX:
            self.errors.append(f"Output capacitance is {total(self.cout) * 1e6:.3g} uF; the limit is "
                               f"{self.COUT_MAX * 1e6:g} uF.")

    def check_thermal(self) -> None:
        if self.iout is None:
            self.report.append("Thermal not checked: no current given (iout)")
            return
        ground = self.ground_current()
        watts = (self.vin_high - self.vout) * self.iout + self.vin_high * ground
        rth = self.rth_table[self.ic.code] if self.rth_ja is None else self.rth_ja
        source = "datasheet" if self.rth_ja is None else "given"
        tj = self.ambient + watts * rth
        allowed = (self.TJ_MAX - self.ambient) / watts
        self.notes += [
            f"Loss at {self.iout:g} A: ({self.vin_high:.4g} - {self.vout:.4g}) V x {self.iout:g} A + "
            f"{self.vin_high:.4g} V x {ground * 1e3:.3g} mA = {watts:.3g} W",
            f"RthJA needed: below {allowed:.3g} C/W for Tj {self.TJ_MAX:g} C at {self.ambient:g} C ambient",
            f"RthJA {self.ic.package}: {rth:g} C/W ({source}), Tj {tj:.0f} C"]
        self.report += self.notes[-3:]
        if tj > self.TJ_MAX:
            self.errors.append(f"Thermal: {watts:.2f} W at {rth:g} C/W brings Tj to {tj:.0f} C (limit "
                               f"{self.TJ_MAX:g} C). RthJA would have to be below {allowed:.3g} C/W. Reduce iout, "
                               f"vin or ambient, use another package, or set rth_ja if your board is better.")
        elif tj > self.TJ_MAX - 25:
            self.warnings.append(f"Thermal: Tj is {tj:.0f} C at {self.iout:g} A, limit {self.TJ_MAX:g} C. "
                                 f"Copper area matters.")

    # -- output
    def summary(self) -> str:
        amps = "" if self.iout is None else f" @ {self.iout:g} A"
        divider = [f"  Divider  Rtop={self.fb.top}  Rbot={self.fb.bottom}"] if self.fb else []
        accuracy = self.ic.part.fields["Accuracy"]
        return "\n".join([f"{self.ic.part.mpn}: {self.in_rail} -> {self.out_rail}{amps}, {self.ic.package}",
                          f"  IC accuracy {accuracy}", *divider, *(f"  {r}" for r in self.report),
                          *(f"  WARNING: {w}" for w in self.warnings)])

    def library_symbol(self) -> Node:
        return symbol.library_symbol(self.ic.part)

    def draw(self, sheet: Sheet) -> None:
        drawing.draw(self, sheet)


def total(caps: Sequence[Cap]) -> float:
    return sum(c.farads for c in caps)


def esr(c: Cap) -> float:
    return CERAMIC_ESR if c.esr is None else c.esr


def left(c: Cap, volts: float) -> float:
    """Capacitance under bias. Tantalum and aluminium capacitors keep theirs."""
    return biased(c, volts) if c.esr is None else c.farads
