"""Resistors, capacitors, inductors, clocks and flash, read from gigalib with its own lookup tool."""
import functools
import os
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, NamedTuple, Protocol

from .values import E12, E24, E96, DesignError, fmt_ohms, nearest, parse_ohms

Row = dict[str, Any]        # one part as the lookup tool returns it


class Database(Protocol):
    """What is used of gigalib's PartsDB."""

    def get(self, mpn: str) -> Row | None: ...

    def search(self, query: str = "", category: str = "", filters: dict[str, str] | None = None,
               manufacturer: str = "", limit: int = 20) -> Row: ...


class Gigalib(NamedTuple):
    db: Database
    root: Path
    quantity: Callable[[str, str], float]       # ("4.7uF", "F") -> 4.7e-6


@dataclass(frozen=True)
class Part:
    mpn: str
    symbol: str             # "Library:MPN"
    footprint: str
    spec: str
    fields: dict[str, str] = field(compare=False, repr=False)

    def __str__(self) -> str:
        return f"{self.mpn} ({self.spec})"


@dataclass(frozen=True)
class Cap(Part):
    farads: float
    volts: float            # rated voltage
    esr: float | None = None    # ohm; None for ceramics


@dataclass(frozen=True)
class Inductor(Part):
    henries: float
    tol: float
    isat: float
    irms: float
    dcr: float              # max, ohm


@dataclass(frozen=True)
class Resistor(Part):
    ohms: float
    tol: float


@dataclass(frozen=True)
class Crystal(Part):
    hertz: float
    load: float             # F
    esr: float              # max, ohm


@dataclass(frozen=True)
class Oscillator(Part):
    hertz: float
    supply: tuple[float, float]     # V


@dataclass(frozen=True)
class Flash(Part):
    mbit: int
    supply: tuple[float, float]     # V


class Divider(NamedTuple):
    top: Resistor
    bottom: Resistor

    @property
    def gain(self) -> float:
        """Voltage across both resistors, relative to the tap."""
        return 1 + self.top.ohms / self.bottom.ohms


def biased(c: Cap, volts: float) -> float:
    """Rough ceramic capacitance left under DC bias. An ASSUMPTION, not vendor data."""
    return c.farads * max(0.2, 1 - 0.9 * volts / c.volts)


@functools.lru_cache(None)
def gigalib() -> Gigalib:
    beside_this_repo = Path(__file__).resolve().parents[3] / "kicad-gigalib"
    root = Path(os.environ.get("GIGALIB_DIR") or beside_this_repo)
    tool = root / "tools" / "parts_mcp"
    if not (tool / "partsdb.py").exists():
        raise FileNotFoundError(
            f"gigalib not found at {root}. Clone https://github.com/zbigos/kicad-gigalib and "
            f"set GIGALIB_DIR to it (or use --gigalib).")
    sys.path.insert(0, str(tool))
    from partsdb import PartsDB, quantity
    return Gigalib(PartsDB(root), root, quantity)


@functools.lru_cache(None)
def _row(mpn: str, category: str) -> Row:
    db = gigalib().db
    row = db.get(mpn)
    # get() also matches prefixes; accept only a missing packaging letter
    if row and len(row["mpn"]) - len(mpn) <= 1:
        if row["category"] != category:
            raise ValueError(f"{mpn} is in gigalib as: {row['category']}. Expected: {category}.")
        return row
    near: list[str] = []
    for n in range(len(mpn) - 1, 5, -1):
        near = [r["mpn"] for r in db.search(mpn[:n], limit=3)["results"]]
        if near:
            break
    raise ValueError(f"{mpn} is not in gigalib." +
                     (f" Closest part numbers: {', '.join(near)}." if near else ""))


def _base(row: Row) -> tuple[str, str, str, str, dict[str, str]]:
    return row["mpn"], row["symbol"], row["footprint"], row["spec"], row["fields"]


def library_part(mpn: str, category: str) -> Part:
    """A part of any other category, such as "ldo". Its data are in `fields`."""
    return Part(*_base(_row(mpn, category)))


def _number(row: Row, key: str, unit: str) -> float:
    return gigalib().quantity(row["fields"][key], unit)


def any_part(mpn: str, category: str) -> Part:
    """A part without numbers to compute with, such as a crystal or a connector."""
    return Part(*_base(_row(mpn, category)))


def cap(mpn: str) -> Cap:
    r = _row(mpn, "capacitor")
    return Cap(*_base(r), farads=_number(r, "Capacitance", "F"), volts=_number(r, "Voltage", "V"))


@functools.lru_cache(None)
def find_c0g(farads: float, case: str) -> Cap | None:
    """The 5 % C0G capacitor of this value and case size, 50 V if there is one."""
    hits = gigalib().db.search(category="capacitor", limit=200, filters={
        "Capacitance": f"{farads * 1e12:.4g}pF", "Dielectric": "C0G", "package": case})["results"]
    found = [cap(h["mpn"]) for h in hits if h["params"]["Case"].startswith(case)]
    usual = ("GRM", "\u00b15%", "\u00b10.25pF")
    return min(found, default=None, key=lambda c: (not c.mpn.startswith(usual[0]), c.volts != 50,
                                                   c.fields.get("Tolerance") not in usual[1:], c.mpn))


