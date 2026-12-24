#!/usr/bin/env python3
"""Generate one, two or four SFP ports with cage, supply filters and pull-ups as a KiCad 10 schematic.

    python3 sfp_gen.py                                          # one port
    python3 sfp_gen.py --ports 4 --ref-j 10 -o sfp4.kicad_sch
    python3 sfp_gen.py --kind sfp+ --ports 2 -o uplinks.kicad_sch
    python3 sfp_gen.py --ports 2 --control-label hierarchical --control TX_FAULT LOS PRESENT_N SCL SDA TX_DIS GND GND

or, as a library:

    from sfp_gen import SfpPorts
    SfpPorts(ports=4, ref_j=10).write("sfp4.kicad_sch")

Every part is a gigalib part number. Invalid designs raise DesignError listing every problem found.
"""
import math
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[3] / "common")]
import sfp_drawing as drawing  # noqa: E402
from kicad_blocks import (PORTS, Block, Cap, DesignError, Inductor, Node, Resistor, Sheet, any_cap, biased,  # noqa: E402
                          gigalib_symbol, inductor, main, resistor, smallest_paper)
from kicad_blocks.parts import any_part  # noqa: E402
from kicad_blocks.signals import group  # noqa: E402

# SFF-8431 Rev. 4.1, read as extracts: 2.8 (Table 8) and 2.4
V_MIN, V_MAX = 3.14, 3.46           # V at the connector, VccT and VccR
I_SUSTAINED, I_PEAK = 0.5, 0.6      # A through each inductor, power level II
P_MODULE = 1.5                      # W, power level II
R_PULL = (4.7e3, 10e3)              # ohm, pull-ups of the host
# Broadcom AFBR-703SDZ, Figure 3, recommended power supply filter: 4.7 uH, 22 uF, 0.1 uF
L_REF, C_BULK, C_FAST = 4.7e-6, 22e-6, 100e-9

CONNECTORS = {"sfp": "UE75-A20-3000T", "sfp+": "UE76-A20-3000T"}
CAGES = {"sfp": {1: "U77-A1118-200T", 2: "U77-A2114-200T", 4: "U77-A4114-2001"},
         "sfp+": {1: "U77-A1618-2001", 2: "U77-A261M-2081", 4: "U77-A461M-2081"}}
CONTROL = ("TX_FAULT", "RX_LOS", "MOD_ABS", "SCL", "SDA", "TX_DISABLE", "RS0", "RS1")
NEED_PULL = CONTROL[:5]             # open collector, two-wire, or a switch to ground
TIEABLE = CONTROL[5:]               # inputs of the module, may go straight to GND
UNUSED = ("-", "GND")


def corner(henries: float, farads: float) -> float:
    return 1 / (2 * math.pi * math.sqrt(henries * farads))


