# memory/dram

One folder per kind of chip: generation and data width, since chips of one kind share their ballout.

| Folder | Chips | Per channel |
|---|---|---|
| [`ddr3_x8/`](ddr3_x8/) | DDR3 and DDR3L, x8, 78 balls | 1 to 4 chips, 8 to 32 bits |

They fit the other templates here: [`TPS51200DRC`](../../power/linear/TPS51200DRC/) makes VTT and VREF, and [`artix7`](../../fpga/xilinx/artix7/) the FPGA's side of the supply.

## Adding a chip

Give it its own folder and copy `ddr3_x8/`. Type the ballout as a grid in the drawing file (`BALLS`), so that it can be compared with the datasheet's figure line by line. Add the folder to `mypy_path` in `pyproject.toml` and to `tests/helpers.py`, and the template to `tests/test_drawing.py`.
