"""The connector symbols made by conn_symbols.py are KiCad's own. Needs the KiCad 10 symbol libraries:
set KICAD10_SYMBOL_DIR if they are not in the usual place. Skipped without them."""
import os
from pathlib import Path
from typing import Any

import conn_symbols as symbols
import pytest

from kicad_blocks.sexpr import dump, parse
from kicad_blocks.symbols import _block

LIBRARIES = Path(os.environ.get("KICAD10_SYMBOL_DIR", "/usr/share/kicad/symbols"))


def normal(node: Any) -> Any:
    """Numbers as numbers, so that 0 and 0.0 are the same."""
    if isinstance(node, list):
        return [normal(c) for c in node]
    try:
        return float(str(node))
    except ValueError:
        return str(node)


@pytest.mark.parametrize("shell", symbols.SHELLS)
def test_same_as_kicad(shell: str) -> None:
    library = symbols.lib_id(1, 1, "odd_even", shell).split(":")[0]
    path = LIBRARIES / f"{library}.kicad_sym"
    if not path.exists():
        pytest.skip(f"no {path}")
    text = path.read_text(encoding="utf-8")
    for rows, numbering in [(1, "odd_even"), *((2, n) for n in symbols.NUMBERINGS)]:
        for count in range(1, symbols.MAX_PER_ROW + 1):
            name = symbols.lib_id(rows, count, numbering, shell).split(":")[1]
            ours = normal(parse(dump(symbols.symbol(rows, count, numbering, shell))))
            ours[1] = name                          # embedded symbols carry the library's name too
            assert ours == normal(_block(text, name)), name
