"""Code shared by the clock templates.

labels      net names such as CLK_156M25, room for them, input and output labels
oscillator  options, supply and enable checks of the oscillators
drawing     the oscillator with its supply, bypass capacitors and enable
pair        a differential pair with its terminations, coupling capacitors and net class
"""
from .drawing import draw_oscillator
from .labels import draw_input, draw_label, short_mhz, width
from .oscillator import Oscillator
from .pair import Pair, between

__all__ = ["Oscillator", "Pair", "between", "draw_input", "draw_label", "draw_oscillator", "short_mhz", "width"]
