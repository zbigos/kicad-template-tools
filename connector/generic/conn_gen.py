#!/usr/bin/env python3
"""Generate a connector with what each of its pins needs as a KiCad 10 schematic.

    python3 conn_gen.py                                         # 2x5 header: supply, UART and SPI
    python3 conn_gen.py --size 1x03 --pins "1=+12V:tvs,fb,cap" "2=CAN_P:esd,r=10R" 3=GND
    python3 conn_gen.py --size 2x04 --shell shield --shell-rc --pins "1-4=D[0..3]:esd" 5-8=GND

A pin is "PINS=NET[:PART[=VALUE],...]". Pins that are not listed stay unconnected.
The symbol is KiCad's generic one, Connector_Generic*:Conn_... Every part is a gigalib part number.
Invalid designs raise DesignError listing every problem found.
"""
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[2] / "common"), str(HERE.parent)]
import conn_drawing as drawing  # noqa: E402
import conn_symbols as symbols  # noqa: E402
from conn_array import read_array  # noqa: E402
from conn_pins import Net, Parts, expand, net_of  # noqa: E402
from kicad_blocks import PORTS, Block, DesignError, Node, Sheet, any_cap, main, resistor, smallest_paper  # noqa: E402

RC_R, RC_C = "1M", "GRM31BR73A472KW01L"         # shell to its net: 1 Mohm and 4.7 nF for 1 kV
DEFAULT_PINS = ["1=+3V3:tvs,fb,cap", "2=GND", "3=SPI.SCK:esd,r=33R", "4=UART_TX:esd", "5=SPI.MOSI:esd,r=33R",
                "6=UART_RX:esd", "7=SPI.MISO:esd,r=33R", "8=RESET_N:esd,pu=10k,c=100p", "9=SPI.CS_N:esd,pu=10k", "10=GND"]

