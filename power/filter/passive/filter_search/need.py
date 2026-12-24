"""What a filter has to do, and what all topologies use to get there."""
import math
from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace

from kicad_filter.model import damping, gain_db, res, si
from kicad_filter.parts import BEAD_H_PER_OHM, Choke, Stage, area, corners, farads, sections
from .pool import Bank, banks, near

from kicad_blocks import Inductor

GND = res(0)


@dataclass(frozen=True)
class Need:
    vin: float
    iout: float
    atten: float                        # dB at freq, with every L and C at the low end of its tolerance
    freq: float = 500e3
    damping: float = 0.7
    max_drop: float = 3.0               # %
    load: str = "linear"
    ambient: float = 25.0
    r_case: str = "0603"
    freq2: float | None = None
    atten2: float | None = None
    choke: Choke | None = None          # in front of the filter

    @property
    def max_ohms(self) -> float:
        """What the choke leaves."""
        return self.max_drop / 100 * self.vin / self.iout - (self.choke.dcr if self.choke else 0)

    @property
    def targets(self) -> str:
        second = f" and {self.atten2:g} dB at {si(self.freq2, 'Hz')}" if self.freq2 else ""
        return f"{self.atten:g} dB at {si(self.freq, 'Hz')}{second}"


def size(stages: list[Stage]) -> float:
    return sum(area(p) for s in stages for p in s.parts)


def filters_enough(n: Need, stages: list[Stage]) -> bool:
    """At both frequencies, in the worst case, as RailFilter works it out."""
    wanted = [(n.freq, n.atten)] + ([(n.freq2, n.atten2)] if n.freq2 and n.atten2 is not None else [])
    for side in corners(stages):
        model = sections(stages, n.vin, n.iout, True, side, n.choke)
        if any(-gain_db(GND, model, f) < db for f, db in wanted):
            return False
    return True


def factor(n: Need, stages: list[Stage]) -> float:
    return damping(GND, sections(stages, n.vin, n.iout, False, ch=n.choke))


def r0(n: Need, s: Stage) -> float:
    """Characteristic impedance sqrt(L/C) of a stage."""
    assert s.coil
    henries = s.coil.henries if isinstance(s.coil, Inductor) else s.coil.left(n.iout) * s.coil.ohms * BEAD_H_PER_OHM
    return math.sqrt(henries / sum(farads(c, n.vin) for c in s.caps))


def enough(n: Need, make: Callable[[Bank], list[Stage]], wider: int = 1) -> Iterator[list[Stage]]:
    """The designs of the smallest banks that filter enough, smallest first."""
    count = 0
    for bank in banks(n.vin):
        stages = make(bank)
        if count or filters_enough(n, stages):
            count += 1
            yield stages
            if count == wider:
                return


def damp_rcd(n: Need, stages: list[Stage], which: tuple[int, ...], limit: float) -> list[Stage] | None:
    """Add the smallest resistor and capacitor branch that damps enough to the stages `which`."""
    own = sum(farads(c, n.vin) for c in stages[which[-1]].caps)
    for bank in banks(n.vin):
        ratio = bank.farads / own
        if ratio < 0.5:
            continue
        if size(stages) + len(which) * bank.area > limit or ratio > 40:
            return None
        ideal = r0(n, stages[which[-1]]) * math.sqrt((2 + ratio) * (4 + 3 * ratio) / (2 * ratio ** 2 * (4 + ratio)))    # Erickson
        best, found = 0.0, None
        for rd in near(ideal, n.r_case, 0.5, 2.5)[:12]:
            trial = [replace(s, rd=rd, cd=bank.caps) if i in which else s for i, s in enumerate(stages)]
            z = factor(n, trial)
            if z > best + 1e-3:
                best, found = z, trial
        if best >= n.damping:
            return found
    return None
