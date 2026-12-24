#!/usr/bin/env python3
"""Work out a supply filter from requirements: which topology, which parts, and the schematic and plot of it.

    python3 filter_calc.py --vin 5 --iout 1 --atten 40 --freq 500k
    python3 filter_calc.py --vin 3.3 --iout 0.3 --ripple-in 30m --ripple-out 100u --freq 2.2M --vout-net +3V3A
    python3 filter_calc.py --vin 12 --iout 2 --atten 50 --freq 400k --load switching --topology lc-esr
    python3 filter_calc.py --vin 12 --iout 2 --atten 40 --cm-ohms 500                    # board input, with a common mode choke
    python3 filter_calc.py --vin 5 --iout 1 --atten 40 --json

It tries every topology, prints the smallest filter of each that meets all requirements, and writes the best
one. All results are checked by RailFilter in filter_gen.py; the printed command makes the same filter again.
"""
import argparse
import json
import math
import os
import re
import shlex
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parent), str(HERE.parents[3] / "common")]
from filter_gen import RailFilter  # noqa: E402
from filter_search.find import Found, find  # noqa: E402
from filter_search.need import Need  # noqa: E402
from filter_search.pool import smallest_choke  # noqa: E402
from filter_search.topologies import TOPOLOGIES  # noqa: E402
from kicad_filter.checks import LOADS  # noqa: E402
from kicad_filter.model import si  # noqa: E402
from kicad_filter.parts import choke  # noqa: E402

CM_DROP = 0.6                           # share of the voltage drop that the choke may take
PREFIX = {"": 1.0, "u": 1e-6, "m": 1e-3, "k": 1e3, "M": 1e6}


def number(text: str) -> float:
    """'500k', '2.2M', '30m' or '5e5'"""
    m = re.fullmatch(r"([\d.]+(?:e[-+]?\d+)?)([umkM]?)", text)
    if not m:
        raise argparse.ArgumentTypeError(f"can't read {text!r}; use e.g. 500k, 2.2M, 30m")
    return float(m[1]) * PREFIX[m[2]]


def search(need: Need, topologies: Sequence[str] = ()) -> list[Found]:
    """The smallest filter of each topology that has one, the best first."""
    found = [find(need, t) for t in topologies or TOPOLOGIES]
    return sorted((f for f in found if f), key=lambda f: f.rank)


def command(design: RailFilter) -> str:
    """Makes the same filter with filter_gen.py."""
    stages = " ".join(shlex.quote(s) for s in design.stages)
    options = {"vin": design.volts, "iout": design.amps, "freq": design.freq, "atten": design.atten, "freq2": design.freq2, "atten2": design.atten2, "max-drop": design.max_drop,
               "min-damping": design.min_damping, "load": design.load, "ambient": design.ambient,
               "cm-choke": design.choke and design.choke.mpn, "vin-net": design.vin_net, "vout-net": design.vout_net}
    return f"python3 filter_gen.py --stages {stages} " + " ".join(f"--{k} {v:g}" if isinstance(v, float) else f"--{k} {v}" for k, v in options.items() if v is not None)


def as_data(f: Found) -> dict[str, Any]:
    d = f.design
    (peak, at), (nominal, worst), (z, z_at) = d.curve.peak, d.attenuation, d.curve.peak_zout
    return {"topology": f.topology, "cm_choke": d.choke and d.choke.mpn, "input_caps": [c.mpn for c in d.cin], "stages": d.stages, "area_mm2": round(f.area, 1), "drop_v": d.drop, "corner_hz": d.curve.corner,
            "attenuation_db": round(nominal, 1), "attenuation_worst_db": round(worst, 1),
            **({"attenuation2_worst_db": round(d.attenuation_at(d.freq2)[1], 1)} if d.freq2 else {}),
            "damping_factor": round(d.damping_factor, 3),
            "damping_factor_worst": round(d.damping_low, 3), "peak_db": round(max(0.0, peak), 2), "peak_hz": at, "zout_max_ohm": z,
            "zout_max_hz": z_at, "bead_estimated": f.rank[0], "warnings": d.warnings, "command": command(d)}


