#!/usr/bin/env python3
"""Generate a checked passive supply filter (RC, LC, ferrite bead, damped, several stages) as a KiCad 10 schematic.

    python3 filter_gen.py                                           # 5 V, 1 A, damping factor 0.7
    python3 filter_gen.py --preset lc-3a-z1.0 --vin 3.3 -o filter.kicad_sch
    python3 filter_gen.py --vin 3.3 --iout 0.5 --stages "FB=BLM21SP601SN1D C=GRM21BR61A226ME44L RD=0R47 CD=2xGRM21BR61A226ME44L"

or, as a library:

    from filter_gen import RailFilter
    RailFilter(preset="lc-3a-z1.0", vin=3.3).write("filter.kicad_sch")

It also saves a plot of the gain and the output impedance next to the schematic. To get the parts from
requirements instead, use filter_calc.py. Invalid designs raise DesignError listing every problem found.
"""
import functools
import sys
from dataclasses import dataclass, field, replace
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parent), str(HERE.parents[3] / "common")]
from kicad_blocks import Block, Cap, DesignError, Node, Sheet, any_cap, main, rail_name, smallest_paper  # noqa: E402
from kicad_filter import checks, drawing  # noqa: E402
from kicad_filter.model import Response, Section, Z, coil, damping, gain_db, overshoot, res, response, si  # noqa: E402
from kicad_filter.parts import Bead, Side, Stage, choke, corners, front, input_caps, parse, sections  # noqa: E402
from kicad_filter.plot import plot  # noqa: E402
from kicad_filter.presets import PRESETS  # noqa: E402


