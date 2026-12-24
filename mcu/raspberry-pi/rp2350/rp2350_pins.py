"""The four chips of the family. The ones with flash inside have the same pins."""
from kicad_rp import Chip
from kicad_rp.chip import gpio_names

# RP2350 datasheet, Release 9, 1.2.1 Pin Locations; compared with KiCad 10's symbols
QFN60 = """
IOVDD GPIO0 GPIO1 GPIO2 GPIO3 DVDD GPIO4 GPIO5 GPIO6 GPIO7 IOVDD GPIO8 GPIO9 GPIO10 GPIO11
GPIO12 GPIO13 GPIO14 GPIO15 IOVDD XIN XOUT DVDD SWCLK SWDIO RUN GPIO16 GPIO17 GPIO18 IOVDD
GPIO19 GPIO20 GPIO21 GPIO22 GPIO23 GPIO24 GPIO25 IOVDD DVDD GPIO26 GPIO27 GPIO28 GPIO29 ADC_AVDD IOVDD
VREG_AVDD VREG_PGND VREG_LX VREG_VIN VREG_FB USB_DM USB_DP USB_OTP_VDD QSPI_IOVDD
QSPI_SD3 QSPI_SCLK QSPI_SD0 QSPI_SD2 QSPI_SD1 QSPI_SS GND
"""
QFN80 = """
GPIO4 GPIO5 GPIO6 GPIO7 IOVDD GPIO8 GPIO9 GPIO10 GPIO11 DVDD GPIO12 GPIO13 GPIO14 GPIO15 IOVDD GPIO16 GPIO17 GPIO18
GPIO19 GPIO20
GPIO21 GPIO22 GPIO23 IOVDD GPIO24 GPIO25 GPIO26 GPIO27 IOVDD XIN XOUT DVDD SWCLK SWDIO RUN GPIO28 GPIO29 GPIO30
GPIO31 GPIO32
IOVDD GPIO33 GPIO34 GPIO35 GPIO36 GPIO37 GPIO38 GPIO39 GPIO40 IOVDD DVDD GPIO41 GPIO42 GPIO43 GPIO44 GPIO45 GPIO46
GPIO47 ADC_AVDD IOVDD
VREG_AVDD VREG_PGND VREG_LX VREG_VIN VREG_FB USB_DM USB_DP USB_OTP_VDD QSPI_IOVDD
QSPI_SD3 QSPI_SCLK QSPI_SD0 QSPI_SD2 QSPI_SD1 QSPI_SS IOVDD GPIO0 GPIO1 GPIO2 GPIO3 GND
"""
FLASH_PINS = ("QSPI_SS", "QSPI_SCLK", "QSPI_SD0", "QSPI_SD1", "QSPI_SD2", "QSPI_SD3")
# Pin -> row from the top
LEFT = {"IOVDD": 0, "QSPI_IOVDD": 1, "USB_OTP_VDD": 2, "ADC_AVDD": 3, "VREG_VIN": 4, "VREG_AVDD": 7, "VREG_LX": 9,
        "VREG_FB": 11, "DVDD": 12, "RUN": 19, "XIN": 22, "XOUT": 26, "USB_DP": 35, "USB_DM": 36, "SWCLK": 41,
        "SWDIO": 42, "VREG_PGND": 44, "GND": 45}
SUPPLIES = ("IOVDD", "QSPI_IOVDD", "USB_OTP_VDD", "ADC_AVDD", "VREG_VIN")
# DVDD is fed through the inductor, which ERC would report as "not driven" if it were a power input
KINDS = {**dict.fromkeys((*SUPPLIES, "VREG_PGND", "GND"), "power_in"),
         **dict.fromkeys(("VREG_AVDD", "VREG_LX", "VREG_FB", "DVDD"), "passive")}


def make(name: str, pins: str, gpios: list[str], package: str, footprint: str) -> Chip:
    order = [*LEFT, *FLASH_PINS, *gpios]
    printed = {g.split("_")[0]: g for g in gpios}           # GPIO26 -> GPIO26_ADC0
    names = [printed.get(p, p) for p in pins.split()]
    return Chip(name=name, symbol=f"a7_board:RP2350_{package}", footprint=footprint,
                datasheet="https://datasheets.raspberrypi.com/rp2350/rp2350-datasheet.pdf",
                numbers={n: tuple(i for i, p in enumerate(names, 1) if p == n) for n in order},
                left=LEFT, kinds=KINDS, supplies=SUPPLIES, decoupled=SUPPLIES[:-1], grounds=("VREG_PGND", "GND"),
                middle=101.6, crystal_max=50e6,         # 8.2
                usb_boot="The USB and UART bootloaders expect 12 MHz. For another clock, program BOOTSEL_XOSC_CFG and "
                         "BOOTSEL_PLL_CFG in OTP over SWD, then ENABLE_BOOTSEL_NON_DEFAULT_PLL_XOSC_CFG in BOOT_FLAGS0.")


CHIPS = {name: make(name, QFN60, gpio_names(30, 26), "QFN60", "Package_DFN_QFN:QFN-60-1EP_7x7mm_P0.4mm_EP3.4x3.4mm")
         for name in ("RP2350A", "RP2354A")}
CHIPS |= {name: make(name, QFN80, gpio_names(48, 40), "QFN80", "Package_DFN_QFN:QFN-80-1EP_10x10mm_P0.4mm_EP3.4x3.4mm")
          for name in ("RP2350B", "RP2354B")}
