"""The gain and the output impedance of a filter over frequency, as an SVG."""
import math
from collections.abc import Callable, Sequence
from html import escape
from typing import TYPE_CHECKING

from filter_model import si

if TYPE_CHECKING:
    from filter_gen import RailFilter

WIDTH, LEFT, RIGHT, PANEL, TOP, GAP = 820, 78, 36, 250, 92, 74
INK, SOFT, GRID, AXIS, BLUE, ORANGE = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#257de0", "#f47230"
F_LOW, F_HIGH = 100.0, 1e8
Curve = Sequence[tuple[float, float]]


def _x(f: float) -> float:
    return LEFT + (WIDTH - LEFT - RIGHT) * math.log10(f / F_LOW) / math.log10(F_HIGH / F_LOW)


def _text(x: float, y: float, text: str, anchor: str = "start", color: str = SOFT, size: int = 12, weight: int = 400) -> str:
    return (f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" fill="{color}" font-size="{size}" '
            f'font-weight="{weight}">{escape(text)}</text>')


def _label(x: float, y: float, text: str, anchor: str) -> list[str]:
    """Text over the curves, on a white outline of itself. As two elements, because not every viewer knows paint-order."""
    front = _text(x, y, text, anchor, INK)
    return [front.replace("<text ", '<text stroke="#ffffff" stroke-width="4" stroke-linejoin="round" '), front]


def _line(x1: float, y1: float, x2: float, y2: float, color: str, extra: str = "") -> str:
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{color}" {extra}/>'


def _hz(f: float) -> str:
    return f"{f / 1e6:g} MHz" if f >= 1e6 else f"{f / 1e3:g} kHz" if f >= 1e3 else f"{f:g} Hz"


def _ohm(z: float) -> str:
    return f"{z * 1e3:g} m\u03a9" if z < 0.999 else f"{z / 1e3:g} k\u03a9" if z > 999 else f"{z:g} \u03a9"


def _panel(top: float, title: str, ticks: Sequence[tuple[float, str]], y: Callable[[float], float],
           curves: Sequence[tuple[Curve, str]], clip: str) -> list[str]:
    out = [_text(LEFT, top - 12, title, color=INK, size=13, weight=600)]
    for value, label in ticks:
        out += [_line(LEFT, y(value), WIDTH - RIGHT, y(value), GRID), _text(LEFT - 8, y(value) + 4, label, "end")]
    for i in range(round(math.log10(F_HIGH / F_LOW)) + 1):
        f = F_LOW * 10 ** i
        out += [_line(_x(f), top, _x(f), top + PANEL, GRID), _text(_x(f), top + PANEL + 18, _hz(f), "middle")]
    out.append(_line(LEFT, top + PANEL, WIDTH - RIGHT, top + PANEL, AXIS))
    out.append(f'<clipPath id="{clip}"><rect x="{LEFT}" y="{top}" width="{WIDTH - LEFT - RIGHT}" height="{PANEL}"/></clipPath>')
    for curve, color in curves:
        points = " ".join(f"{_x(f):.1f},{y(v):.1f}" for f, v in curve if F_LOW <= f <= F_HIGH)
        out.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2" stroke-linejoin="round" '
                   f'clip-path="url(#{clip})"/>')
    return out


def plot(d: "RailFilter") -> str:
    shown = [(d.undamped, ORANGE)] if d.undamped else []
    shown.append((d.curve, BLUE))
    height = TOP + 2 * PANEL + GAP + 34
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {height}" font-family="system-ui, Segoe UI, Helvetica, Arial, sans-serif">',
           f'<rect width="{WIDTH}" height="{height}" fill="#ffffff"/>',
           _text(LEFT, 26, f"{d.in_rail} to {d.out_rail}: damping factor {d.damping_factor:.2f}, "
                           f"{-d.attenuation[0]:.0f} dB at {si(d.freq, 'Hz')}", color=INK, size=16, weight=600)]
    if d.undamped:
        for x, color, name in ((LEFT, BLUE, "this filter"), (LEFT + 110, ORANGE, "without its damping parts")):
            out += [_line(x, 48, x + 18, 48, color, 'stroke-width="2"'), _text(x + 24, 52, name)]

    # Gain
    top_db = max(10.0, 10 * math.ceil(max(max(r.gain) for r, _ in shown) / 10))
    low_db = max(-140.0, min(-60.0, 20 * math.floor(min(g for f, g in zip(d.curve.freqs, d.curve.gain) if f >= F_LOW) / 20)))

    def y_db(v: float) -> float:
        return TOP + PANEL * (top_db - v) / (top_db - low_db)
    ticks = [(float(v), f"{v:g} dB".replace("-", "\u2212")) for v in range(int(low_db), int(top_db) + 1) if v % 20 == 0]
    out += _panel(TOP, "Gain from input to output", ticks, y_db, [(list(zip(r.freqs, r.gain)), c) for r, c in shown], "a")
    marks = []
    for freq, needed in ((d.freq, d.atten), (d.freq2, d.atten2)):
        if not freq:
            continue
        got = d.attenuation_at(freq)[0]
        marks.append((freq, -got, "end", -10, 14) if needed is not None else (freq, -got, "start", 10, -8))
        if needed is not None and F_LOW <= freq <= F_HIGH:              # a bar over the frequency; the curve must be below it
            a, b, y = _x(freq) - 45, min(_x(freq) + 45, WIDTH - RIGHT), y_db(-needed)
            out += [_line(a, y, b, y, INK, 'stroke-width="2"'),
                    _text(a + 45, y - 7, f"needed: \u2212{needed:g} dB", "start" if freq < 3e7 else "end")]
    if d.curve.peak[0] > 0.1:
        marks.append((d.curve.peak[1], d.curve.peak[0], "end", -10, 20))
    for f, g, anchor, dx, dy in marks:
        if F_LOW <= f <= F_HIGH and g >= low_db:
            out += [f'<circle cx="{_x(f):.1f}" cy="{y_db(g):.1f}" r="4.5" fill="{BLUE}" stroke="#ffffff" stroke-width="2"/>',
                    *_label(_x(f) + dx, y_db(g) + dy, f"{g:+.1f} dB at {si(f, 'Hz')}".replace("-", "\u2212"), anchor)]

    # Output impedance
    top2 = TOP + PANEL + GAP
    values = [z for r, _ in shown for f, z in zip(r.freqs, r.zout) if f >= F_LOW]
    high = math.ceil(math.log10(max(values)))
    low = max(high - 5, math.floor(math.log10(min(values))))

    def y_z(z: float) -> float:
        return top2 + PANEL * (high - math.log10(z)) / (high - low)
    out += _panel(top2, "Output impedance", [(10.0 ** e, _ohm(10.0 ** e)) for e in range(low, high + 1)], y_z,
                  [(list(zip(r.freqs, r.zout)), c) for r, c in shown], "b")
    if d.load == "switching" and low < math.log10(d.volts / d.amps) < high:
        z = d.volts / d.amps
        out += [_line(LEFT, y_z(z), WIDTH - RIGHT, y_z(z), SOFT, 'stroke-width="1.5" stroke-dasharray="6 4"'),
                _text(LEFT + 6, y_z(z) - 6, f"input of the converter behind it: {si(z, 'Ohm')}")]
    return "\n".join([*out, "</svg>"]) + "\n"
