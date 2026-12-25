"""Design checks that apply to any buck. They add to self.errors, self.warnings and self.report."""
import math
from typing import NamedTuple

from kicad_blocks import Cap, Divider, Inductor, Regulator, biased


class Ripple(NamedTuple):
    nominal: float          # A, peak to peak
    worst: float            # with the inductor at its lower tolerance and the lowest frequency
    peak: float             # worst inductor current


class Checks(Regulator):
    vout: float
    vin: float
    iout: float
    vout_tol: float
    # set by Converter
    vlo: float
    vhi: float
    in_rail: str
    cin: list[Cap]
    cout: list[Cap]
    coil: Inductor
    fb: Divider

    def check_ranges(self, vref: float, vout_max: float, iout_max: float, vin_min: float,
                     vin_max: float, vin_tol: float) -> None:
        if not vref < self.vout <= vout_max:
            self.errors.append(f"VOUT={self.vout:g} V is outside the {self.PART} range "
                               f"({vref} V < VOUT <= {vout_max} V).")
        if not 0 < self.iout <= iout_max:
            self.errors.append(f"IOUT={self.iout:g} A: the {self.PART} delivers at most "
                               f"{iout_max:g} A continuous.")
        if self.vlo < vin_min or self.vhi > vin_max:
            self.errors.append(f"VIN={self.vin:g} V +/-{100 * vin_tol:g} % spans {self.vlo:.2f}.."
                               f"{self.vhi:.2f} V; the part needs {vin_min}..{vin_max} V.")
        if self.vout >= self.vin:
            self.errors.append(f"VOUT={self.vout:g} V is not below VIN={self.vin:g} V; "
                               f"this is a buck.")
        if self.in_rail == self.out_rail:
            self.errors.append(f"Input and output rails are both called {self.in_rail}; "
                               f"they would be shorted.")
        if not self.cin or not self.cout:
            self.errors.append("input_caps and output_caps each need at least one part.")

    def report_vout(self, vref: float, vref_tol: float) -> None:
        v = vref * self.fb.gain
        spread = vref_tol + (self.fb.top.tol + self.fb.bottom.tol) * (1 - vref / v)
        self.report.append(f"VOUT {v:.3f} V nominal, {v * (1 - spread):.3f}..{v * (1 + spread):.3f} V "
                           f"worst case (Vref and R tolerance)")

    def check_on_time(self, fsw: float, t_min: float) -> None:
        t_on = self.vout / (self.vhi * fsw)
        if t_on < t_min:
            self.errors.append(f"On-time at VIN={self.vhi:.2f} V is {t_on * 1e9:.0f} ns, below the "
                               f"{t_min * 1e9:.0f} ns minimum.")

    def check_dropout(self, rds_hs: float, duty_max: float = 1.0) -> bool:
        need = (self.vout + self.iout * (rds_hs + self.coil.dcr)) / duty_max
        if self.vlo < need:
            self.errors.append(f"Dropout: {self.vout:g} V at {self.iout:g} A needs VIN >= "
                               f"{need:.2f} V, but VIN can fall to {self.vlo:.2f} V.")
        return self.vlo >= need

    def check_inductor(self, fsw: float, limit_min: float, limit_high: float, which: str,
                        fsw_min: float | None = None) -> Ripple:
        """limit_min: guaranteed current limit; limit_high: the `which` (typical, maximum) one. fsw is the typical
        frequency; the worst ripple is at fsw_min, if given."""
        tag = f"Inductor {self.coil}"
        di = self.vout * (self.vhi - self.vout) / (self.vhi * self.coil.henries * fsw)
        worst = di / (1 - self.coil.tol) * fsw / (fsw_min or fsw)
        peak = self.iout + worst / 2
        if self.coil.isat < peak:
            self.errors.append(f"{tag}: saturates at {self.coil.isat:g} A but the peak current is "
                               f"{peak:.2f} A.")
        elif self.coil.isat < limit_high:
            self.warnings.append(f"{tag}: Isat {self.coil.isat:g} A is below the {limit_high} A {which} "
                                 f"current limit, so it saturates in an overload.")
        if peak > limit_min:
            self.errors.append(f"Peak inductor current {peak:.2f} A exceeds the guaranteed "
                               f"{limit_min} A current limit; reduce IOUT or raise L.")
        return Ripple(di, worst, peak)

    def check_caps(self, cin_min: float, cout_min: float) -> None:
        for bank, caps, vmax, minimum in (("Input", self.cin, self.vhi, cin_min),
                                          ("Output", self.cout, self.vout, cout_min)):
            for c in dict.fromkeys(caps):
                self.check_cap_voltage(f"{bank} cap", c, vmax)
            total = sum(c.farads for c in caps)
            if total < 0.999 * minimum:
                self.errors.append(f"{bank} capacitance is {total * 1e6:.3g} uF nominal; the "
                                   f"datasheet recommends at least {minimum * 1e6:g} uF.")

    def check_output_ripple(self, ripple: Ripple, fsw: float) -> float:
        """Returns the output capacitance left under bias."""
        left = sum(biased(c, self.vout) for c in self.cout)
        volts = ripple.worst / (8 * fsw * left)
        if volts > 0.01 * self.vout:
            self.errors.append(f"Output ripple is about {volts * 1e3:.0f} mV, over 1 % of VOUT; "
                               f"add output capacitance.")
        d = self.vout / self.vin
        self.report.append(
            f"Output ripple ~{volts * 1e3:.1f} mVpp (~{left * 1e6:.0f} uF left under bias, "
            f"ESR ignored); input cap RMS {self.iout * math.sqrt(d * (1 - d)):.2f} A")
        return left

    def check_soft_start(self, t_ss: float, limit: float) -> None:
        total = sum(c.farads for c in self.cout)
        amps = total * self.vout / t_ss
        if self.iout + amps > limit:
            self.warnings.append(
                f"Soft-start: charging {total * 1e6:.0f} uF in {t_ss * 1e3:g} ms takes "
                f"{amps:.2f} A; with {self.iout:g} A load it can hit the {limit} A current limit.")

    def check_thermal(self, rds_hs: float, rds_ls: float, theta: float, tj_max: float) -> None:
        # Conduction only, so this is a lower bound.
        d = self.vout / self.vin
        watts = self.iout ** 2 * (d * rds_hs + (1 - d) * rds_ls)
        tj = self.ambient + watts * theta
        self.report.append(f"IC conduction loss {watts:.2f} W, Tj >= {tj:.0f} C at "
                           f"{self.ambient:g} C ambient ({theta:g} C/W, no switching loss)")
        if tj > tj_max:
            self.errors.append(f"Thermal: Tj reaches {tj:.0f} C from conduction loss alone "
                               f"(limit {tj_max:g} C). Reduce IOUT or ambient.")
        elif tj > tj_max - 25:
            self.warnings.append(f"Thermal: Tj is at least {tj:.0f} C at {self.iout:g} A before "
                                 f"switching loss, limit {tj_max:g} C. Copper area matters.")
