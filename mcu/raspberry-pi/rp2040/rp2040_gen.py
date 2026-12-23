#!/usr/bin/env python3
"""Generate an RP2040 with its supplies, crystal, USB and debug port as a KiCad 10 schematic.

    python3 rp2040_gen.py                                   # nothing on the GPIOs
    python3 rp2040_gen.py --gpio 0=UART_RX 1=UART_TX 16-19=JTAG:TDI,TDO,TCK,TMS -o rp2040.kicad_sch

or, as a library:

    from rp2040_gen import Rp2040
    Rp2040(gpio=["0=UART_RX", "8-15=DATA"], ref_u=6).write("rp2040.kicad_sch")

The flash is not included: its signals leave on a bus. R and C are gigalib part numbers.
Invalid designs raise DesignError listing every problem found.
"""
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parents[3] / "common")]
from kicad_blocks import Cap, Sheet, cap, main  # noqa: E402
from kicad_blocks.banks import CAP_PITCH  # noqa: E402
from kicad_rp import Chip, Microcontroller  # noqa: E402
from kicad_rp.chip import gpio_names  # noqa: E402

# RP2040 datasheet, Release 14: pins 1.4, supplies 2.9, regulator 2.10
C_VREG = 1e-6           # F, at VREG_IN and at VREG_VOUT: 2.10.1
GPIO_PINS = (2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 13, 14, 15, 16, 17, 18, 27, 28, 29, 30, 31, 32, 34, 35, 36, 37, 38, 39, 40, 41)
RP2040 = Chip(
    name="RP2040", symbol="a7_board:RP2040_QFN56",
    footprint="Package_DFN_QFN:QFN-56-1EP_7x7mm_P0.4mm_EP3.2x3.2mm",
    datasheet="https://datasheets.raspberrypi.com/rp2040/rp2040-datasheet.pdf",
    numbers={"IOVDD": (1, 10, 22, 33, 42, 49), "USB_VDD": (48,), "ADC_AVDD": (43,), "VREG_IN": (44,),
             "VREG_VOUT": (45,), "DVDD": (23, 50), "RUN": (26,), "XIN": (20,), "XOUT": (21,), "USB_DP": (47,),
             "USB_DM": (46,), "SWCLK": (24,), "SWD": (25,), "TESTEN": (19,), "GND": (57,), "QSPI_SS": (56,),
             "QSPI_SCLK": (52,), "QSPI_SD0": (53,), "QSPI_SD1": (55,), "QSPI_SD2": (54,), "QSPI_SD3": (51,),
             **{name: (n,) for name, n in zip(gpio_names(30, 26), GPIO_PINS)}},
    left={"IOVDD": 0, "USB_VDD": 1, "ADC_AVDD": 2, "VREG_IN": 3, "VREG_VOUT": 5, "DVDD": 6, "RUN": 12, "XIN": 15,
          "XOUT": 19, "USB_DP": 28, "USB_DM": 29, "SWCLK": 34, "SWD": 35, "TESTEN": 37, "GND": 38},
    kinds={"IOVDD": "power_in", "USB_VDD": "power_in", "ADC_AVDD": "power_in", "VREG_IN": "power_in",
           "DVDD": "power_in", "GND": "power_in", "VREG_VOUT": "power_out"},
    supplies=("IOVDD", "USB_VDD", "ADC_AVDD", "VREG_IN"), decoupled=("IOVDD", "USB_VDD", "ADC_AVDD"),
    grounds=("TESTEN", "GND"), middle=93.98)


@dataclass
class Rp2040(Microcontroller):
    PART, KEY, WHAT = "RP2040", "rp2040", "microcontroller"

    vreg_in_cap: str = "GRM155R61C105KA12D"
    vreg_out_cap: str = "GRM155R61C105KA12D"
    dvdd_caps: list[str] = field(default_factory=lambda: ["GRM155R71C104KA88D"] * 2)

    def find_chip(self) -> Chip:
        return RP2040

    def read_core(self) -> tuple[Cap, list[Cap]]:
        return cap(self.vreg_in_cap), [cap(c) for c in (self.vreg_out_cap, *self.dvdd_caps)]

    def check_core(self) -> None:
        for pin, c in (("VREG_IN", self.c_vreg_in), ("VREG_VOUT", self.c_core[0])):
            if c.farads < 0.99 * C_VREG:
                self.errors.append(f"{pin} cap {c}: the core regulator needs 1 uF there.")
        self.check_count("DVDD", self.c_core[1:], len(RP2040.numbers["DVDD"]))

    def notes(self) -> list[str]:
        return [f"  Flash bus {self.flash()} ({self.qspi_type}), the flash itself is not included"]

    def draw_core(self, s: Sheet, lx: float, y: dict[str, float]) -> None:
        """The regulator's output feeds DVDD. Its capacitors hang on the wire to the left."""
        top, join = y["VREG_VOUT"], lx - 2.54
        s.wire((lx, top), (join, top))
        s.wire((lx, y["DVDD"]), (join, y["DVDD"]), (join, top))
        s.junction(join, top)
        left = join
        for i, c in enumerate(self.c_core):
            x = join - CAP_PITCH * (i + 1)
            s.wire((left, top), (x, top))
            s.junction(x, top)
            s.wire((x, top), (x, top + 3.81))
            s.cap(c, self.first_core_cap + i, x, top + 6.35, tight=True)
            s.wire((x, top + 8.89), (x, top + 11.43))
            s.rail("GND", x, top + 11.43)
            left = x
        s.wire((left, top), (left - 7.62, top))
        s.small_net(self.inner("1V1"), left - 7.62, top)


if __name__ == "__main__":
    main(Rp2040)
