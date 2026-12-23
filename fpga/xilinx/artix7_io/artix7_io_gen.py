#!/usr/bin/env python3
"""Generate the pins of an Artix-7 as a KiCad 10 schematic, from a pinout made with
https://github.com/zbigos/xilinx-ballout-tools.

    python3 artix7_io_gen.py                                # the example in this folder
    python3 artix7_io_gen.py --pinout out/pinout.csv --names ddr3=CH0 -o fpga_io.kicad_sch

or, as a library:

    from artix7_io_gen import Pins
    Pins(pinout="out/pinout.csv", names=["ddr3=CH0"]).write("fpga_io.kicad_sch")

Every I/O bank becomes a unit with its pins sorted by interface. Each interface gets a bus, net class
directives and a box, VREF its capacitors, and unused pins a cross. The transceiver and configuration
units are placed as KiCad draws them, without wires. The pinout is taken as it is: check it with
`ballout check`. Invalid input raises DesignError.
"""
import re
import sys
from dataclasses import dataclass, field, replace
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[1] / "artix7"), str(HERE.parents[3] / "common")]
import artix7_io_drawing as drawing  # noqa: E402
import artix7_part  # noqa: E402
import artix7_symbol  # noqa: E402
import interfaces  # noqa: E402
from kicad_blocks import (PORTS, Block, DesignError, LibraryPin, Node, Sheet, cap, library_pins,  # noqa: E402
                          main, rail_name)
from pinout import read_pinout  # noqa: E402

EXAMPLE = HERE.parent / "example_pinout.csv"
VREF_CAP = (0.022e-6, 0.47e-6)      # F, one per VREF pin: UG483 v1.14, VREF Stabilization Capacitors


