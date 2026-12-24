"""The supply filter for a board: with the capacitors that the chips add behind it, and the designators that follow."""
from dataclasses import dataclass, field, replace

from filter_gen import RailFilter
from kicad_blocks import cap
from kicad_filter.model import Section, Z
from kicad_filter.parts import Bead, Side


@dataclass
class BoardFilter(RailFilter):
    behind: list[str] = field(default_factory=list)     # MPNs at the load. They count in every result, but aren't drawn

    def __post_init__(self) -> None:
        self.at_load = tuple(cap(c) for c in self.behind)
        super().__post_init__()

    def model(self, parasitics: bool = True, side: Side = (0, 0)) -> tuple[Z, list[Section]]:
        chain = self.chain
        self.chain = [*chain[:-1], replace(chain[-1], caps=chain[-1].caps + self.at_load)]
        try:
            return super().model(parasitics, side)
        finally:
            self.chain = chain

    def next_refs(self) -> dict[str, int]:
        """The first free designators behind this filter."""
        coils = [p for s in self.chain for p in (s.coil, s.lp) if p]
        beads = sum(isinstance(p, Bead) for p in coils)
        return {"ref_r": self.ref_r + sum(p is not None for s in self.chain for p in (s.r, s.rd, s.rp, s.rn)),
                "ref_c": self.ref_c + len(self.cin) + sum(len(s.caps) + len(s.cd) + bool(s.cn) for s in self.chain),
                "ref_l": self.ref_l + len(coils) - beads, "ref_fb": self.ref_fb + beads}
