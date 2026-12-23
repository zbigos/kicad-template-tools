# power/linear

Linear regulator templates, one folder per part number.

| Folder | Regulator | Use it for | Enable | Extras |
|---|---|---|---|---|
| [`TPS51200DRC/`](TPS51200DRC/) | TI TPS51200DRC | VTT and VREF of DDR2, DDR3, DDR3L and DDR4 | VIN, or a net | PGOOD |

Options, dividers, part numbers, text sizes and net names work as in [`../switching/`](../switching/README.md#what-the-templates-have-in-common).

## Adding a regulator

1. Create `<part number>/` with `<name>_gen.py` (options, limits, checks) and `<name>_drawing.py` (symbol, layout). Copy `TPS51200DRC/` and subclass `Regulator` from [`common/`](../../common/).
2. Put the datasheet limits at the top as constants, with the document and revision.
3. Add the folder to `mypy_path` in `pyproject.toml` and to `tests/helpers.py`, and tests to `tests/test_linear.py`.
4. Generate the example into the folder, check its connections in KiCad, and add a picture.
5. Write the folder's README and add a row to the tables here and in the top-level README.
