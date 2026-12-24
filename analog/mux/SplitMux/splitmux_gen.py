#!/usr/bin/env python3
"""Generate the input multiplexer for four ADS1299 channels on split rails as a KiCad 10 schematic: two TMUX1109 with
16 filtered inputs, an SN74LVC244A that shifts their control lines from 3.3 to 2.5 V, and a two-stage damped LC filter
for each of the +2.5 and -2.5 V rails. It needs no options.

    python3 splitmux_gen.py                                     # channels 1 to 4
    python3 splitmux_gen.py --first-channel 5 --ref-u 4 --ref-d 17 --ref-r 40 --ref-c 60 --ref-l 5

or, as a library:

    from splitmux_gen import SplitMux
    SplitMux(vdd_caps=["GRM188R61E106KA73D", "GRM155R71C104KA88D"]).write("mux.kicad_sch")

The parts are those of three other templates: TMUX1109, SN74LVC244A and the supply filter. They do the checks and hold
the limits. Invalid designs raise DesignError listing every problem found.
"""
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, TypeVar

HERE = Path(__file__).resolve()
ROOT = HERE.parents[3]
sys.path[:0] = [str(ROOT / p) for p in ("common", "analog/mux/TMUX1109", "logic/buffer/SN74LVC244A", "power/filter/passive")]
import splitmux_drawing as drawing  # noqa: E402
from board_filter import BoardFilter  # noqa: E402
from kicad_blocks import Block, DesignError, Node, Sheet, gigalib_symbol, main, smallest_paper  # noqa: E402
from kicad_blocks.signals import group  # noqa: E402
from lvc244_gen import OctalBuffer  # noqa: E402
from tmux1109_gen import InputMux  # noqa: E402

VOLTS = 2.5                     # of both rails
AMPS = 0.05                     # that the filters are made for
FREQ, ATTEN = 500e3, 90.0       # dB at Hz, over the tolerances of L and C
FREQ2, ATTEN2 = 30e6, 80.0
MIN_DAMPING = 0.7

U1, N100, U22 = "GRM155R61C105KA12D", "GRM155R71C104KA88D", "GRM21BR61E226ME44L"
# From filter_calc.py --vin 2.5 --iout 0.05 --freq 500k --atten 90 --freq2 30M --atten2 80 --topology lc-lc
STAGE = f"L=LQH2MPN4R7MGRL C={U22} RD=ERJ3BQFR43V CD={U22}"

T = TypeVar("T")


