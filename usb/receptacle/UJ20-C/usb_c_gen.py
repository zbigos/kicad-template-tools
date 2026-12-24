#!/usr/bin/env python3
"""Generate a USB-C receptacle for USB 2.0 with its protection diodes as a KiCad 10 schematic.

    python3 usb_c_gen.py                                        # for a port with USB PD up to 20 V
    python3 usb_c_gen.py --vbus-max 5.5 --tvs PTVS6V0P1UP --rd 5k1 # 5 V only, without a PD controller
    python3 usb_c_gen.py --ref-j 3 --ref-d 5 -o port.kicad_sch

or, as a library:

    from usb_c_gen import UsbC
    UsbC(ref_j=3, ref_d=5).write("port.kicad_sch")

Every part is a gigalib part number. Invalid designs raise DesignError listing every problem found.
"""
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[3] / "common")]
import usb_c_drawing as drawing  # noqa: E402
from kicad_blocks import PORTS, Block, DesignError, Node, Part, Sheet, any_part, gigalib_symbol, main, resistor, smallest_paper  # noqa: E402
from kicad_blocks.parts import gigalib  # noqa: E402

V_ABS = 28.0                                # V, VBUS of the TPS25730, TI SLVSGP9, 6.1.1
RD = (5.1e3 * 0.9, 5.1e3 * 1.1)             # ohm, USB Type-C specification, sink termination
C_DATA = 2e-12                              # F at D+ and D-. ASSUMPTION: enough margin for 480 Mb/s
C_CC = 100e-12                              # F at CC, on top of the PD controller's own capacitor. USB PD allows 600 pF in all


