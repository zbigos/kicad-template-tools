"""Shared by the templates of TI's LDOs, whose symbols, footprints and data come from gigalib.

choice      finds the part number for a voltage and a package
regulator   options and checks that every LDO has: ranges, dropout, capacitors, thermal
options     what some of them add: an output divider, an enable pin
ldo1117     what the TLV1117 and the LM1117 share
symbol      the IC, drawn from the pin list in gigalib
drawing     the layout
"""
from .choice import IcPart
from .drawing import NR_CAP, Layout
from .ldo1117 import Ldo1117
from .options import Adjustable, WithEnable
from .regulator import LinearRegulator

__all__ = ["Adjustable", "IcPart", "Layout", "Ldo1117", "LinearRegulator", "NR_CAP", "WithEnable"]
