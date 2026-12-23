#!/usr/bin/env python3
"""Generate the supply section of an Artix-7 FPGA as a KiCad 10 schematic: every supply pin
grouped onto its rail, and the decoupling capacitors UG483 asks for.

    python3 artix7_gen.py                       # XC7A100T-2FGG484I, DDR3L on banks 34 and 35
    python3 artix7_gen.py --part XC7A35T-1CPG236C --vcco 0,14,16=3.3 34,35=1.8 -o fpga.kicad_sch

or, as a library:

    from artix7_gen import Supplies
    Supplies(part="XC7A35T-1CPG236C", vcco=["0,14,16=3.3", "34,35=1.8"]).write("fpga.kicad_sch")

Uses KiCad's own FPGA symbols and gigalib capacitors. Invalid input raises DesignError.
"""
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[3] / "common")]
import artix7_drawing as drawing  # noqa: E402
import artix7_symbol  # noqa: E402
import ug483  # noqa: E402
from kicad_blocks import (Block, Cap, DesignError, Node, Sheet, any_cap, library_pins,  # noqa: E402
                          library_symbol, main, rail_name)

LIBRARY = "FPGA_Xilinx_Artix7"
VCCO = (1.2, 1.35, 1.5, 1.8, 2.5, 3.3)          # V, HR banks (Artix-7 has no others)
VCCO_0 = (1.5, 1.8, 2.5, 3.3)                   # V, configuration bank
MGTAVCC, MGTAVTT = 1.0, 1.2                    # V, nominal
CONFIG_BANKS = (14, 15)                         # share CFGBVS with bank 0 during configuration


@dataclass
class Rail:
    net: str
    volts: float
    supplies: list[str]                         # what it feeds, for the notes
    counts: ug483.Counts
    caps: list[Cap] = field(default_factory=list)       # largest first


