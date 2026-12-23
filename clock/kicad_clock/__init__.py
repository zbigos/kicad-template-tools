"""Code shared by the clock templates.

labels      net names such as CLK_156M25, room for them, input and output labels
oscillator  options, supply and enable checks of the oscillators
drawing     the oscillator with its supply, bypass capacitors and enable
pair        a differential pair with its terminations, coupling capacitors and net class
"""
from .drawing import draw_oscillator
from .labels import draw_input, draw_label, short_mhz, width
from .oscillator import Oscillator
from .pair import GAP, RAIL, REACH, WIDE, Pair, between, part_flat

__all__ = ["GAP", "RAIL", "REACH", "WIDE", "Oscillator", "Pair", "between", "draw_input", "draw_label", "draw_oscillator",
           "part_flat", "short_mhz", "width"]
