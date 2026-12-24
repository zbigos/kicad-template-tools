"""One stage of a filter: read from text, with its parts from gigalib and what the model assumes about them."""
import math
import re
from collections.abc import Sequence
from dataclasses import dataclass

from .model import Section, Z, capacitor, coil, res

from kicad_blocks import Cap, Inductor, Part, Resistor, any_cap, any_part, biased, inductor, resistor
from kicad_blocks.cli import expand
from kicad_blocks.parts import gigalib

# ASSUMPTIONS: gigalib and most datasheets don't give these. See the README.
ESR_CERAMIC = 0.005                     # ohm
ESL_CASE = {"0201": 0.5e-9, "0402": 0.6e-9, "0603": 0.8e-9, "0805": 0.9e-9, "1206": 1.2e-9, "1210": 1.2e-9}    # H, on a board
ESL_OTHER, ESL_CAN = 2e-9, 4e-9         # H: larger chips and moulded polymer parts; cans
# Ferrite beads. From Analog Devices AN-1368 Rev. 0: a bead of 1 kOhm at 100 MHz measures 1.208 uH, and two
# beads keep 30 % and 15 % of their inductance at 20 % of the rated current, down to 10 % at 50 %.
BEAD_H_PER_OHM = 1.2e-9
BEAD_BIAS = 12.0                        # L = L0 / (1 + BEAD_BIAS * I / Irated)
KEYS = ("R", "L", "FB", "RP", "LP", "RN", "CN", "C", "RD", "CD")


@dataclass(frozen=True)
class Bead(Part):
    ohms: float                         # impedance at 100 MHz, without current
    amps: float
    amps_hot: float                     # at 125 C
    dcr: float                          # max, ohm

    def left(self, current: float) -> float:
        """Rough share of inductance and impedance left with a DC current."""
        return 1 / (1 + BEAD_BIAS * current / self.amps)


def bead(mpn: str) -> Bead:
    p = any_part(mpn, "ferrite_bead")
    q, f = gigalib().quantity, p.fields
    amps = q(f["Rated current"], "A")
    return Bead(p.mpn, p.symbol, p.footprint, p.spec, f, q(f["Impedance"], "Ohm"), amps,
                q(f["Rated current 125C"], "A") if "Rated current 125C" in f else amps, q(f["DCR max"], "Ohm"))


@dataclass(frozen=True)
class Choke(Part):
    """A common mode choke: one winding in the supply, one in its return."""
    ohms: float                         # common mode, at 100 MHz; 0 where there is only a peak value
    volts: float
    dcr: float                          # max, both windings
    leakage: float | None               # H, what the ripple between supply and return sees; None if not given

    @property
    def impedance(self) -> str:
        return self.fields.get("Impedance") or self.fields["Peak impedance"] + " peak"

    def amps(self, ambient: float) -> float:
        """The rating at this temperature, as far as the vendor gives it by temperature. 0 above the operating range."""
        q, f = gigalib().quantity, self.fields
        highest = re.search(r"to \+?(\d+) C", f.get("Operating temperature", ""))
        if highest and ambient > float(highest[1]):
            return 0
        steps = (("Rated current", 60 if "Rated current 85C" in f else 85), ("Rated current 85C", 85), ("Rated current 105C", 105),
                 ("Rated current 125C", 125))
        given = [(q(f[key], "A"), top) for key, top in steps if key in f]
        return next((amps for amps, top in given if ambient <= top), given[-1][0])


def choke(mpn: str) -> Choke:
    p = any_part(mpn, "common_mode_choke")
    q, f = gigalib().quantity, p.fields
    return Choke(p.mpn, p.symbol, p.footprint, p.spec, f, q(f["Impedance"], "Ohm") if "Impedance" in f else 0, q(f["Voltage"], "V"),
                 2 * q(f["DCR max"], "Ohm"), q(f["Leakage inductance"], "H") if "Leakage inductance" in f else None)


def esl(c: Cap) -> float:
    size = c.fields.get("Size", "")
    return ESL_CASE.get(size.split(" ")[0], ESL_CAN if size.startswith("D") else ESL_OTHER)


def farads(c: Cap, volts: float) -> float:
    """What is left under DC bias. Only the ceramics of class 2 lose capacitance."""
    return c.farads if c.esr is not None or c.fields.get("Dielectric") == "C0G" else biased(c, volts)


def tolerance(c: Cap) -> float:
    m = re.search(r"([\d.]+)\s*%", c.fields.get("Tolerance", ""))
    return float(m[1]) / 100 if m else 0.2


