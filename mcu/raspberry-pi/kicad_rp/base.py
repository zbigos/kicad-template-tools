"""Base class of the microcontrollers: what the RP2040 and the RP2350 family have in common."""
import re
from abc import abstractmethod
from collections import Counter
from dataclasses import dataclass, field

from kicad_blocks import PORTS, Block, Cap, DesignError, Node, Resistor, Sheet, cap, resistor, smallest_paper
from kicad_blocks.parts import Crystal, Oscillator
from kicad_blocks.signals import group

from . import clock, layout
from .chip import Chip, chip_symbol
from .gpio import read_uses

# Datasheets and hardware design guides of both families
CORE = 1.1              # V, nominal
C_PINS = 100e-9         # F, one per supply pin
R_USB = 27.0            # ohm
FLASH = ["SS", "SCLK", "SD[0..3]"]
C100N = "GRM155R71C104KA88D"


@dataclass
class Microcontroller(Block):
    VDD = 3.3                       # V. USB needs it, and the crystal circuit is tuned for it

    # GPIOs: 20=NET, 8-15=BUS (BUS0 to BUS7) or 16-19=BUS:A,B,C,D (BUS.A to BUS.D). The others are left open
    gpio: list[str] = field(default_factory=list)
    labels: list[str] = field(default_factory=list)     # name=type for some of them, e.g. JTAG=local
    # labels: "local", "hierarchical" or "global"
    label: str = "global"           # GPIOs, RUN, and SWD without header
    qspi_type: str = "local"        # the flash bus
    usb_type: str = "global"
    name: str = "RP"                # start of the nets RP_QSPI, RP_RUN, RP_SWCLK and RP_SWDIO
    usb_nets: list[str] = field(default_factory=lambda: ["USB_DP", "USB_DN"])
    vdd_net: str = "+3V3"
    core_net: str | None = None     # an external 1.1 V supply; the regulator on the chip when None
    run_tied: bool = False          # RUN straight to the supply instead of a pull-up and a net
    no_usb: bool = False
    no_swd_header: bool = False     # bring SWCLK and SWDIO out on labels instead
    no_netclasses: bool = False     # leave out the directives; the boxes stay
    # parts
    vdd_caps: list[str] = field(default_factory=list)       # default: 100 nF per pin
    clock: str = clock.RECOMMENDED  # a crystal, or an oscillator with a CMOS output
    xtal_caps: list[str] = field(default_factory=list)      # XIN, XOUT; default: from the crystal's load capacitance
    osc_cap: str = C100N            # at the supply of an oscillator
    r_xtal: str = "ERJ2RKF1001X"
    r_usb: str = "ERJ2RKF27R0X"
    r_run: str = "ERJ2RKF1002X"
    footprint: str | None = None
    swd_footprint: str = "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical"
    # first reference designators
    ref_u: int = 1
    ref_r: int = 1                  # RUN, crystal, USB D+, USB D-
    ref_c: int = 1                  # supply, input of the core regulator, core supply, XIN, XOUT
    ref_y: int = 1                  # crystal Y1, or oscillator X1
    ref_j: int = 1
    ref_pwr: int = 1
    strict: bool = False            # treat warnings as errors

    def __post_init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.source: Crystal | Oscillator
        self.c_clock: list[Cap]     # load capacitors, or the one of the oscillator
        self.chip = self.find_chip()
        self.uses = read_uses(self.gpio, len(self.chip.gpios), self.label, self.labels, self.errors)
        self.rows = layout.gpio_rows(self.chip, self.uses)
        self.c_vdd = [cap(c) for c in self.vdd_caps or [C100N] * self.chip.decoupled_pins]
        self.c_vreg_in, self.c_core = self.read_core()
        self.check_names()
        self.check_supplies()
        self.check_core()
        self.check_resistors()
        clock.check(self)
        if self.strict:
            self.errors += self.warnings
        if self.errors:
            raise DesignError(self.errors)

    # -- what differs
    @abstractmethod
    def find_chip(self) -> Chip:
        """The chip that the options ask for."""

    @abstractmethod
    def read_core(self) -> tuple[Cap, list[Cap]]:
        """The capacitors of the core regulator's input, and of the core supply in order of their numbers. With
        `core_net` the core supply only has the ones of the DVDD pins."""

    @abstractmethod
    def check_core(self) -> None:
        """The core regulator and its parts."""

    @abstractmethod
    def draw_core(self, s: Sheet, lx: float, y: dict[str, float]) -> float:
        """The core supply. The pins on the left end at lx; y has the height of each. Returns how far to the
        left it goes at the height of RUN's pull-up, or lx if it doesn't."""

    @property
    def supplied(self) -> tuple[str, ...]:
        """Pins that share the supply's symbol, from the top."""
        return self.chip.supplies

    # -- names
    def net(self, name: str) -> str:
        """A signal for use elsewhere."""
        return f"{self.name}_{name}"

    def inner(self, name: str) -> str:
        """A net that never leaves the block."""
        return f"U{self.ref_u}_{name}"

    @property
    def flash_bus(self) -> str:
        return self.net("QSPI")

    @property
    def usb_class(self) -> str:
        return self.net("USB")

    def flash(self) -> str:
        """The label of the flash bus. It is short enough to do without an alias."""
        return group(self.flash_bus, "", FLASH)

    # -- designators
    @property
    def first_core_cap(self) -> int:
        return self.ref_c + len(self.c_vdd) + 1

    @property
    def first_clock_cap(self) -> int:
        return self.first_core_cap + len(self.c_core)

    @property
    def first_usb_resistor(self) -> int:
        return self.ref_r + (0 if self.run_tied else 1) + isinstance(self.source, Crystal)

    # -- checks
    def check_names(self) -> None:
        for option in ("qspi_type", "usb_type"):
            if getattr(self, option) not in PORTS:
                self.errors.append(f"{option}={getattr(self, option)!r}: use {', '.join(PORTS)}.")
        if not re.fullmatch(r"[A-Za-z_]\w*", self.name):
            self.errors.append(f"name={self.name!r}: use letters, digits and underscores only.")
        if len(self.usb_nets) != 2:
            self.errors.append(f"usb_nets: give two names, D+ first, not {len(self.usb_nets)}.")
            self.usb_nets = ["USB_DP", "USB_DN"]
        nets = [n for u in self.uses for n in u.nets] + [self.vdd_net, "GND"]
        nets += [self.core_net] if self.core_net else []
        nets += [] if self.no_usb else self.usb_nets
        nets += [] if self.run_tied else [self.net("RUN")]
        nets += [self.net("SWCLK"), self.net("SWDIO")] if self.no_swd_header else []
        if twice := [n for n, count in Counter(nets).items() if count > 1]:
            self.errors.append(f"Net {', '.join(twice)} is on several pins.")

    def check_supplies(self) -> None:
        self.check_count(self.vdd_net, self.c_vdd, self.chip.decoupled_pins)
        for what, caps, volts in ((self.vdd_net, [*self.c_vdd, self.c_vreg_in], self.VDD), ("core supply", self.c_core, CORE)):
            self.check_rating(what, caps, volts)

    def check_count(self, what: str, caps: list[Cap], pins: int) -> None:
        good = sum(c.farads >= 0.99 * C_PINS for c in caps)
        if good < pins:
            self.warnings.append(f"{what} has {good} capacitors of 100 nF or more for {pins} pins. "
                                 f"The datasheet asks for one per pin.")

    def check_rating(self, what: str, caps: list[Cap], volts: float) -> None:
        for c in dict.fromkeys(caps):
            if c.volts < 1.1 * volts:
                self.errors.append(f"{what} cap {c}: rated {c.volts:g} V but sees {volts:g} V.")

    def check_ohms(self, what: str, r: Resistor, ohms: float, why: str) -> None:
        if abs(r.ohms / ohms - 1) > 0.02:
            self.errors.append(f"{what} resistor {r}: {why}")

    def check_resistors(self) -> None:
        self.r_xtal_part, self.r_usb_part = resistor(self.r_xtal, "0402"), resistor(self.r_usb, "0402")
        self.r_run_pullup = resistor(self.r_run, "0402")
        self.check_ohms("USB", self.r_usb_part, R_USB, "the datasheet specifies 27 Ohm.")
        if not 1e3 <= self.r_run_pullup.ohms <= 100e3:
            self.errors.append(f"RUN pull-up {self.r_run_pullup} is outside the sane 1k..100k range.")

    # -- result
    def notes(self) -> list[str]:
        """More lines for the summary."""
        return []

    def summary(self) -> str:
        def count(caps: list[Cap]) -> str:
            return ", ".join(f"{n}x {v}" for v, n in Counter(c.fields["Capacitance"] for c in caps).items())
        lines = [f"{self.chip.name}, U{self.ref_u}",
                 f"  {self.vdd_net}: {count([*self.c_vdd, self.c_vreg_in])}; core: {count(self.c_core)}",
                 clock.summary(self),
                 *([f"  Core from {self.core_net}, 1.1 V. The regulator on the chip starts too, until software turns it off"]
                   if self.core_net else []),
                 *self.notes(),
                 *(f"  GPIO{u.first}{f'-{u.last}' if u.bus else ''}: {u.bus or u.nets[0]} ({u.label})" for u in self.uses)]
        if not self.no_netclasses:
            lines.append(f"  Net classes: {', '.join([self.flash_bus] + ([] if self.no_usb else [self.usb_class]))}")
        return "\n".join(lines + [f"  WARNING: {w}" for w in self.warnings])

    # -- drawing
    def library_symbol(self) -> Node:
        return chip_symbol(self.chip, self.rows)

    def draw(self, sheet: Sheet) -> None:
        layout.draw(self, sheet)

    def seed(self, project: str) -> str:
        return f"{self.KEY}/{project}/U{self.ref_u}"

    def paper(self, sheet: Sheet) -> str:
        return smallest_paper(sheet)
