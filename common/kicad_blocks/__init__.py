"""Code shared by all templates.

values      E-series, reading and printing resistances, rail names, DesignError
parts       resistors, capacitors, inductors, crystals, oscillators and flash from gigalib
sexpr       KiCad's file format: parse, dump and common nodes
symbols     library symbols: from library files, power rails, ICs
sheet       places symbols and wires
banks       rows of decoupling capacitors
signals     buses with their labels, net class directives, boxes around groups of nets
block       base class of the templates: summary, schematic, clipboard, write
regulator   what regulators add to it: net names, dividers, voltage and thermal checks
cli         the command line, built from a template's fields

Every R, L and C is a part number in https://github.com/zbigos/kicad-gigalib. Point
GIGALIB_DIR (the variable KiCad uses for the 3D models) at a clone of it, or clone it
next to this repository.
"""
from .block import Block, smallest_paper
from .cli import main
from .parts import Cap, Divider, Inductor, Part, Resistor, any_cap, any_part, biased, cap, find_c0g, find_load_cap, inductor, library_part, resistor
from .regulator import Regulator
from .sexpr import Node, Q, effects
from .sheet import LEFT, PITCH, PORTS, Sheet, Text
from .symbols import Field, LibraryPin, Pin, gigalib_symbol, lib_symbol, library_pins, library_symbol, style
from .values import E96, DesignError, fmt_ohms, nearest, rail_name

__all__ = ["Block", "Cap", "DesignError", "Divider", "E96", "Field", "Inductor", "LibraryPin", "Node", "PORTS", "Part", "Pin",
           "Q", "Regulator", "Resistor", "LEFT", "PITCH", "Sheet", "Text", "any_cap", "any_part", "biased", "cap", "effects", "find_c0g", "find_load_cap",
           "fmt_ohms", "gigalib_symbol", "inductor", "lib_symbol", "library_part", "library_pins", "library_symbol", "main", "nearest", "rail_name",
           "resistor", "smallest_paper", "style"]
