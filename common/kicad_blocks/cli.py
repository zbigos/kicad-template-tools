"""The command line, built from the fields of a template's dataclass."""
import argparse
import dataclasses
import os
import re
import sys
import typing
from collections.abc import Sequence
from pathlib import Path

from .block import Block

SHORT = {"input_caps": "--cin", "output_caps": "--cout"}      # flags that differ from the field


def expand(tokens: Sequence[str]) -> list[str]:
    """['2xGRM...', 'GRM...'] -> one entry per part"""
    out: list[str] = []
    for token in tokens:
        m = re.fullmatch(r"(\d+)x(.+)", token)
        out += [m[2]] * int(m[1]) if m else [token]
    return out


def _parser(cls: type[Block], fields: Sequence[dataclasses.Field[typing.Any]]) -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=f"Generate a checked {cls.PART} {cls.WHAT} for KiCad 10. "
                                            "Parts are gigalib part numbers.")
    p.add_argument("-o", "--output", default=f"{cls.KEY}_{cls.WHAT.split()[0]}.kicad_sch")
    p.add_argument("--paste", metavar="FILE", help="also write a fragment to paste into a schematic")
    p.add_argument("--gigalib", metavar="DIR", help="kicad-gigalib clone; default: $GIGALIB_DIR")
    hints = typing.get_type_hints(cls)
    for f in fields:
        flag = SHORT.get(f.name, "--" + f.name.replace("_", "-"))
        if f.default_factory is not dataclasses.MISSING:
            p.add_argument(flag, dest=f.name, nargs="+", metavar="VALUE",
                           help="default: " + " ".join(f.default_factory()))
        elif isinstance(f.default, bool):
            p.add_argument(flag, action="store_true", help="default: off")
        else:
            allowed = typing.get_args(hints[f.name]) or (hints[f.name],)    # float | None -> float
            kind = next(t for t in (str, int, float) if t in allowed)
            p.add_argument(flag, type=kind, help=f"default: {'auto' if f.default is None else f.default}")
    return p


def main(cls: type[Block], argv: Sequence[str] | None = None) -> None:
    assert dataclasses.is_dataclass(cls)
    fields = dataclasses.fields(cls)
    args = _parser(cls, fields).parse_args(argv)
    if args.gigalib:
        os.environ["GIGALIB_DIR"] = args.gigalib
    try:
        options = {f.name: getattr(args, f.name) for f in fields if getattr(args, f.name) is not None}
        options = {k: expand(v) if isinstance(v, list) else v for k, v in options.items()}
        design = cls(**options)
        out = design.write(args.output)
        if args.paste:
            Path(args.paste).write_text(design.clipboard(), encoding="utf-8")
    except (ValueError, OSError) as e:
        sys.exit(f"error: {e}")
    print(design.summary())
    print(f"wrote {out}" + (f" and {args.paste}" if args.paste else ""))
