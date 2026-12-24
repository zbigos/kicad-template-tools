#!/usr/bin/env python3
"""Generate an ADS1299 EEG front end as a KiCad 10 schematic: supplies, reference, inputs as a bus,
bias drive, clock and interface.

    python3 ads1299_gen.py                                         # 8 channels, both inputs of each, 5 V
    python3 ads1299_gen.py --clock external --bus ADS_B            # clock and START from another board
    python3 ads1299_gen.py --avdd 2.5 --avdd-net +2V5 --avss -2.5 --avss-net=-2V5 --n-pins ref

or, as a library:

    from ads1299_gen import Ads1299
    Ads1299(channels=4, part="ADS1299-4PAG").write("eeg.kicad_sch")

All parts are gigalib part numbers. Input filters, ESD protection, supply rails, the external
reference and an oscillator are other blocks. Invalid designs raise DesignError listing every problem found.

Limits: TI ADS1299 datasheet SBAS499C (January 2017), section 7.3.
"""
import math
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[3] / "common")]
import ads1299_analog as analog  # noqa: E402
import ads1299_digital as digital  # noqa: E402
from kicad_blocks import (PORTS, Block, DesignError, Node, Sheet, any_part, cap, gigalib_symbol, main,  # noqa: E402
                          resistor, smallest_paper)
from kicad_blocks.signals import group  # noqa: E402

AVDD_AVSS = (4.75, 5.25)        # V, analog supply across AVDD and AVSS
AVSS_DGND = (-3.0, 0.0)         # V
DVDD = (1.8, 3.6)               # V
AVDD_DVDD = (-2.1, 3.6)         # V
N_PINS = {"bus": "P and N in the bus", "ref": "N pins tied to REF", "avdd": "N pins on AVDD, reference on SRB1"}
CHANNELS = {"ADS1299IPAG": 8, "ADS1299IPAGR": 8, "ADS1299-6PAG": 6, "ADS1299-6PAGR": 6,
            "ADS1299-4PAG": 4, "ADS1299-4PAGR": 4}

U1, U10 = "GRM155R61C105KA12D", "GRM188R61E106KA73D"                   # 1 uF, 10 uF
N100, U100 = "GRM155R71C104KA88D", "GRM31CR61A107MEA8L"                # 100 nF, 100 uF


