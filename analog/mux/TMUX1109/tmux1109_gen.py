#!/usr/bin/env python3
"""Generate a 4:1 input multiplexer for the P inputs of an ADS1299 as a KiCad 10 schematic: TI TMUX1109, with a
TVS diode, a series resistor and a capacitor at every input.

    python3 tmux1109_gen.py                                        # four chips: 32 inputs to 8 channels, 5 V
    python3 tmux1109_gen.py --channels 2 --first-channel 5         # one chip for channels 5 and 6
    python3 tmux1109_gen.py --vdd 2.5 --vdd-net +2V5 --vss -2.5 --vss-net=-2V5 --logic 1.8

or, as a library:

    from tmux1109_gen import InputMux
    InputMux(channels=4, r="2.2k").write("mux.kicad_sch")

Each chip serves two channels, which share its address. The chips are independent of each other, unless
shared_address is set. Invalid designs raise DesignError listing every problem found.

Limits: TI TMUX1109 datasheet SCDS406A (February 2024), sections 5.3 to 5.7, and ADS1299 datasheet SBAS499C (January
2017), sections 7.1, 7.5 and 9.4.
"""
import math
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[3] / "common")]
import tmux1109_drawing as drawing  # noqa: E402
from kicad_blocks import (PORTS, Block, DesignError, Node, Part, Sheet, any_part, cap, gigalib_symbol, main,  # noqa: E402
                          resistor, smallest_paper)
from kicad_blocks.parts import gigalib  # noqa: E402
from kicad_blocks.signals import group  # noqa: E402

SPAN = (4.75, 5.25)             # V, VDD - VSS. The mux works from 1.08 to 5.5 V, the ADS1299 on the same rails does not
VSS = (-2.75, 0.0)              # V, TMUX1109
VIH = {"single": (1.49, 5.5), "dual": (1.2, 2.75)}      # V, at VDD = 5 V and at +/-2.5 V
C_MUX, C_ADC = 38e-12, 20e-12   # F, typical: a closed switch, an ADS1299 input
I_MAX = 10e-3                   # A, ADS1299, continuous into an input
V_OVER = 0.3                    # V beyond the rails, ADS1299 absolute maximum
RATES = (250, 500, 1000, 2000, 4000, 8000, 16000)       # samples/s of the ADS1299
SETTLED = 1e-6                  # V, target of the settling check

U1, N100 = "GRM155R61C105KA12D", "GRM155R71C104KA88D"


