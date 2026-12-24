"""Net names and labels."""
import math

from kicad_blocks import Sheet


def short_mhz(mhz: float) -> str:
    """12 -> 12M, 156.25 -> 156M25: for net names, like +3V3"""
    whole, _, fraction = f"{mhz:.6f}".rstrip("0").partition(".")
    return f"{whole}M{fraction}"


def width(name: str, size: float = 1.27) -> float:
    """Room for a label, rounded up to the grid."""
    return math.ceil((0.95 * size * len(name) + 1.27) / 1.27) * 1.27


def draw_label(s: Sheet, name: str, kind: str, x: float, y: float) -> float:
    """An output label at the end of a wire that starts at x. Returns where the wire ends."""
    local = kind == "local"
    end = x + (width(name) + 1.27 if local else 2.54)
    s.wire((x, y), (end, y))
    if local:
        s.label(name, end, y, end=True)         # on the end of the wire, or ERC calls that unconnected
    else:
        s.port(name, kind, end, y, output=True)
    s.xs.append(end + (0 if local else width(name) + 2.54))
    return end


def draw_input(s: Sheet, name: str, kind: str, x: float, y: float) -> float:
    """An input label at the start of a wire. Returns where the wire has to go on."""
    s.port(name, kind, x, y)
    return x + (width(name) if kind == "local" else 2.54)