def any_cap(mpn: str) -> Cap:
    """A ceramic, or a tantalum or other polarized capacitor (these have an ESR). Of some aluminium parts
    the datasheet gives the impedance at 100 kHz instead, which is nearly all ESR."""
    found = gigalib().db.get(mpn)
    if not found or found["category"] != "polarized_capacitor":
        return cap(mpn)
    r = _row(mpn, "polarized_capacitor")
    return Cap(*_base(r), farads=_number(r, "Capacitance", "F"), volts=_number(r, "Voltage", "V"),
               esr=_number(r, "ESR" if "ESR" in r["fields"] else "Impedance", "Ohm"))


def inductor(mpn: str) -> Inductor:
    r = _row(mpn, "inductor")
    return Inductor(*_base(r), henries=_number(r, "Inductance", "H"),
                    tol=_number(r, "Tolerance", "%") / 100, isat=_number(r, "Isat", "A"),
                    irms=_number(r, "Iheat", "A"), dcr=_number(r, "DCR max", "Ohm"))


def _resistor(mpn: str) -> Resistor:
    r = _row(mpn, "resistor")
    jumper = "Tolerance" not in r["fields"]
    return Resistor(*_base(r), ohms=_number(r, "Resistance", "Ohm"),
                    tol=0 if jumper else _number(r, "Tolerance", "%") / 100)


def clock(mpn: str) -> Crystal | Oscillator:
    """A crystal with two grounded pads, or an oscillator with a CMOS output."""
    found = gigalib().db.get(mpn)
    if not found or found["category"] != "oscillator":
        r = _row(mpn, "crystal")
        if r["fields"]["Mode"] != "fundamental":
            raise ValueError(f"{mpn} is a crystal for its {r['fields']['Mode']}. It needs a different circuit.")
        return Crystal(*_base(r), hertz=_number(r, "Frequency", "Hz"), load=_number(r, "Load capacitance", "F"),
                       esr=_number(r, "ESR max", "Ohm"))
    r = _row(mpn, "oscillator")
    if r["fields"]["Output"] != "CMOS":
        raise ValueError(f"{mpn} has an {r['fields']['Output']} output. A CMOS output is needed.")
    low, high = re.findall(r"[\d.]+", r["fields"]["Supply voltage range"])
    return Oscillator(*_base(r), hertz=_number(r, "Frequency", "Hz"), supply=(float(low), float(high)))


def flash(mpn: str) -> Flash:
    """A quad SPI flash in an 8-pin package."""
    r = _row(mpn, "ic")
    if "flash" not in r["fields"]["Function"]:
        raise ValueError(f"{mpn} is not a flash but: {r['fields']['Function']}.")
    return Flash(*_base(r), mbit=int(r["fields"]["Capacity"].split()[0]),
                 supply=(_number(r, "Vin min", "V"), _number(r, "Vin max", "V")))


def find_load_cap(farads: float) -> Cap | None:
    """An 0402 C0G part of Murata for 50 V, 5 % if there is one. General purpose (GRM) before automotive (GCM)."""
    hits = gigalib().db.search(category="capacitor", limit=200, filters={
        "Capacitance": f"{farads * 1e12:.4g}pF", "Dielectric": "C0G", "Voltage": "50V", "package": "0402"})["results"]
    mpns = sorted((h["mpn"] for h in hits if re.match("G(RM|CM)1555C1H", h["mpn"])),
                  key=lambda m: ("GRM" not in m, "J" not in m[10:], m))
    return cap(mpns[0]) if mpns else None


@functools.lru_cache(None)
def find_resistor(ohms: float, case: str) -> Resistor | None:
    """The 1 % resistor of this value and case size, if there is one."""
    hits = gigalib().db.search(category="resistor", limit=200, filters={
        "Resistance": f"{ohms:.10g}Ohm", "Tolerance": "1%", "package": case})["results"]
    mpns = [h["mpn"] for h in hits if h["params"]["Case"].startswith(case + " ")]
    return _resistor(mpns[0]) if mpns else None


def _jumper(case: str) -> Resistor | None:
    hits = gigalib().db.search("jumper", category="resistor", limit=200, filters={"package": case})["results"]
    mpns = [h["mpn"] for h in hits if h["params"]["Case"].startswith(case + " ")]
    return _resistor(mpns[0]) if mpns else None


def resistor(spec: str | float, case: str) -> Resistor:
    """A part number, or a value ('453k', 453e3) looked up as 1 % in `case`."""
    try:
        ohms = parse_ohms(spec)
    except ValueError:
        return _resistor(str(spec))
    found = find_resistor(ohms, case) if ohms else _jumper(case)
    if not found:
        raise ValueError(f"gigalib has no 1 % {case} resistor of {fmt_ohms(ohms)}.")
    return found


def pick_resistor(ideal: float, error_of: Callable[[Resistor], float], tol: float,
                  case: str) -> Resistor:
    """The most common value (E12, E24, then E96) landing within tol/2."""
    found: Resistor | None = None
    for series in (E12, E24, E96):
        found = find_resistor(nearest(series, ideal), case)
        if found and error_of(found) <= tol / 2:
            return found
    if not found:
        raise DesignError([f"gigalib has no 1 % {case} resistor near {fmt_ohms(ideal)}."])
    return found
