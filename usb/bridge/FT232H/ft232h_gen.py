#!/usr/bin/env python3
"""Generate an FTDI FT232H USB bridge with its EEPROM, crystal and supply filters as a KiCad 10 schematic.

    python3 ft232h_gen.py                               # synchronous FIFO, 3.3 V from the board, next to a USB PD sink
    python3 ft232h_gen.py --power 5v --supply-net +5V   # from a 5 V supply of the board
    python3 ft232h_gen.py --power bus                   # from a VBUS that is never more than 5 V
    python3 ft232h_gen.py --mode mpsse --ref-u 7 -o jtag.kicad_sch

or, as a library:

    from ft232h_gen import Ft232h
    Ft232h(mode="mpsse", ref_u=7).write("jtag.kicad_sch")

Every part is a gigalib part number. Invalid designs raise DesignError listing every problem found.
"""
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[3] / "common")]
import ft232h_drawing as drawing  # noqa: E402
from kicad_blocks import (PORTS, Block, DesignError, Node, Resistor, Sheet, any_cap, any_part, biased, gigalib_symbol,  # noqa: E402
                          main, resistor, smallest_paper)
from kicad_blocks.parts import Crystal, clock, find_load_cap, gigalib  # noqa: E402
from kicad_blocks.signals import group  # noqa: E402
from kicad_blocks.values import E12, nearest  # noqa: E402

# FTDI DS_FT232H, version 2.3
SUPPLY = {"3v3": (3.0, 3.6), "5v": (3.6, 5.5), "bus": (3.6, 5.5)}       # V at VREGIN, table 5.2
VIH, V_PIN = 2.0, 5.8                       # V, tables 5.3 and 5.1
R_PULLDOWN = (40e3, 190e3)                  # ohm, table 5.3, of ACBUS7
R_REF, R_DO, R_DO_PULL = 12e3, 2.2e3, 10e3  # ohm, tables 3.2 and 3.3
F_XTAL, F_TOL = 12e6, 30e-6                 # table 6.1
C_BULK, C_FAST = 4.7e-6, 100e-9             # F, figures 6.1 to 6.3
EE_VMIN = 2.97                              # V, 7.1
C_VBUS_MAX = 10e-6                          # F, USB 2.0, 7.2.4.1
# Names of ADBUS0 to 7 and ACBUS0 to 9, tables 3.6, 3.7 and 3.10. "-" is not connected
MODES = {
    "fifo": [*(f"D{i}" for i in range(8)), "RXF_N", "TXE_N", "RD_N", "WR_N", "SIWU_N", "CLK", "OE_N", "-", "-", "-"],
    "async-fifo": [*(f"D{i}" for i in range(8)), "RXF_N", "TXE_N", "RD_N", "WR_N", "SIWU_N", *["-"] * 5],
    "uart": ["TXD", "RXD", "RTS_N", "CTS_N", *["-"] * 14],
    "mpsse": ["TCK", "TDI", "TDO", "TMS", *["-"] * 14]}
ALIASES = {"fifo": "FT_FIFO", "async-fifo": "FT_FIFO_ASYNC", "uart": "FT_UART", "mpsse": "FT_MPSSE"}
SENSE, CLOCK_PIN = 15, 13                   # ACBUS7 and ACBUS5 in these lists