@dataclass
class SplitMux(Block):
    PART, KEY, WHAT = "TMUX1109 and SN74LVC244A", "splitmux", "mux board"

    first_channel: int = 1          # of four
    pos_net: str = "+2V5"
    neg_net: str = "-2V5"
    pos_out: str | None = None      # behind the filter; +2V5_CH1_4 when None
    neg_out: str | None = None
    stages: list[str] = field(default_factory=lambda: [STAGE, STAGE])   # of both filters, as in filter_gen.py
    inputs: str = "EEG_IN"          # EEG_IN.CH1_1 to EEG_IN.CH4_4
    input_type: str = "global"      # "local", "hierarchical" or "global"
    electrodes: str = "EEG"         # output bus, the input bus of the ADS1299 template
    electrode_type: str = "global"
    control: str = "CTRL_3V3"       # CTRL_3V3.MUX1_A0 and so on
    control_type: str = "global"
    long_labels: bool = False       # write the members out in the bus labels instead of using aliases
    logic: float = 3.3              # high level on the control bus
    data_rate: int = 16000          # of the ADS1299, for the settling check
    tvs: str = "PESD5V0V1BL"        # at every input, or "none"
    r: str = "1k"
    c: str = "GRM1555C1H472JE01D"   # 4.7 nF C0G
    r_case: str = "0402"
    pull: str = "10k"               # from every control line to GND
    vdd_caps: list[str] = field(default_factory=lambda: [U1, N100])     # at each mux
    vss_caps: list[str] = field(default_factory=lambda: [U1, N100])     # at each mux
    vcc_caps: list[str] = field(default_factory=lambda: [N100])         # at the buffer
    mux_part: str = "TMUX1109RSVR"
    buffer_part: str = "SN74LVC244ARKSR"
    ref_u: int = 1                  # the buffer, then the muxes
    ref_d: int = 1
    ref_r: int = 1
    ref_c: int = 1
    ref_l: int = 1
    ref_fb: int = 1
    ref_pwr: int = 1
    strict: bool = False            # treat warnings as errors

    def __post_init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        last = self.first_channel + 3
        self.pos_rail = self.pos_out or f"{self.pos_net}_CH{self.first_channel}_{last}"
        self.neg_rail = self.neg_out or f"{self.neg_net}_CH{self.first_channel}_{last}"
        self.check_names()
        mux = self.attempt(self.make_mux)
        buffer = self.attempt(lambda: self.make_buffer(mux)) if mux else None
        rails = self.attempt(lambda: self.make_filters(mux)) if mux else None
        if self.errors or not (mux and buffer and rails):
            raise DesignError(list(dict.fromkeys(self.errors)))
        self.mux, self.buffer, self.filters = mux, buffer, rails
        for part in (mux, buffer, *rails):
            self.warnings += part.warnings
        self.warnings = list(dict.fromkeys(self.warnings))
        if self.strict and self.warnings:
            raise DesignError(self.warnings)

    def attempt(self, make: Callable[[], T]) -> T | None:
        """The part, or None and its problems in self.errors."""
        try:
            return make()
        except DesignError as e:
            self.errors += e.problems
            return None

    def check_names(self) -> None:
        if not 1 <= self.first_channel <= 5:
            self.errors.append(f"first_channel={self.first_channel}: the sheet has four channels, so use 1 to 5.")
        nets = [self.pos_net, self.neg_net, self.pos_rail, self.neg_rail, "GND"]
        if len(set(nets)) < len(nets):
            self.errors.append("pos_net, neg_net, pos_out, neg_out and GND need five different names.")
        if self.control in (self.inputs, self.electrodes) or not re.fullmatch(r"[A-Za-z_]\w*", self.control):
            self.errors.append(f"control={self.control!r}: use a name of its own, with letters, digits and underscores only.")

    # -- the parts, as the other templates make them
    def make_mux(self) -> InputMux:
        return InputMux(
            part=self.mux_part, channels=4, first_channel=self.first_channel, vdd=VOLTS, vdd_net=self.pos_rail, vss=-VOLTS,
            vss_net=self.neg_rail, logic=VOLTS, data_rate=self.data_rate, tvs=self.tvs, r=self.r, c=self.c, r_case=self.r_case,
            inputs=self.inputs, input_type=self.input_type, electrodes=self.electrodes, electrode_type=self.electrode_type,
            en="bus", vdd_caps=self.vdd_caps, vss_caps=self.vss_caps, ref_u=self.ref_u + 1, ref_d=self.ref_d, ref_r=self.ref_r,
            ref_c=self.ref_c)

    def make_buffer(self, mux: InputMux) -> OctalBuffer:
        one, two = ([f"{mux.address_bus(i)}_{pin}" for pin in ("A0", "A1", "EN")] for i in (0, 1))
        return OctalBuffer(
            part=self.buffer_part, signals=[*one, "-", *two, "-"], in_bus=self.control, in_type=self.control_type, vin=self.logic,
            out_bus=f"{self.control}_SHIFTED", vcc=VOLTS, vcc_net=self.pos_net, pull=self.pull, r_case=self.r_case,
            caps=self.vcc_caps, ref_u=self.ref_u, ref_r=self.ref_r + 16,
            ref_c=self.ref_c + 16 + 2 * (len(self.vdd_caps) + len(self.vss_caps)))

    def make_filters(self, mux: InputMux) -> tuple[BoardFilter, BoardFilter]:
        """Seen from the filter, the negative rail is a positive one: its parts have no polarity."""
        c = self.ref_c + 16 + 2 * (len(self.vdd_caps) + len(self.vss_caps)) + len(self.vcc_caps)
        refs: dict[str, Any] = {"ref_r": self.ref_r + 16 + (0 if self.pull == "none" else 6), "ref_c": c, "ref_l": self.ref_l, "ref_fb": self.ref_fb}

        def make(net: str, out: str, behind: list[str], refs: dict[str, Any]) -> BoardFilter:
            return BoardFilter(stages=self.stages, vin=VOLTS, iout=AMPS, freq=FREQ, atten=ATTEN, freq2=FREQ2, atten2=ATTEN2,
                               min_damping=MIN_DAMPING, vin_net=net, vout_net=out, behind=behind, **refs)
        pos = make(self.pos_net, self.pos_rail, 2 * self.vdd_caps, refs)
        if any(p.esr is not None for s in pos.chain for p in (*s.caps, *s.cd)):
            raise DesignError(["stages: use ceramics only. A polarized capacitor would be the wrong way round on the negative rail."])
        neg = make(self.neg_net, self.neg_rail, 2 * self.vss_caps, pos.next_refs())
        return pos, neg

    # -- names
    def channels(self) -> range:
        return range(self.first_channel, self.first_channel + 4)

    def input_members(self) -> tuple[str, list[str]]:
        """The bus alias of the inputs, and what it stands for."""
        return f"CHANNELS_{self.first_channel}_{self.first_channel + 3}", [f"CH{n}_[1..4]" for n in self.channels()]

    def control_members(self) -> tuple[str, list[str]]:
        one, two = (self.mux.address_bus(i) for i in (0, 1))
        return f"{one}_{two.removeprefix('MUX')}", [n for n in self.buffer.nets if n]

    def aliases(self) -> dict[str, list[str]]:
        return {} if self.long_labels else dict((self.input_members(), self.control_members()))

    def input_bus(self) -> str:
        alias, members = self.input_members()
        return group(self.inputs, "" if self.long_labels else alias, members)

    def control_bus(self) -> str:
        alias, members = self.control_members()
        return group(self.control, "" if self.long_labels else alias, members)

    def output_bus(self) -> str:
        return group(self.electrodes, "", [f"P[{self.first_channel}..{self.first_channel + 3}]"])

    def shifted(self, signal: str) -> str:
        """The net of a control line behind the buffer."""
        return f"U{self.ref_u}_{signal}_2V5"

    def summary(self) -> str:
        first, last, mux = self.first_channel, self.first_channel + 3, self.mux
        muxes = [mux.address_bus(i) for i in (0, 1)]
        lines = [f"2 x {self.mux_part} (U{self.ref_u + 1}, U{self.ref_u + 2}) and {self.buffer_part} (U{self.ref_u}): 16 inputs to "
                 f"P{first} to P{last} of bus {self.electrodes}",
                 f"  Inputs: {self.input_bus()}, low pass at {mux.cutoff / 1e3:.3g} kHz",
                 f"  Outputs: {self.output_bus()}",
                 f"  Control: {self.control_bus()}, {self.logic:g} V, shifted to 2.5 V. {muxes[0]} is for channels {first} "
                 f"and {first + 1}, {muxes[1]} for {first + 2} and {last}",
                 "  Address: A1 A0 = 00 to 11 select input 1 to 4. EN high to run"
                 + ("; off until the source drives it" if self.pull != "none" else ""),
                 f"  Speed: switch right after DRDY and use the 4th sample: {mux.data_rate / 16:g} samples/s per input at "
                 f"{mux.data_rate} SPS. {mux.residue * 1e6:.2g} uV left from the switching"]
        for f in self.filters:
            lines.append(f"  Filter {f.in_rail} to {f.out_rail}: " + "; ".join(f.notes))
        lines.append(f"  Supplies: +2.5 V on {self.pos_net}, -2.5 V on {self.neg_net}. The buffer runs from {self.pos_net}, in front of the filter")
        lines += [f"  Bus alias {name}: {' '.join(members)}" for name, members in self.aliases().items()]
        return "\n".join(lines + [f"  WARNING: {w}" for w in self.warnings])

    # -- drawing
    def library_symbol(self) -> Node | None:
        return gigalib_symbol(self.buffer.chip.symbol)

    def draw(self, sheet: Sheet) -> None:
        sheet.parts.add(self.mux.chip.symbol)
        sheet.local |= {self.pos_rail, self.neg_rail}
        drawing.draw(self, sheet)

    def seed(self, project: str) -> str:
        return f"{self.KEY}/{project}/U{self.ref_u}"

    def paper(self, sheet: Sheet) -> str:
        return smallest_paper(sheet)


if __name__ == "__main__":
    main(SplitMux)
