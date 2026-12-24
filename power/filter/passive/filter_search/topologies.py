"""The topologies the calculator knows. Each one yields designs that filter and damp enough."""
import math
from collections.abc import Callable, Iterator, Sequence
from dataclasses import replace
from itertools import product

from kicad_filter.checks import BEAD_LEFT
from .need import Need, damp_rcd, enough, factor, filters_enough, r0, size
from kicad_filter.parts import Bead, Stage, farads
from .pool import Bank, banks, beads, coils, for_power, near, polarized, trap

from kicad_blocks import Inductor, any_cap

WIDER = 5                               # banks to try beyond the smallest one that filters enough
FIRST = 8                               # banks to try in the first of two stages
SECOND = 6                              # and in the second one
PAIRS = 600                             # of two stages, to try damping

Options = Iterator[list[Stage]]


def _coils(n: Need, bead: bool, share: float = 1) -> Sequence[Inductor | Bead]:
    ohms = share * n.max_ohms
    return beads(n.iout, ohms, n.ambient > 85) if bead else coils(n.iout, ohms)


def rc(n: Need, count: int = 1) -> Options:
    ohms = n.max_ohms / count
    r = for_power(ohms, n.iout ** 2 * ohms, n.r_case, 0.5, 1)
    if r:
        yield from enough(n, lambda b: [Stage(r, None, None, b.caps, None, ())] * count)


def plain(n: Need, bead: bool) -> Options:
    """Damped by its own losses only."""
    for c in _coils(n, bead):
        for stages in enough(n, lambda b: [Stage(None, c, None, b.caps, None, ())], WIDER):
            if factor(n, stages) >= n.damping:
                yield stages
                break


def with_rcd(n: Need, bead: bool) -> Options:
    best = math.inf
    for c in _coils(n, bead):
        for stages in enough(n, lambda b: [Stage(None, c, None, b.caps, None, ())], WIDER):
            if size(stages) < best and (done := damp_rcd(n, stages, (0,), best)):
                best = min(best, size(done))
                yield done


def with_esr(n: Need) -> Options:
    """One polarized capacitor beside the ceramics."""
    best = math.inf
    for c in _coils(n, False):
        for stages in enough(n, lambda b: [Stage(None, c, None, b.caps, None, ())], 2):
            z, own = r0(n, stages[0]), sum(farads(x, n.vin) for x in stages[0].caps)
            for p in polarized(n.vin):
                if size(stages) + p.area >= best:
                    break
                if not 0.2 * z < p.esr < 3 * z or p.farads < own:
                    continue
                trial = [replace(stages[0], caps=(*stages[0].caps, any_cap(p.mpn)))]
                if factor(n, trial) >= n.damping:
                    best = size(trial)
                    yield trial
                    break


def with_rp(n: Need) -> Options:
    """A resistor across the coil."""
    for c in _coils(n, False):
        def make(b: Bank, c: Inductor | Bead = c) -> list[Stage]:
            bare = Stage(None, c, None, b.caps, None, ())
            r = near(r0(n, bare) / (2 * n.damping), n.r_case, 0.5, 1)
            return [replace(bare, rp=r[0])] if r else [bare]
        for stages in enough(n, make):
            if stages[0].rp and factor(n, stages) >= n.damping:
                yield stages


def with_rs(n: Need) -> Options:
    """A resistor in series with the coil. Needs a small current."""
    for c in _coils(n, False):
        def make(b: Bank, c: Inductor | Bead = c) -> list[Stage]:
            bare = Stage(None, c, None, b.caps, None, ())
            ohms = 2 * n.damping * r0(n, bare) - c.dcr
            r = for_power(ohms, n.iout ** 2 * ohms, n.r_case, 1, 1.5) if 0 < ohms < n.max_ohms else None
            return [replace(bare, r=r)] if r else [bare]
        for stages in enough(n, make, WIDER):
            if stages[0].r and stages[0].dc_ohms <= n.max_ohms and factor(n, stages) >= n.damping:
                yield stages
                break


def two_lc(n: Need) -> Options:
    """Two equal stages. The branch goes to the second one, or to both if that is not enough."""
    best = math.inf
    for c in _coils(n, False, 0.5):
        for stages in enough(n, lambda b: [Stage(None, c, None, b.caps, None, ())] * 2, 2):
            for which in ((1,), (0, 1)):
                if size(stages) < best and (done := damp_rcd(n, stages, which, best)):
                    best = min(best, size(done))
                    yield done
                    break


def with_rl(n: Need) -> Options:
    """A resistor and a small coil across the coil. No large capacitor, but the small coil lets more through."""
    best = math.inf
    small = coils(0.2 * n.iout, math.inf)
    for c in coils(n.iout, n.max_ohms):
        helpers = [h for h in small if 0.1 < h.henries / c.henries < 1.2]
        for bank in banks(n.vin):
            bare = Stage(None, c, None, bank.caps, None, ())
            if size([bare]) >= best:
                break
            if not filters_enough(n, [bare]):
                continue
            z = r0(n, bare)
            tried = ([replace(bare, rp=r, lp=h)] for h in helpers for r in near(z, n.r_case, 0.25, 2)[:16:2])
            done = min((t for t in tried if size(t) < best and factor(n, t) >= n.damping and filters_enough(n, t)), key=size, default=None)
            if done:
                best = size(done)
                yield done
                break