def table(found: Sequence[Found]) -> str:
    rows = [("topology", "area", "drop", "worst case", "-3 dB", "damping", "peak", "Zout max", "parts")]
    for f in found:
        d = f.design
        rows.append((f.topology, f"{f.area:.0f} mm2", si(d.drop, "V"), f"{-d.attenuation[1]:.0f} dB" + (f", {-d.attenuation_at(d.freq2)[1]:.0f} dB" if d.freq2 else ""), si(d.curve.corner, "Hz"),
                     f"{d.damping_factor:.2f}", f"{max(0.0, d.curve.peak[0]):.1f} dB", si(d.curve.peak_zout[0], "Ohm"),
                     f"{len(d.cin) + bool(d.choke) + sum(len(s.parts) for s in d.chain)}" + (", bead estimated" if f.rank[0] else "") + (", warnings" if d.warnings else "")))
    widths = [max(len(r[i]) for r in rows) for i in range(len(rows[0]))]
    return "\n".join("  ".join(cell.ljust(w) for cell, w in zip(r, widths)).rstrip() for r in rows)


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Work out a supply filter from requirements. Numbers can end in u, m, k or M.")
    p.add_argument("--vin", type=number, required=True, help="V, the rail")
    p.add_argument("--iout", type=number, required=True, help="A, its highest DC current")
    p.add_argument("--freq", type=number, default=500e3, help="Hz, of the ripple, usually the switching frequency; default: 500k")
    p.add_argument("--atten", type=number, help="dB needed at --freq; default: 40")
    p.add_argument("--freq2", type=number, help="Hz, of a second requirement, such as 30M for the noise of switching edges")
    p.add_argument("--atten2", type=number, help="dB needed at --freq2")
    p.add_argument("--ripple-in", type=number, help="V, with --ripple-out instead of --atten")
    p.add_argument("--ripple-out", type=number, help="V")
    p.add_argument("--damping", type=number, default=0.7, help="lowest damping factor, up to 1; default: 0.7")
    p.add_argument("--max-drop", type=number, default=3.0, help="%% of --vin; default: 3")
    p.add_argument("--cm-ohms", type=number, help="also a common mode choke, with at least this impedance at 100 MHz, such as 500")
    p.add_argument("--cm-choke", metavar="MPN", help="this choke instead")
    p.add_argument("--load", choices=LOADS, default="linear", help="switching: also keep a converter behind the filter stable")
    p.add_argument("--topology", nargs="+", choices=TOPOLOGIES, default=[], metavar="NAME",
                   help="only these: " + ", ".join(f"{k} ({v[0]})" for k, v in TOPOLOGIES.items()))
    p.add_argument("--ambient", type=float, default=25.0)
    p.add_argument("--r-case", default="0603", help="smallest case of the resistors; default: 0603")
    p.add_argument("--vin-net", help="default: from --vin")
    p.add_argument("--vout-net", help="default: --vin-net with _FILT")
    p.add_argument("--gnd-in-net", default="GND_IN", help="the return in front of the choke; default: GND_IN")
    for kind, name in (("l", "inductor"), ("fb", "bead"), ("fl", "choke"), ("r", "resistor"), ("c", "capacitor")):
        p.add_argument(f"--ref-{kind}", type=int, default=1, help=f"first {name}; default: 1")
    p.add_argument("-o", "--output", default="filter_supply.kicad_sch", help="the plot goes next to it, as .svg")
    p.add_argument("--paste", metavar="FILE", help="also write a fragment to paste into a schematic")
    p.add_argument("--json", action="store_true", help="print the results as JSON and write no files")
    p.add_argument("--gigalib", metavar="DIR", help="kicad-gigalib clone; default: $GIGALIB_DIR")
    return p