@dataclass
class Ads1299(Block):
    PART, KEY, WHAT = "ADS1299", "ads1299", "front end"

    part: str = "ADS1299IPAG"
    channels: int | None = None     # electrodes in use; all of the part's by default
    n_pins: str = "bus"             # INxN: "bus" (in the input bus), "ref" (tied together, to the bus's REF)
    #                                 or "avdd" (tied to AVDD, the reference electrode is on SRB1)
    clock: str = "internal"         # "internal", "external" (CLK is an input) or "output" (CLK drives others)
    reference: str = "internal"     # "internal" or "external" (VREFP is a rail from another block)
    avdd: float = 5.0
    avdd_net: str = "+5VA"
    avss: float = 0.0
    avss_net: str = "GND"
    dvdd: float = 3.3
    dvdd_net: str = "+3V3"
    vref: float = 4.5               # external reference only
    vref_net: str = "VREF4V5"
    electrodes: str = "EEG"         # EEG1..EEG8 (or EEG1_P, EEG1_N), EEG_REF, EEG_BIAS
    electrode_type: str = "global"  # "local", "hierarchical" or "global"
    input_buses: int = 1            # the channels leave as this many buses of equal size
    bus: str = "ADS"                # SPI bus; give each chip its own
    bus_type: str = "local"
    control_bus: str = "ADS_CTL"    # START, RESET_N, PWDN_N; share it between chips that sample together
    clk_net: str = "ADS_CLK"
    control_type: str = "global"    # the control bus, CLK and the GPIO bus
    bus_aliases: bool = False       # short labels for the SPI and control buses: ADS{ADS1299}, ADS_CTL{ADS1299_CTL}
    gpio_bus: str = ""              # label to bring GPIO1..4 out as; without it they are pulled down
    no_bias: bool = False           # leave out the bias drive
    shared_analog: bool = False     # REF and the BIAS pins leave as labels of control_type, without bias parts
    r_bias: str = "4.99k"           # in series with the bias electrode
    r_fb: str = "1M"
    c_fb: str = "GRM1555C1H152JA01D"    # 1.5 nF C0G
    avdd_caps: list[str] = field(default_factory=lambda: [U10] + [N100] * 6)   # one per supply pin
    avss_caps: list[str] = field(default_factory=lambda: [U10] + [N100] * 6)   # bipolar supply only
    dvdd_caps: list[str] = field(default_factory=lambda: [U10] + [N100] * 2)
    vref_caps: list[str] = field(default_factory=lambda: [U10, N100])
    vcap1: str = U100
    vcap2: str = U1
    vcap3: list[str] = field(default_factory=lambda: [U1, N100])
    vcap4: str = U1
    ref_u: int = 1
    ref_r: int = 1
    ref_c: int = 1
    ref_pwr: int = 1
    strict: bool = False            # treat warnings as errors

    def __post_init__(self) -> None:
        self.next_refs = (0, 0)     # first free R and C after the analog unit
        self.right, self.x2 = 0.0, 0.0  # reach of the analog unit, centre of the digital one
        self.errors: list[str] = []
        self.warnings: list[str] = []
        if self.part not in CHANNELS:
            raise DesignError([f"part={self.part!r}: use {', '.join(CHANNELS)}."])
        self.size = CHANNELS[self.part]
        self.used = self.size if self.channels is None else self.channels
        self.chip = any_part(self.part, "adc")
        self.check_options()
        self.check_supplies()
        self.r_drive = resistor(self.r_bias, "0402")
        self.r_feedback = resistor(self.r_fb, "0402")
        self.r_pull = resistor("10k", "0402")
        self.c_feedback = cap(self.c_fb)
        self.c_avdd = [cap(c) for c in self.avdd_caps]
        self.c_avss = [cap(c) for c in self.avss_caps] if self.bipolar else []
        self.c_dvdd = [cap(c) for c in self.dvdd_caps]
        self.c_vref = [cap(c) for c in self.vref_caps]
        self.c_vcap = [[cap(self.vcap1)], [cap(self.vcap2)], [cap(c) for c in self.vcap3], [cap(self.vcap4)]]
        self.check_parts()
        if self.strict:
            self.errors += self.warnings
        if self.errors:
            raise DesignError(self.errors)

    @property
    def bipolar(self) -> bool:
        return self.avss < 0

    def check_options(self) -> None:
        if not 1 <= self.used <= self.size:
            self.errors.append(f"channels={self.used}: {self.part} has 1 to {self.size}.")
        for option, value, allowed in (("n_pins", self.n_pins, ("bus", "ref", "avdd")),
                                       ("clock", self.clock, ("internal", "external", "output")),
                                       ("reference", self.reference, ("internal", "external")),
                                       ("electrode_type", self.electrode_type, tuple(PORTS)),
                                       ("bus_type", self.bus_type, tuple(PORTS)),
                                       ("control_type", self.control_type, tuple(PORTS))):
            if value not in allowed:
                self.errors.append(f"{option}={value!r}: use {', '.join(allowed)}.")
        if self.input_buses < 1 or self.used % self.input_buses:
            self.errors.append(f"input_buses={self.input_buses}: {self.used} channels don't divide into that.")
        elif self.input_buses > 1 and self.n_pins != "bus" and not self.shared_analog:
            self.errors.append("input_buses: REF can't be in several buses. Bring it out on its own with shared_analog.")
        if self.shared_analog and self.no_bias:
            self.errors.append("shared_analog brings the BIAS pins out, no_bias leaves them open: use one of them.")
        for name in (self.electrodes, self.bus, self.control_bus, self.clk_net, self.gpio_bus or "GPIO"):
            if not re.fullmatch(r"[A-Za-z_]\w*", name):
                self.errors.append(f"{name!r}: use letters, digits and underscores only.")

    def check_supplies(self) -> None:
        for what, volts, (low, high) in (("AVDD - AVSS", self.avdd - self.avss, AVDD_AVSS),
                                         ("AVSS", self.avss, AVSS_DGND), ("DVDD", self.dvdd, DVDD),
                                         ("AVDD - DVDD", self.avdd - self.dvdd, AVDD_DVDD)):
            if not low - 1e-9 <= volts <= high + 1e-9:
                self.errors.append(f"{what} is {volts:g} V; it must be {low:g} to {high:g} V.")
        if self.bipolar == (self.avss_net == "GND"):
            self.errors.append(f"avss={self.avss:g} V does not fit avss_net={self.avss_net!r}: "
                               "GND is 0 V, a negative AVSS needs its own net.")
        if self.reference == "external" and not 0 < self.vref <= self.avdd - self.avss:
            self.errors.append(f"vref={self.vref:g} V must be above 0 and at most AVDD - AVSS.")

    def check_parts(self) -> None:
        analog_span = self.avdd - self.avss
        for caps, volts in ((self.c_avdd, self.avdd), (self.c_avss, -self.avss), (self.c_dvdd, self.dvdd),
                            (self.c_vref, analog_span), *((c, analog_span) for c in self.c_vcap),
                            ([self.c_feedback], analog_span)):
            for c in dict.fromkeys(caps):
                if c.volts < 1.1 * volts:
                    self.errors.append(f"Cap {c}: rated {c.volts:g} V but sees {volts:g} V.")
        for name, caps, need in (("vref_caps", self.c_vref, 10e-6), ("vcap1", self.c_vcap[0], 100e-6),
                                 ("vcap2", self.c_vcap[1], 1e-6), ("vcap3", self.c_vcap[2], 1.1e-6),
                                 ("vcap4", self.c_vcap[3], 1e-6), ("avdd_caps", self.c_avdd, 10e-6),
                                 ("dvdd_caps", self.c_dvdd, 10e-6)):
            if sum(c.farads for c in caps) < 0.99 * need:
                self.errors.append(f"{name}: the datasheet asks for {need * 1e6:g} uF or more.")

    # -- result
    def bus_channels(self, i: int) -> range:
        size = self.used // self.input_buses
        return range(1 + size * i, 1 + size * (i + 1))

    def bus_members(self, i: int = 0) -> str:
        first, last = self.bus_channels(i)[0], self.bus_channels(i)[-1]
        n = f"[{first}..{last}]" if last > first else f"{first}"
        others = [f"N{n}"] if self.n_pins == "bus" else [] if self.shared_analog else ["REF"]
        return group(self.electrodes, "", [f"P{n}", *others])

    def aliases(self) -> dict[str, list[str]]:
        return {"ADS1299": list(digital.SIGNALS), "ADS1299_CTL": list(digital.CONTROLS)} if self.bus_aliases else {}

    def spi_bus(self) -> str:
        return group(self.bus, "ADS1299" if self.bus_aliases else "", list(digital.SIGNALS))

    def shared_bus(self) -> str:
        return group(self.control_bus, "ADS1299_CTL" if self.bus_aliases else "", list(digital.CONTROLS))

    def settings(self) -> list[str]:
        """What software has to set for this wiring to work."""
        out = []
        if self.reference == "internal":
            out.append("CONFIG3.PD_REFBUF = 1 (internal reference on)")
        if self.n_pins == "avdd":
            out.append("MISC1.SRB1 = 1 (all negative inputs to the reference electrode)")
        if self.shared_analog:
            out.append("CONFIG3.PD_BIAS = 1 only on the chip whose BIASOUT is used")
        elif not self.no_bias:
            out.append("CONFIG3.PD_BIAS = 1 and BIASREF_INT = 1 (bias drive on)")
        if self.clock == "output":
            out.append("CONFIG1.CLK_EN = 1 (clock out on CLK)")
        if self.used < self.size:
            out.append(f"CHnSET.PD = 1 for channels {self.used + 1} to {self.size}")
        return out

    def summary(self) -> str:
        clocks = {"internal": "internal oscillator", "external": f"clock in on {self.clk_net}",
                  "output": f"internal oscillator, driving {self.clk_net}"}
        lines = [f"{self.part}, U{self.ref_u}: {self.used} of {self.size} channels, {N_PINS[self.n_pins]}",
                 f"  Supplies: AVDD {self.avdd:g} V ({self.avdd_net}), AVSS {self.avss:g} V ({self.avss_net}), "
                 f"DVDD {self.dvdd:g} V ({self.dvdd_net})",
                 f"  Reference: {self.reference}. Clock: {clocks[self.clock]}. START on {self.control_bus}.START",
                 f"  Inputs: bus {', '.join(self.bus_members(i) for i in range(self.input_buses))}, no filter",
                 f"  SPI bus {self.bus} ({self.bus_type}): CS_N, SCLK, DIN, DOUT, DRDY_N",
                 "  Software: " + "; ".join(self.settings()),
                 "  Not included: input filters, ESD protection, supply rails, patient isolation"]
        lines += [f"  Bus alias {name}: {' '.join(members)}" for name, members in self.aliases().items()]
        return "\n".join(lines + [f"  WARNING: {w}" for w in self.warnings])

    # -- drawing
    def library_symbol(self) -> Node | None:
        return gigalib_symbol(self.chip.symbol)

    def draw(self, sheet: Sheet) -> None:
        analog.draw(self, sheet)
        digital.draw(self, sheet)

    def free_refs(self) -> tuple[int, int]:
        """The first free R and C behind this chip. For drawings that put its two halves on sheets of their own."""
        analog.draw(self, Sheet("", "", "", 1))         # the digital half goes on where this one ends
        r, c = self.next_refs
        return r + (1 if self.gpio_bus else 5), c + len(self.c_dvdd)

    def seed(self, project: str) -> str:
        return f"{self.KEY}/{project}/U{self.ref_u}"

    def paper(self, sheet: Sheet) -> str:
        return smallest_paper(sheet)


if __name__ == "__main__":
    main(Ads1299)
