#!/usr/bin/env python3
"""Generate a USB PD sink with a TI TPS25730S and two N-MOSFETs as a KiCad 10 schematic.

    python3 tps25730_gen.py                                     # 20 V, needs 1.5 A, takes up to 5 A
    python3 tps25730_gen.py --i-op 3 --i-max 3 --ref-u 7 -o pd.kicad_sch
    python3 tps25730_gen.py --vmin 9 --vmax 15 --signals SINK_EN_N CAP_MIS VBUS_GOOD

or, as a library:

    from tps25730_gen import PdSink
    PdSink(i_op=3, i_max=3, ref_u=7).write("pd.kicad_sch")

Every part is a gigalib part number. Invalid designs raise DesignError listing every problem found.
"""
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[3] / "common")]
import tps25730_drawing as drawing  # noqa: E402
from kicad_blocks import (PORTS, Block, Cap, DesignError, Divider, Node, Sheet, any_cap, any_part, biased,  # noqa: E402
                          fmt_ohms, gigalib_symbol, main, rail_name, resistor, smallest_paper)
from kicad_blocks.parts import gigalib  # noqa: E402
from kicad_blocks.signals import group  # noqa: E402
from kicad_blocks.values import E96, nearest  # noqa: E402

# TI SLVSGP9, October 2023
VOLTS = (5, 9, 12, 15, 20)                              # table 8-4, by the decoded value of ADCIN1
MAX_CODE = {9: 1, 12: 3, 15: 5, 20: 7}                  # table 8-5, ADCIN2
DECODE = ((0.0, 0.0114, 0.0228), (0.0229, 0.0475, 0.0722), (0.0723, 0.1074, 0.1425), (0.1425, 0.1899, 0.2372),
          (0.2373, 0.3022, 0.3671), (0.3672, 0.5368, 0.7064), (0.7065, 0.8062, 0.9060), (0.9061, 0.9530, 1.0))   # table 8-1
