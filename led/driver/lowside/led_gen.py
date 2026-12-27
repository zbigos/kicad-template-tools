#!/usr/bin/env python3
"""N LEDs from a supply rail, each through a resistor and switched by half a dual N-MOSFET.

    python3 led_gen.py                                   # 4 green LEDs on +5V, 2x2
    python3 led_gen.py --leds 8 --grid 2x2 --colours red green --order 2 1 4 3 6 5 8 7

The gates are the members of a bus. --order says which signal drives which position.
--grid counts dual MOSFET blocks. Grids too tall for one A4 sheet are written as several.
"""
import math
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[3] / "common"), str(HERE.parent)]
from kicad_blocks import (Block, DesignError, E96, Node, Part, Resistor, Sheet, fmt_ohms,  # noqa: E402
                          library_part, main, resistor)
from led_drawing import ROW, TOP, Led, buses, geometry, half  # noqa: E402

COLOURS = {"red": "RS", "superred": "SS", "amber": "AS", "yellow": "YS",
           "yellowgreen": "VS", "green": "GS", "blue": "BS"}
SIZES = {"0402": "40", "0603": "60", "0805": "80", "1206": "120"}
HEADROOM = 0.5      # V across the resistor, less makes the current depend on Vf too much


def number(text: str) -> float:
    """The first number of a gigalib field such as '3.2 V typ, 3.5 V max'."""
    m = re.search(r"\d+(\.\d+)?", text)
    assert m, text
    return float(m[0])


