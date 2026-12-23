"""Decoupling capacitor counts from UG483, 7 Series FPGAs PCB Design Guide, v1.14, and for the
GTP transceivers from UG482, 7 Series FPGAs GTP Transceivers User Guide, v1.9.

Table 2-2 (Artix-7) for the counts, Table 2-5 for the capacitors. The guide's counts assume a
heavily used device. UG482 Table 5-14 has the GTP supplies.
"""
import math
from collections import Counter
from typing import NamedTuple


class Kind(NamedTuple):
    """One capacitor value of Table 2-5."""
    name: str
    farads: float
    esr: tuple[float, float] | None     # ohm, allowed range; only checked for tantalums


KINDS = (Kind("680u", 680e-6, (0.005, 0.040)), Kind("330u", 330e-6, (0.005, 0.040)),
         Kind("100u", 100e-6, (0.001, 0.040)), Kind("47u", 47e-6, None),
         Kind("4u7", 4.7e-6, None), Kind("0u47", 0.47e-6, None),
         Kind("0u1", 0.1e-6, None))

Counts = Counter[str]       # Kind.name -> number of capacitors


def _counts(**n: int) -> Counts:
    return Counter({k.removeprefix("c"): v for k, v in n.items() if v})


# device -> VCCINT, VCCBRAM. The same in every package.
CORE = {
    "XC7A15T": (_counts(c100u=1, c4u7=2, c0u47=2), _counts(c47u=1, c0u47=1)),
    "XC7A35T": (_counts(c100u=1, c4u7=2, c0u47=3), _counts(c47u=1, c0u47=1)),
    "XC7A50T": (_counts(c330u=1, c4u7=3, c0u47=5), _counts(c100u=1, c0u47=1)),
    "XC7A75T": (_counts(c330u=1, c4u7=4, c0u47=6), _counts(c100u=1, c0u47=2)),
    "XC7A100T": (_counts(c330u=1, c4u7=6, c0u47=8), _counts(c100u=1, c0u47=2)),
    "XC7A200T": (_counts(c680u=1, c4u7=12, c0u47=14), _counts(c100u=1, c0u47=3)),
}

# package -> devices -> VCCAUX as (4.7 uF, 0.47 uF); every one also has 1x 47 uF
_SMALL, _LARGE = ("XC7A15T", "XC7A35T", "XC7A50T"), ("XC7A75T", "XC7A100T")
AUX: dict[str, dict[tuple[str, ...], tuple[int, int]]] = {
    "CPG236": {_SMALL: (1, 2)},
    "FTG256": {_SMALL + _LARGE: (2, 3)},
    "CSG324": {_SMALL + _LARGE: (2, 4)},
    "CSG325": {_SMALL: (2, 3)},
    "FGG484": {_SMALL: (2, 5), _LARGE: (3, 5)},
    "FGG676": {_LARGE: (3, 5)},
    "SBG484": {("XC7A200T",): (3, 5)},
    "FBG484": {("XC7A200T",): (3, 5)},
    "FBG676": {("XC7A200T",): (4, 7)},
    "FFG1156": {("XC7A200T",): (5, 9)},
}


def vccint(device: str) -> Counts:
    return CORE[device][0]


def vccbram(device: str) -> Counts:
    return CORE[device][1]


def vccaux(device: str, package: str) -> Counts | None:
    """None if the table has no such device in this package."""
    for devices, (medium, small) in AUX.get(package, {}).items():
        if device in devices:
            return _counts(c47u=1, c4u7=medium, c0u47=small)
    return None


def vcco(banks: list[int]) -> Counts:
    """Banks on one supply. One 47 uF serves up to four banks; bank 0 needs only its own 47 uF."""
    io = len([b for b in banks if b != 0])
    return _counts(c47u=math.ceil(io / 4) + (0 in banks), c4u7=2 * io, c0u47=4 * io)


def mgt(groups: int) -> Counts:
    """MGTAVCC or MGTAVTT, per power supply group of the package."""
    return _counts(c4u7=groups, c0u1=2 * groups)


def more(counts: Counts, extra: float) -> Counts:
    """`extra` 0.25 adds 25 %, rounding each value up."""
    return Counter({k: math.ceil(round(n * (1 + extra), 6)) for k, n in counts.items()})
