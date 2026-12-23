"""What the layout knows about a chip, and the symbols of the chip and of the SWD connector."""
from collections.abc import Mapping
from dataclasses import dataclass

from kicad_blocks import Field, Node, Pin, lib_symbol, style

SWD = "a7_board:SWD_1x03"
ROW = 2.54
HALF, PIN = 15.24, 2.54             # half the body's width, pin length
SWD_HALF, SWD_GND = 6.35, -3.81     # half the body of the connector, where its GND pin is
KIND = {"RUN": "input", "XIN": "input", "XOUT": "passive", "SWCLK": "input", "TESTEN": "input", "QSPI_SCLK": "output"}


@dataclass(frozen=True)
class Chip:
    name: str
    symbol: str
    footprint: str
    datasheet: str
    numbers: Mapping[str, tuple[int, ...]]      # name -> numbers; equal names are stacked into one pin
    left: Mapping[str, int]         # pins on the left -> row from the top, with room for their parts
    kinds: Mapping[str, str]        # electrical type, where KIND doesn't have it
    supplies: tuple[str, ...]       # pins that share the supply's symbol, from the top
    decoupled: tuple[str, ...]      # the ones that get 100 nF per pin
    grounds: tuple[str, ...]        # at the bottom, with one GND symbol
    middle: float                   # x of the chip on the page, moved right for longer rows of capacitors
    crystal_max: float              # Hz
    usb_boot: str                   # what the USB bootloader needs if the clock is not 12 MHz

    @property
    def gpios(self) -> list[str]:
        return [n for n in self.numbers if n.startswith("GPIO")]

    @property
    def qspi(self) -> dict[str, int]:
        """Row of each pin of the flash, at the top right."""
        return {name: i for i, name in enumerate(n for n in self.numbers if n.startswith("QSPI_S"))}

    @property
    def decoupled_pins(self) -> int:
        return sum(len(self.numbers[n]) for n in self.decoupled)


def gpio_names(count: int, first_adc: int) -> list[str]:
    return [f"GPIO{i}" + (f"_ADC{i - first_adc}" if i >= first_adc else "") for i in range(count)]


def chip_symbol(chip: Chip, right: Mapping[str, int]) -> list[Node]:
    """`right` has the rows of the GPIOs, which depend on the buses drawn there."""
    rows = {**chip.left, **chip.qspi, **right}
    pins = []
    for name, numbers in chip.numbers.items():
        side = -1 if name in chip.left else 1
        for i, number in enumerate(numbers):
            kind = "passive" if i else chip.kinds.get(name) or KIND.get(name, "bidirectional")
            at = (side * (HALF + PIN), -ROW * rows[name], 180 if side > 0 else 0)
            pins.append(Pin(kind, at, PIN, name, str(number), hidden=i > 0))
    body: Node = ["rectangle", ["start", -HALF, ROW], ["end", HALF, -ROW * (max(rows.values()) + 1)],
                  *style(0.254, "background")]
    made = lib_symbol(chip.symbol, Field("Reference", "U"), Field("Value", chip.name, (0, -2.54, 0)), [], [[body]], pins,
                      name_offset=1.016)
    assert isinstance(made, list)
    return made


def swd_symbol() -> Node:
    """Three pins in the order of Raspberry Pi's debug connector, GND at the bottom."""
    pins = [Pin("passive", (SWD_HALF + PIN, 0, 180), PIN, "SWCLK", "1"),
            Pin("passive", (SWD_GND, -7.62, 90), PIN, "GND", "2"),
            Pin("passive", (SWD_HALF + PIN, -ROW, 180), PIN, "SWDIO", "3")]
    body: Node = ["rectangle", ["start", -SWD_HALF, ROW], ["end", SWD_HALF, -5.08], *style(0.254, "background")]
    return lib_symbol(SWD, Field("Reference", "J"), Field("Value", "SWD", (0, -2.54, 0)), [], [[body]], pins,
                      name_offset=1.016)
