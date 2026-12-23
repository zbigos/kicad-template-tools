# fpga/xilinx

One folder per device family.

| Folder | Makes | Devices |
|---|---|---|
| [`artix7/`](artix7/) | supply pins grouped by rail, and their decoupling | XC7A15T to XC7A200T, every package KiCad has a symbol for |
| [`artix7_io/`](artix7_io/) | every signal pin, sorted by interface, from a pinout made with [xilinx-ballout-tools](https://github.com/zbigos/xilinx-ballout-tools) | the same |

## Adding a family

Give it its own folder: other families have other supplies and capacitor tables. Copy `artix7/` and replace the table (`ug483.py`), the allowed voltages and the mapping from pin names to rails (`net_of()`). Take the counts from the vendor's guide and check a few rows against a second reading: a shifted column is easy to miss. Add the folder to `mypy_path` in `pyproject.toml` and to `tests/helpers.py`.