@dataclass
class RailFilter(Block):
    PART, KEY, WHAT = "passive", "filter", "supply filter"

    preset: str = "lc-1a-z0.7"
    stages: list[str] = field(default_factory=list)     # replaces the preset; "L=<mpn> C=<mpn>,<mpn> RD=0R47 CD=<mpn>"
    vin: float | None = None            # V; None is that of the preset
    iout: float | None = None           # A; the same
    freq: float = 500e3                 # Hz, of the ripple to be filtered
    atten: float | None = None          # dB at freq that are needed at least
    freq2: float | None = None          # Hz, of a second requirement, such as the noise of the switching edges
    atten2: float | None = None         # dB at freq2 that are needed at least
    max_drop: float = 3.0               # % of vin
    min_damping: float = 0.45           # 0 allows an undamped filter
    load: str = "linear"                # "switching": also check that a converter behind it stays stable
    source_r: float = 0.0               # ohm, of whatever feeds the filter
    source_l: float = 0.0               # H, such as a cable
    input_caps: list[str] = field(default_factory=list)     # none given: one like C, if a coil or choke comes first; "none" leaves it out
    cm_choke: str | None = None         # common mode choke at the input; "none" drops that of the preset
    r_case: str = "0603"                # for resistors given as values
    ambient: float = 25.0
    vin_net: str | None = None
    vout_net: str | None = None
    gnd_in_net: str = "GND_IN"          # the return in front of the choke
    ref_l: int = 1
    ref_fb: int = 1
    ref_fl: int = 1                     # the choke
    ref_r: int = 1
    ref_c: int = 1                      # input capacitors first, then stage by stage
    ref_pwr: int = 1
    no_plot: bool = False
    strict: bool = False                # treat warnings as errors

    def __post_init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.saved: Path | None = None
        if not self.stages and self.preset not in PRESETS:
            raise DesignError([f"preset={self.preset!r}: use {', '.join(PRESETS)}, or give stages."])
        if self.stages and (self.vin is None or self.iout is None):
            raise DesignError(["vin, iout: give the voltage and the current of the rail."])
        chosen = PRESETS.get(self.preset, PRESETS[RailFilter.preset])
        self.chain = [parse(text, self.r_case) for text in self.stages or chosen.stages]
        self.volts = chosen.volts if self.vin is None else self.vin
        self.amps = chosen.amps if self.iout is None else self.iout
        wanted = self.cm_choke or (None if self.stages else chosen.choke)
        self.choke = choke(wanted) if wanted and wanted.lower() != "none" else None
        self.cin: list[Cap] = [any_cap(c) for c in self.input_caps if c.lower() != "none"] if self.input_caps else input_caps(self.chain, self.choke)
        self.in_rail = self.vin_net or rail_name(self.volts)
        self.out_rail = self.vout_net or f"{self.in_rail}_FILT"
        checks.ranges(self)
        self.stop_on_errors()
        for i, stage in enumerate(self.chain, 1):
            checks.one_stage(self, stage, f"Stage {i}, " if len(self.chain) > 1 else "")
        checks.common_mode(self)
        checks.voltages(self)
        checks.result(self)
        if self.strict:
            self.errors += self.warnings
        self.stop_on_errors()

    def stop_on_errors(self) -> None:
        if self.errors:
            raise DesignError(self.errors)

    # -- the model
    def model(self, parasitics: bool = True, side: Side = (0, 0)) -> tuple[Z, list[Section]]:
        """`side`: at which end of their tolerances L and C are."""
        out = sections(self.chain, self.volts, self.amps, parasitics, side, self.choke)
        if self.cin and (self.source_r or self.source_l):
            out.insert(0, front(self.cin, self.volts, parasitics))
        return coil(self.source_l, self.source_r), out

    @functools.cached_property
    def curve(self) -> Response:
        return response(*self.model())

    @functools.cached_property
    def undamped(self) -> Response | None:
        """The same filter without what damps it, for comparison: RD with CD, RP, and capacitors with an ESR."""
        def bare(s: Stage) -> Stage:
            ceramics = tuple(c for c in s.caps if c.esr is None)
            return replace(s, rd=None, cd=(), rp=None, lp=None, caps=ceramics or s.caps)
        chain = [bare(s) for s in self.chain]
        if chain == self.chain or not any(s.coil for s in chain):
            return None
        twin = object.__new__(RailFilter)
        twin.__dict__.update(self.__dict__, chain=chain)
        return response(*twin.model())

    def own_damping(self, side: Side = (0, 0)) -> float:
        """Of the filter itself: seen from the input capacitors, or from the source if there are none."""
        source, sections = self.model(parasitics=False, side=side)
        return damping(res(0), sections[-len(self.chain):]) if self.cin else damping(source, sections)

    @functools.cached_property
    def damping_factor(self) -> float:
        return self.own_damping()

    @functools.cached_property
    def front_damping(self) -> float:
        """Of the source's inductance with the input capacitors."""
        return damping(coil(self.source_l, self.source_r), [front(self.cin, self.volts, False)]) if self.cin and self.source_l else 1

    @functools.cached_property
    def damping_low(self) -> float:
        """With L and C at the ends of their tolerances."""
        return min(self.own_damping((a, b)) for a in (-1, 1) for b in (-1, 1))

    def attenuation_at(self, freq: float) -> tuple[float, float]:
        """dB: nominal, and with L and C at the ends of their tolerances where it is lowest."""
        return -gain_db(*self.model(), freq), min(-gain_db(*self.model(side=side), freq) for side in corners(self.chain))

    @property
    def attenuation(self) -> tuple[float, float]:
        """At freq."""
        return self.attenuation_at(self.freq)

    @property
    def drop(self) -> float:
        return self.amps * (sum(s.dc_ohms for s in self.chain) + (self.choke.dcr if self.choke else 0))

    @property
    def overshoot(self) -> float:
        """Share of a voltage step at the input, roughly."""
        return overshoot(self.damping_factor)

    # -- result
    @property
    def notes(self) -> list[str]:
        """Under the drawing."""
        (peak, at), (nominal, _) = self.curve.peak, self.attenuation
        lines = [f"-3 dB at {si(self.curve.corner, 'Hz')}, {-nominal:.0f} dB at {si(self.freq, 'Hz')}"
                 + (f", {-self.attenuation_at(self.freq2)[0]:.0f} dB at {si(self.freq2, 'Hz')}" if self.freq2 else ""),
                 f"damping factor {self.damping_factor:.2f}" + (f", peak +{peak:.1f} dB at {si(at, 'Hz')}" if peak > 0.1 else ", no peak"),
                 f"{si(self.drop, 'V')} drop at {self.amps:g} A"]
        if any(isinstance(s.coil, Bead) for s in self.chain):
            lines.append("bead: estimated, not measured")
        if self.choke:
            lines.append(f"common mode {self.choke.impedance.replace('Ohm', ' Ohm')}")
        return lines

    def summary(self) -> str:
        (peak, at), (nominal, worst), (z, z_at) = self.curve.peak, self.attenuation, self.curve.peak_zout
        lines = [f"{self.in_rail} ({self.volts:g} V) -> {self.out_rail}, up to {self.amps:g} A, {si(self.drop, 'V')} drop"
                 + (f", preset {self.preset}" if not self.stages else "")]
        if self.choke:
            leak = f"{si(self.choke.leakage, 'H')} leakage" if self.choke.leakage else "leakage inductance not given by the vendor, so left out"
            lines.append(f"  Choke: {self.choke}, common mode {self.choke.impedance}, {leak}. Join {self.gnd_in_net} and GND nowhere else")
        if self.cin:
            lines.append("  Input: " + ", ".join(f"{self.cin.count(c)}x {c}" for c in dict.fromkeys(self.cin)))
        lines += [f"  Stage {i}: {stage.text()}" for i, stage in enumerate(self.chain, 1)]
        second = f"; at {si(self.freq2, 'Hz')} {self.attenuation_at(self.freq2)[0]:.0f} and {self.attenuation_at(self.freq2)[1]:.0f} dB" if self.freq2 else ""
        lines += [f"  -3 dB at {si(self.curve.corner, 'Hz')}; at {si(self.freq, 'Hz')} {nominal:.0f} dB attenuation, {worst:.0f} dB over tolerances" + second,
                  "  Gain: " + ", ".join(f"{gain_db(*self.model(), f):.1f} dB at {si(f, 'Hz')}" for f in (1e4, 1e5, 1e6, 1e7)),
                  f"  Damping factor {self.damping_factor:.2f} ({self.damping_low:.2f} over tolerances), "
                  + (f"peak +{peak:.1f} dB at {si(at, 'Hz')}" if peak > 0.1 else "no peak")
                  + f", a step at the input overshoots by about {100 * self.overshoot:.0f} %",
                  f"  Output impedance: at most {si(z, 'Ohm')}, at {si(z_at, 'Hz')}"]
        if self.saved:
            lines.append(f"  Plot: {self.saved}")
        return "\n".join(lines + [f"  WARNING: {w}" for w in self.warnings])

    def write(self, path: str | Path, project: str | None = None) -> Path:
        out = super().write(path, project)
        if not self.no_plot:
            self.saved = out.with_suffix(".svg")
            self.saved.write_text(plot(self), encoding="utf-8")
        return out

    # -- drawing
    def inner_net(self, name: str) -> str:
        return f"{self.out_rail.lstrip('+')}_{name}"

    def library_symbol(self) -> Node | None:
        return None

    def draw(self, sheet: Sheet) -> None:
        drawing.draw(self, sheet)

    def seed(self, project: str) -> str:
        return f"{self.KEY}/{project}/{self.out_rail}"

    def paper(self, sheet: Sheet) -> str:
        return smallest_paper(sheet)


if __name__ == "__main__":
    main(RailFilter)
