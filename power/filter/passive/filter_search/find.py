"""Finds filters for a rail: for each topology the smallest one that meets the requirements."""
from dataclasses import dataclass

from filter_gen import RailFilter
from .need import Need, size
from kicad_filter.parts import Bead, area
from .topologies import TOPOLOGIES

from kicad_blocks import DesignError


@dataclass(frozen=True)
class Found:
    topology: str
    design: RailFilter
    area: float                         # mm2, all parts

    @property
    def rank(self) -> tuple[bool, bool, float]:
        """Beads last, because their inductance is an estimate; then designs with warnings; then by size."""
        return any(isinstance(s.coil, Bead) for s in self.design.chain), bool(self.design.warnings), self.area


def find(n: Need, topology: str) -> Found | None:
    """The smallest design of this topology, checked by RailFilter."""
    tried = sorted(TOPOLOGIES[topology][1](n), key=size)
    done: list[Found] = []
    for stages in tried:
        try:
            design = RailFilter(stages=[s.text() for s in stages], vin=n.vin, iout=n.iout, freq=n.freq, atten=n.atten, freq2=n.freq2, atten2=n.atten2,
                                max_drop=n.max_drop,
                                min_damping=n.damping, cm_choke=n.choke.mpn if n.choke else None, load=n.load, r_case=n.r_case, ambient=n.ambient)
        except DesignError:
            continue
        done.append(Found(topology, design, size(stages) + sum(map(area, design.cin)) + (area(n.choke) if n.choke else 0)))
        if not design.warnings:
            break
    return min(done, key=lambda f: f.rank, default=None)
