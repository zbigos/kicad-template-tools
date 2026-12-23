#!/usr/bin/env python3
"""Generate the FPGA side of a DDR3 data bus as a KiCad 10 schematic: the Artix-7's data banks,
with the pins of each byte in order, on a bus, and in a net class.

    python3 artix7_ddr3_gen.py                              # DQ0-15 on bank 35 of an XC7A100T-2FGG484I
    python3 artix7_ddr3_gen.py --pins DQ0=N4 DQ1=P1 ... DM1=E2 --channel CH1 -o fpga_ddr3.kicad_sch

or, as a library:

    from artix7_ddr3_gen import DataBanks
    DataBanks(pins=["DQ0=N4", ...], vref_net="VREF_0V75").write("fpga_ddr3.kicad_sch")

Checks the pinout against the byte group rules of UG586. Invalid input raises DesignError.
"""
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[1] / "artix7"), str(HERE.parents[3] / "common")]
import artix7_ddr3_drawing as drawing  # noqa: E402
import artix7_part  # noqa: E402
import artix7_symbol  # noqa: E402
from kicad_blocks import (PORTS, Block, DesignError, LibraryPin, Node, Sheet, cap, library_pins,  # noqa: E402
                          main, smallest_paper)
from kicad_blocks.signals import byte_members, byte_signals, group  # noqa: E402

VREF_CAP = (0.022e-6, 0.47e-6)      # F, one per VREF pin: UG483 v1.14, VREF Stabilization Capacitors

PINOUT = """DQ0=N4 DQ1=P1 DQ2=M5 DQ3=P6 DQ4=N5 DQ5=R1 DQ6=M6 DQ7=N2 DQS0_P=P5 DQS0_N=P4 DM0=P2
DQ8=C2 DQ9=D2 DQ10=B2 DQ11=F3 DQ12=B1 DQ13=G1 DQ14=A1 DQ15=F1 DQS1_P=E1 DQS1_N=D1 DM1=E2"""