def notch(n: Need) -> Options:
    """A small capacitor across the coil, tuned to freq. The tolerance of the coil decides how much that helps, so
    its resistor can be large: it damps the resonance of the capacitor with the ESL behind it."""
    best = math.inf
    for c in _coils(n, False):
        if isinstance(c, Bead):
            continue
        z = 2 * math.pi * n.freq * c.henries
        for tuned, rn in product(trap(1 / (2 * math.pi * n.freq * z), n.vin)[:2], near(z / 5, n.r_case, 0.2, 1.5)[:12:4]):
            for stages in enough(n, lambda b: [Stage(None, c, None, b.caps, None, (), rn=rn, cn=tuned)], WIDER):
                if size(stages) < best and (done := damp_rcd(n, stages, (0,), best)) and filters_enough(n, done):
                    best = min(best, size(done))
                    yield done


def _damped(n: Need, tried: list[list[Stage]], ways: Sequence[tuple[int, ...]]) -> Options:
    """Damps two stages, starting with the smallest pair, at the stages of one of the `ways`."""
    best = math.inf
    for stages in sorted(tried, key=size)[:PAIRS]:
        if size(stages) >= best:
            return
        if factor(n, stages) >= n.damping:
            yield stages
            return
        for which in ways:
            if done := damp_rcd(n, stages, which, best):
                best = size(done)
                yield done


def _second(n: Need, first: Stage, make: Callable[[Bank], Stage]) -> Options:
    """With the smallest second stages that are enough behind the first one."""
    return enough(n, lambda b: [first, make(b)], SECOND)


def uneven(n: Need) -> Options:
    """Two LC stages of different size."""
    tried: list[list[Stage]] = []
    all_coils = coils(n.iout, 0.8 * n.max_ohms, 3)
    for c1 in all_coils:
        for c2 in all_coils:
            if c1.dcr + c2.dcr > n.max_ohms:
                continue
            for b1 in banks(n.vin)[:FIRST]:
                pairs = _second(n, Stage(None, c1, None, b1.caps, None, ()), lambda b: Stage(None, c2, None, b.caps, None, ()))
                tried += [p for p in pairs if p[0] != p[1]]
    yield from _damped(n, tried, ((1,), (0,), (0, 1)))


def lc_rc(n: Need) -> Options:
    """An LC stage, then a resistor and a capacitor. The resistor also damps the coil a little."""
    tried: list[list[Stage]] = []
    for c in _coils(n, False, 0.7):
        ohms = n.max_ohms - c.dcr
        r = for_power(ohms, n.iout ** 2 * ohms, n.r_case, 0.5, 1)
        for b1 in banks(n.vin)[:FIRST] if r else []:
            tried += _second(n, Stage(None, c, None, b1.caps, None, ()), lambda b: Stage(r, None, None, b.caps, None, ()))
    yield from _damped(n, tried, ((0,),))


def lc_bead(n: Need) -> Options:
    """An LC stage, then a bead for high frequencies. Each resonates, so each gets a branch where it needs one."""
    tried: list[list[Stage]] = []
    for c in _coils(n, False, 0.7):
        for f in beads(n.iout, n.max_ohms - c.dcr, n.ambient > 85):
            if f.left(n.iout) < BEAD_LEFT:
                continue
            for b1 in banks(n.vin)[:FIRST]:
                tried += _second(n, Stage(None, c, None, b1.caps, None, ()), lambda b: Stage(None, f, None, b.caps, None, ()))
    yield from _damped(n, tried, ((0,), (1,), (0, 1)))


TOPOLOGIES: dict[str, tuple[str, Callable[[Need], Options]]] = {
    "rc": ("resistor and capacitor", rc),
    "rc-rc": ("two RC stages", lambda n: rc(n, 2)),
    "lc": ("LC without extra damping", lambda n: plain(n, False)),
    "lc-rs": ("LC, resistor in series with the coil", with_rs),
    "lc-rp": ("LC, resistor across the coil", with_rp),
    "lc-rcd": ("LC, resistor and capacitor to GND", lambda n: with_rcd(n, False)),
    "lc-rl": ("LC, resistor and small coil across the coil", with_rl),
    "lc-esr": ("LC, polarized capacitor whose ESR damps", with_esr),
    "lc-notch": ("LC with a notch at the ripple frequency, damped to GND", notch),
    "lc-lc": ("two equal LC stages", two_lc),
    "lc-lc-uneven": ("two different LC stages", uneven),
    "lc-rc": ("LC, then RC", lc_rc),
    "lc-fb": ("LC, then a ferrite bead", lc_bead),
    "fb": ("ferrite bead without extra damping", lambda n: plain(n, True)),
    "fb-rcd": ("ferrite bead, resistor and capacitor to GND", lambda n: with_rcd(n, True)),
}
