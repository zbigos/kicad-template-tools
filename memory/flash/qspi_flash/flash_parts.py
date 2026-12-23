"""Reads a part number of an 8-pin quad SPI flash: size, supply, package, QE bit.

One `Family` per series, with the packages that its datasheet lists for each size. A part number that is
not in the datasheet's list is refused, even if it looks right.
"""
import re
from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class Package:
    name: str
    footprint: str              # empty if KiCad has none that fits
    pad: bool = False           # exposed pad
    unsure: str = ""            # what to compare before using the footprint


@dataclass(frozen=True)
class Flash:
    mpn: str
    maker: str
    mbit: int
    volts: tuple[float, float]
    package: Package
    qe: bool | None             # quad enable bit as delivered; None if the datasheet doesn't say


@dataclass(frozen=True)
class Family:
    maker: str
    pattern: str                # with the groups size, package and option
    sizes: Mapping[str, tuple[int, str]]        # size in the part number -> Mbit, packages separated by spaces
    packages: Mapping[str, Package]
    volts: Mapping[str, tuple[float, float]]    # by size; "" for the others
    qe: Mapping[str, bool | None]               # by option, or option and size; "" for the others
    example: str


SOIC150 = Package("SOIC-8 150 mil", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm")
SOIC208 = Package("SOIC-8 208 mil", "Package_SO:SOIC-8_5.3x5.3mm_P1.27mm")
VSOP208 = Package("VSOP-8 208 mil", "")
WSON65 = Package("WSON-8 6x5 mm", "Package_SON:WSON-8-1EP_6x5mm_P1.27mm_EP3.4x4.3mm", True)
WSON86 = Package("WSON-8 8x6 mm", "Package_SON:WSON-8-1EP_8x6mm_P1.27mm_EP3.4x4.3mm", True)
SIZE = "the exposed pad is the size of Winbond's; compare it with the datasheet"
WSON65_OTHER = Package(WSON65.name, WSON65.footprint, True, SIZE)
WSON86_OTHER = Package(WSON86.name, WSON86.footprint, True, SIZE)
USON23, USON34, XSON44 = (Package(n, "", True) for n in ("USON-8 2x3 mm", "USON-8 3x4 mm", "8 pins, 4x4 mm"))

FAMILIES = (
    # W25Q16JV Rev. G, W25Q32JV Rev. I, W25Q64JV Rev. I, W25Q128JV Rev. J, W25Q256JV Rev. Q. TR: on tape
    Family("Winbond", r"W25Q(?P<size>16|32|64|128|256)JV(?P<package>S[NST]|U[XU]|XG|Z[PE]|[SPE])[IJ](?P<option>[QMN])(?: ?TR)?",
           {"16": (16, "SN SS UX UU XG ZP"), "32": (32, "SN SS ST UU XG ZP ZE"), "64": (64, "SS XG ZP ZE"),
            "128": (128, "S P E"), "256": (256, "E")},
           {"SN": SOIC150, "SS": SOIC208, "S": SOIC208, "ST": VSOP208, "ZP": WSON65, "P": WSON65, "ZE": WSON86, "E": WSON86,
            "UX": Package(USON23.name, "Package_SON:Winbond_USON-8-1EP_3x2mm_P0.5mm_EP0.2x1.6mm", True),
            "UU": Package(USON34.name, "Package_SON:Winbond_USON-8-2EP_3x4mm_P0.8mm_EP0.2x0.8mm", True), "XG": XSON44},
           {"": (2.7, 3.6)}, {"Q": True, "N": True, "M": False}, "W25Q16JVSNIQ"),
    # GD25Q16E Rev. 1.3, GD25Q32E Rev. 1.3, GD25Q64E Rev. 1.4, GD25Q128E Rev. 1.2. R: on tape
    Family("GigaDevice", r"GD25Q(?P<size>16|32|64|128)E(?P<package>[TSENQWY])[IJEF](?P<option>[GS])R?",
           {"16": (16, "T S E N Q W"), "32": (32, "T S E N W"), "64": (64, "T S N Q W Y"), "128": (128, "S Q W Y")},
           {"T": SOIC150, "S": SOIC208, "W": WSON65_OTHER, "Y": WSON86, "E": USON23, "N": USON34, "Q": XSON44},
           {"": (2.7, 3.6)}, {"": False}, "GD25Q32ESIG"),
    # IS25LP016D Rev. B12, IS25LP032D Rev. A16, IS25LP064D Rev. A5, IS25LP128F Rev. A1. TR: on tape
    Family("ISSI", r"IS25LP(?P<size>016D|032D|064D|128F)-(?P<option>[JQ])(?P<package>[BNKLUTE])L(?:E|A3)(?:-?TR)?",
           {"016D": (16, "B N K U T"), "032D": (32, "B N T E K L"), "064D": (64, "B E K L"), "128F": (128, "B K L")},
           {"B": SOIC208, "N": SOIC150, "K": WSON65_OTHER, "L": WSON86_OTHER, "U": USON23, "T": USON34, "E": XSON44},
           {"": (2.3, 3.6)}, {"Q": True, "J064D": False, "J128F": False, "": None}, "IS25LP064D-JBLE"),
    # MX25L3233F Rev. 1.7, MX25L6433F Rev. 1.9, MX25L12833F Rev. 1.1
    Family("Macronix", r"MX25L(?P<size>3233|6433|12833)F(?P<package>M1|M2|ZB|ZN|ZC|Z2)I-(?:08|10)(?P<option>[GQ])",
           {"3233": (32, "M1 M2 ZB ZN ZC"), "6433": (64, "M2 ZB ZN ZC Z2"), "12833": (128, "M2 ZN Z2")},
           {"M1": SOIC150, "M2": SOIC208, "ZN": Package(WSON65.name, "Package_SON:WSON-8-1EP_6x5mm_P1.27mm_EP3.4x4mm", True),
            "Z2": WSON86_OTHER, "ZB": USON34, "ZC": XSON44},
           {"12833": (2.7, 3.6), "": (2.65, 3.6)}, {"": False}, "MX25L6433FM2I-08G"))


def read_part(mpn: str) -> Flash | str:
    """The part, or what is wrong with its number."""
    for f in FAMILIES:
        m = re.fullmatch(f.pattern, mpn)
        if not m:
            continue
        size, package, option = m["size"], m["package"], m["option"]
        mbit, packages = f.sizes[size]
        if package not in packages.split():
            return f"{mpn}: {f.maker} doesn't list package {package} for this size, only {', '.join(packages.split())}."
        qe = f.qe.get(option, f.qe.get(option + size, f.qe.get("")))
        return Flash(mpn, f.maker, mbit, f.volts.get(size, f.volts[""]), f.packages[package], qe)
    examples = ", ".join(f.example for f in FAMILIES)
    return (f"{mpn}: not a complete part number of a series known here. Examples: {examples}. "
            f"Other series can be added to flash_parts.py, from their datasheets.")
