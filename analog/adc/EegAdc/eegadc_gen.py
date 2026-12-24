#!/usr/bin/env python3
"""Generate one ADS1299 with 32 multiplexed inputs on split rails as KiCad 10 schematics: a top sheet and four sheets
below it, all A4. Two are mux boards for four channels each, one has the analog half of the ADS1299 with filters for
AVDD and AVSS, one the digital half with a filter for DVDD. It needs no options.

    python3 eegadc_gen.py                                       # eegadc_adc.kicad_sch and its four sheets
    python3 eegadc_gen.py -o adc.kicad_sch --ref-u 10

or, as a library:

    from eegadc_gen import EegAdc
    EegAdc().write("adc.kicad_sch")

What several ADS1299 share leaves the top sheet as hierarchical labels, without parts: clock, START, RESET and PWDN,
reference electrode, bias drive. The parts are those of three other templates: ADS1299, SplitMux and the supply filter.
They do the checks and hold the limits. Invalid designs raise DesignError listing every problem found.
"""
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, TypeVar

HERE = Path(__file__).resolve()
ROOT = HERE.parents[3]
sys.path[:0] = [str(ROOT / p) for p in ("common", "analog/adc/ADS1299", "analog/mux/SplitMux", "analog/mux/TMUX1109",
                                        "logic/buffer/SN74LVC244A", "power/filter/passive")]
from ads1299_gen import N100, U10, Ads1299  # noqa: E402
from board_filter import BoardFilter  # noqa: E402
from eegadc_sheets import Analog, Digital, draw_top  # noqa: E402
from kicad_blocks import Block, DesignError, Node, Sheet, main, smallest_paper  # noqa: E402
from splitmux_gen import AMPS, ATTEN, ATTEN2, FREQ, FREQ2, MIN_DAMPING, STAGE, U1, VOLTS, SplitMux  # noqa: E402

T = TypeVar("T")


