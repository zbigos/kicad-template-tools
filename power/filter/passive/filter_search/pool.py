"""The parts the calculator chooses from: what gigalib has for a rail, with the bigger of equals left out."""
import functools
import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import NamedTuple

from kicad_filter.checks import ISAT_MARGIN, MARGIN_CERAMIC, MARGIN_ESR
from kicad_filter.parts import Bead, Choke, area, area_of, bead, choke, farads

from kicad_blocks import Cap, Inductor, Resistor, cap, inductor, resistor
from kicad_blocks.parts import Row, gigalib
from kicad_blocks.values import E24

# The largest value the calculator takes in each case. ASSUMPTION: the bias formula doesn't know the size of a part, and
# the densest ones lose far more than it says. Any part can still be named in a stage by hand.
CASES = {"0402": 1e-6, "0603": 4.7e-6, "0805": 22e-6, "1206": 47e-6, "1210": 100e-6}
CLASS_2 = ("X7R", "X7S", "X7T", "X6S", "X6T", "X5R")
VALUES = (100e-9, 220e-9, 470e-9, 1e-6, 2.2e-6, 4.7e-6, 10e-6, 22e-6, 47e-6, 100e-6)
MOST = 6                                # equal capacitors in a bank


class Bank(NamedTuple):
    caps: tuple[Cap, ...]
    farads: float                       # after DC bias
    area: float


@functools.lru_cache(None)
def _rows(category: str) -> list[Row]:
    rows: list[Row] = gigalib().db.search(category=category, limit=10 ** 6)["results"]
    return rows


def _number(row: Row, key: str, unit: str) -> float:
    return gigalib().quantity(row["params"].get(key, "0" + unit), unit) or 0


@functools.lru_cache(None)
def ceramics(volts: float) -> list[Cap]:
    """Murata GRM: for each value and case the highest rated voltage, which keeps most of its capacitance."""
    best: dict[tuple[float, str], tuple[float, str]] = {}
    for row in _rows("capacitor"):
        p = row["params"]
        rated, value = _number(row, "Voltage", "V"), _number(row, "Capacitance", "F")
        if (not row["mpn"].startswith("GRM") or p.get("Dielectric") not in CLASS_2 or p.get("Case") not in CASES
                or rated < MARGIN_CERAMIC * volts):
            continue
        nominal = next((v for v in VALUES if math.isclose(v, value, rel_tol=1e-3)), None)
        if nominal and nominal <= 1.01 * CASES[p["Case"]] and best.get((nominal, p["Case"]), (0, ""))[0] < rated:
            best[nominal, p["Case"]] = rated, row["mpn"]
    return [cap(mpn) for _, mpn in best.values()]


@functools.lru_cache(None)
def banks(volts: float) -> list[Bank]:
    """Smallest first; each one holds more than all the smaller ones."""
    found = [Bank((c,) * n, n * farads(c, volts), n * area(c)) for c in ceramics(volts) for n in range(1, MOST + 1)]
    out: list[Bank] = []
    for b in sorted(found, key=lambda b: (b.area, len(b.caps), -b.farads)):
        if not out or b.farads > 1.05 * out[-1].farads:
            out.append(b)
    return out


def trap(value: float, volts: float) -> list[Cap]:
    """Capacitors for a notch, close to `value` and with 10 % tolerance or less: C0G first, then the smallest."""
    fits = []
    for row in _rows("capacitor"):
        p, c = row["params"], _number(row, "Capacitance", "F")
        if (row["mpn"].startswith("GRM") and p.get("Case") in CASES and abs(c / value - 1) < 0.12 and _number(row, "Voltage", "V") >= volts
                and p.get("Dielectric") in ("C0G", "X7R") and p.get("Tolerance") in ("\u00b11%", "\u00b12%", "\u00b15%", "\u00b110%")):
            fits.append((p["Dielectric"] != "C0G", list(CASES).index(p["Case"]), abs(c / value - 1), row["mpn"]))
    return [cap(mpn) for *_, mpn in sorted(fits)[:3]]


class Polar(NamedTuple):
    mpn: str
    farads: float
    esr: float
    area: float


@functools.lru_cache(None)
def polarized(volts: float) -> list[Polar]:
    """Polymer and aluminium parts, smallest first."""
    found = [Polar(r["mpn"], _number(r, "Capacitance", "F"), _number(r, "ESR", "Ohm") or _number(r, "Impedance", "Ohm"),
                   area_of(r["params"]["Size"]))
             for r in _rows("polarized_capacitor") if _number(r, "Voltage", "V") >= MARGIN_ESR * volts]
    return sorted(found, key=lambda p: (p.area, p.mpn))


