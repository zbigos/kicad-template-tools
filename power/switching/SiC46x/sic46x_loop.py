"""The loop of the SiC448, SiC46x and SiC47x, after "Error Amplifier Compensation Value Selection" in Vishay
77185, 65124 and 75786.

The model is for continuous conduction and takes the output capacitors' ESR as zero, the low end for phase."""
import cmath
import math
from typing import NamedTuple

GM = 300e-6             # error amplifier transconductance, typ
R_OUT = 40e6            # its output resistance
R_VSNS = 65e3           # input resistance of VSNS
ZERO_BELOW_LC = 5       # the compensation zero sits this far below the LC pole


class Stage(NamedTuple):
    """The power stage with its ripple network, and the feedback divider's ratio."""
    vout: float
    fsw: float
    henries: float
    farads: float       # output capacitance left under bias
    r_x: float
    c_x: float
    c_y: float
    ratio: float

    def control_to_output(self, f: float, vin: float, load: float) -> complex:
        """H(s) of the datasheet. `load` is in ohms."""
        s = 2j * math.pi * f
        gain = 2 * vin * self.r_x * self.c_x * self.fsw / self.vout
        x, y = 1 + s * self.r_x * self.c_x, 1 + s * R_VSNS * self.c_y
        lc = self.henries * self.farads
        ramp = 1 + s * (self.r_x * self.c_x + self.henries / load) + s * s * lc
        return gain * x * y / ((1 + s * self.henries / load + s * s * lc) * x * y
                               + gain * R_VSNS * self.c_y * s * ramp)

    def resonance(self) -> float:
        return 1 / (2 * math.pi * math.sqrt(self.henries * self.farads))

    def r_comp(self, crossover: float, vin: float, load: float) -> float:
        return 1 / (abs(self.control_to_output(crossover, vin, load)) * GM * self.ratio)

    def c_comp(self, r_comp: float) -> float:
        return ZERO_BELOW_LC * math.sqrt(self.henries * self.farads) / r_comp

    def loop(self, f: float, vin: float, load: float, r_comp: float, c_comp: float) -> complex:
        s = 2j * math.pi * f
        amp = GM * R_OUT * (1 + s * r_comp * c_comp) * self.ratio / (1 + s * (r_comp + R_OUT) * c_comp)
        return self.control_to_output(f, vin, load) * amp

    def margin(self, vin: float, load: float, r_comp: float, c_comp: float) -> tuple[float, float]:
        """(crossover in Hz, phase margin in degrees) at the first fall of the loop gain below 1."""
        low = high = 100.0
        while abs(self.loop(high, vin, load, r_comp, c_comp)) >= 1:
            if high >= self.fsw / 2:
                return high, 0.0        # still gain at half the switching frequency
            low, high = high, high * 1.05
        for _ in range(40):
            mid = math.sqrt(low * high)
            low, high = (mid, high) if abs(self.loop(mid, vin, load, r_comp, c_comp)) >= 1 else (low, mid)
        return high, 180 + math.degrees(cmath.phase(self.loop(high, vin, load, r_comp, c_comp)))