@dataclass
class EegAdc(Block):
    PART, KEY, WHAT = "ADS1299 and TMUX1109", "eegadc", "adc with multiplexed inputs"

    pos_net: str = "+2V5"
    neg_net: str = "-2V5"
    dvdd: float = 3.3               # also the high level of the control lines of the muxes
    dvdd_net: str = "+3V3"
    inputs: str = "EEG_IN"          # EEG_IN.CH1_1 to EEG_IN.CH8_4
    electrodes: str = "EEG"         # between the muxes and the ADS1299; prefix of REF and the BIAS pins
    control: str = "CTRL_3V3"       # of the muxes, CTRL_3V3.MUX1_A0 and so on
    bus: str = "ADS"                # SPI
    control_bus: str = "ADS_CTL"    # START, RESET_N, PWDN_N
    clk_net: str = "ADS_CLK"
    long_labels: bool = False       # write the members out in the bus labels instead of using aliases
    data_rate: int = 16000          # for the settling check of the muxes
    tvs: str = "PESD5V0V1BL"        # at every input, or "none"
    r: str = "1k"
    c: str = "GRM1555C1H472JE01D"   # 4.7 nF C0G
    pull: str = "10k"               # from every control line of the muxes to GND
    stages: list[str] = field(default_factory=lambda: [STAGE, STAGE])           # of all seven filters
    vdd_caps: list[str] = field(default_factory=lambda: [U1, N100])             # at each mux
    vss_caps: list[str] = field(default_factory=lambda: [U1, N100])
    avdd_caps: list[str] = field(default_factory=lambda: [U10] + [N100] * 6)    # at the ADS1299
    avss_caps: list[str] = field(default_factory=lambda: [U10] + [N100] * 6)
    dvdd_caps: list[str] = field(default_factory=lambda: [U10] + [N100] * 2)
    ref_u: int = 1                  # the ADS1299, then the parts of the muxes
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
        self.stem = f"{self.KEY}_adc"
        for name in (self.inputs, self.electrodes, self.control, self.bus, self.control_bus, self.clk_net):
            if not re.fullmatch(r"[A-Za-z_]\w*", name):
                self.errors.append(f"{name!r}: use letters, digits and underscores only.")
        names = [self.inputs, self.electrodes, self.control, self.bus, self.control_bus, self.clk_net]
        if len(set(names)) < len(names):
            self.errors.append("inputs, electrodes, control, bus, control_bus and clk_net need six different names.")
        adc = self.attempt(self.make_adc)
        rails = self.attempt(lambda: self.make_filters(adc)) if adc else None
        muxes = self.attempt(lambda: self.make_muxes(rails[-1])) if rails else None
        if self.errors or not (adc and rails and muxes):
            raise DesignError(list(dict.fromkeys(self.errors)))
        self.adc, self.filters, self.muxes = adc, rails, muxes
        self.warnings = list(dict.fromkeys([*adc.warnings, *(w for f in rails for w in f.warnings), *(w for m in muxes for w in m.warnings)]))
        if self.strict and self.warnings:
            raise DesignError(self.warnings)
        self.analog = Analog(adc, rails[:2], self.ref_pwr + 100)
        self.digital = Digital(adc, rails[2], self.ref_pwr + 200)

    def attempt(self, make: Callable[[], T]) -> T | None:
        """The part, or None and its problems in self.errors."""
        try:
            return make()
        except DesignError as e:
            self.errors += e.problems
            return None

    # -- the parts, as the other templates make them
    def make_adc(self) -> Ads1299:
        return Ads1299(
            n_pins="ref", clock="external", shared_analog=True, input_buses=2, bus_aliases=not self.long_labels, avdd=VOLTS, avdd_net=f"{self.pos_net}_ADC", avss=-VOLTS,
            avss_net=f"{self.neg_net}_ADC", dvdd=self.dvdd, dvdd_net=f"{self.dvdd_net}_ADC", electrodes=self.electrodes,
            electrode_type="hierarchical", bus=self.bus, bus_type="hierarchical", control_bus=self.control_bus, clk_net=self.clk_net,
            control_type="hierarchical", avdd_caps=self.avdd_caps, avss_caps=self.avss_caps, dvdd_caps=self.dvdd_caps,
            ref_u=self.ref_u, ref_r=self.ref_r, ref_c=self.ref_c)

    def make_filters(self, adc: Ads1299) -> list[BoardFilter]:
        """For AVDD, AVSS and DVDD. Seen from its filter, the negative rail is a positive one: ceramics have no polarity."""
        r, c = adc.free_refs()
        refs: dict[str, Any] = {"ref_r": r, "ref_c": c, "ref_l": self.ref_l, "ref_fb": self.ref_fb}
        out: list[BoardFilter] = []
        for volts, net, rail, behind in ((VOLTS, self.pos_net, adc.avdd_net, self.avdd_caps), (VOLTS, self.neg_net, adc.avss_net, self.avss_caps),
                                         (self.dvdd, self.dvdd_net, adc.dvdd_net, self.dvdd_caps)):
            out.append(BoardFilter(stages=self.stages, vin=volts, iout=AMPS, freq=FREQ, atten=ATTEN, freq2=FREQ2, atten2=ATTEN2,
                                   min_damping=MIN_DAMPING, vin_net=net, vout_net=rail, behind=behind, **refs))
            refs = out[-1].next_refs()
        return out

    def make_muxes(self, last: BoardFilter) -> list[SplitMux]:
        refs, out = last.next_refs(), []
        for i in (0, 1):
            options: dict[str, Any] = {"input_type": "hierarchical", "electrode_type": "hierarchical", "control_type": "hierarchical", **refs}
            out.append(SplitMux(
                first_channel=1 + 4 * i, pos_net=self.pos_net, neg_net=self.neg_net, stages=self.stages, inputs=self.inputs,
                electrodes=self.electrodes, control=self.control, long_labels=self.long_labels, logic=self.dvdd, data_rate=self.data_rate, tvs=self.tvs, r=self.r, c=self.c,
                pull=self.pull, vdd_caps=self.vdd_caps, vss_caps=self.vss_caps, ref_u=self.ref_u + 1 + 3 * i, ref_d=self.ref_d + 16 * i,
                ref_pwr=self.ref_pwr + 300 + 100 * i, **options))
            refs = out[-1].filters[1].next_refs()
        return out

    # -- result
    def summary(self) -> str:
        lines = [f"{self.adc.part} (U{self.ref_u}) with 32 inputs through four TMUX1109, for +-2.5 V",
                 "  Sheets, all below the top one: " + ", ".join(name for name, _ in self.children(self.stem)),
                 f"  Inputs: {self.inputs}.CH1_1 to {self.inputs}.CH8_4. Each mux board has its own control bus, {self.control}",
                 f"  SPI bus: {self.adc.spi_bus()}",
                 f"  Shared by several chips, hierarchical labels without parts: {self.clk_net}, {self.adc.shared_bus()}, "
                 + ", ".join(f"{self.electrodes}_{pin}" for pin in ("REF", "BIASIN", "BIASINV", "BIASREF", "BIASOUT")),
                 "  Software: " + "; ".join(self.adc.settings())]
        for f in self.filters:
            lines.append(f"  Filter {f.in_rail} to {f.out_rail}: " + "; ".join(f.notes))
        lines += [f"  Bus alias {name}: {' '.join(members)}" for name, members in self.adc.aliases().items()]
        for m in self.muxes:
            lines += m.summary().split("\n  WARNING")[0].splitlines()
        return "\n".join(lines + [f"  WARNING: {w}" for w in self.warnings])

    # -- files
    def children(self, stem: str) -> list[tuple[str, Block]]:
        return [(f"{stem}_{name}.kicad_sch", block) for name, block in (
            ("mux_1_4", self.muxes[0]), ("mux_5_8", self.muxes[1]), ("analog", self.analog), ("digital", self.digital))]

    def files(self, stem: str, project: str) -> dict[str, str]:
        self.stem = stem
        top = self.schematic(project)               # drawing it gives the paths of the others
        return {f"{stem}.kicad_sch": top, **{name: block.schematic(project, path)
                                             for (name, block), path in zip(self.children(stem), self.paths)}}

    def library_symbol(self) -> Node | None:
        return None

    def draw(self, sheet: Sheet) -> None:
        self.paths = draw_top(self, sheet, [name for name, _ in self.children(self.stem)])

    def seed(self, project: str) -> str:
        return f"{self.KEY}/{project}/U{self.ref_u}"

    def paper(self, sheet: Sheet) -> str:
        return smallest_paper(sheet)


if __name__ == "__main__":
    main(EegAdc)