@dataclass
class Conn(Block):
    PART, KEY, WHAT = "generic", "conn", "header"

    size: str = "2x05"                  # ROWSxPINS per row: 1 or 2 rows of 1 to 40
    numbering: str = "odd_even"         # of two rows: odd_even, counter_clockwise, top_bottom
    shell: str = "none"                 # "shield" or "mp": the symbol with a shield or mounting pin
    shell_net: str = "GND"              # where that pin goes, or "nc"
    shell_rc: bool = False              # through 1M parallel to 4.7nF
    pins: list[str] = field(default_factory=lambda: list(DEFAULT_PINS))
    label: str = "global"               # of signals and buses: local, hierarchical, global
    value: str | None = None            # shown below the designator; the symbol's name
    footprint: str = ""
    io_volts: float = 3.3               # V on signals, for ESD diodes and capacitors
    pull_rail: str = "+3V3"             # of pu=
    r_case: str = "0402"
    ref_j: int = 1
    ref_d: int = 1
    ref_fb: int = 1
    ref_r: int = 1
    ref_c: int = 1
    ref_pwr: int = 1
    strict: bool = False                # treat warnings as errors

    def __post_init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        m = re.fullmatch(r"([12])x0*(\d+)", self.size)
        if not m or not 1 <= int(m[2]) <= symbols.MAX_PER_ROW:
            raise DesignError([f"size={self.size!r}: 1xN or 2xN with N from 1 to {symbols.MAX_PER_ROW}."])
        self.rows, self.per_row = int(m[1]), int(m[2])
        self.check_options()
        self.nets: dict[int, Net] = {}              # pin -> net
        self.shell_pin: Net | None = None
        self.read_pins()
        self.check_nets()
        self.add_shell()
        if self.strict:
            self.errors += self.warnings
        if self.errors:
            raise DesignError(self.errors)

    # -- checks
    def check_options(self) -> None:
        for what, allowed in (("numbering", symbols.NUMBERINGS), ("shell", symbols.SHELLS), ("label", tuple(PORTS))):
            if getattr(self, what) not in allowed:
                self.errors.append(f"{what}={getattr(self, what)!r}: use {', '.join(allowed)}.")
        if self.shell == "none" and (self.shell_rc or self.shell_net != "GND"):
            self.errors.append("shell_net and shell_rc need --shell shield or mp.")
        if self.shell_rc and self.shell_net == "nc":
            self.errors.append("shell_rc needs a shell_net to go to.")
        if self.errors:
            raise DesignError(self.errors)

    def read_pins(self) -> None:
        count = self.rows * self.per_row
        maker = Parts(self.io_volts, self.pull_rail, self.r_case)
        for spec in self.pins:
            try:
                for pin, text, options in expand(spec):
                    if not 1 <= pin <= count:
                        raise ValueError(f"the connector has pins 1 to {count}, not {pin}.")
                    if pin in self.nets:
                        raise ValueError(f"pin {pin} is listed twice.")
                    net = net_of(text)
                    maker.fill(net, [o for o in options.split(",") if o])
                    self.nets[pin] = net
            except ValueError as e:
                self.errors.append(f"pin {spec!r}: {e}")

    def check_nets(self) -> None:
        """Pins of one net agree, and buses are usable as KiCad buses."""
        seen: dict[str, tuple[int, Net]] = {}
        for pin, net in sorted(self.nets.items()):
            if net.kind == "nc" or net.kind == "gnd":
                continue
            first, other = seen.setdefault(net.name, (pin, net))
            if (other.options, other.kind) != (net.options, net.kind):
                self.errors.append(f"pins {first} and {pin} are both {net.name}: give them the same parts.")
            elif first != pin and net.bus:
                self.errors.append(f"{net.name} is on pins {first} and {pin}: a bus member is on one.")
        for bus in {n.bus for n in self.nets.values() if n.bus}:
            members = [n.member for n in self.nets.values() if n.bus == bus]
            vector = [m for m in members if m.isdigit()]
            if vector and (len(vector) != len(members) or sorted(map(int, vector))
                           != list(range(min(map(int, vector)), min(map(int, vector)) + len(vector)))):
                self.errors.append(f"bus {bus}: use names, or numbers without gaps such as {bus}[0..7].")
        unlisted = [p for p in range(1, self.rows * self.per_row + 1) if p not in self.nets]
        if unlisted and not self.errors:
            self.warnings.append(f"pins {', '.join(map(str, unlisted))} are not listed and stay unconnected.")
        if not any(n.kind == "gnd" for n in self.nets.values()):
            self.warnings.append("no pin is GND.")
        for (_, mpn), (used, channels) in sorted(self.array_use().items()):
            if used % channels:
                self.warnings.append(f"{used} pins on one side name {mpn}, which has {channels} channels: "
                                     f"{-used % channels} stay unused.")
        for kind, part, what in (("signal", "esd", "ESD protection"), ("power", "tvs", "a TVS")):
            bare = sorted({n.name for n in self.nets.values() if n.kind == kind and part not in n.parts})
            if bare:
                self.warnings.append(f"without {what}: {', '.join(bare)}.")

    def array_use(self) -> dict[tuple[int, str], tuple[int, int]]:
        """(side, part number) -> (nets naming it, its channels). Each side has its own packages."""
        out: dict[tuple[int, str], tuple[int, int]] = {}
        seen: set[str] = set()
        for pin, net in sorted(self.nets.items()):
            part = net.parts.get("esd")
            array = read_array(part) if part and part.fields["Pinout"] not in ("1:K 2:A", "1:A1 2:A2") else None
            if array and net.name not in seen:
                seen.add(net.name)
                key = drawing.side_of(self, pin), array.part.mpn
                out[key] = out.get(key, (0, 0))[0] + 1, len(array.channels)
        return out

    def add_shell(self) -> None:
        if self.shell_rc:
            self.shell_pin = Net(f"J{self.ref_j}_SHELL", "shell")
            self.shell_pin.parts = {"pd": resistor(RC_R, self.r_case), "c": any_cap(RC_C)}

    # -- result
    def buses(self) -> dict[str, list[tuple[int, Net]]]:
        """Bus -> its (pin, net), in the order of the pins, or of the numbers of a vector."""
        out: dict[str, list[tuple[int, Net]]] = {}
        for pin, net in sorted(self.nets.items()):
            if net.bus:
                out.setdefault(net.bus, []).append((pin, net))
        for members in out.values():
            if members[0][1].member.isdigit():
                members.sort(key=lambda m: int(m[1].member))
        return out

    def bus_name(self, bus: str) -> str:
        """The label: D[0..7] for a vector, SPI{SCK MOSI} for a group."""
        names = [n.member for _, n in self.buses()[bus]]
        if names[0].isdigit():
            return f"{bus}[{names[0]}..{names[-1]}]"
        return f"{bus}{{{' '.join(names)}}}"

    def symbol_name(self) -> str:
        return symbols.lib_id(self.rows, self.per_row, self.numbering, self.shell)

    def summary(self) -> str:
        lines = [f"J{self.ref_j}: {self.symbol_name()}"]
        for pin in range(1, self.rows * self.per_row + 1):
            net = self.nets.get(pin, Net("", "nc"))
            parts = ", ".join(f"{k} {p.mpn}" for k, p in net.parts.items())
            lines.append(f"  {pin:>2}  {net.name or '-':<12}{parts}".rstrip())
        lines += [f"  bus {self.bus_name(b)}" for b in self.buses()]
        if self.shell != "none":
            lines.append(f"  {'shield' if self.shell == 'shield' else 'mounting pin'}: {self.shell_net}"
                         + (" through 1M and 4.7nF" if self.shell_rc else ""))
        lines.append("  The contacts' current and voltage ratings depend on the part you fit; they are not checked.")
        return "\n".join(lines + [f"  WARNING: {w}" for w in self.warnings])

    # -- drawing
    def library_symbol(self) -> Node:
        return symbols.symbol(self.rows, self.per_row, self.numbering, self.shell)

    def draw(self, sheet: Sheet) -> None:
        drawing.draw(self, sheet)

    def seed(self, project: str) -> str:
        return f"{self.KEY}/{project}/J{self.ref_j}"

    def paper(self, sheet: Sheet) -> str:
        return smallest_paper(sheet)


if __name__ == "__main__":
    main(Conn)