@dataclass
class InputMux(Block):
    PART, KEY, WHAT = "TMUX1109", "tmux1109", "input mux"

    part: str = "TMUX1109RSVR"
    channels: int = 8               # ADS1299 channels to feed, two for each chip
    first_channel: int = 1
    vdd: float = 5.0                # the ADS1299's AVDD
    vdd_net: str = "+5VA"
    vss: float = 0.0                # the ADS1299's AVSS
    vss_net: str = "GND"
    logic: float = 3.3              # high level on the control bus
    data_rate: int = 16000          # of the ADS1299, for the settling check
    tvs: str = "PESD5V0V1BL"        # at every input, or "none"
    r: str = "1k"
    c: str = "GRM1555C1H472JE01D"   # 4.7 nF C0G
    r_case: str = "0402"
    inputs: str = "EEG_IN"          # EEG_IN.CH1_1 to EEG_IN.CH8_4
    input_type: str = "global"      # "local", "hierarchical" or "global"
    electrodes: str = "EEG"         # output bus, the input bus of the ADS1299 template
    electrode_type: str = "global"
    control_bus: str = "MUX"        # A0 and A1: MUX1 for the first chip, MUX2 for the second and so on
    shared_address: bool = False    # one bus, MUX, for all chips
    control_type: str = "global"
    en: str = "supply"              # "supply" (EN tied to VDD, always on) or "bus" (EN in the control buses)
    vdd_caps: list[str] = field(default_factory=lambda: [U1, N100])     # for each chip
    vss_caps: list[str] = field(default_factory=lambda: [U1, N100])     # for each chip, bipolar supply only
    ref_u: int = 1
    ref_d: int = 1
    ref_r: int = 1
    ref_c: int = 1
    ref_pwr: int = 1
    strict: bool = False            # treat warnings as errors

    def __post_init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.chip = any_part(self.part, "analog_mux")
        self.diode = self.find_tvs()
        self.r_in = resistor(self.r, self.r_case)
        self.c_in = cap(self.c)
        self.c_vdd = [cap(c) for c in self.vdd_caps]
        self.c_vss = [cap(c) for c in self.vss_caps] if self.bipolar else []
        self.check_options()
        self.check_supplies()
        self.check_parts()
        self.check_settling()
        if self.strict:
            self.errors += self.warnings
        if self.errors:
            raise DesignError(self.errors)

    # -- numbers
    @property
    def bipolar(self) -> bool:
        return self.vss < 0

    @property
    def chips(self) -> int:
        return self.channels // 2

    @property
    def tau(self) -> float:
        return self.r_in.ohms * (self.c_in.farads + C_MUX + C_ADC)

    @property
    def cutoff(self) -> float:
        return 1 / (2 * math.pi * self.r_in.ohms * self.c_in.farads)

    @property
    def residue(self) -> float:
        """What is left one ADS1299 sample after switching between inputs at opposite rails. The capacitor of the new
        input shares its charge with the switch and the ADS1299 input, then recovers through R."""
        load = C_MUX + C_ADC
        return (self.vdd - self.vss) * load / (load + self.c_in.farads) * math.exp(-1 / self.data_rate / self.tau)

    @property
    def beyond(self) -> float:
        """Volts beyond a rail that R holds to the ADS1299's 10 mA."""
        return V_OVER + I_MAX * self.r_in.ohms

    # -- checks
    def find_tvs(self) -> Part | None:
        if self.tvs == "none":
            return None
        found = gigalib().db.get(self.tvs)
        return any_part(self.tvs, "tvs" if found and found["category"] == "tvs" else "esd")

    def check_options(self) -> None:
        last = self.first_channel + self.channels - 1
        if self.channels % 2 or self.channels < 2 or self.first_channel < 1 or last > 8:
            self.errors.append(f"channels={self.channels} from {self.first_channel}: use 2, 4, 6 or 8 (two for each chip), "
                               "within channels 1 to 8.")
        if self.en not in ("supply", "bus"):
            self.errors.append(f"en={self.en!r}: use supply, bus.")
        if self.data_rate not in RATES:
            self.errors.append(f"data_rate={self.data_rate}: use {', '.join(map(str, RATES))}.")
        for option, kind in (("input_type", self.input_type), ("electrode_type", self.electrode_type),
                             ("control_type", self.control_type)):
            if kind not in PORTS:
                self.errors.append(f"{option}={kind!r}: use {', '.join(PORTS)}.")
        buses = [self.inputs, self.electrodes, *dict.fromkeys(self.address_bus(i) for i in range(self.chips))]
        for name in buses:
            if not re.fullmatch(r"[A-Za-z_]\w*", name):
                self.errors.append(f"{name!r}: use letters, digits and underscores only.")
        if len(set(buses)) < len(buses):
            self.errors.append("inputs, electrodes and the control buses need different names.")

    def check_supplies(self) -> None:
        span = self.vdd - self.vss
        for what, volts, (low, high) in (("VDD - VSS", span, SPAN), ("VSS", self.vss, VSS)):
            if not low - 1e-9 <= volts <= high + 1e-9:
                self.errors.append(f"{what} is {volts:g} V; it must be {low:g} to {high:g} V.")
        if self.bipolar == (self.vss_net == "GND"):
            self.errors.append(f"vss={self.vss:g} V does not fit vss_net={self.vss_net!r}: "
                               "GND is 0 V, a negative VSS needs its own net.")
        if self.vdd_net in ("GND", self.vss_net):
            self.errors.append(f"vdd_net={self.vdd_net!r} would short VDD.")
        low, high = VIH["dual" if self.bipolar else "single"]
        if not low <= self.logic <= high:
            self.errors.append(f"logic={self.logic:g} V: the control buses need a high level of {low:g} to {high:g} V with "
                               f"VDD={self.vdd:g} V and VSS={self.vss:g} V.")

    def check_parts(self) -> None:
        worst = max(self.vdd, -self.vss)
        for caps, volts in ((self.c_vdd, self.vdd), (self.c_vss, -self.vss), ([self.c_in], worst)):
            for c in dict.fromkeys(caps):
                if c.volts < 1.1 * volts:
                    self.errors.append(f"Cap {c}: rated {c.volts:g} V but sees {volts:g} V.")
        for name, bank in (("vdd_caps", self.c_vdd), ("vss_caps", self.c_vss)):
            if (name == "vdd_caps" or self.bipolar) and sum(c.farads for c in bank) < 0.99e-7:
                self.errors.append(f"{name}: the datasheet asks for 0.1 to 10 uF.")
        if self.c_in.fields["Dielectric"] != "C0G":
            self.errors.append(f"c={self.c_in}: use a C0G part. Others change with voltage and distort the signal.")
        if not self.diode:
            self.warnings.append("No TVS diodes: the inputs have only the 2 kV HBM protection of the mux.")
            return
        standoff = float(self.diode.fields["Vrwm"].split()[0])
        if len(self.diode.fields["Pinout"].split()) != 2:
            self.errors.append(f"tvs={self.diode}: use a part with two pins.")
        if self.diode.fields["Direction"] != "bidirectional":
            self.errors.append(f"tvs={self.diode}: use a bidirectional part; a unidirectional one conducts below ground.")
        if standoff < worst:
            self.errors.append(f"tvs={self.diode}: standoff {standoff:g} V is below the supply of {worst:g} V.")

    def check_settling(self) -> None:
        if self.data_rate in RATES and self.residue > SETTLED:
            self.warnings.append(f"After switching, up to {self.residue * 1e6:.3g} uV is left when the first sample starts "
                                 f"({1e6 / self.data_rate:.4g} us at {self.data_rate} SPS). Use a smaller R or a lower data rate, "
                                 "or drop more samples.")

    # -- result
    def output_channels(self, chip: int) -> tuple[int, int]:
        n = self.first_channel + 2 * chip
        return n, n + 1

    def address_bus(self, chip: int) -> str:
        """Numbered by channel: MUX3 is for channels 5 and 6, also in a block that starts there."""
        return self.control_bus if self.shared_address else f"{self.control_bus}{(self.first_channel - 1) // 2 + chip + 1}"

    def input_bus(self, chip: int) -> str:
        return group(self.inputs, "", [f"CH{n}_[1..4]" for n in self.output_channels(chip)])

    def addresses(self) -> str:
        """Which bus is for which chip."""
        if self.shared_address:
            return f"{self.control_bus} for all chips"
        return ", ".join(f"{self.address_bus(i)} for channels {a} and {b}"
                         for i in range(self.chips) for a, b in [self.output_channels(i)])

    def summary(self) -> str:
        last = self.first_channel + self.channels - 1
        lines = [f"{self.chips} x {self.part}, U{self.ref_u} up: {4 * self.channels} inputs to P{self.first_channel} to "
                 f"P{last} of bus {self.electrodes}",
                 f"  Supplies: VDD {self.vdd:g} V ({self.vdd_net}), VSS {self.vss:g} V ({self.vss_net})",
                 f"  Inputs: {self.inputs}.CH{self.first_channel}_1 to {self.inputs}.CH{last}_4, each with "
                 f"{f'{self.diode.mpn}, ' if self.diode else ''}{self.r} and {self.c_in.fields['Capacitance']}: "
                 f"low pass at {self.cutoff / 1e3:.3g} kHz",
                 f"  Address: {self.addresses()}. A1 A0 = 00 to 11 select input 1 to 4. "
                 + ("EN high to run" if self.en == "bus" else "EN is tied to VDD"),
                 f"  Speed: switch right after DRDY and use the 4th sample: {self.data_rate / 16:g} samples/s per input at "
                 f"{self.data_rate} SPS. {self.residue * 1e6:.2g} uV left from the switching",
                 f"  Overvoltage: {self.r} keeps the ADS1299 input within 10 mA up to {self.beyond:.3g} V beyond its rails",
                 f"  ADS1299 template: --n-pins ref --electrodes {self.electrodes}. The reference electrode needs its own "
                 "filter and TVS"]
        return "\n".join(lines + [f"  WARNING: {w}" for w in self.warnings])

    def library_symbol(self) -> Node | None:
        return gigalib_symbol(self.chip.symbol)

    def draw(self, sheet: Sheet) -> None:
        drawing.draw(self, sheet)

    def seed(self, project: str) -> str:
        return f"{self.KEY}/{project}/U{self.ref_u}"

    def paper(self, sheet: Sheet) -> str:
        return smallest_paper(sheet)


if __name__ == "__main__":
    main(InputMux)