@dataclass
class Supplies(Block):
    PART, KEY, WHAT = "Artix-7", "artix7", "power section"

    part: str = "XC7A100T-2FGG484I"
    vcco: list[str] = field(default_factory=lambda: ["0,13,14,15,16=3.3", "34,35=1.35"])
    vccint: float = 1.0
    vccbram: float = 1.0
    vccaux: float = 1.8
    # net names, derived from the voltages when None
    vccint_net: str | None = None
    vccbram_net: str | None = None
    vccaux_net: str | None = None
    # tied to GND when None: battery backup unused, transceivers unused
    vccbatt_net: str | None = None
    mgtavcc_net: str | None = None
    mgtavtt_net: str | None = None
    extra: float = 0.0              # 0.25: 25 % more capacitors than UG483 asks for
    # one part per UG483 value
    cap_680u: str = "6TPE680MI"     # tantalum
    cap_330u: str = "4TPE330M"      # tantalum
    cap_100u: str = "6TPE100MPB"    # tantalum
    cap_47u: str = "GRM32ER70J476KE20L"
    cap_4u7: str = "GRM188Z71A475KE15D"
    cap_0u47: str = "GRM155R71A474KE01D"
    cap_0u1: str = "GRM155R71C104KA88D"     # GTP supplies
    io_units: bool = False          # also place the units with the I/O, GTP and configuration pins
    symbol_lib: str | None = None   # KiCad's FPGA_Xilinx_Artix7 library; default: the copy here
    footprint: str | None = None
    ref_u: int = 1
    ref_c: int = 1
    ref_pwr: int = 1
    strict: bool = False            # treat warnings as errors

    def __post_init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.read_part()
        self.read_symbol()
        self.banks = self.read_vcco()
        self.stop_on_errors()
        self.build_rails()
        self.stop_on_errors()
        self.pick_caps()
        if self.strict:
            self.errors += self.warnings
        self.stop_on_errors()
        self.split = artix7_symbol.split(self.stock, self.lib_id, self.net_of, drawing.pin_rows(self))

    def stop_on_errors(self) -> None:
        if self.errors:
            raise DesignError(self.errors)

    # -- input
    def read_part(self) -> None:
        """XC7A100T-2FGG484I -> device XC7A100T, package FGG484."""
        m = re.fullmatch(r"X[CA](7A\d+T)-?(L?\d)?([A-Z]{3})(\d{3,4})([A-Z]?)", self.part.strip().upper())
        if not m:
            raise DesignError([f"{self.part!r} is not an Artix-7 part number such as "
                               f"XC7A100T-2FGG484I. Other families are not supported."])
        # V is the fully lead-free version of a G package, with the same balls
        self.device, self.package = "XC" + m[1], m[3].replace("V", "G") + m[4]
        if (m[2] or "").startswith("L"):
            self.warnings.append(f"{self.part} is a low-voltage grade. Take VCCINT and VCCBRAM from "
                                 f"DS181; they are set to {self.vccint:g} V and {self.vccbram:g} V.")

    def read_symbol(self) -> None:
        text = library_text(Path(self.symbol_lib) if self.symbol_lib else HERE.parent / "symbols")
        self.lib_id = f"a7_board:{self.device}-{self.package}_split"
        try:
            self.stock = library_symbol(text, f"{LIBRARY}:{self.device}-{self.package}")
        except KeyError:
            names = sorted(set(re.findall(r'\(symbol "(XC7A\d+T-[A-Z]+\d+)"', text)))
            raise DesignError([f"KiCad has no symbol {self.device}-{self.package}. It has: "
                               f"{', '.join(names)}."]) from None
        aux = ug483.vccaux(self.device, self.package)
        if aux is None:
            raise DesignError([f"UG483 has no capacitor counts for {self.device} in {self.package}."])
        self.aux_counts = aux
        self.pins = library_pins(self.stock)

    def read_vcco(self) -> dict[int, tuple[float, str]]:
        """["0,14=3.3", "34=1.35@+1V35_DDR"] -> {bank: (volts, net)}"""
        out: dict[int, tuple[float, str]] = {}
        for token in self.vcco:
            m = re.fullmatch(r"(\d+(?:,\d+)*)=(\d+(?:\.\d+)?)(?:@(\S+))?", token)
            if not m:
                self.errors.append(f"cannot read VCCO setting {token!r}; use e.g. 34,35=1.35 or "
                                   f"34,35=1.35@+1V35_DDR.")
                continue
            volts = float(m[2])
            for bank in map(int, m[1].split(",")):
                if bank in out:
                    self.errors.append(f"VCCO of bank {bank} is given twice.")
                if volts not in (VCCO if bank else VCCO_0):
                    self.errors.append(f"VCCO_{bank}={volts:g} V: use one of "
                                       f"{', '.join(f'{v:g}' for v in (VCCO if bank else VCCO_0))} V.")
                out[bank] = volts, m[3] or rail_name(volts)
        real = {int(p.name[5:]) for p in self.pins if re.fullmatch(r"VCCO_\d+", p.name)}
        if missing := sorted(real - set(out)):
            self.errors.append(f"No VCCO given for bank {', '.join(map(str, missing))} of {self.part}.")
        if unknown := sorted(set(out) - real):
            self.errors.append(f"{self.part} has no bank {', '.join(map(str, unknown))}; "
                               f"it has {', '.join(map(str, sorted(real)))}.")
        return out

    # -- result
    def build_rails(self) -> None:
        self.rails: dict[str, Rail] = {}
        self.add(self.vccint_net, self.vccint, "VCCINT", ug483.vccint(self.device))
        self.bram = self.add(self.vccbram_net, self.vccbram, "VCCBRAM", ug483.vccbram(self.device))
        self.aux = self.add(self.vccaux_net, self.vccaux, "VCCAUX", self.aux_counts)
        for net in dict.fromkeys(n for _, n in self.banks.values()):
            banks = sorted(b for b, (_, n) in self.banks.items() if n == net)
            for b in banks:
                self.add(net, self.banks[b][0], "", Counter())
            self.add(net, self.banks[banks[0]][0], f"VCCO {', '.join(map(str, banks))}", ug483.vcco(banks))
        high = {b: self.banks[b][0] >= 2.5 for b in (0, *CONFIG_BANKS) if b in self.banks}
        self.cfgbvs = "VCCO_0" if high[0] else "GND"
        if odd := [b for b in high if high[b] != high[0]]:
            self.warnings.append(
                f"Bank 0 is at {self.banks[0][0]:g} V but bank {' and '.join(map(str, odd))} is on the "
                f"other side of the CFGBVS limit (2.5 V and up, or 1.8 V and down). Don't use "
                f"{'it' if len(odd) == 1 else 'them'} for configuration.")
        self.build_mgt()

    def build_mgt(self) -> None:
        """The GTP supplies, unless they are tied to GND because no transceiver is used."""
        self.rref = ""
        if not any(p.name.startswith("MGTRREF") for p in self.pins):
            return
        if bool(self.mgtavcc_net) != bool(self.mgtavtt_net):
            self.errors.append("Set mgtavcc_net and mgtavtt_net together, or neither.")
        self.rref = f"through 100 Ohm 1 % to {self.mgtavtt_net}" if self.mgtavtt_net else "to GND"
        for name, volts, net in (("MGTAVCC", MGTAVCC, self.mgtavcc_net), ("MGTAVTT", MGTAVTT, self.mgtavtt_net)):
            if net:
                if net in self.rails:
                    self.warnings.append(f"{name} shares {net} with other loads. UG482 asks for a supply "
                                         f"of its own, with less than 10 mVpp of noise.")
                groups = len({p.name for p in self.pins if p.name.startswith(name)})
                self.add(net, volts, name, ug483.mgt(groups))

    def add(self, net: str | None, volts: float, supply: str, counts: ug483.Counts) -> str:
        net = net or rail_name(volts)
        rail = self.rails.setdefault(net, Rail(net, volts, [], Counter()))
        if rail.volts != volts:
            problem = f"Rail {net} is used for {rail.volts:g} V and for {volts:g} V."
            self.errors += [problem] if problem not in self.errors else []
        rail.supplies += [supply] if supply else []
        rail.counts += counts
        return net

    def pick_caps(self) -> None:
        for kind in ug483.KINDS:
            users = [r for r in self.rails.values() if r.counts[kind.name]]
            if not users:
                continue
            c = any_cap(getattr(self, f"cap_{kind.name}"))
            what = f"cap_{kind.name} {c}"
            if c.farads < 0.999 * kind.farads:
                self.errors.append(f"{what}: UG483 asks for at least {kind.farads * 1e6:g} uF.")
            if c.esr and kind.esr and not kind.esr[0] <= c.esr <= kind.esr[1]:
                self.errors.append(f"{what}: ESR {c.esr * 1e3:g} mOhm is outside UG483's "
                                   f"{kind.esr[0] * 1e3:g}..{kind.esr[1] * 1e3:g} mOhm.")
            if kind.farads > 300e-6 and c.esr is None:
                self.warnings.append(f"{what}: UG483 specifies a tantalum here and warns that a "
                                     f"ceramic can lose about half its capacitance in use.")
            for rail in users:
                if c.volts < rail.volts:
                    self.errors.append(f"{what}: rated {c.volts:g} V, but {rail.net} is {rail.volts:g} V.")
                rail.caps += [c] * ug483.more(rail.counts, self.extra)[kind.name]

    def net_of(self, pin: str) -> str | None:
        """The rail of a supply pin, or None for any other pin."""
        if m := re.fullmatch(r"VCCO_(\d+)", pin):
            return self.banks[int(m[1])][1]
        for prefix, net in (("VCCINT", self.vccint_net or rail_name(self.vccint)),
                            ("VCCBRAM", self.bram), ("VCCAUX", self.aux), ("VCCADC", self.aux),
                            ("VCCBATT", self.vccbatt_net or "GND"), ("GND", "GND"),
                            ("MGTAVCC", self.mgtavcc_net or "GND"),
                            ("MGTAVTT", self.mgtavtt_net or "GND")):
            if pin.startswith(prefix):
                return net
        return None

    def summary(self) -> str:
        units = self.split.units
        lines = [f"{self.part}: symbol {self.lib_id}, unit {units[-1]} has all supply pins"
                 + ("" if self.io_units else f"; place units {units[0]} to {units[-2]} yourself")]
        lines += [f"  {drawing.describe(r)}" for r in self.rails.values()]
        lines.append(f"  Tie CFGBVS to {self.cfgbvs}" + (f", MGTRREF {self.rref}" if self.rref else ""))
        return "\n".join(lines + [f"  WARNING: {w}" for w in self.warnings])

    # -- drawing
    def library_symbol(self) -> Node:
        return self.split.symbol

    def draw(self, sheet: Sheet) -> None:
        drawing.draw(self, sheet)

    def seed(self, project: str) -> str:
        return f"{self.KEY}/{project}/{self.part}/U{self.ref_u}"

    def paper(self, sheet: Sheet) -> str:
        for name, width, height in (("A4", 297, 210), ("A3", 420, 297), ("A2", 594, 420), ("A1", 841, 594), ("A0", 1189, 841)):
            if max(sheet.xs) < width - 12 and max(sheet.ys) < height - 12:
                return name
        raise DesignError(["The drawing does not fit on A0."])


def library_text(path: Path) -> str:
    """A .kicad_sym file, or a folder with the library as one file or one file per symbol."""
    if path.is_dir():
        inside = [path / f"{LIBRARY}.kicad_sym", path / f"{LIBRARY}.kicad_symdir"]
        path = next((p for p in inside if p.exists()), path)
    files = sorted(path.glob("*.kicad_sym")) if path.is_dir() else [path]
    if not files or not files[0].exists():
        raise FileNotFoundError(f"no {LIBRARY} symbol library at {path}")
    return "\n".join(f.read_text(encoding="utf-8") for f in files)


if __name__ == "__main__":
    main(Supplies)