@dataclass
class Pins(Block):
    PART, KEY, WHAT = "Artix-7", "artix7_io", "pins"

    pinout: str | None = None       # pinout.csv from ballout; default: the example here
    part: str = "XC7A100T-2FGG484I"
    names: list[str] = field(default_factory=list)      # block=NAME, e.g. ddr3=CH0
    label: str = "global"           # of buses and single nets: "local", "hierarchical" or "global"
    labels: list[str] = field(default_factory=list)     # name=type for some of them, e.g. CH0=local
    clock_bus: str = "CLK"          # name of the bus with all clock inputs
    long_labels: bool = False       # write the members out in the bus labels instead of using aliases
    no_netclasses: bool = False     # leave out the directives; the boxes stay
    banks: list[str] = field(default_factory=list)      # only these; default: all of them
    open_unused: bool = False       # leave unused pins open instead of marking them
    vref_net: str | None = None     # from the I/O standard when None
    internal_vref: list[str] = field(default_factory=list)      # banks that don't use their VREF pins
    vref_cap: str = "GCM155R71C473KA37D"    # one per VREF pin
    symbol_lib: str | None = None   # KiCad's FPGA_Xilinx_Artix7 library; default: the copy in artix7/
    footprint: str | None = None
    ref_u: int = 1
    ref_c: int = 1
    ref_pwr: int = 1

    def __post_init__(self) -> None:
        self.errors: list[str] = []
        self.device, self.package, _ = artix7_part.read_part(self.part)
        self.stock = artix7_part.stock_symbol(self.device, self.package, self.symbol_lib)
        self.pins = {p.number: p for p in library_pins(self.stock) if artix7_symbol.bank_of(p.name) is not None}
        self.ports = read_pinout(Path(self.pinout) if self.pinout else EXAMPLE)
        self.check_balls()
        self.stop_on_errors()
        self.groups = self.read_groups()
        self.vref = self.find_vref()
        self.shown = self.read_banks()
        self.c_vref = cap(self.vref_cap)
        if not VREF_CAP[0] <= self.c_vref.farads <= VREF_CAP[1]:
            self.errors.append(f"VREF cap {self.c_vref}: UG483 asks for {VREF_CAP[0] * 1e6:g} to "
                               f"{VREF_CAP[1] * 1e6:g} uF per pin.")
        self.stop_on_errors()
        self.build_symbol()

    def stop_on_errors(self) -> None:
        if self.errors:
            raise DesignError(self.errors)

    # -- input
    def check_balls(self) -> None:
        names = {p.number: p.name for p in library_pins(self.stock)}
        for p in self.ports:
            if p.ball not in names:
                self.errors.append(f"{p.name}: {self.part} has no ball {p.ball}. Is --part the one of the pinout?")
            elif p.ball not in self.pins:
                self.errors.append(f"{p.name}: ball {p.ball} is {names[p.ball]}, a supply pin.")

    def assignments(self, option: str) -> dict[str, str]:
        """["ddr3=CH0"] -> {"ddr3": "CH0"}"""
        out = {}
        for token in getattr(self, option):
            m = re.fullmatch(r"(\w+)=(\w+)", token)
            if m:
                out[m[1]] = m[2]
            else:
                self.errors.append(f"{option}: cannot read {token!r}; use name=value.")
        return out

    def read_groups(self) -> list[interfaces.Group]:
        names, labels = self.assignments("names"), self.assignments("labels")
        if unknown := sorted(set(names) - {p.block for p in self.ports}):
            self.errors.append(f"names: the pinout has no block {', '.join(unknown)}.")
        groups = interfaces.groups(self.ports, names, self.clock_bus)
        owner = {id(g): g.prefix or g.title for g in groups}
        if unknown := sorted(set(labels) - set(owner.values())):
            self.errors.append(f"labels: there is no {', '.join(unknown)}; use {', '.join(dict.fromkeys(owner.values()))}.")
        if bad := sorted({self.label, *labels.values()} - set(PORTS)):
            self.errors.append(f"label type {', '.join(bad)}: use {', '.join(PORTS)}.")
        nets = [g.net(w) for g in groups for w in g.wires]
        if twice := sorted({n for n in nets if nets.count(n) > 1}):
            self.errors.append(f"Net {', '.join(twice)} is on several pins. Give the blocks different names.")
        aliases: dict[str, list[str]] = {}
        for g in groups:
            if g.prefix and aliases.setdefault(g.alias, g.members) != g.members:
                self.errors.append(f"{g.title} needs another alias {g.alias} than an interface before it; use long_labels.")
        self.stop_on_errors()
        return [replace(g, label=labels.get(owner[id(g)], self.label)) for g in groups]

    def read_banks(self) -> list[int]:
        """The banks, quads and configuration (0) to draw."""
        all_banks = {artix7_symbol.bank_of(p.name) for p in self.pins.values()}
        for option in ("banks", "internal_vref"):
            if odd := [b for b in getattr(self, option) if not b.isdigit() or int(b) not in all_banks]:
                self.errors.append(f"{option}: {self.part} has no bank {', '.join(odd)}.")
        shown = [b for b in all_banks if b is not None and (not self.banks or str(b) in self.banks)]
        return sorted(shown)

    def find_vref(self) -> dict[int, str]:
        """Bank -> VREF net, for the banks with inputs that need one."""
        out: dict[int, str] = {}
        used = {p.ball for p in self.ports}
        for p in self.ports:
            m = re.search(r"SSTL(\d)(\d+)", p.std)
            bank = artix7_symbol.bank_of(self.pins[p.ball].name)
            if not m or p.dir == "out" or bank is None or str(bank) in self.internal_vref:
                continue
            if any(q.number in used for q in self.vref_pins(bank)):
                continue                                    # taken by a signal, so VREF is internal
            net = self.vref_net or "VREF_" + rail_name(float(f"{m[1]}.{m[2]}") / 2).lstrip("+")
            if out.setdefault(bank, net) != net:
                self.errors.append(f"Bank {bank} has inputs that need {out[bank]} and others that need {net}.")
        return out

    # -- result
    def build_symbol(self) -> None:
        self.lib_id = f"a7_board:{self.device}-{self.package}_io"
        supplies = sorted({p.name for p in library_pins(self.stock)} - {p.name for p in self.pins.values()})
        self.units = {bank: drawing.plan(self, bank) for bank in self.shown if self.is_io(bank)}
        self.split = artix7_symbol.split(self.stock, self.lib_id, lambda pin: artix7_symbol.bank_of(pin) is None,
                                         {name: 2.54 * i for i, name in enumerate(supplies)},
                                         {bank: unit.places for bank, unit in self.units.items()})
        self.kept = sorted({self.split.banks[bank] for bank in self.shown if not self.is_io(bank)})

    def bank_pins(self, bank: int) -> list[LibraryPin]:
        return sorted((p for p in self.pins.values() if artix7_symbol.bank_of(p.name) == bank), key=artix7_symbol.site)

    def vref_pins(self, bank: int) -> list[LibraryPin]:
        return [p for p in self.bank_pins(bank) if "VREF" in p.name and p.name.startswith("IO_")]

    def netclasses(self) -> list[str]:
        return list(dict.fromkeys(w.netclass for u in self.units.values() for g, *_ in u.groups for w in g.wires if w.netclass))

    def aliases(self) -> dict[str, list[str]]:
        return {} if self.long_labels else {g.alias: g.members for u in self.units.values() for g, *_ in u.groups if g.prefix}

    def summary(self) -> str:
        lines = [f"{self.part}: symbol {self.lib_id}, {len(self.ports)} pins used"]
        for bank, unit in self.units.items():
            parts = [f"{g.title} ({len(g.wires)})" for g, *_ in unit.groups]
            lines.append(f"  Unit {self.split.banks[bank]}, bank {bank}: {', '.join(parts) or 'unused'}"
                         + (f"; {self.vref[bank]} with {len(self.vref_pins(bank))}x {self.c_vref.fields['Capacitance']}"
                            if bank in self.vref else ""))
        lines += [f"  Unit {unit}: as KiCad draws it, {self.not_wired(unit)}" for unit in self.kept]
        if not self.no_netclasses:
            lines.append(f"  Net classes: {', '.join(self.netclasses())}")
        if aliases := self.aliases():
            lines.append("  Aliases: after pasting, add them under Schematic Setup > Bus Alias Definitions, once per project")
            lines += [f"           {name} = {' '.join(members)}" for name, members in aliases.items()]
        return "\n".join(lines)

    def is_io(self, bank: int) -> bool:
        return any(p.name.startswith("IO_") and artix7_symbol.bank_of(p.name) == bank for p in self.pins.values())

    def not_wired(self, unit: int) -> str:
        """What the pinout has on a unit that is placed without wires."""
        balls = {p.number for p in self.split.pins if p.unit == unit}
        parts = [f"{g.title} ({len(g.wires)})" for g in (g.part(balls) for g in self.groups) if g.wires]
        return f"wire {', '.join(parts)} yourself" if parts else "without wires"

    # -- drawing
    def library_symbol(self) -> Node:
        return self.split.symbol

    def draw(self, sheet: Sheet) -> None:
        drawing.draw(self, sheet)

    def seed(self, project: str) -> str:
        return f"{self.KEY}/{project}/U{self.ref_u}/{','.join(self.banks)}"

    def paper(self, sheet: Sheet) -> str:
        return sheet.paper


if __name__ == "__main__":
    main(Pins)
