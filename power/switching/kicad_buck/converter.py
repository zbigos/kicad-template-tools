"""Base class of the converters: resolves the parts, runs the checks, and
reports the result."""
from abc import abstractmethod

from kicad_blocks import cap, inductor, rail_name

from .checks import Checks


class Converter(Checks):
    """Subclasses are dataclasses. Their fields are the options and stay as given; what they
    resolve to is in cin, cout, coil, fb, in_rail and out_rail."""

    vin_tol: float
    input_caps: list[str]
    output_caps: list[str]
    inductor: str
    vin_net: str | None
    vout_net: str | None
    strict: bool

    def __post_init__(self) -> None:
        self.cin = [cap(c) for c in self.input_caps]
        self.cout = [cap(c) for c in self.output_caps]
        self.coil = inductor(self.inductor)
        self.in_rail = self.vin_net or rail_name(self.vin)
        self.out_rail = self.vout_net or rail_name(self.vout)
        self.vlo = self.vin * (1 - self.vin_tol)
        self.vhi = self.vin * (1 + self.vin_tol)
        self.errors, self.warnings, self.report = [], [], []
        self.check()
        if self.strict:
            self.errors += self.warnings
        self.stop_on_errors()

    @abstractmethod
    def check(self) -> None:
        """Set self.fb and fill errors, warnings and report. Check ranges first and call
        stop_on_errors() before any maths."""

    def summary(self) -> str:
        return "\n".join(
            [f"{self.PART}: {self.in_rail} -> {self.out_rail} @ {self.iout:g} A",
             f"  FB  Rtop={self.fb.top}  Rbot={self.fb.bottom}",
             f"  L   {self.coil}",
             *(f"  {r}" for r in self.report),
             *(f"  WARNING: {w}" for w in self.warnings)])
