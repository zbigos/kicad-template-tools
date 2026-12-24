"""Options that only some LDOs have."""
from dataclasses import dataclass
from typing import ClassVar

from kicad_blocks import Divider, Resistor, fmt_ohms
from kicad_blocks.parts import gigalib

from .regulator import LinearRegulator


@dataclass
class WithEnable(LinearRegulator):
    """EN is tied to VIN unless a net drives it."""
    EN_HIGH: ClassVar[float]        # on above, V
    EN_LOW: ClassVar[float]         # off below

    en_signal: str | None = None
    en_signal_type: str = "local"   # "local", "hierarchical" or "global"

    def enable(self) -> tuple[str, str] | None:
        return (self.en_signal, self.en_signal_type) if self.en_signal else None

    def check_enable(self) -> None:
        self.notes.append(f"EN follows {self.in_rail}" if not self.en_signal else
                          f"{self.en_signal} above {self.EN_HIGH:g} V: on, below {self.EN_LOW:g} V: off")


@dataclass
class Adjustable(LinearRegulator):
    """Has versions with an output divider. Its reference is across the lower resistor (FB pin),
    or across the upper one (ADJ pin, REF_ON_TOP)."""
    VREF: ClassVar[float]
    VOUT_MAX: ClassVar[float]
    R_DEFAULT: ClassVar[str]        # the resistor across the reference
    I_DIVIDER_MIN: ClassVar[float]  # A, through the divider
    I_PIN: ClassVar[float]          # A, into FB or out of ADJ, through the other resistor
    REF_ON_TOP: ClassVar[bool] = False

    # output divider: part number or value; None is picked
    rtop: str | float | None = None
    rbot: str | float | None = None
    vout_tol: float = 0.01          # allowed nominal error of the divider
    ref_r: int = 1                  # Rtop, Rbot

    def wants_adjustable(self) -> bool:
        return self.rtop is not None or self.rbot is not None

    def uses_divider(self) -> bool:
        return self.ic.volts is None

    def set_output(self) -> None:
        if not self.uses_divider():
            super().set_output()
            if self.wants_adjustable():
                self.errors.append(f"{self.ic.part.mpn} has no divider. Leave out rtop and rbot, or pick an "
                                   f"adjustable part.")
            return
        self.first_r = self.ref_r
        if not self.VREF < self.vout <= self.VOUT_MAX:
            self.errors.append(f"VOUT={self.vout:g} V is outside the adjustable range (above {self.VREF:g} up to "
                               f"{self.VOUT_MAX:g} V).")
            self.stop_on_errors()
        if self.REF_ON_TOP:
            low, high = self.divider("Output divider", self.VREF, self.vout, self.vout_tol, self.rbot, self.rtop,
                                     self.R_DEFAULT, names=("Rbot", "Rtop"), least=10)
            self.fb = Divider(high, low)
            gain, across, other = 1 + low.ohms / high.ohms, high, low
        else:
            self.fb = self.divider("Output divider", self.VREF, self.vout, self.vout_tol, self.rtop, self.rbot,
                                   self.R_DEFAULT)
            gain, across, other = self.fb.gain, self.fb.bottom, self.fb.top
        nominal, amps = self.VREF * gain, self.VREF / across.ohms
        if amps < self.I_DIVIDER_MIN:
            self.errors.append(f"The divider carries {amps * 1e6:.3g} uA; the datasheet asks for at least "
                               f"{self.I_DIVIDER_MIN * 1e6:g} uA. Use {self.VREF / self.I_DIVIDER_MIN:.3g} ohm or "
                               f"less instead of {across}.")
        spread = nominal * (1 - 1 / gain) * (across.tol + other.tol)
        self.report.append(f"Divider: {nominal:.3f} V +/-{spread * 1e3:.0f} mV from the resistors, "
                           f"+{self.I_PIN * other.ohms * 1e3:.2g} mV from the pin's typical current")
        self.check_power(across, self.VREF)
        self.check_power(other, nominal - self.VREF)
        self.notes.append(f"{self.out_rail} = {self.VREF:g} V x (1 + {fmt_ohms(other.ohms)}/{fmt_ohms(across.ohms)}) = "
                          f"{nominal:.3f} V")

    def check_power(self, r: Resistor, volts: float) -> None:
        watts, rated = volts ** 2 / r.ohms, gigalib().quantity(r.fields["Power"], "W")
        if watts > rated:
            self.errors.append(f"Divider resistor {r}: {watts * 1e3:.0f} mW, rated {rated * 1e3:.0f} mW. Use a larger "
                               f"r_case.")
        elif watts > 0.5 * rated:
            self.warnings.append(f"Divider resistor {r}: {watts * 1e3:.0f} mW, more than half of its rating.")
