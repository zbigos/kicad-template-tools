# power/linear

Linear regulator templates, one folder per part number.

| Folder | Regulator | Use it for | Enable | Extras |
|---|---|---|---|---|
| [`TPS51200DRC/`](TPS51200DRC/) | TI TPS51200DRC | VTT and VREF of DDR2, DDR3, DDR3L and DDR4 | VIN, or a net | PGOOD |
| [`TPS7A3001DGN/`](TPS7A3001DGN/) | TI TPS7A3001 | negative rail, 200 mA, low noise | always on, or a net | NR/SS, CFF |
| [`TPS7A3301RGW/`](TPS7A3301RGW/) | TI TPS7A3301 | negative rail, 1 A, low noise | always on, or a net | NR/SS, CFF |
| [`TPS72301DBV/`](TPS72301DBV/) | TI TPS72301 | negative rail, 200 mA, up to -10 V in | always on, or a net | CFF |
| [`LM2991S/`](LM2991S/) | TI LM2991 | negative rail, 1 A | always on, or a net | polymer capacitors |

Options, dividers, part numbers, text sizes and net names work as in [`../switching/`](../switching/README.md#what-the-templates-have-in-common).

The negative regulators share [`kicad_negldo/`](kicad_negldo/): options and checks in `regulator.py`, the layout in `drawing.py`. Each folder holds only the datasheet limits and defaults.

## Adding a regulator

1. Create `<part number>/` with `<name>_gen.py` (options, limits, checks) and `<name>_drawing.py` (symbol, layout). Copy `TPS51200DRC/` and subclass `Regulator` from [`common/`](../../common/).
2. Put the datasheet limits at the top as constants, with the document and revision.
3. Add the folder to `mypy_path` in `pyproject.toml` and to `tests/helpers.py`, and tests to `tests/test_linear.py`.
4. Generate the example into the folder, check its connections in KiCad, and add a picture.
5. Write the folder's README and add a row to the tables here and in the top-level README.
