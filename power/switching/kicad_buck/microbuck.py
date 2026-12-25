"""What the Vishay microBUCK templates share: the options and checks around EN, power-good and boot."""
from kicad_blocks import PORTS, Cap, Part, Resistor, resistor

from .converter import Converter

R_PG_MIN = 10e3


class Microbuck(Converter):
    """Attributes that the subclasses' dataclass fields and checks provide."""

    ff_cap: str
    en_signal: str | None
    en_signal_type: str
    pg_type: str
    pg_net: str | None
    pg_rail: float | None
    pg_r: str | float
    r_case: str
    ref_u: int
    ref_l: int
    ref_c: int
    ref_r: int
    # set by check()
    ic: Part
    boot: Cap
    r_boot: Resistor
    ff: Cap | None
    r_pg: Resistor | None

    def check_choices(self, *choices: tuple[str, object, tuple[object, ...]]) -> None:
        """(name, value, allowed) of each option with a fixed set of values."""
        ports = (("en_signal_type", self.en_signal_type, tuple(PORTS)), ("pg_type", self.pg_type, tuple(PORTS)))
        for name, value, allowed in (*choices, *ports):
            if value not in allowed:
                self.errors.append(f"{name}={value!r}: use {', '.join(str(a) for a in allowed if a is not None)}.")
        if (self.pg_net is None) != (self.pg_rail is None):
            self.errors.append("Set pg_net and pg_rail together (name and voltage of the PG pull-up rail).")
        if self.en_signal in (self.out_rail, self.inner_net("SW"), self.inner_net("FB")):
            self.errors.append(f"EN is fed from the converter's own net {self.en_signal}; it would never start.")

    def check_enable_and_pg(self, en_on: float, en_off: float, en_max: float, pg_max: float) -> None:
        if self.en_signal:
            self.report.append(f"EN from {self.en_signal} ({self.en_signal_type}), level not checked: on above "
                               f"{en_on} V, off below {en_off} V, at most {en_max:g} V")
        else:
            self.report.append("EN tied to VIN: starts with the input")
        self.r_pg = None
        if self.pg_net is None or self.pg_rail is None:
            self.report.append("PGOOD: open drain, no pull-up fitted")
            return
        self.r_pg = resistor(self.pg_r, self.r_case)
        if self.pg_rail > pg_max:
            self.errors.append(f"PGOOD is pulled up to {self.pg_rail:g} V but the pin's absolute maximum is "
                               f"{pg_max:g} V.")
        if self.r_pg.ohms <= R_PG_MIN * 0.99:
            self.errors.append(f"PGOOD pull-up {self.r_pg} is below the datasheet's 10k.")