@dataclass
class DataBanks(Block):
    PART, KEY, WHAT = "Artix-7 DDR3", "artix7_ddr3", "data bus"

    part: str = "XC7A100T-2FGG484I"
    pins: list[str] = field(default_factory=PINOUT.split)       # signal=ball
    channel: str = "CH0"            # name of the buses and start of every signal name
    dq_type: str = "local"          # label of each byte's bus: "local", "hierarchical" or "global"
    bus_alias: str = "DDR3"         # as in the ddr3_x8 template; "" writes the members out in the label
    netclass: str | None = None     # DDR3_CH0 gives DDR3_CH0_B0 and DDR3_CH0_B0_DQS; "" for none
    vref_net: str = "VREF_0V675"
    vref_cap: str = "GCM155R71C473KA37D"    # one per VREF pin
    open_unused: bool = False       # leave the bank's other pins open instead of marking them unused
    symbol_lib: str | None = None   # KiCad's FPGA_Xilinx_Artix7 library; default: the copy in artix7/
    footprint: str | None = None
    ref_u: int = 1
    ref_c: int = 1
    ref_pwr: int = 1

    def __post_init__(self) -> None:
        self.errors: list[str] = []
        self.device, self.package, _ = artix7_part.read_part(self.part)
        self.stock = artix7_part.stock_symbol(self.device, self.package, self.symbol_lib)
        self.classes = f"DDR3_{self.channel}" if self.netclass is None else self.netclass
        self.check_options()
        self.ball = self.read_pins()                        # signal -> pin
        self.stop_on_errors()
        self.banks = self.group_bytes()                     # bank -> byte lanes
        self.stop_on_errors()
        self.build_symbol()

    def stop_on_errors(self) -> None:
        if self.errors:
            raise DesignError(self.errors)

    # -- input
    def check_options(self) -> None:
        for name, pattern in (("channel", r"\w+"), ("bus_alias", r"\w*")):
            if not re.fullmatch(pattern, getattr(self, name)):
                self.errors.append(f"{name}={getattr(self, name)!r}: use letters, digits and underscores only.")
        if self.dq_type not in PORTS:
            self.errors.append(f"dq_type={self.dq_type!r}: use {', '.join(PORTS)}.")
        self.c_vref = cap(self.vref_cap)
        if not VREF_CAP[0] <= self.c_vref.farads <= VREF_CAP[1]:
            self.errors.append(f"VREF cap {self.c_vref}: UG483 asks for {VREF_CAP[0] * 1e6:g} to "
                               f"{VREF_CAP[1] * 1e6:g} uF per pin.")

    def read_pins(self) -> dict[str, LibraryPin]:
        """["DQ0=N4", ...] -> the FPGA's pin of every signal"""
        of_ball = {p.number: p for p in library_pins(self.stock)}
        out: dict[str, LibraryPin] = {}
        for token in self.pins:
            m = re.fullmatch(r"(DQ\d+|DQS\d+_[PN]|DM\d+)=([A-Z]+\d+)", token)
            if not m:
                self.errors.append(f"cannot read pin {token!r}; use e.g. DQ0=N4, DQS0_P=P5 or DM0=P2.")
                continue
            signal, pin = m[1], of_ball.get(m[2])
            if signal in out:
                self.errors.append(f"{signal} is given twice.")
            if pin is None or artix7_symbol.bank_of(pin.name) is None:
                self.errors.append(f"{token}: " + (f"{self.part} has no ball {m[2]}." if pin is None else
                                                   f"that ball is {pin.name}, not an I/O."))
                continue
            if clash := next((s for s, p in out.items() if p.number == pin.number), None):
                self.errors.append(f"Ball {pin.number} is given to {clash} and {signal}.")
            out[signal] = pin
        return out

    def group_bytes(self) -> dict[int, list[int]]:
        """Checks every byte against UG586, Bank and Pin Selection Guides for DDR3 Designs."""
        lanes = sorted({int(re.findall(r"\d+", s)[0]) // (8 if re.match(r"DQ\d", s) else 1) for s in self.ball})
        banks: dict[int, list[int]] = {}
        used: dict[tuple[int, str], int] = {}
        for lane in lanes:
            if missing := [s for s in byte_signals(lane) if s not in self.ball]:
                self.errors.append(f"Byte {lane} has no ball for {', '.join(missing)}.")
                continue
            pins = {s: self.ball[s] for s in byte_signals(lane)}
            places = {s: byte_group(p.name) for s, p in pins.items()}
            home = places[f"DQS{lane}_P"]
            if strays := [f"{s} ({p.name})" for s, p in pins.items() if places[s] != home]:
                self.errors.append(f"Byte {lane}: {', '.join(strays)} not in the byte group of DQS{lane}_P, "
                                   f"{home[1]} of bank {home[0]}. The whole byte has to be in one group.")
            for sign in "PN":
                p = pins[f"DQS{lane}_{sign}"]
                if not re.match(rf"IO_L\d+{sign}_T\d_DQS", p.name):
                    self.errors.append(f"DQS{lane}_{sign} is on {p.name}, but needs the {sign} pin of a DQS pair.")
            self.errors += [f"{s} is on {p.name}, which is needed for {self.vref_net}."
                            for s, p in pins.items() if "VREF" in p.name]
            if home in used:
                self.errors.append(f"Bytes {used[home]} and {lane} are both in {home[1]} of bank {home[0]}.")
            used[home] = lane
            banks.setdefault(home[0], []).append(lane)
        return dict(sorted(banks.items()))

    # -- result
    def build_symbol(self) -> None:
        self.lib_id = f"a7_board:{self.device}-{self.package}_ddr3"
        names = sorted({p.name for p in library_pins(self.stock) if is_supply(p.name)})
        layouts = {bank: drawing.layout(self, bank) for bank in self.banks}
        self.split = artix7_symbol.split(self.stock, self.lib_id, is_supply,
                                         {name: 2.54 * i for i, name in enumerate(names)}, layouts)

    def member(self, name: str) -> str:
        """A net in a bus, as KiCad names it."""
        return f"{self.channel}.{name}"

    def alias(self, lane: int) -> str:
        return f"{self.bus_alias}_B{lane}" if self.bus_alias else ""

    def bus(self, lane: int) -> str:
        return group(self.channel, self.alias(lane), byte_members(lane))

    def vref_pins(self, bank: int) -> list[LibraryPin]:
        return [p for p in library_pins(self.stock) if artix7_symbol.bank_of(p.name) == bank and "VREF" in p.name]

    def summary(self) -> str:
        count = Counter({bank: len(self.vref_pins(bank)) for bank in self.banks})
        lines = [f"{self.part}: symbol {self.lib_id}"]
        for bank, lanes in self.banks.items():
            lines.append(f"  Bank {bank}, unit {self.split.banks[bank]}: " + ", ".join(
                f"DQ{8 * n}-{8 * n + 7} in {byte_group(self.ball[f'DQS{n}_P'].name)[1]} as {self.bus(n)}" for n in lanes))
        if self.classes:
            lines.append(f"  Net classes {', '.join(f'{self.classes}_B{n} and _B{n}_DQS' for n in self.lanes())}")
        lines.append(f"  {self.vref_net}: {count.total()}x {self.c_vref.fields['Capacitance']}")
        if self.bus_alias:
            lines.append("  Aliases  After pasting, add them under Schematic Setup > Bus Alias Definitions, once per project:")
            lines += [f"           {self.alias(n)} = {' '.join(byte_members(n))}" for n in self.lanes()]
        return "\n".join(lines)

    def lanes(self) -> list[int]:
        return sorted(n for lanes in self.banks.values() for n in lanes)

    # -- drawing
    def library_symbol(self) -> Node:
        return self.split.symbol

    def draw(self, sheet: Sheet) -> None:
        drawing.draw(self, sheet)

    def seed(self, project: str) -> str:
        return f"{self.KEY}/{project}/{self.channel}/U{self.ref_u}"

    def paper(self, sheet: Sheet) -> str:
        return smallest_paper(sheet)


def byte_group(name: str) -> tuple[int, str]:
    """IO_L21P_T3_DQS_35 -> (35, "T3"). IO_0 and IO_25 are in none."""
    m = re.match(r"IO_L\d+[PN]_(T\d)", name)
    return artix7_symbol.bank_of(name) or 0, m[1] if m else "no byte group"


def is_supply(name: str) -> bool:
    return bool(re.match(r"VCC|GND|MGTAV", name))


if __name__ == "__main__":
    main(DataBanks)