@dataclass
class Leds(Block):
    PART, KEY, WHAT = "LED", "led", "matrix with low-side switches"
    ref_pwr = 9000

    leds: int = 4
    grid: str | None = None             # COLUMNSxROWS of dual MOSFET blocks
    colours: list[str] = field(default_factory=lambda: ["green"])   # cycled over the positions
    size: str = "0603"
    rail: str = "+5V"
    vin: float | None = None            # volts of the rail; read from its name
    current: float = 2.0                # mA per LED
    mosfet: str = "PMGD175XNE"
    vgate: float = 3.3
    bus: str = "LED"
    bus_kind: str = "hierarchical"
    first: int | None = None            # number of the first gate signal, default ref_d
    order: list[str] = field(default_factory=list)     # signal of each position
    pulldown: str = "100k"              # or none
    gate_resistor: str = "100R"
    r_case: str = "0402"
    ref_d: int = 1
    ref_r: int = 1
    ref_q: int = 1

    def __post_init__(self) -> None:
        bad: list[str] = []
        self.page: int | None = None
        n = self.leds
        if n < 1:
            raise DesignError(["--leds must be at least 1."])
        pairs = (n + 1) // 2
        self.start = self.ref_d if self.first is None else self.first
        self.geo = geometry(f"{self.bus}{self.start + n - 1}", self.ref_r + 2 * n - 1)
        widest = int((285 - self.geo.x0) // self.geo.width)
        cols = max(1, min(math.isqrt(pairs), widest))
        a, _, b = (self.grid or f"{cols}x{math.ceil(pairs / cols)}").partition("x")
        self.cols, self.rows = int(a), int(b)
        if self.cols * self.rows < pairs or not 1 <= self.cols <= widest:
            bad.append(f"grid {a}x{b} must hold {pairs} duals, with 1 to {widest} columns.")
        # a third row only where it stays left of the title block
        self.per_sheet = 3 if self.geo.x0 + self.cols * self.geo.width < 180 else 2
        volts = self.vin
        if volts is None:
            volts = float(self.rail.lstrip("+").replace("V", ".").rstrip("."))
        self.volts = volts
        signals = list(range(self.start, self.start + n))
        self.signals = [int(v) for v in self.order] or signals
        if sorted(self.signals) != signals:
            bad.append(f"--order must list each of {signals[0]} to {signals[-1]} once.")
        if self.bus_kind not in ("local", "hierarchical", "global"):
            bad.append("--bus-kind is local, hierarchical or global.")
        if self.bus_kind == "local" and self.rows > self.per_sheet:
            bad.append("a local bus can't cross sheets: use hierarchical or global.")
        unknown = [c for c in self.colours if c not in COLOURS]
        if unknown or self.size not in SIZES:
            bad.append(f"colours: {', '.join(COLOURS)}; sizes: {', '.join(SIZES)}.")
        if bad:
            raise DesignError(bad)
        self.fet = self._mosfet(bad)
        self.kinds = {c: self._led(c, bad) for c in dict.fromkeys(self.colours)}
        if bad:
            raise DesignError(bad)
        self.series = resistor(self.gate_resistor, self.r_case)
        self.pd = None if self.pulldown == "none" else resistor(self.pulldown, self.r_case)

    def _mosfet(self, bad: list[str]) -> Part:
        part = library_part(self.mosfet, "mosfet")
        f = part.fields
        if not part.symbol.startswith("Nexperia_MOSFETs_Dual:") or f["Channel"] != "N":
            bad.append(f"{self.mosfet} is not a dual N-channel MOSFET.")
            return part
        threshold = max(float(v) for v in f["Vgs(th) min/typ/max"].split()[0].split("/")[-1:])
        if self.vgate < threshold + 0.5:
            bad.append(f"gate drive {self.vgate} V is too close to Vgs(th) max {threshold} V.")
        if self.vgate > number(f["Vgs max"]):
            bad.append(f"gate drive {self.vgate} V is above Vgs max of {self.mosfet}.")
        if self.volts > number(f["Vds"]):
            bad.append(f"the rail is above Vds of {self.mosfet}.")
        return part

    def _led(self, colour: str, bad: list[str]) -> tuple[Part, Resistor | None, float]:
        """The LED, its resistor (the next E96 value up) and the current with typical Vf."""
        tail = "73240" if self.size == "0402" else "75000"
        led = library_part(f"1500{SIZES[self.size]}{COLOURS[colour]}{tail}", "led")
        vf = number(led.fields["Forward voltage"])
        if self.volts - vf < HEADROOM:
            bad.append(f"{colour}: Vf {vf} V leaves less than {HEADROOM} V on {self.rail}.")
            return led, None, 0
        ideal = (self.volts - vf) / (self.current * 1e-3)
        scale = 10.0 ** (math.floor(math.log10(ideal)) - 2)
        value = next(v * scale for v in (*E96, 1000) if v * scale >= ideal * 0.999)
        r = resistor(round(value, 3), self.r_case)
        amps = (self.volts - vf) / r.ohms
        if amps * 1e3 > number(led.fields["Forward current max"]):
            bad.append(f"{colour}: {amps * 1e3:.1f} mA is above the LED's maximum.")
        rating = number(r.fields["Power"]) if "Power" in r.fields else 0.0
        if rating and amps ** 2 * r.ohms > rating * (1e-3 if "mW" in r.fields["Power"] else 1) / 2:
            bad.append(f"{colour}: the resistor runs above half its power rating.")
        return led, r, amps

    def cells(self) -> list[Led]:
        out = []
        for k in range(self.leds + self.leds % 2):
            used = k < self.leds
            led, r, _ = self.kinds[self.colours[k % len(self.colours)]]
            out.append(Led(led.symbol if used else None, {"Value": led.mpn, **led.fields}, self.ref_d + k,
                           r if used else None, self.ref_r + k, self.ref_q + k // 2, 1 + k % 2,
                           f"{self.bus}{self.signals[k]}" if used else "", self.pd,
                           self.ref_r + self.leds + k, self.series, self.ref_r + 2 * self.leds + k))
        return out

    def pages(self) -> int:
        return math.ceil(math.ceil((self.leds + 1) // 2 / self.cols) / self.per_sheet)

    @property
    def label(self) -> str:
        return f"{self.bus}[{self.start}..{self.start + self.leds - 1}]"

    def library_symbol(self) -> Node | None:
        return None

    def draw(self, sheet: Sheet) -> None:
        lowest: dict[int, int] = {}         # column -> lowest row drawn
        for k, c in enumerate(self.cells()):
            row, col = divmod(k // 2, self.cols)
            if self.page is not None:       # set by write(): one sheet of several
                if row // self.per_sheet != self.page:
                    continue
                row %= self.per_sheet
            if c.led:
                lowest[col] = max(lowest.get(col, 0), row)
            half(sheet, c, self.geo, self.fet, self.rail,
                 self.geo.x0 + self.geo.width * col, TOP + ROW * row)
        buses(sheet, self.geo, lowest, self.label, self.bus_kind)

    def seed(self, project: str) -> str:
        return f"{self.KEY}/{project}/{self.ref_d}/{self.bus}"

    def paper(self, sheet: Sheet) -> str:
        return "A4"

    def write(self, path: str | Path, project: str | None = None) -> Path:
        """One A4 sheet per 2 or 3 rows: name.kicad_sch, or name_1, name_2, ..."""
        path = Path(path)
        pages = self.pages()
        if pages == 1:
            return super().write(path, project)
        for page in range(pages):
            self.page = page
            out = path.with_name(f"{path.stem}_{page + 1}{path.suffix}")
            super().write(out, project or out.stem)
        self.page = None
        return path.with_name(f"{path.stem}_1{path.suffix}")

    def summary(self) -> str:
        lines = [f"{self.leds} LEDs, {self.cols}x{self.rows}, {self.rail}, bus {self.label}"]
        total = 0.0
        for colour, (led, r, amps) in self.kinds.items():
            assert r
            lines.append(f"  {colour}: {led.mpn}, {fmt_ohms(r.ohms)}, {amps * 1e3:.2f} mA (typ Vf)")
        for k in range(self.leds):
            total += self.kinds[self.colours[k % len(self.colours)]][2]
        lines.append(f"  all on: {total * 1e3:.1f} mA from {self.rail}")
        lines.append("WARNING: Vf is the datasheet value at 20 mA; at less current Vf is lower, "
                     "so the current is higher than calculated.")
        return "\n".join(lines)


if __name__ == "__main__":
    main(Leds)
