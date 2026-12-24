"""The filter as a ladder of impedances: gain, output impedance and the damping of its poles.

An impedance is a ratio of polynomials in s, so one description serves the frequency response and the poles.
"""
import cmath
import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import NamedTuple

Poly = tuple[float, ...]                # coefficients, lowest power first
F_MIN, F_MAX, PER_DECADE = 10.0, 1e8, 60


def _add(a: Poly, b: Poly) -> Poly:
    n = max(len(a), len(b))
    return tuple((a[i] if i < len(a) else 0.0) + (b[i] if i < len(b) else 0.0) for i in range(n))


def _mul(a: Poly, b: Poly) -> Poly:
    out = [0.0] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            out[i + j] += x * y
    return tuple(out)


def _at(p: Poly, s: complex) -> complex:
    out = 0j
    for c in reversed(p):
        out = out * s + c
    return out


class Z(NamedTuple):
    """An impedance num(s) / den(s)."""
    num: Poly
    den: Poly = (1.0,)

    def plus(self, other: "Z") -> "Z":
        return Z(_add(_mul(self.num, other.den), _mul(other.num, self.den)), _mul(self.den, other.den))

    def beside(self, other: "Z") -> "Z":
        """In parallel."""
        return Z(_mul(self.num, other.num), _add(_mul(self.num, other.den), _mul(other.num, self.den)))

    def at(self, s: complex) -> complex:
        return _at(self.num, s) / _at(self.den, s)


def res(ohms: float) -> Z:
    return Z((ohms,))


def coil(henries: float, ohms: float = 0, farads: float = 0) -> Z:
    """An inductor with its resistance and, across both, its winding capacitance."""
    return Z((ohms, henries), (1.0, ohms * farads, henries * farads) if farads else (1.0,))


def capacitor(farads: float, ohms: float = 0, henries: float = 0) -> Z:
    """A capacitor with its ESR and ESL."""
    return Z((1.0, ohms * farads, henries * farads) if henries else (1.0, ohms * farads), (0.0, farads))


def parallel(parts: Sequence[Z]) -> Z:
    out = parts[0]
    for z in parts[1:]:
        out = out.beside(z)
    return out


def si(value: float, unit: str) -> str:
    """0.0123, "V" -> "12.3 mV" """
    exponent = max(-4, min(3, math.floor(math.log10(abs(value)) / 3 + 1e-9))) if value else 0
    return f"{value / 1000 ** exponent:.3g} {['p', 'n', 'u', 'm', '', 'k', 'M', 'G'][exponent + 4]}{unit}"


def overshoot(z: float) -> float:
    """Of a second order filter with damping factor z, as a share of the step."""
    return math.exp(-math.pi * z / math.sqrt(1 - z * z)) if z < 1 else 0


class Section(NamedTuple):
    series: Z
    shunt: tuple[Z, ...]                # the branches from the rail to GND


@dataclass(frozen=True)
class Response:
    freqs: tuple[float, ...]
    gain: tuple[float, ...]             # dB
    zout: tuple[float, ...]             # ohm

    @property
    def peak(self) -> tuple[float, float]:
        """The highest gain in dB, and its frequency."""
        return max(zip(self.gain, self.freqs))

    @property
    def peak_zout(self) -> tuple[float, float]:
        """The highest output impedance up to 1 MHz, and its frequency. Above, the leads of the capacitors decide."""
        return max((z, f) for z, f in zip(self.zout, self.freqs) if f <= 1e6)

    @property
    def corner(self) -> float:
        """Where the gain first falls below -3 dB."""
        return next((f for f, g in zip(self.freqs, self.gain) if g < -3.01), self.freqs[-1])


def _point(source: Z, sections: Sequence[Section], f: float) -> tuple[complex, complex]:
    """Gain and output impedance at one frequency, from Thevenin's theorem, section by section."""
    s = 2j * math.pi * f
    gain, z = 1 + 0j, source.at(s)
    for section in sections:
        z += section.series.at(s)
        admittance = sum(1 / branch.at(s) for branch in section.shunt)
        gain /= 1 + z * admittance
        z /= 1 + z * admittance
    return gain, z


def gain_db(source: Z, sections: Sequence[Section], f: float) -> float:
    return 20 * math.log10(abs(_point(source, sections, f)[0]))


def grid() -> tuple[float, ...]:
    n = round(PER_DECADE * math.log10(F_MAX / F_MIN))
    return tuple(F_MIN * 10 ** (i / PER_DECADE) for i in range(n + 1))


def response(source: Z, sections: Sequence[Section], freqs: Iterable[float] | None = None) -> Response:
    fs = tuple(freqs or grid())
    points = [_point(source, sections, f) for f in fs]
    return Response(fs, tuple(20 * math.log10(abs(g)) for g, _ in points), tuple(abs(z) for _, z in points))


# ---------------------------------------------------------------- poles
def _laguerre(p: Sequence[complex], x: complex) -> complex:
    """One root of p, lowest power first."""
    n = len(p) - 1
    for step in range(1, 200):
        b, d, f = p[-1], 0j, 0j
        for c in reversed(p[:-1]):
            f, d, b = x * f + d, x * d + b, x * b + c
        if abs(b) <= 1e-15 * sum(abs(c) * abs(x) ** i for i, c in enumerate(p)):
            return x
        g = d / b
        h = g * g - 2 * f / b
        root = cmath.sqrt((n - 1) * (n * h - g * g))
        below = max(g + root, g - root, key=abs)
        move = n / below if below else cmath.rect(1 + abs(x), step)
        if abs(move) <= 1e-14 * abs(x):
            return x
        x -= move if step % 10 else 0.5 * move          # breaks a rare cycle
    return x


def roots(p: Poly) -> list[complex]:
    """Every root, smallest first, each polished on the whole polynomial."""
    while p[-1] == 0:
        p = p[:-1]
    left: list[complex] = [complex(c) for c in p]
    found: list[complex] = []
    while len(left) > 1:
        x = _laguerre(left, 0j)
        found.append(_laguerre([complex(c) for c in p], x))
        carry = left[-1]                                # divide by (s - x)
        for i in range(len(left) - 2, -1, -1):
            left[i], carry = carry, left[i] + x * carry
        left.pop()
    return found


def damping(source: Z, sections: Sequence[Section]) -> float:
    """The damping factor of the least damped pair of poles; 1 if all poles are real.

    Give it sections without ESL and winding capacitance: their resonances are far above the corner,
    and are damped by losses that no datasheet gives."""
    z = source
    for section in sections:
        z = z.plus(section.series).beside(parallel(section.shunt))
    p = z.den
    while p[0] == 0:
        p = p[1:]
    while p[-1] == 0:
        p = p[:-1]
    unit = (p[0] / p[-1]) ** (1 / (len(p) - 1))         # rad/s: keeps the coefficients near each other
    scaled = tuple(c * unit ** i / p[0] for i, c in enumerate(p))
    return min((-r.real / abs(r) for r in roots(scaled) if abs(r.imag) > 1e-5 * abs(r)), default=1.0)
