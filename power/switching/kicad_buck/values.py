"""Numbers and names: E-series, resistances as text, rail names, and DesignError."""
import math
import re
from collections.abc import Iterable, Sequence

E12 = (10, 12, 15, 18, 22, 27, 33, 39, 47, 56, 68, 82)
E24 = E12 + (11, 13, 16, 20, 24, 30, 36, 43, 51, 62, 75, 91)
E96 = tuple(round(100 * 10 ** (i / 96)) for i in range(96))


class DesignError(ValueError):
    """The requested converter is not OK. `.problems` lists every reason."""

    def __init__(self, problems: Iterable[str]) -> None:
        self.problems = list(problems)
        super().__init__("invalid converter design:\n" + "\n".join(f"  - {p}" for p in self.problems))


def nearest(series: Sequence[int], ohms: float) -> float:
    """The value of an E-series closest to `ohms`."""
    base = 10 if series[0] == 10 else 100
    decade = math.floor(math.log10(ohms))
    return min((s / base * 10.0 ** d for s in series for d in (decade, decade + 1)),
               key=lambda x: abs(math.log(x / ohms)))


def parse_ohms(value: str | float) -> float:
    """453e3, '453k', '4k53', '100R', '1M' -> ohms."""
    if not isinstance(value, str):
        return value
    m = re.fullmatch(r"(\d+(?:\.\d+)?)([RkKM]?)(\d*)", value.strip())
    if not m or (m[3] and (not m[2] or "." in m[1])):
        raise ValueError(f"cannot read resistance {value!r}; use e.g. 453k, 4k53, 100R")
    number = float(f"{m[1]}.{m[3]}") if m[3] else float(m[1])
    return number * {"": 1, "R": 1, "k": 1e3, "K": 1e3, "M": 1e6}[m[2]]


def fmt_ohms(ohms: float) -> str:
    for scale, unit in ((1e6, "M"), (1e3, "k")):
        if ohms >= scale:
            return f"{ohms / scale:.4g}{unit}"
    return f"{ohms:.4g}R"


def rail_name(volts: float) -> str:
    """3.3 -> +3V3, 1.35 -> +1V35, 1.0 -> +1V0, 5.0 -> +5V"""
    whole, fraction = f"{volts:.3f}".split(".")
    fraction = fraction.rstrip("0")
    return f"+{whole}V{fraction or ('' if volts >= 5 else '0')}"
