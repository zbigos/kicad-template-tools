#!/usr/bin/env python3
"""Generate a checked negative supply around the AP63356DV-7 (inverting buck-boost) for KiCad 10.

    python3 ap63356_inv_gen.py                              # +16V -> -5V, 0.1 A
    python3 ap63356_inv_gen.py --vin 12 --vin-tol 0.1 --vout -3.3 --inductor IHLP2525CZEK4R7M01

or, as a library:

    from ap63356_inv_gen import Inverter
    Inverter(iout=0.5).write("neg_5v.kicad_sch")

The chip's GND pin is the negative rail. The formulas are not those of a buck (see README).

Invalid designs raise DesignError listing every problem found.
"""
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parents[1] / "AP63356DV-7"), str(HERE.parents[3] / "common")]
import ap63356_gen as buck  # noqa: E402        the datasheet's constants and Table 1
import ap63356_inv_drawing as drawing  # noqa: E402
from kicad_blocks import (Cap, Divider, Node, Sheet, biased, cap, find_load_cap,  # noqa: E402
                          library_part, main, rail_name)
from kicad_buck import Converter  # noqa: E402

EN_PIN_MAX = buck.EN_ABS_MAX
F_RHP_MIN = 100e3                   # rule of thumb, not from the datasheet


@dataclass
class Inverter(Converter):
    PART, KEY, WHAT = "AP63356 inverting", "ap63356_inv", "supply"

    mpn: str = "AP63356DV-7"        # or "AP63357DV-7"
    vout: float = -5.0
    iout: float = 0.1
    vin: float = 16.0
    vin_tol: float = 0.3125
    input_caps: list[str] = field(       # VIN to the negative rail, at the chip
        default_factory=lambda: ["GRM31CD71H106KE11L", "GRM155R61H104KE14D"])
    bulk_caps: list[str] = field(        # VIN to system ground
        default_factory=lambda: ["GRM31CD71H106KE11L"])
    output_caps: list[str] = field(      # system ground to the negative rail
        default_factory=lambda: ["GRM32ER71E226KE15L"] * 2)
    inductor: str = "IHLP2525CZEK100M5A"
    clamp: str = "PMEG2010ER"       # Schottky across the output, or "none"
    boot_cap: str = "GRM155R71H104KE14D"
    r_case: str = "0402"
    rtop: str | float | None = None
    rbot: str | float | None = None
    vout_tol: float = 0.015
    ff_cap: str = "auto"            # across rtop: "auto" (Table 1), "none" or a part number
    # EN is tied to VIN unless both are given. Volts from VIN to system ground.
    vin_on: float | None = None
    vin_off: float | None = None
    en_rtop: str | float | None = None
    en_rbot: str | float | None = None
    ambient: float = 25.0
    vin_net: str | None = None
    vout_net: str | None = None
    ref_u: int = 1
    ref_l: int = 1
    ref_c: int = 1                  # boot, output, input, bulk, feedforward
    ref_r: int = 1                  # feedback, enable
    ref_d: int = 1
    ref_pwr: int = 310
    strict: bool = False

    @property
    def vo(self) -> float:
        """The size of the output voltage."""
        return -self.vout

    def duty(self, vin: float) -> float:
        return self.vo / (vin + self.vo)

    def coil_average(self, vin: float) -> float:
        return self.iout / (1 - self.duty(vin))

    def coil_ripple(self, vin: float) -> float:
        return vin * self.duty(vin) / (buck.FSW * self.coil.henries)

    def rhp_zero(self, vin: float) -> float:
        d = self.duty(vin)
        return (1 - d) ** 2 * (self.vo / self.iout) / (2 * math.pi * d * self.coil.henries)

    def check(self) -> None:
        self.out_rail = self.vout_net or "-" + rail_name(abs(self.vout)).lstrip("+")
        self.bulk = [cap(c) for c in self.bulk_caps]
        self.check_limits()
        self.stop_on_errors()

        self.ic = library_part(self.mpn, "ic")
        self.mode = buck.MPNS[self.mpn]
        self.boot = cap(self.boot_cap)
        self.fb = self.divider("Feedback divider", buck.VREF, self.vo, self.vout_tol, self.rtop, self.rbot, "30k")
        v = buck.VREF * self.fb.gain
        spread = buck.VREF_TOL + (self.fb.top.tol + self.fb.bottom.tol) * (1 - buck.VREF / v)
        self.report.append(f"VOUT -{v:.3f} V nominal, -{v * (1 - spread):.3f}..-{v * (1 + spread):.3f} V "
                           f"worst case (Vref and R tolerance)")
        self.row = min(buck.TABLE, key=lambda r: abs(r[0] - self.vo))
        self.check_enable()
        self.check_switching()
        self.check_coil()
        self.check_capacitors()
        self.check_clamp()
        self.check_heat()

    def check_limits(self) -> None:
        if self.mpn not in buck.MPNS:
            self.errors.append(f"mpn={self.mpn!r}: use {', '.join(buck.MPNS)}.")
        if not -buck.VOUT_MAX <= self.vout < -buck.VREF:
            self.errors.append(f"vout={self.vout:g} V must be negative, from -{buck.VREF} down to "
                               f"-{buck.VOUT_MAX:g} V.")
            return
        if not 0 < self.iout <= buck.IOUT_MAX:
            self.errors.append(f"IOUT={self.iout:g} A must be above 0 and at most {buck.IOUT_MAX:g} A.")
        if self.vlo < buck.VIN_MIN:
            self.errors.append(f"VIN can fall to {self.vlo:.2f} V. At start the chip sees VIN alone and "
                               f"needs {buck.VIN_MIN} V.")
        if self.vhi + self.vo > buck.VIN_MAX:
            self.errors.append(f"The chip sees VIN + |VOUT| = {self.vhi + self.vo:.2f} V, above the "
                               f"{buck.VIN_MAX:g} V recommended maximum.")
        if len({self.in_rail, self.out_rail, "GND"}) < 3:
            self.errors.append("The input rail, the output rail and GND need three different names.")
        if not self.input_caps or not self.bulk_caps or not self.output_caps:
            self.errors.append("input_caps, bulk_caps and output_caps each need at least one part.")

    def check_enable(self) -> None:
        self.en: Divider | None = None
        if (self.vin_on is None) != (self.vin_off is None):
            self.errors.append("Set vin_on and vin_off together.")
        if self.vin_on is None or self.vin_off is None:
            if self.en_rtop is not None or self.en_rbot is not None:
                self.errors.append("en_rtop and en_rbot need vin_on and vin_off.")
            self.report.append(f"EN tied to VIN: starts with the input, sees up to {self.vhi + self.vo:.1f} V")
            return
        # The divider ends on the negative rail: at 0 V before the start, at vout afterwards.
        divider = buck.uvlo(self.vin_on, self.vin_off + self.vo, self.en_rtop, self.en_rbot, self.r_case)
        if divider is None or self.vin_off <= 0:
            self.errors.append(f"UVLO: vin_off={self.vin_off:g} V must be above 0 and below "
                               f"{buck.EN_OFF / buck.EN_ON * self.vin_on - self.vo:.2f} V.")
            return
        self.en, on, chip_off = divider
        off = chip_off - self.vo
        self.report.append(f"EN  Rtop={self.en.top}  Rbot={self.en.bottom} to {self.out_rail}: on at VIN "
                           f"{on:.2f} V, off at {off:.2f} V (typical)")
        for name, got, wanted in (("on", on, self.vin_on), ("off", off, self.vin_off)):
            if abs(got - wanted) > 0.05 * max(wanted, self.vin_on / 2):
                self.errors.append(f"UVLO: turns {name} at {got:.2f} V, wanted {wanted:g} V.")
        if on >= self.vlo:
            self.errors.append(f"UVLO: needs {on:.2f} V to start, but VIN can sit at {self.vlo:.2f} V.")
        pin = (self.vhi + self.vo) / self.en.gain
        if pin > EN_PIN_MAX:
            self.errors.append(f"EN pin reaches {pin:.1f} V, above its {EN_PIN_MAX:g} V maximum.")

    def check_switching(self) -> None:
        t_on = self.duty(self.vhi) / buck.FSW_MAX
        if t_on < buck.T_ON_MIN:
            self.errors.append(f"On-time at VIN={self.vhi:.2f} V and {buck.FSW_MAX / 1e3:g} kHz is {t_on * 1e9:.0f} "
                               f"ns, below the {buck.T_ON_MIN * 1e9:.0f} ns minimum.")
        zero = self.rhp_zero(self.vlo)
        self.report.append(f"Duty {self.duty(self.vhi):.3f}..{self.duty(self.vlo):.3f}, right half plane zero "
                           f"{zero / 1e3:.0f} kHz at the lowest VIN. Loop stability is not checked.")
        if zero < F_RHP_MIN:
            self.warnings.append(f"Right half plane zero is down at {zero / 1e3:.0f} kHz (under "
                                 f"{F_RHP_MIN / 1e3:g} kHz, a rule of thumb): the loop may ring or oscillate.")

    def check_coil(self) -> None:
        ind, tag = self.coil, f"Inductor {self.coil}"
        ends = (self.vlo, self.vhi)
        slow = buck.FSW / buck.FSW_MIN           # inductance and frequency at their low ends
        ripple = {v: self.coil_ripple(v) * slow / (1 - ind.tol) for v in ends}
        peak = max(self.coil_average(v) + ripple[v] / 2 for v in ends)
        valley = self.coil_average(self.vlo) - self.coil_ripple(self.vlo) / 2
        average = self.coil_average(self.vlo)
        if ind.isat < peak:
            self.errors.append(f"{tag}: saturates at {ind.isat:g} A but the peak current is {peak:.2f} A.")
        elif ind.isat < buck.I_PEAK_TYP:
            self.warnings.append(f"{tag}: Isat {ind.isat:g} A is below the {buck.I_PEAK_TYP} A typical current "
                                 f"limit, so it saturates in an overload.")
        if peak > buck.I_PEAK_MIN:
            self.errors.append(f"Peak inductor current {peak:.2f} A exceeds the guaranteed {buck.I_PEAK_MIN} A "
                               f"current limit; reduce IOUT or raise L.")
        if valley > buck.I_VALLEY_MIN:
            self.errors.append(f"Valley inductor current {valley:.2f} A exceeds the guaranteed "
                               f"{buck.I_VALLEY_MIN} A low-side limit; reduce IOUT.")
        if ind.irms < buck.IRMS_MARGIN * average:
            self.errors.append(f"{tag}: rated {ind.irms:g} A DC; 135 % of its average current is "
                               f"{buck.IRMS_MARGIN * average:.2f} A.")
        if not 0.999 * buck.L_MIN <= ind.henries <= 1.001 * buck.L_MAX:
            self.warnings.append(f"{tag}: outside the recommended 2.2..10 uH.")
        self.report.append(f"Coil {average:.3f} A average, ripple {self.coil_ripple(self.vhi):.2f} A, "
                           f"peak {peak:.2f} A (L at -{100 * ind.tol:g} %, {buck.FSW_MIN / 1e3:g} kHz)")

    def check_capacitors(self) -> None:
        for bank, caps, volts, least in (
                (f"VIN to {self.out_rail} cap", self.cin, self.vhi + self.vo, buck.CIN_MIN),
                ("VIN to GND cap", self.bulk, self.vhi, buck.CIN_MIN),
                ("Output cap", self.cout, self.vo, self.row[2])):
            for c in dict.fromkeys(caps):
                self.check_cap_voltage(bank, c, volts)
            total = sum(c.farads for c in caps)
            if total < 0.999 * least:
                self.errors.append(f"{bank}s: {total * 1e6:.3g} uF nominal, at least {least * 1e6:g} uF needed.")
        self.check_cap_voltage("Boot cap", self.boot, 6.0)
        self.ff: Cap | None = None
        if self.ff_cap == "auto":
            if abs(self.row[0] / self.vo - 1) < 0.02 and self.row[3]:
                self.ff = find_load_cap(self.row[3])
        elif self.ff_cap != "none":
            self.ff = cap(self.ff_cap)
        if self.ff:
            self.check_cap_voltage("Feedforward cap", self.ff, self.vo)

        left = sum(biased(c, self.vo) for c in self.cout)
        d = self.duty(self.vlo)
        volts = self.iout * d / (buck.FSW_MIN * left)
        if volts > 0.01 * self.vo:
            self.errors.append(f"Output ripple is about {volts * 1e3:.0f} mV, over 1 % of VOUT; add capacitance.")
        rms = self.coil_average(self.vlo) * math.sqrt(d * (1 - d))
        self.report.append(f"Output ripple ~{volts * 1e3:.1f} mVpp (~{left * 1e6:.0f} uF left under bias, ESR "
                           f"ignored); VIN to {self.out_rail} cap RMS {rms:.2f} A")
        amps = sum(c.farads for c in self.cout) * self.vo / buck.T_SS
        start = (self.iout + amps) / (1 - d) + self.coil_ripple(self.vlo) / 2
        if start > buck.I_PEAK_MIN:
            self.warnings.append(f"Soft-start: charging the output takes the coil to {start:.2f} A, over the "
                                 f"{buck.I_PEAK_MIN} A current limit.")

    def check_clamp(self) -> None:
        self.diode = None if self.clamp == "none" else library_part(self.clamp, "schottky")
        if self.diode is None:
            self.warnings.append(f"No clamp: the VIN to {self.out_rail} capacitors pull {self.out_rail} above "
                                 f"ground when VIN rises.")
            return
        rating = float(self.diode.fields["Vr max"].split()[0])
        if rating < self.vo:
            self.errors.append(f"Clamp {self.diode}: rated {rating:g} V reverse, sees {self.vo:g} V.")

    def check_heat(self) -> None:
        # Conduction only, so this is a lower bound.
        d, amps = self.duty(self.vlo), self.coil_average(self.vlo)
        watts = amps ** 2 * (d * buck.RDS_HS + (1 - d) * buck.RDS_LS)
        tj = self.ambient + watts * buck.THETA_JA
        self.report.append(f"IC conduction loss {watts:.2f} W, Tj >= {tj:.0f} C at {self.ambient:g} C ambient "
                           f"({buck.THETA_JA:g} C/W, no switching loss)")
        if tj > buck.TJ_MAX:
            self.errors.append(f"Thermal: Tj reaches {tj:.0f} C from conduction loss alone "
                               f"(limit {buck.TJ_MAX:g} C).")

    def library_symbol(self) -> Node | None:
        return None                 # the regulator's symbol comes from gigalib

    def draw(self, sheet: Sheet) -> None:
        drawing.draw(self, sheet)


if __name__ == "__main__":
    main(Inverter)