def area(p: Part) -> float:
    return area_of(p.fields.get("Size") or p.fields.get("Case", ""))


def area_of(text: str) -> float:
    """Board area in mm2 of a size as gigalib writes it, with 0.25 mm around the part."""
    if can := re.search(r"D([\d.]+)x", text):
        a = b = float(can[1]) + 0.3                     # the base is wider than the can
    elif body := re.search(r"([\d.]+)x([\d.]+)x[\d.]+", text):
        a, b = float(body[1]), float(body[2])
    else:                                               # resistors: "0402 (1005)"
        metric = re.search(r"\((\d\d)(\d\d)\)", text)
        a, b = (int(metric[1]) / 10, int(metric[2]) / 10) if metric else (6.3, 3.2)
    return (a + 0.5) * (b + 0.5)


@dataclass(frozen=True)
class Stage:
    r: Resistor | None                  # in series
    coil: Inductor | Bead | None        # in series, after it
    rp: Resistor | None                 # across the coil
    caps: tuple[Cap, ...]               # rail to GND
    rd: Resistor | None                 # damping branch: rd, then cd to GND
    cd: tuple[Cap, ...]
    lp: Inductor | None = None          # in series with rp
    rn: Resistor | None = None          # across the coil: rn and cn, a notch
    cn: Cap | None = None

    @property
    def dc_ohms(self) -> float:
        return (self.r.ohms if self.r else 0) + (self.coil.dcr if self.coil else 0)

    @property
    def parts(self) -> list[Part]:
        return [p for p in (self.r, self.coil, self.rp, self.lp, self.rn, self.cn, *self.caps, self.rd, *self.cd) if p]

    @property
    def lp_share(self) -> float:
        """The share of the DC current that takes the way through rp and lp."""
        if not (self.lp and self.rp and self.coil):
            return 0
        return self.coil.dcr / (self.coil.dcr + self.rp.ohms + self.lp.dcr)

    def text(self) -> str:
        """The stage as an option, with part numbers."""
        def bank(caps: Sequence[Cap]) -> str:
            return ",".join(f"{caps.count(c)}x{c.mpn}" if caps.count(c) > 1 else c.mpn for c in dict.fromkeys(caps))
        found = {"R": self.r and self.r.mpn, "L": isinstance(self.coil, Inductor) and self.coil.mpn,
                 "FB": isinstance(self.coil, Bead) and self.coil.mpn, "RP": self.rp and self.rp.mpn,
                 "LP": self.lp and self.lp.mpn, "RN": self.rn and self.rn.mpn,
                 "CN": self.cn and self.cn.mpn,
                 "C": bank(self.caps), "RD": self.rd and self.rd.mpn, "CD": bank(self.cd)}
        return " ".join(f"{k}={v}" for k, v in found.items() if v)

    def section(self, volts: float, amps: float, parasitics: bool = True, k_l: float = 1, k_c: float = 1) -> Section:
        """For the model. k_l and k_c scale the inductance and the capacitance, for the tolerances."""
        series = res(self.r.ohms if self.r else 0)
        if self.coil:
            z = self._bead(self.coil, amps, k_l) if isinstance(self.coil, Bead) else self._coil(self.coil, k_l, parasitics)
            if self.rp:
                across = res(self.rp.ohms)
                z = z.beside(across.plus(self._coil(self.lp, k_l, parasitics)) if self.lp else across)
            if self.cn and self.rn:                         # no DC voltage on it, so no bias
                z = z.beside(capacitor(k_c * self.cn.farads, self.rn.ohms + ESR_CERAMIC, esl(self.cn) if parasitics else 0))
            series = series.plus(z)

        def bank(caps: Sequence[Cap], ohms: float = 0) -> list[Z]:
            """Equal capacitors become one, which keeps the polynomials short."""
            out = []
            for c in dict.fromkeys(caps):
                n = caps.count(c)
                out.append(capacitor(n * k_c * farads(c, volts), ohms + (ESR_CERAMIC if c.esr is None else c.esr) / n,
                                     esl(c) / n if parasitics else 0))
            return out
        shunt = bank(self.caps)
        if self.rd and len(set(self.cd)) == 1:
            shunt += bank(self.cd, self.rd.ohms)
        elif self.rd:
            each = bank(self.cd)
            both = each[0]
            for z in each[1:]:
                both = both.beside(z)
            shunt.append(both.plus(res(self.rd.ohms)))
        return Section(series, tuple(shunt))

    @staticmethod
    def _coil(c: Inductor, k: float, parasitics: bool) -> Z:
        srf = gigalib().quantity(c.fields["SRF"], "Hz") if parasitics and "SRF" in c.fields else 0
        return coil(k * c.henries, c.dcr, 1 / ((2 * math.pi * srf) ** 2 * c.henries) if srf else 0)

    @staticmethod
    def _bead(b: Bead, amps: float, k: float) -> Z:
        """Its resistance, then an inductance with the losses of the ferrite across it."""
        left = b.left(amps)
        return res(b.dcr).plus(coil(k * left * b.ohms * BEAD_H_PER_OHM).beside(res(left * b.ohms)))


