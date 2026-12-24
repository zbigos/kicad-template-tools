"""Finds an LDO's part number in gigalib."""
import functools
import re
from dataclasses import dataclass

from kicad_blocks import DesignError, Part, library_part
from kicad_blocks.parts import gigalib


@dataclass(frozen=True)
class IcPart:
    part: Part
    volts: float | None     # None if the output is set outside
    code: str               # TI's package code, "DBV"
    package: str            # "SOT-23-5"

    @property
    def coldest(self) -> float:
        """Lower end of the junction temperature range."""
        return float(self.part.fields["Operating temperature"].split("..")[0])

    @property
    def rank(self) -> tuple[bool, bool, bool, bool, str]:
        """Which one to take of several that fit: standard reel, no special suffix, widest
        temperature range, active output discharge."""
        mpn = self.part.mpn
        return ("TUBE" in self.part.fields["Packing"], bool(re.search(r"(G3|G4|M3)$", mpn)),
                self.coldest > -40, "active output discharge" not in self.part.fields["Description"], mpn)


def _ic(mpn: str) -> IcPart:
    part = library_part(mpn, "ldo")
    fixed = re.fullmatch(r"([\d.]+) V", part.fields["Vout"])
    found = re.fullmatch(r"(\S+).*\((\w+)\)", part.fields["Package"])
    if not found:
        raise ValueError(f"{mpn}: cannot read the package {part.fields['Package']!r}.")
    return IcPart(part, float(fixed[1]) if fixed else None, found[2], found[1])


@functools.lru_cache(None)
def series(name: str) -> tuple[IcPart, ...]:
    rows = gigalib().db.search(category="ldo", limit=10000)["results"]
    parts = [_ic(row["mpn"]) for row in rows if row["mpn"].startswith(name)]
    if not parts:
        raise ValueError(f"gigalib has no {name}. Update the clone.")
    return tuple(sorted(parts, key=lambda p: p.rank))


def named(name: str, mpn: str) -> IcPart:
    """The part number the user gave."""
    ic = _ic(mpn)
    if ic.part.fields["Series"] != name:
        raise DesignError([f"{mpn} is a {ic.part.fields['Series']}, not a {name}."])
    return ic


def pick(name: str, package: str, volts: float, adjustable: bool) -> IcPart:
    """A fixed version of this voltage, or else an adjustable one. `adjustable` skips the first."""
    everything = series(name)
    here = [p for p in everything if package in (p.code, p.package)]
    if not here:
        codes = sorted({f"{p.code} ({p.package})" for p in everything})
        raise DesignError([f"package={package!r}: the {name} comes in {', '.join(codes)}."])
    fixed = [p for p in here if p.volts is not None and abs(p.volts - volts) < 1e-6]
    outside = [p for p in here if p.volts is None]
    if fixed and not adjustable:
        return fixed[0]
    if outside:
        return outside[0]
    if adjustable:
        raise DesignError([f"There is no adjustable {name} in {package}."])
    offered = ", ".join(f"{v:g}" for v in sorted({p.volts for p in here if p.volts is not None}))
    others = sorted({p.code for p in everything if p.volts is not None and abs(p.volts - volts) < 1e-6})
    raise DesignError([f"There is no {volts:g} V {name} in {package}. It has {offered} V." +
                       (f" {volts:g} V comes in {', '.join(others)}." if others else "")])
