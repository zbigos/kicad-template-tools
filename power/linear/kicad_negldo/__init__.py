"""Code shared by the negative linear regulator templates.

limits      what a datasheet says about a regulator
regulator   options, dividers and checks
drawing     the IC symbol and the layout of the schematic
"""
from .limits import Limits, Pinout
from .regulator import NegativeLdo, neg_rail

__all__ = ["Limits", "NegativeLdo", "Pinout", "neg_rail"]
