"""Shared code of the buck converter generators.

values      E-series, reading and printing resistances, rail names, DesignError
parts       resistors, capacitors and inductors from gigalib
sexpr       KiCad's file format: parse, dump and common nodes
symbols     library symbols: gigalib's, power rails, hand-made ICs
sheet       places symbols and wires
checks      design checks that apply to any buck
converter   base class: resolves the parts, runs the checks, writes the schematic
cli         the command line, built from a converter's fields

Every R, L and C is a part number in https://github.com/zbigos/kicad-gigalib. Point
GIGALIB_DIR (the variable KiCad uses for the 3D models) at a clone of it, or clone it
next to this repository.
"""
from .cli import main
from .converter import Converter
from .parts import Cap, Divider, Inductor, Part, Resistor, biased, cap, inductor, resistor
from .sexpr import Node, Q, effects
from .sheet import PORTS, Sheet
from .symbols import Field, Pin, lib_symbol, style
from .values import DesignError, fmt_ohms, rail_name

__all__ = ["Cap", "Converter", "DesignError", "Divider", "Field", "Inductor", "Node", "PORTS", "Part",
           "Pin", "Q", "Resistor", "Sheet", "biased", "cap", "effects", "fmt_ohms", "inductor", "lib_symbol",
           "main", "rail_name", "resistor", "style"]