@dataclass
class Ft232h(Block):
    PART, KEY, WHAT = "FT232H", "ft232h", "bridge"

    part: str = "FT232HL-REEL"
    mode: str = "fifo"                      # names of the signals: "fifo" (synchronous 245), "async-fifo", "uart", "mpsse"
    signals: list[str] = field(default_factory=list)        # 18 names for ADBUS0 to 7 and ACBUS0 to 9, instead of the mode's
    bus: str = "FT"                         # name of the bus and of its net class
    bus_alias: str | None = None            # name for its members, by the mode when None; "" lists them in the label
    label: str = "global"
    power: str = "3v3"                      # "3v3" and "5v": a supply of the board. "bus": VBUS of up to 5.5 V
    supply_net: str | None = None           # +3V3, +5V or VBUS when None
    vcc_net: str | None = None              # 3.3 V made by the chip, with "5v" and "bus"; +3V3_USB when None
    vbus_max: float = 21.0                  # V, the highest that VBUS can be
    sense_net: str | None = None            # tells that USB is plugged in; PD.VBUS_GOOD when None. Not used with "bus"
    sense_type: str = "global"              # or "power", for VBUS itself
    sense_min: float = 3.0                  # V, of sense_net when USB is plugged in
    sense_max: float = 3.6
    r_sense: str = "10k"
    usb_nets: list[str] = field(default_factory=lambda: ["USB_DP", "USB_DN"])
    usb_type: str = "global"
    usb_class: str = "USB_90R"
    reset_net: str | None = None            # brings RESET# out
    eeprom: str = "93LC56BT-I/OT"           # or "none"
    crystal: str = "ABM8-12.000MHZ-12-B1U-T"
    xtal_caps: list[str] = field(default_factory=list)      # two; picked from the crystal's load when empty
    c_stray: float = 3.0                    # pF, of the board, across the crystal
    bead: str = "BLM18SP601SN1D"
    supply_caps: list[str] = field(default_factory=lambda: ["GRM155R61C475ME01D", "GRM155R71C104KA88D"])        # VREGIN
    vcc_caps: list[str] = field(default_factory=lambda: ["GRM155R61A475ME01D", *["GRM155R71C104KA88D"] * 4])    # VCCD, VCCIO
    cap_100n: str = "GRM155R71C104KA88D"    # VPHY, VPLL, VCCA, VCORE and the EEPROM
    r_clk: str = "27R"                      # in series with the FIFO's clock
    r_case: str = "0402"
    no_netclasses: bool = False
    ref_u: int = 1                          # the EEPROM is the next one
    ref_y: int = 1
    ref_fb: int = 1
    ref_r: int = 1
    ref_c: int = 1
    ref_pwr: int = 1
    strict: bool = False                    # treat warnings as errors

    def __post_init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        if self.power not in SUPPLY or (self.mode not in MODES and not self.signals):
            raise DesignError([f"power={self.power!r}, mode={self.mode!r}: use {', '.join(SUPPLY)} and {', '.join(MODES)}."])
        self.ic = any_part(self.part, "ic")
        if not self.ic.fields["Series"] == "FT232H":
            raise DesignError([f"{self.part} is not an FT232H."])
        self.rom = None if self.eeprom.lower() == "none" else any_part(self.eeprom, "eeprom")
        self.fb = any_part(self.bead, "ferrite_bead")
        self.supply = self.supply_net or {"3v3": "+3V3", "5v": "+5V", "bus": "VBUS"}[self.power]
        self.vcc = self.supply if self.power == "3v3" else self.vcc_net or "+3V3_USB"
        self.names = list(self.signals or MODES[self.mode])
        self.sense = None if self.power == "bus" else self.sense_net or "PD.VBUS_GOOD"
        self.r = {k: resistor(v, self.r_case) for k, v in (("reset", "10k"), ("ref", R_REF), ("do", R_DO), ("pull", R_DO_PULL),
                                                          ("clk", self.r_clk), ("sense", self.r_sense))}
        self.c_supply = [] if self.power == "3v3" else [any_cap(c) for c in self.supply_caps]
        self.c_vcc = [any_cap(c) for c in self.vcc_caps]
        self.c_100n = any_cap(self.cap_100n)
        self.check_names()
        self.check_power()
        self.check_eeprom()
        self.check_crystal()
        self.check_caps()
        if self.strict:
            self.errors += self.warnings
        if self.errors:
            raise DesignError(self.errors)

    # -- checks
    def check_names(self) -> None:
        if len(self.names) != 18:
            self.errors.append("signals: give 18 names, for ADBUS0 to 7 and ACBUS0 to 9. '-' leaves one out.")
            self.names = (self.names + ["-"] * 18)[:18]
        if self.sense and self.names[SENSE] != "-":
            self.errors.append("ACBUS7 tells the chip whether USB is plugged in. It is free for a signal with --power bus only.")
        used = [n for n in self.names if n != "-"]
        if len(set(used)) < len(used) or not used:
            self.errors.append("signals: give at least one name, and different ones.")
        for name in (*used, self.bus, self.usb_class, self.alias or "A"):
            if not re.fullmatch(r"[A-Za-z_]\w*", name):
                self.errors.append(f"{name!r}: use letters, digits and underscores only.")
        if len(self.usb_nets) != 2:
            self.errors.append("usb_nets: give two names, for D+ and D-.")
        for what in ("label", "usb_type"):
            if getattr(self, what) not in PORTS:
                self.errors.append(f"{what}={getattr(self, what)!r}: use {', '.join(PORTS)}.")
        if self.sense_type not in (*PORTS, "power"):
            self.errors.append(f"sense_type={self.sense_type!r}: use power, {', '.join(PORTS)}.")

    def check_power(self) -> None:
        if self.power == "bus" and self.vbus_max > SUPPLY["bus"][1]:
            self.errors.append(f"power=bus: the chip takes {SUPPLY['bus'][1]} V, VBUS can be {self.vbus_max:g} V. With USB PD use a supply "
                               "of the board (--power 3v3 or 5v). If VBUS is always 5 V, say so with --vbus-max 5.5.")
        if not self.sense:
            return
        low, high = self.sense_min, self.sense_max
        if self.sense_type == "power":              # VBUS itself
            low, high = 4.4, self.vbus_max
        at_low = low * R_PULLDOWN[0] / (R_PULLDOWN[0] + self.r["sense"].ohms)
        at_high = high * R_PULLDOWN[1] / (R_PULLDOWN[1] + self.r["sense"].ohms)
        if at_high > V_PIN - 0.3:
            self.errors.append(f"sense_net {self.sense}: up to {high:g} V puts {at_high:.1f} V on ACBUS7, which takes {V_PIN} V. Use the "
                               "3.3 V output of the USB PD controller (VBUS_GOOD of the TPS25730S template).")
        elif at_low < VIH:
            self.errors.append(f"sense_net {self.sense}: {low:g} V leaves {at_low:.1f} V on ACBUS7, {VIH:g} V are needed. Use a smaller r_sense.")

    def check_eeprom(self) -> None:
        if not self.rom:
            if self.mode in ("fifo", "async-fifo"):
                self.errors.append(f"mode={self.mode}: the FIFO modes are set in the EEPROM. Without one the chip is a UART.")
            elif self.sense:
                self.warnings.append("Without an EEPROM the chip ignores ACBUS7 and describes itself as bus powered.")
            return
        f = self.rom.fields
        if "128 x 16" != f["Organization"]:
            self.errors.append(f"eeprom {self.rom}: 128 x 16 bits are needed, a 93xx56B.")
        if gigalib().quantity(f["Vin min"], "V") > EE_VMIN:
            self.errors.append(f"eeprom {self.rom}: works from {f['Vin min']}, it gets 3.3 V.")
        if f["Package"] != "SOT-23-6" and "7:NC" not in f["Pinout"]:
            self.errors.append(f"eeprom {self.rom}: has another pinout: {f['Pinout']}.")

    def check_crystal(self) -> None:
        source = clock(self.crystal)
        if not isinstance(source, Crystal):
            raise DesignError([f"{self.crystal} is an oscillator. This block has room for a crystal only."])
        self.xtal = source
        if abs(source.hertz / F_XTAL - 1) > 1e-6:
            self.errors.append(f"crystal {source}: 12 MHz is needed.")
        off = [float(m[1]) for key in ("Tolerance", "Stability") if (m := re.search(r"([\d.]+) ppm", source.fields.get(key, "")))]
        if sum(off) * 1e-6 > F_TOL * 1.001:
            self.warnings.append(f"crystal {source}: off by up to {sum(off):g} ppm over temperature, FTDI asks for 30 ppm.")
        if self.xtal_caps:
            self.c_xtal = [any_cap(c) for c in self.xtal_caps]
        else:
            ideal = 2 * (source.load - self.c_stray * 1e-12)
            found = find_load_cap(nearest(E12, ideal))
            self.c_xtal = [found, found] if found else []
        if len(self.c_xtal) != 2:
            self.errors.append("xtal_caps: give two.")
            return
        if abs(self.load / source.load - 1) > 0.15:
            self.errors.append(f"crystal {source}: gets {self.load * 1e12:.1f} pF, wants {source.load * 1e12:g} pF.")

    @property
    def load(self) -> float:
        a, b = (c.farads for c in self.c_xtal)
        return a * b / (a + b) + self.c_stray * 1e-12

    def check_caps(self) -> None:
        for what, caps, volts in (("supply_caps", self.c_supply, SUPPLY[self.power][1]), ("vcc_caps", self.c_vcc, 3.6),
                                  ("cap_100n", [self.c_100n], 3.6)):
            for c in dict.fromkeys(caps):
                if c.volts < 1.1 * volts:
                    self.errors.append(f"{what} {c}: rated {c.volts:g} V but sees {volts:g} V.")
        for what, caps in (("supply_caps", self.c_supply), ("vcc_caps", self.c_vcc)):
            if caps and sum(c.farads for c in caps) < 0.99 * C_BULK:
                self.warnings.append(f"{what}: FTDI draws 4.7 uF and 100 nF.")
        if sum(1 for c in self.c_vcc if c.farads >= 0.99 * C_FAST) < 4:
            self.warnings.append("vcc_caps: FTDI draws one capacitor of 100 nF for each of the three VCCIO pins and one for VCCD.")
        if self.power == "bus" and sum(c.farads for c in self.c_supply) > C_VBUS_MAX:
            self.errors.append("supply_caps: USB allows 10 uF on VBUS.")
        if biased(self.c_100n, 3.3) < 0.5 * C_FAST:
            self.errors.append(f"cap_100n {self.c_100n}: 100 nF are needed.")

    # -- result
    def inner_net(self, name: str) -> str:
        return f"U{self.ref_u}_{name}"

    @property
    def has_clock(self) -> bool:
        """The synchronous FIFO's clock gets a series resistor."""
        return self.mode == "fifo" and self.names[CLOCK_PIN] != "-"

    @property
    def members(self) -> list[str]:
        return [n for n in self.names if n != "-"]

    @property
    def alias(self) -> str:
        if self.bus_alias is not None:
            return self.bus_alias
        return f"{self.bus}_SIGNALS" if self.signals else ALIASES[self.mode]

    @property
    def alias_members(self) -> list[str]:
        members = self.members
        return ["D[0..7]", *members[8:]] if members[:8] == [f"D{i}" for i in range(8)] else members

    def bus_label(self) -> str:
        return group(self.bus, self.alias, self.alias_members)

    def notes(self) -> list[str]:
        """What to set with FT_PROG."""
        if not self.rom:
            return ["No EEPROM: the chip starts as a UART"]
        kind = {"fifo": "245 FIFO", "async-fifo": "245 FIFO", "uart": "RS232 UART", "mpsse": "RS232 UART"}.get(self.mode, "")
        lines = [f"FT_PROG: hardware {kind}, " + ("self powered, suspend on ACBUS7 low" if self.sense else "bus powered")]
        if self.mode in ("fifo", "mpsse"):
            lines.append("The software then sets bit mode " + ("0x40, synchronous FIFO" if self.mode == "fifo" else "0x02, MPSSE"))
        return lines

    def summary(self) -> str:
        r: Resistor = self.r["sense"]
        lines = [f"{self.part}, U{self.ref_u}: {self.mode if not self.signals else 'own signal names'}, powered from {self.supply}"
                 + ("" if self.power == "3v3" else f", makes {self.vcc}"),
                 f"  Bus {self.bus_label()} ({self.label})",
                 *([f"  Bus alias {self.alias}: {' '.join(self.alias_members)}"] if self.alias else []),
                 *("  " + n for n in self.notes()),
                 f"  Crystal {self.xtal}: {self.load * 1e12:.1f} pF, wants {self.xtal.load * 1e12:g} pF"]
        if self.rom:
            lines.append(f"  EEPROM U{self.ref_u + 1}: {self.rom}")
        if self.sense:
            lines.append(f"  USB plugged in: {self.sense} through {r.spec.split()[0]} to ACBUS7")
        if not self.no_netclasses:
            lines.append(f"  Net classes: {self.bus}, and {self.usb_class} for the USB pair")
        return "\n".join(lines + [f"  WARNING: {w}" for w in self.warnings])

    # -- drawing
    def library_symbol(self) -> Node:
        return gigalib_symbol(self.ic.symbol)

    def draw(self, sheet: Sheet) -> None:
        if self.rom:
            sheet.parts.add(self.rom.symbol)
        sheet.parts.add(self.xtal.symbol)
        drawing.draw(self, sheet)

    def seed(self, project: str) -> str:
        return f"{self.KEY}/{project}/U{self.ref_u}"

    def paper(self, sheet: Sheet) -> str:
        return smallest_paper(sheet)


if __name__ == "__main__":
    main(Ft232h)