@dataclass
class SfpPorts(Block):
    PART, KEY, WHAT = "SFP", "sfp", "ports"

    ports: int = 1
    kind: str = "sfp"                   # "sfp" up to 6 Gb/s, "sfp+" up to 16 Gb/s: picks connector and cage
    connector: str | None = None
    cage: str | None = None
    bus: str = "SFP{n}"                 # {n} is the number of the port
    first_port: int = 1
    data: list[str] = field(default_factory=lambda: ["TD_P", "TD_N", "RD_P", "RD_N"])
    control: list[str] = field(default_factory=lambda: list(CONTROL))      # "-" leaves out, "GND" ties
    data_alias: str = "SFP_DATA"        # bus alias of the data pairs
    control_alias: str = "SFP_CTL"      # and of the control signals
    data_label: str = "global"          # "local", "hierarchical" or "global"
    control_label: str = "global"
    vcc: float = 3.3
    vcc_tol: float = 3.0                # %, of the supply
    vcc_net: str = "+3V3"
    l_tx: str = "IHLP1210BZEZ4R7M5Z"
    l_rx: str = "IHLP1210BZEZ4R7M5Z"
    host_caps: list[str] = field(default_factory=lambda: ["GRM21BR61A226ME44L", "GRM155R71C104KA88D"])
    tx_caps: list[str] = field(default_factory=lambda: ["GRM21BR61A226ME44L", "GRM155R71C104KA88D"])
    rx_caps: list[str] = field(default_factory=lambda: ["GRM21BR61A226ME44L", "GRM155R71C104KA88D"])
    pull_net: str | None = None         # vcc_net when None
    r_tx_fault: str = "4.7k"            # "none" leaves a pull-up out
    r_rx_los: str = "4.7k"
    r_mod_abs: str = "4.7k"
    r_scl: str = "4.7k"
    r_sda: str = "4.7k"
    r_tx_disable: str = "none"
    r_rs0: str = "none"
    r_rs1: str = "none"
    r_case: str = "0402"
    chassis_net: str = "GND"            # the cage
    netclass: str = "SFP"               # of the data pairs
    no_netclasses: bool = False         # leave out the directives; the box stays
    ref_j: int = 1                      # first connector; the cage comes after the last one
    ref_cage: int | None = None
    ref_l: int = 1
    ref_r: int = 1
    ref_c: int = 1
    ref_pwr: int = 1
    strict: bool = False                # treat warnings as errors

    def __post_init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        if self.kind not in CAGES:
            raise DesignError([f"kind={self.kind!r}: use {', '.join(CAGES)}."])
        if self.ports not in CAGES[self.kind]:
            raise DesignError([f"ports={self.ports}: there are cages for {', '.join(map(str, CAGES[self.kind]))} ports."])
        self.j = any_part(self.connector or CONNECTORS[self.kind], "sfp_connector")
        self.shell = any_part(self.cage or CAGES[self.kind][self.ports], "sfp_cage")
        self.coils = {"VCCT": inductor(self.l_tx), "VCCR": inductor(self.l_rx)}
        self.c_host = [any_cap(c) for c in self.host_caps]
        self.c_out = {"VCCT": [any_cap(c) for c in self.tx_caps], "VCCR": [any_cap(c) for c in self.rx_caps]}
        self.pulls: dict[str, Resistor] = {}
        for pin in CONTROL:
            value = str(getattr(self, "r_" + pin.lower()))
            if value.lower() != "none":
                self.pulls[pin] = resistor(value, self.r_case)
        self.pull_rail = self.pull_net or self.vcc_net
        self.numbers = range(self.first_port, self.first_port + self.ports)
        self.cage_ref = self.ref_j + self.ports if self.ref_cage is None else self.ref_cage
        self.check_mechanics()
        self.check_names()
        self.check_supply()
        self.check_caps()
        self.check_pulls()
        if self.strict:
            self.errors += self.warnings
        if self.errors:
            raise DesignError(self.errors)

    # -- checks
    def check_mechanics(self) -> None:
        if self.shell.fields["Ports"] != str(self.ports):
            self.errors.append(f"Cage {self.shell} has {self.shell.fields['Ports']} ports, not {self.ports}.")
        for part in (self.j, self.shell):
            if self.kind == "sfp+" and not part.fields["Type"].startswith("SFP+"):
                self.errors.append(f"{part} is made for SFP, not for SFP+.")
        if self.ref_j <= self.cage_ref < self.ref_j + self.ports:
            self.errors.append(f"ref_cage: J{self.cage_ref} is already a connector.")

    def check_names(self) -> None:
        if len(self.data) != 4:
            self.errors.append("data: give four names, for TD+, TD-, RD+ and RD-.")
        if len(self.control) != len(CONTROL):
            self.errors.append(f"control: give eight names, for {', '.join(CONTROL)}. '-' leaves one out.")
        names = [*self.data, *(n for n in self.control if n not in UNUSED)]
        if len(set(names)) < len(names):
            self.errors.append("data, control: the names must be different.")
        for name in (*names, self.bus.replace("{n}", "1"), self.data_alias, self.control_alias,
                     self.netclass):
            if not re.fullmatch(r"[A-Za-z_]\w*", name):
                self.errors.append(f"{name!r}: use letters, digits and underscores only.")
        if self.data_alias == self.control_alias:
            self.errors.append("data_alias, control_alias: the names must be different.")
        if self.ports > 1 and "{n}" not in self.bus:
            self.errors.append(f"bus={self.bus!r}: put {{n}} into it, or all ports have the same nets.")
        for what in ("data_label", "control_label"):
            if getattr(self, what) not in PORTS:
                self.errors.append(f"{what}={getattr(self, what)!r}: use {', '.join(PORTS)}.")

    def v_connector(self, coil: Inductor) -> float:
        """Lowest supply at the contact."""
        return self.vcc * (1 - self.vcc_tol / 100) - I_SUSTAINED * coil.dcr

    def check_supply(self) -> None:
        high = self.vcc * (1 + self.vcc_tol / 100)
        if high > V_MAX:
            self.errors.append(f"{self.vcc_net} can reach {high:.3f} V, a module takes {V_MAX} V.")
        for rail, coil in self.coils.items():
            low = self.v_connector(coil)
            if low < V_MIN:
                self.errors.append(f"{rail}: {coil} drops {1e3 * I_SUSTAINED * coil.dcr:.0f} mV at {I_SUSTAINED} A. That leaves "
                                   f"{low:.3f} V, a module needs {V_MIN} V. Use an inductor of less resistance or a tighter supply.")
            if coil.isat < I_PEAK:
                self.errors.append(f"{rail}: {coil} saturates at {coil.isat:g} A, a module may draw {I_PEAK} A for a moment.")
            if coil.irms < I_SUSTAINED:
                self.errors.append(f"{rail}: {coil} is rated {coil.irms:g} A, a module may draw {I_SUSTAINED} A.")

    def filter_corner(self, rail: str) -> float:
        return corner(self.coils[rail].henries, sum(biased(c, self.vcc) if c.esr is None else c.farads for c in self.c_out[rail]))

    def check_caps(self) -> None:
        limit = 2 * corner(L_REF, C_BULK)
        banks: dict[str, Sequence[Cap]] = {"host_caps": self.c_host, "tx_caps": self.c_out["VCCT"], "rx_caps": self.c_out["VCCR"]}
        for what, caps in banks.items():
            if not any(c.esr is None and 0.99 * C_FAST <= c.farads < 1e-6 for c in caps):
                self.errors.append(f"{what}: a ceramic of 100 nF is missing.")
            for c in dict.fromkeys(caps):
                if c.volts < 1.1 * self.vcc:
                    self.errors.append(f"{what} {c}: rated {c.volts:g} V but sees {self.vcc:g} V.")
        for rail, caps in self.c_out.items():
            if caps and self.filter_corner(rail) > limit:
                self.warnings.append(f"{rail}: the filter starts at {self.filter_corner(rail) / 1e3:.0f} kHz. The recommended one, 4.7 uH and "
                                     f"22 uF, starts at {limit / 2e3:.0f} kHz.")
        if sum(c.farads for c in self.c_host) < 0.99 * C_BULK:
            self.warnings.append("host_caps: under 22 uF in front of the inductors.")

    def check_pulls(self) -> None:
        if len(self.control) != len(CONTROL):
            return
        for pin, name in zip(CONTROL, self.control):
            r = self.pulls.get(pin)
            if r and not 0.99 * R_PULL[0] <= r.ohms <= 1.01 * R_PULL[1]:
                self.errors.append(f"{pin}: pull-up {r} is outside of 4.7k to 10k.")
            if name == "GND" and pin not in TIEABLE:
                self.errors.append(f"{pin} can't be tied to GND, only {', '.join(TIEABLE)} can.")
            elif name == "GND" and r:
                self.errors.append(f"{pin} is tied to GND and has a pull-up.")
            elif pin in NEED_PULL and not r and name != "-":
                self.warnings.append(f"{pin} has no pull-up here. It needs one of 4.7k to 10k at the host.")
        if self.control[CONTROL.index("TX_DISABLE")] == "-":
            self.warnings.append("TX_DISABLE is open: the module's own pull-up keeps the transmitter off. Use GND to turn it on.")

    # -- result
    def port_bus(self, n: int) -> str:
        return self.bus.replace("{n}", str(n))

    def data_bus(self, n: int) -> str:
        return group(self.port_bus(n), self.data_alias, self.data)

    @property
    def control_members(self) -> list[str]:
        return [name for name in self.control if name not in UNUSED]

    def control_bus(self, n: int) -> str:
        return group(self.port_bus(n), self.control_alias, self.control_members)

    def filter_note(self) -> list[str]:
        return [f"{rail}: filter from {self.filter_corner(rail) / 1e3:.0f} kHz, at least {self.v_connector(coil):.3f} V at {I_SUSTAINED:g} A"
                for rail, coil in self.coils.items()]

    def summary(self) -> str:
        last = self.ref_j + self.ports - 1
        refs = f"J{self.ref_j}" + (f" to J{last}" if self.ports > 2 else f" and J{last}" if self.ports > 1 else "")
        lines = [f"{self.ports} {self.kind.upper()} port{'s' if self.ports > 1 else ''}: {refs} {self.j.mpn}, cage J{self.cage_ref} {self.shell.mpn} "
                 f"({self.shell.fields['Manufacturer']}, {self.shell.spec})",
                 f"  On the board: J{self.cage_ref} and J{self.ref_j} on the same point"
                 + (", the next connectors 14.25 mm apart" if self.ports > 1 else ""),
                 *("  " + line for line in self.filter_note()),
                 f"  {self.vcc_net}: up to {self.ports * P_MODULE / V_MIN:.2f} A with modules of {P_MODULE} W",
                 f"  Pull-ups to {self.pull_rail}: " + (", ".join(f"{p} {r.fields['Resistance']}" for p, r in self.pulls.items()) or "none")]
        for n in self.numbers:
            lines.append(f"  Port {n}: {self.data_bus(n)} ({self.data_label})"
                         + (f", {self.control_bus(n)} ({self.control_label})" if self.control_members else ""))
        lines.append(f"  Bus alias {self.data_alias}: {' '.join(self.data)}")
        if self.control_members:
            lines.append(f"  Bus alias {self.control_alias}: {' '.join(self.control_members)}")
        if not self.no_netclasses:
            lines.append(f"  Net classes: {self.netclass}, for pairs of 100 ohm")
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
    main(SfpPorts)
