"""Shared code of Raspberry Pi's microcontrollers, on top of common/kicad_blocks.

chip        what a chip is: pins, rows of its symbol, footprint
base        base class of the templates: options, names, checks that apply to all of them
gpio        reads what the GPIOs are used for
clock       crystal or oscillator: checks and drawing
layout      the drawing, except for the core supply
"""
from .base import Microcontroller
from .chip import Chip

__all__ = ["Chip", "Microcontroller"]