# Table 8-6: (operating current, maximum current) -> ADCIN3, ADCIN4
CURRENTS = {(op / 2, imax): (op // 2, 4 * (op % 2) + i) for op in range(11) for i, imax in enumerate((1.5, 3, 4, 5))
            if op / 2 <= imax}
C_VBUS, C_OUT_MAX = (1e-6, 10e-6), 100e-6               # F, 6.4. The minima are without derating
C_LDO3V3, C_LDO1V5, C_VIN, C_CC = (5e-6, 25e-6), (4.5e-6, 12e-6), 5e-6, (200e-12, 480e-12)
# What can go on the bus: the pin and its row in the symbol. VBUS_GOOD is LDO_3V3: 3.4 V while VBUS is there
SIGNALS = {"VBUS_GOOD": 1, "SINK_EN_N": 2, "CAP_MIS": 3, "DBG_ACC": 4, "PLUG_EVENT": 5, "PLUG_FLIP": 6, "FAULT_IN_N": 7, "SCL": 8, "SDA": 9}
OPEN_DRAIN = ("SINK_EN_N", "CAP_MIS", "DBG_ACC", "PLUG_EVENT", "PLUG_FLIP", "SCL", "SDA")
V_VBUS_CAP, V_ABS = 25.0, 28.0                          # V, 6.4 and 6.1.1
VGS_ON, QG_MAX = (6.0, 12.0), 40e-9                     # V and C, 6.9 and its note 1
R_HOT = 1.6                                             # ASSUMPTION: resistance of a hot MOSFET, relative to 25 C


@dataclass
class PdSink(Block):
    PART, KEY, WHAT = "TPS25730S", "tps25730", "sink"

    vmax: int = 20                      # V: 9, 12, 15 or 20
    vmin: int = 20                      # V: 5, 9, 12, 15 or 20; an adapter below it is reported as a mismatch
    i_op: float = 1.5                   # A that the board needs, 0 to 5 in steps of 0.5
    i_max: float = 5.0                  # A that it may draw: 1.5, 3, 4 or 5
    vbus_net: str = "VBUS"              # from the receptacle
    vout_net: str | None = None         # after the switch; +20V when None
    vin_3v3_net: str | None = None      # 3.3 V supply of the board, or "none"; +3V3 when None, without VBUS_GOOD
    cc: list[str] = field(default_factory=lambda: ["USB_CC1", "USB_CC2"])
    cc_type: str = "global"
    signals: list[str] = field(default_factory=list)        # from SIGNALS: what goes to the board, on one bus
    bus: str = "PD"                     # its name
    bus_alias: str = "USB_PD"           # name for its members; "" lists them in the label
    label: str = "global"
    fet: str = "PSMN6R4-30MLD"
    vbus_caps: list[str] = field(default_factory=lambda: ["GRM31CR71H475KA12L", "GRM155R71H103KA88D"])
    vout_caps: list[str] = field(default_factory=lambda: ["EEHZA1V470P", "GRM31CD71H106KE11L"])
    c_downstream: float = 0.0           # uF that the rest of the board has on the output
    cc_cap: str = "GRM1555C1H331JA01D"
    ldo_3v3_cap: str = "GRM188R61A106ME69D"
    ldo_1v5_cap: str = "GRM188R61A106ME69D"
    vin_3v3_cap: str = "GRM188R61A106ME69D"
    r_case: str = "0402"
    protected: bool = False             # VBUS has its TVS and Schottky diode elsewhere on the board
    ref_u: int = 1
    ref_q: int = 1
    ref_r: int = 1
    ref_c: int = 1
    ref_pwr: int = 1
    strict: bool = False                # treat warnings as errors

    def __post_init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.ic = any_part("TPS25730SRSMR", "ic")
        self.q = any_part(self.fet, "mosfet")
        self.c_vbus, self.c_vout = [any_cap(c) for c in self.vbus_caps], [any_cap(c) for c in self.vout_caps]
        self.c_cc, self.c_3v3, self.c_1v5, self.c_vin = map(
            any_cap, (self.cc_cap, self.ldo_3v3_cap, self.ldo_1v5_cap, self.vin_3v3_cap))
        self.out_rail = self.vout_net or rail_name(self.vmax)
        self.check_contract()
        self.check_names()
        self.check_caps()
        self.check_fet()
        if not self.protected:
            self.warnings.append(f"{self.vbus_net} needs a TVS (TI names the TVS2200) and a Schottky diode to GND. They are not in this "
                                 "block; the USB-C receptacle's has the TVS. Use --protected once both are on the board.")
        if self.strict:
            self.errors += self.warnings
        if self.errors:
            raise DesignError(self.errors)
        self.codes = (VOLTS.index(self.vmin), MAX_CODE[self.vmax], *CURRENTS[self.i_op, self.i_max])
        self.straps = [self.strap(code) for code in self.codes]
        if self.errors:
            raise DesignError(self.errors)

    # -- checks
    def check_contract(self) -> None:
        if self.vmax not in MAX_CODE:
            self.errors.append(f"vmax={self.vmax}: use {', '.join(map(str, MAX_CODE))}.")
        if self.vmin not in VOLTS or self.vmin > self.vmax:
            self.errors.append(f"vmin={self.vmin}: use one of {', '.join(map(str, VOLTS))}, not above vmax.")
        if (self.i_op, self.i_max) not in CURRENTS:
            self.errors.append(f"i_op={self.i_op:g}, i_max={self.i_max:g}: i_max is 1.5, 3, 4 or 5 A, and i_op 0 to i_max in steps of 0.5 A.")

    def check_names(self) -> None:
        for what in ("cc_type", "label"):
            if getattr(self, what) not in PORTS:
                self.errors.append(f"{what}={getattr(self, what)!r}: use {', '.join(PORTS)}.")
        if len(set(self.cc)) != 2 or len(self.cc) != 2:
            self.errors.append("cc: give two different names, for CC1 and CC2.")
        if wrong := [n for n in self.signals if n not in SIGNALS]:
            self.errors.append(f"signals: {', '.join(wrong)} is not one of {', '.join(SIGNALS)}.")
        if ("SCL" in self.signals) != ("SDA" in self.signals):
            self.errors.append("signals: SCL and SDA go together.")
        for name in (self.bus, self.bus_alias or "A"):
            if not re.fullmatch(r"[A-Za-z_]\w*", name):
                self.errors.append(f"{name!r}: use letters, digits and underscores only.")
        if "VBUS_GOOD" in self.signals and self.vin_rail:
            self.errors.append("VBUS_GOOD only tells whether VBUS is there if the chip has no other supply. Leave out vin_3v3_net.")

    @property
    def vin_rail(self) -> str:
        """The supply at VIN_3V3. With VBUS_GOOD the chip has to run from VBUS alone."""
        name = self.vin_3v3_net or ("none" if "VBUS_GOOD" in self.signals else "+3V3")
        return "" if name.lower() == "none" else name

    @property
    def members(self) -> list[str]:
        """The signals of the bus, in the order of the rows."""
        return [n for n in SIGNALS if n in self.signals]

    @property
    def rows(self) -> dict[str, int]:
        return SIGNALS

    @property
    def ldo_net(self) -> str:
        """LDO_3V3 has the name of the signal if it goes to the bus."""
        return f"{self.bus}.VBUS_GOOD" if "VBUS_GOOD" in self.signals else self.inner_net("LDO_3V3")

    def check_caps(self) -> None:
        for what, caps in (("vbus_caps", self.c_vbus), ("vout_caps", self.c_vout)):
            for c in dict.fromkeys(caps):
                if c.volts < V_VBUS_CAP:
                    self.errors.append(f"{what} {c}: rated {c.volts:g} V, TI asks for {V_VBUS_CAP:g} V.")
        total, left = sum(c.farads for c in self.c_vbus), sum(biased(c, self.vmax) for c in self.c_vbus)
        if left < C_VBUS[0]:
            self.errors.append(f"vbus_caps: about {left * 1e6:.2g} uF left at {self.vmax} V, at least 1 uF is needed.")
        if total > C_VBUS[1]:
            self.errors.append(f"vbus_caps: {total * 1e6:.3g} uF, at most 10 uF may be in front of the switch.")
        behind = sum(c.farads for c in self.c_vout) + self.c_downstream * 1e-6
        if behind > 1.001 * C_OUT_MAX:
            self.errors.append(f"vout_caps: {behind * 1e6:.3g} uF behind the switch with c_downstream, USB PD allows 100 uF.")
        for what, c, volts, (low, high) in (("ldo_3v3_cap", self.c_3v3, 3.4, C_LDO3V3), ("ldo_1v5_cap", self.c_1v5, 1.5, C_LDO1V5),
                                            ("vin_3v3_cap", self.c_vin, 3.3, (C_VIN, 1.0))):
            self.check_ldo_cap(what, c, volts, low, high)
        if not C_CC[0] <= self.c_cc.farads <= C_CC[1]:
            self.errors.append(f"cc_cap {self.c_cc}: use 200 to 480 pF.")
        if self.c_cc.volts < V_VBUS_CAP:
            self.warnings.append(f"cc_cap {self.c_cc}: rated {self.c_cc.volts:g} V. A bad plug can put VBUS on CC.")

    def check_ldo_cap(self, what: str, c: Cap, volts: float, low: float, high: float) -> None:
        if c.volts < 1.5 * volts:
            self.errors.append(f"{what} {c}: rated {c.volts:g} V, use at least {1.5 * volts:.3g} V.")
        elif biased(c, volts) < low or c.farads > high:
            self.errors.append(f"{what} {c}: about {biased(c, volts) * 1e6:.2g} uF left at {volts:g} V. Use {low * 1e6:g} uF"
                               + (f" to {high * 1e6:g} uF." if high < 1 else " or more."))

    def fet_number(self, key: str, unit: str) -> float:
        return gigalib().quantity(self.q.fields[key].replace("+-", ""), unit)

    def check_fet(self) -> None:
        f = self.q.fields
        if f["Channel"] != "N":
            self.errors.append(f"fet {self.q}: an N-channel MOSFET is needed.")
            return
        if self.fet_number("Vds", "V") < V_ABS:
            self.errors.append(f"fet {self.q}: rated {f['Vds']}, VBUS may reach {V_ABS:g} V before the chip is damaged.")
        if not f["Pinout"].startswith("1:S 2:S 3:S 4:G"):
            self.errors.append(f"fet {self.q}: the drawing is for the pinout 1:S 2:S 3:S 4:G tab:D, this one has {f['Pinout']}.")
        if self.fet_number("Vgs max", "V") < VGS_ON[1]:
            self.errors.append(f"fet {self.q}: takes {f['Vgs max']} at the gate, the chip drives up to {VGS_ON[1]:g} V.")
        if "Vgs(th)" in f and self.fet_number("Vgs(th)", "V") > 2.5:
            self.errors.append(f"fet {self.q}: threshold {f['Vgs(th)']}. The chip may drive only {VGS_ON[0]:g} V, take a logic level type.")
        if self.fet_number("Qg", "C") > QG_MAX:
            self.errors.append(f"fet {self.q}: gate charge {f['Qg']}. TI's switching times are for up to {QG_MAX * 1e9:g} nC.")

    def strap(self, code: int) -> Divider:
        """100k on one side and the E96 value that puts the ratio in the middle of the code's window on the other."""
        low, target, high = DECODE[code]
        if target < 0.5:
            pair = Divider(resistor("100k", self.r_case), resistor(nearest(E96, 100e3 * target / (1 - target)), self.r_case))
        else:
            pair = Divider(resistor(nearest(E96, 100e3 * (1 - target) / target), self.r_case), resistor("100k", self.r_case))
        t, b = pair.top, pair.bottom
        ratios = [b.ohms * (1 + s * b.tol) / (b.ohms * (1 + s * b.tol) + t.ohms * (1 - s * t.tol)) for s in (-1, 1)]
        if not low <= min(ratios) <= max(ratios) <= high:
            self.errors.append(f"No divider for the value {code}: {t} over {b} gives {min(ratios):.4f} to {max(ratios):.4f}.")
        return pair

    # -- result
    def inner_net(self, name: str) -> str:
        return f"U{self.ref_u}_{name}"

    @property
    def fet_loss(self) -> float:
        """W in one MOSFET at i_max, hot."""
        return self.i_max ** 2 * self.fet_number("Rds(on)", "Ohm") * R_HOT

    def notes(self) -> list[str]:
        volts = f"{self.vmax} V" if self.vmin == self.vmax else f"{self.vmin} to {self.vmax} V"
        return [f"Asks for {volts}, needs {self.i_op:g} A, takes up to {self.i_max:g} A",
                f"{self.out_rail} has 5 V first, and stays lower with an adapter that has no {self.vmax} V",
                f"Q{self.ref_q}, Q{self.ref_q + 1}: {self.fet_loss:.2f} W each at {self.i_max:g} A (hot, estimate)"]

    def summary(self) -> str:
        lines = [f"TPS25730S USB PD sink, U{self.ref_u}: {self.vbus_net} -> {self.out_rail}", *("  " + n for n in self.notes()),
                 "  Straps: " + ", ".join(f"ADCIN{i} = {code} ({fmt_ohms(p.top.ohms)} over {fmt_ohms(p.bottom.ohms)})"
                                          for i, (code, p) in enumerate(zip(self.codes, self.straps), 1)),
                 f"  MOSFETs: {self.q}",
                 f"  Behind the switch: {sum(c.farads for c in self.c_vout) * 1e6 + self.c_downstream:.3g} of 100 uF"]
        if self.members:
            lines.append(f"  Bus {group(self.bus, self.bus_alias, self.members)} ({self.label})")
            if self.bus_alias:
                lines.append(f"  Bus alias {self.bus_alias}: {' '.join(self.members)}")
        if pulls := [n for n in self.members if n in OPEN_DRAIN]:
            lines.append(f"  Open drain, each needs a pull-up where it is read: {', '.join(pulls)}")
        return "\n".join(lines + [f"  WARNING: {w}" for w in self.warnings])

    # -- drawing
    def library_symbol(self) -> Node:
        return gigalib_symbol(self.ic.symbol)

    def draw(self, sheet: Sheet) -> None:
        drawing.draw(self, sheet)

    def seed(self, project: str) -> str:
        return f"{self.KEY}/{project}/U{self.ref_u}"

    def paper(self, sheet: Sheet) -> str:
        return smallest_paper(sheet)


if __name__ == "__main__":
    main(PdSink)