@functools.lru_cache(None)
def _body(footprint: str, mpn: str) -> tuple[float, bool]:
    """Area, and whether the coil is open: it then spreads its field, and picks up others."""
    c = inductor(mpn)
    return area(c), c.fields.get("Shield") == "none"


def _useful(found: Sequence[tuple[float, float, str]]) -> list[str]:
    """(inductance, area, part number) without those that are bigger than one of more inductance."""
    out: list[tuple[float, str]] = []
    for henries, _, mpn in sorted(found, key=lambda f: (f[1], -f[0], f[2])):
        if not out or henries > 1.05 * out[-1][0]:
            out.append((henries, mpn))
    return [mpn for _, mpn in out]


def _coils(amps: float, max_ohms: float) -> list[tuple[float, tuple[float, bool], str]]:
    """(inductance, body, part number)"""
    first: dict[str, str] = {}
    found = []
    for r in _rows("inductor"):
        if "DCR max" in r["params"] and _number(r, "Iheat", "A") >= amps and _number(r, "Isat", "A") >= ISAT_MARGIN * amps \
                and _number(r, "DCR max", "Ohm") <= max_ohms:
            mpn = first.setdefault(r["footprint"], r["mpn"])
            found.append((_number(r, "Inductance", "H"), _body(r["footprint"], mpn), r["mpn"]))
    return found


def coils(amps: float, max_ohms: float, per_decade: int = 6) -> list[Inductor]:
    """For each step of inductance the smallest coil, shielded if there is a choice. The smallest first."""
    best: dict[int, tuple[tuple[float, bool], float, str]] = {}
    for henries, body, mpn in _coils(amps, max_ohms):
        step, this = round(per_decade * math.log10(henries)), (body, -henries, mpn)
        best[step] = min(best.get(step, this), this)
    return [inductor(mpn) for _, _, mpn in sorted(best.values())]


@functools.lru_cache(None)
def _chokes() -> list[Choke]:
    return [choke(r["mpn"]) for r in _rows("common_mode_choke")]


def smallest_choke(ohms: float, amps: float, volts: float, ambient: float, max_ohms: float) -> Choke | None:
    """With at least this common mode impedance at 100 MHz."""
    fits = [c for c in _chokes() if c.ohms >= ohms and c.amps(ambient) >= amps and c.volts >= volts and c.dcr <= max_ohms]
    return min(fits, key=lambda c: (area(c), c.dcr, c.mpn), default=None)


@functools.lru_cache(None)
def _beads() -> list[Bead]:
    return [bead(r["mpn"]) for r in _rows("ferrite_bead")]


def beads(amps: float, max_ohms: float, hot: bool) -> list[Bead]:
    fits = {b.mpn: b for b in _beads() if (b.amps_hot if hot else b.amps) >= amps and b.dcr <= max_ohms}
    return [fits[mpn] for mpn in _useful([(b.left(amps) * b.ohms, area(b), b.mpn) for b in fits.values()])]


@dataclass(frozen=True)
class _Resistors:
    by_case: dict[str, dict[float, str]]


@functools.lru_cache(None)
def _resistors() -> _Resistors:
    """The 1 % parts in E24 values, by case."""
    found: dict[str, dict[float, str]] = {}
    for r in _rows("resistor"):
        ohms = _number(r, "Resistance", "Ohm")
        if ohms <= 0 or r["params"].get("Tolerance") != "1%":
            continue
        scaled = 10 * ohms / 10 ** math.floor(math.log10(ohms) + 1e-9)
        if any(math.isclose(scaled, e, rel_tol=1e-3) for e in E24):
            found.setdefault(r["params"]["Case"].split(" ")[0], {}).setdefault(float(f"{ohms:.3g}"), r["mpn"])
    return _Resistors(found)


def near(ohms: float, case: str, low: float, high: float) -> list[Resistor]:
    """The resistors from low * ohms to high * ohms, the closest first."""
    values = _resistors().by_case.get(case, {})
    fits = [v for v in values if low * ohms * 0.999 <= v <= high * ohms * 1.001]
    return [resistor(values[v], case) for v in sorted(fits, key=lambda v: abs(math.log(v / ohms)))]


def for_power(ohms: float, watts: float, case: str, low: float, high: float) -> Resistor | None:
    """The closest resistor that runs at half its rating or less, in `case` or the next larger one that has one."""
    order = ("0402", "0603", "0805", "1206", "1210", "2010", "2512")
    for size in order[order.index(case) if case in order else 0:]:
        for r in near(ohms, size, low, high):
            if float(r.fields["Power"].rstrip("W")) >= 2 * watts * r.ohms / ohms:
                return r
    return None