@dataclass
class UsbC(Block):
    PART, KEY, WHAT = "UJ20-C", "usb_c", "receptacle"

    part: str = "UJ20-C-R-G-TH-P14"
    vbus_net: str = "VBUS"
    vbus_max: float = 21.0                  # V, the highest in normal use: 21 with USB PD of 20 V, 5.5 without
    cc: list[str] = field(default_factory=lambda: ["USB_CC1", "USB_CC2"])
    cc_type: str = "global"
    usb_nets: list[str] = field(default_factory=lambda: ["USB_DP", "USB_DN"])
    usb_type: str = "global"
    usb_class: str = "USB_90R"
    shield_net: str = "GND"
    tvs: str = "SMBJ22A"                    # or "none"
    cc_esd: str = "PESD24VS2UT"             # or "none"
    usb_esd: str = "PESD5V0X2UT"            # or "none"
    rd: str = "none"                        # 5k1 from both CC to GND, for a board without a PD controller
    r_case: str = "0402"
    no_netclasses: bool = False
    ref_j: int = 1
    ref_d: int = 1
    ref_r: int = 1
    ref_pwr: int = 1
    strict: bool = False                    # treat warnings as errors

    def __post_init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.j = any_part(self.part, "usb_connector")
        self.d_vbus = self.diode(self.tvs, "tvs")
        self.d_cc, self.d_usb = self.diode(self.cc_esd, "esd"), self.diode(self.usb_esd, "esd")
        self.r_cc = None if self.rd.lower() == "none" else resistor(self.rd, self.r_case)
        self.check_names()
        self.check_vbus()
        self.check_lines()
        self.warnings.append(f"{self.vbus_net} needs a Schottky diode to GND (TI SLVSGP9, 8.5). It is not in this block, as gigalib has none yet.")
        if self.strict:
            self.errors += self.warnings
        if self.errors:
            raise DesignError(self.errors)

    @staticmethod
    def diode(mpn: str, category: str) -> Part | None:
        return None if mpn.lower() == "none" else any_part(mpn, category)

    @staticmethod
    def volts(p: Part, key: str) -> float:
        return gigalib().quantity(p.fields[key], "V")

    # -- checks
    def check_names(self) -> None:
        for what in ("cc_type", "usb_type"):
            if getattr(self, what) not in PORTS:
                self.errors.append(f"{what}={getattr(self, what)!r}: use {', '.join(PORTS)}.")
        for what in ("cc", "usb_nets"):
            if len(getattr(self, what)) != 2 or len(set(getattr(self, what))) != 2:
                self.errors.append(f"{what}: give two different names.")
        if not re.fullmatch(r"[A-Za-z_]\w*", self.usb_class):
            self.errors.append(f"usb_class={self.usb_class!r}: use letters, digits and underscores only.")
        if self.volts(self.j, "Voltage") < self.vbus_max:
            self.errors.append(f"part {self.j}: rated {self.j.fields['Voltage']}, VBUS can be {self.vbus_max:g} V.")

    def check_vbus(self) -> None:
        if not self.d_vbus:
            self.warnings.append(f"{self.vbus_net} has no TVS.")
            return
        d = self.d_vbus
        if d.fields["Pinout"] != "1:K 2:A" or d.fields["Direction"] != "unidirectional":
            self.errors.append(f"tvs {d}: use a unidirectional one with pinout 1:K 2:A.")
            return
        if self.volts(d, "Vrwm") < self.vbus_max:
            self.errors.append(f"tvs {d}: stands {d.fields['Vrwm']}, {self.vbus_net} can be {self.vbus_max:g} V.")
        if self.volts(d, "Vbr max") > V_ABS:
            self.errors.append(f"tvs {d}: conducts from {d.fields['Vbr max']} at the latest. The PD controller stands {V_ABS:g} V.")

    def check_lines(self) -> None:
        for what, d, volts, farads in (("cc_esd", self.d_cc, self.vbus_max, C_CC), ("usb_esd", self.d_usb, 3.6, C_DATA)):
            if not d:
                self.warnings.append(f"{what}: these lines have no ESD protection.")
                continue
            if d.fields["Pinout"] != "1:K 2:K 3:A":
                self.errors.append(f"{what} {d}: use a pair with pinout 1:K 2:K 3:A.")
                continue
            if self.volts(d, "Vrwm") < volts:
                self.errors.append(f"{what} {d}: stands {d.fields['Vrwm']}, the lines can be {volts:g} V"
                                   + (" when a bad plug puts VBUS on CC." if what == "cc_esd" else "."))
            if gigalib().quantity(d.fields["Cd typ"], "F") > farads:
                self.errors.append(f"{what} {d}: {d.fields['Cd typ']}, at most {farads * 1e12:g} pF.")
        if self.r_cc and not RD[0] <= self.r_cc.ohms <= RD[1]:
            self.errors.append(f"rd {self.r_cc}: USB-C asks for 5.1k.")

    # -- result
    def summary(self) -> str:
        d = self.d_vbus
        lines = [f"{self.j}, J{self.ref_j}: {self.vbus_net} up to {self.vbus_max:g} V, shield on {self.shield_net}",
                 f"  TVS: {d}" + (f", conducts from {d.fields['Vbr min']} to {d.fields['Vbr max']}, {d.fields['Vclamp max']} at "
                                  f"{d.fields['Ipp 10/1000us']}" if d else ""),
                 f"  CC: {self.d_cc}" + (f", {self.r_cc.spec.split()[0]} to GND" if self.r_cc else ", needs a PD controller or --rd 5k1"),
                 f"  D+ and D-: {self.d_usb}"]
        return "\n".join(lines + [f"  WARNING: {w}" for w in self.warnings])

    # -- drawing
    def library_symbol(self) -> Node:
        return gigalib_symbol(self.j.symbol)

    def draw(self, sheet: Sheet) -> None:
        drawing.draw(self, sheet)

    def seed(self, project: str) -> str:
        return f"{self.KEY}/{project}/J{self.ref_j}"

    def paper(self, sheet: Sheet) -> str:
        return smallest_paper(sheet)


if __name__ == "__main__":
    main(UsbC)
