"""Reads the pinout.csv of xilinx-ballout-tools: which ball every port is on, and what it is for."""
import csv
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from kicad_blocks import DesignError

COLUMNS = ("port", "ball", "block", "role", "dir", "iostandard")


@dataclass(frozen=True)
class Port:
    name: str                   # as in the HDL: ddr3_dq[0]
    ball: str
    block: str                  # the interface it belongs to
    role: str                   # dq, dqs, dm, ck, addr, sysclk, gt, refclk, data, clock, gpio, config, strap
    dir: str                    # in, out, inout
    std: str                    # I/O standard, empty for transceivers and configuration pins

    @property
    def base(self) -> str:
        """The name without its index and the name of its block."""
        name = re.sub(r"\[\d+\]$", "", self.name)
        return name[len(self.block):].lstrip("_") if name.startswith(self.block) else name

    @property
    def index(self) -> int | None:
        m = re.search(r"\[(\d+)\]$", self.name)
        return int(m[1]) if m else None


def read_pinout(path: Path) -> list[Port]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f, restval=""))
    if not rows or (missing := [c for c in COLUMNS if c not in rows[0]]):
        raise DesignError([f"{path}: needs the columns {', '.join(COLUMNS)}, as `ballout` writes them."
                           + (f" Missing: {', '.join(missing)}." if rows else "")])
    ports = [Port(*(r[c].strip() for c in COLUMNS)) for r in rows if r["ball"].strip()]
    errors = [f"{path}: {p.name} has no block or role. Run `ballout render` on the pinout to fill them in."
              for p in ports if not (p.block and p.role)]
    for what, count in (("port", Counter(p.name for p in ports)), ("ball", Counter(p.ball for p in ports))):
        errors += [f"{path}: {what} {name} is listed twice." for name, n in count.items() if n > 1]
    if errors:
        raise DesignError(errors)
    return ports


def pairs(ports: list[Port]) -> dict[str, tuple[str, str]]:
    """Port name -> name without the polarity, "P" or "N", for the ports of differential pairs."""
    names = {p.name for p in ports}
    out = {}
    for p in ports:
        m = re.fullmatch(r"(.*?)(_?)([pn])((?:\[\d+\])?)", p.name)
        if m and m[1] + m[2] + {"p": "n", "n": "p"}[m[3]] + m[4] in names:
            out[p.name] = m[1] + m[4], m[3].upper()
    return out
