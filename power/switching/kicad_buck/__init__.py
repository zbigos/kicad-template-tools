"""Shared code of the buck converter generators, on top of common/kicad_blocks.

checks      design checks that apply to any buck
converter   base class: resolves the parts, runs the checks
"""
from .converter import Converter

__all__ = ["Converter"]