def _need(p: argparse.ArgumentParser, a: argparse.Namespace) -> Need:
    if (a.ripple_in is None) != (a.ripple_out is None) or (a.atten is not None and a.ripple_in is not None):
        p.error("give either --atten, or --ripple-in and --ripple-out")
    if min(a.vin, a.iout, a.freq, a.max_drop) <= 0 or not 0 <= a.damping <= 1:
        p.error("--vin, --iout, --freq and --max-drop must be above 0, and --damping from 0 to 1")
    if (a.freq2 is None) != (a.atten2 is None) or (a.freq2 is not None and a.freq2 <= 0):
        p.error("--freq2 and --atten2 belong together, and --freq2 must be above 0")
    atten = 40.0 if a.atten is None else a.atten
    if a.ripple_in is not None:
        if not 0 < a.ripple_out < a.ripple_in:
            p.error("--ripple-out must be below --ripple-in")
        atten = round(20 * math.log10(a.ripple_in / a.ripple_out), 1)
    picked = None
    if a.cm_choke:
        picked = choke(a.cm_choke)
    elif a.cm_ohms:
        picked = smallest_choke(a.cm_ohms, a.iout, a.vin, a.ambient, CM_DROP * a.max_drop / 100 * a.vin / a.iout)
        if not picked:
            raise ValueError(f"no common mode choke has {a.cm_ohms:g} Ohm at 100 MHz, carries {a.iout:g} A at {a.ambient:g} C and leaves "
                             f"enough of the voltage drop for the filter. Loosen one of them, or name a choke with --cm-choke.")
    return Need(a.vin, a.iout, atten, a.freq, a.damping, a.max_drop, a.load, a.ambient, a.r_case, a.freq2, a.atten2, picked)


def main(argv: Sequence[str] | None = None) -> None:
    p = _parser()
    a = p.parse_args(argv)
    if a.gigalib:
        os.environ["GIGALIB_DIR"] = a.gigalib
    try:
        need = _need(p, a)
        found = search(need, a.topology)
        if not found:
            sys.exit(f"error: no {'filter' if not a.topology else ' or '.join(a.topology)} gives {need.targets} for {need.iout:g} A "
                     f"with at most {need.max_drop:g} % drop and a damping factor of {need.damping:g}. Loosen one of them"
                     + (", or allow every topology." if a.topology else "."))
        if a.json:
            print(json.dumps([as_data(f) for f in found], indent=2))
            return
        best = found[0].design
        names = {"vin_net": a.vin_net, "vout_net": a.vout_net, "gnd_in_net": a.gnd_in_net, "cm_choke": best.cm_choke}
        refs = {f"ref_{k}": getattr(a, f"ref_{k}") for k in ("l", "fb", "fl", "r", "c")}
        design = RailFilter(stages=best.stages, vin=best.vin, iout=best.iout, freq=best.freq, atten=best.atten, freq2=best.freq2, atten2=best.atten2,
                            max_drop=best.max_drop,
                            min_damping=best.min_damping, load=best.load, ambient=best.ambient, r_case=best.r_case, **names, **refs)
        out = design.write(a.output)
        if a.paste:
            Path(a.paste).write_text(design.clipboard(), encoding="utf-8")
    except (ValueError, OSError) as e:
        sys.exit(f"error: {e}")
    print(f"Needed: {need.targets}, damping factor {need.damping:g}, at most {need.max_drop:g} % drop"
          + (f", common mode choke {need.choke}" if need.choke else "") + "\n")
    print(table(found) + f"\n\nBest: {found[0].topology}, {TOPOLOGIES[found[0].topology][0]}\n")
    print(design.summary() + f"\n  Again: {command(design)}")
    print(f"wrote {out}" + (f" and {a.paste}" if a.paste else ""))


if __name__ == "__main__":
    main()