def input_caps(chain: Sequence[Stage], ch: Choke | None) -> list[Cap]:
    """In front of the first coil or choke: one like the first ceramic. It keeps the ripple current in a short loop,
    and the inductance of the supply's wiring out of the filter."""
    caps = chain[0].caps
    return [next((c for c in caps if c.esr is None), caps[0])] if chain[0].coil or ch else []


def front(cin: Sequence[Cap], volts: float, parasitics: bool = True) -> Section:
    """Input capacitors, as a stage without anything in series."""
    return Stage(None, None, None, tuple(cin), None, ()).section(volts, 0, parasitics)


Side = tuple[int, int]                  # of the tolerances of all L and of all C: -1, 0 or 1


def sections(chain: Sequence[Stage], volts: float, amps: float, parasitics: bool = True, side: Side = (0, 0),
             ch: Choke | None = None) -> list[Section]:
    """For the model, with every L and every C at one side of its tolerance. The choke counts with its leakage
    inductance and resistance, in series with the first stage: so what damps that stage damps the leakage too."""
    out = []
    for s in chain:
        tol_l = max(((c.tol if isinstance(c, Inductor) else 0.25) for c in (s.coil, s.lp) if c), default=0)
        tol_c = max(map(tolerance, (*s.caps, *s.cd)))
        out.append(s.section(volts, amps, parasitics, 1 + side[0] * tol_l, 1 + side[1] * tol_c))
    if ch:
        out[0] = Section(coil(ch.leakage or 0, ch.dcr).plus(out[0].series), out[0].shunt)
    return out


def corners(chain: Sequence[Stage]) -> list[Side]:
    """Where the attenuation can be worst: with the smallest L and C, but a notch can also be off to the other side."""
    return [(a, b) for a in (-1, 1) for b in (-1, 1)] if any(s.cn for s in chain) else [(-1, -1)]


def _list(text: str) -> list[str]:
    return expand([t for t in text.split(",") if t])


def parse(text: str, case: str) -> Stage:
    """"L=<mpn> C=2x<mpn>,<mpn> RD=0R47 CD=<mpn>" -> Stage"""
    given: dict[str, str] = {}
    for word in text.split():
        key, equals, value = word.partition("=")
        if key not in KEYS or not equals or not value:
            raise ValueError(f"stage {text!r}: can't read {word!r}. Use KEY=value with {', '.join(KEYS)}.")
        if key in given:
            raise ValueError(f"stage {text!r}: {key} is there twice.")
        given[key] = value
    if "L" in given and "FB" in given:
        raise ValueError(f"stage {text!r}: L and FB are both given. Make them two stages.")
    if not given.keys() & {"R", "L", "FB"} or "C" not in given:
        raise ValueError(f"stage {text!r}: needs C and at least one of R, L and FB.")
    if ("RD" in given) != ("CD" in given):
        raise ValueError(f"stage {text!r}: RD and CD belong together. A capacitor whose own ESR does the damping goes into C.")
    if "RP" in given and not given.keys() & {"L", "FB"}:
        raise ValueError(f"stage {text!r}: RP goes across L or FB.")
    if "LP" in given and "RP" not in given:
        raise ValueError(f"stage {text!r}: LP is in series with RP, which is missing.")
    if ("RN" in given) != ("CN" in given) or ("CN" in given and "L" not in given):
        raise ValueError(f"stage {text!r}: RN and CN belong together, across L. Without RN, CN resonates with the ESL of C.")

    def ohms(key: str) -> Resistor | None:
        return resistor(given[key], case) if key in given else None
    series = inductor(given["L"]) if "L" in given else bead(given["FB"]) if "FB" in given else None
    return Stage(ohms("R"), series, ohms("RP"), tuple(map(any_cap, _list(given["C"]))), ohms("RD"),
                 tuple(map(any_cap, _list(given.get("CD", "")))),
                 inductor(given["LP"]) if "LP" in given else None, ohms("RN"),
                 any_cap(given["CN"]) if "CN" in given else None)
