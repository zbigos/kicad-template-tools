# kicad-template-tools

Scripts that generate ready-made KiCad 10 schematic blocks. You give the requirements (voltage, current, parts); a script checks them against the datasheet and writes a schematic, or explains why the design is not valid.

Resistors, capacitors, inductors and LDOs are real part numbers from [gigalib](https://github.com/zbigos/kicad-gigalib). Ratings, footprints and symbols are read from there.

## Find a template

| Path | Template | Input | Output |
|---|---|---|---|
| [`fpga/xilinx/artix7`](fpga/xilinx/artix7/) | Artix-7 supply pins and decoupling | device, VCCO of each bank, GTP supplies | rails wired, UG483 and UG482 capacitors |
| [`memory/dram/ddr3_x8`](memory/dram/ddr3_x8/) | one to four DDR3 x8 chips on a channel | DQ range of each chip | chips wired, address as buses |
| [`power/linear/LM1117`](power/linear/LM1117/) | LDO, 800 mA | up to 15 V | 1.8 to 13.8 V |
| [`power/linear/LM3480`](power/linear/LM3480/) | LDO, 100 mA | up to 30 V | 3.3, 5, 12 or 15 V |
| [`power/linear/TLV1117`](power/linear/TLV1117/) | LDO, 800 mA | up to 15 V | 1.5 to 13.8 V |
| [`power/linear/TLV767`](power/linear/TLV767/) | LDO, 1 A | 2.5 to 16 V | 0.8 to 14.6 V |
| [`power/linear/TPS51200DRC`](power/linear/TPS51200DRC/) | DDR termination (VTT, VREF), sinks and sources 3 A | 1.1 to 3.5 V, plus 3.3 V | 0.5 to 1.8 V |
| [`power/linear/TPS7A20`](power/linear/TPS7A20/) | low-noise LDO, 300 mA | 1.6 to 6 V | 0.8 to 5.5 V |
| [`power/linear/TPS7A47`](power/linear/TPS7A47/) | very low-noise LDO, 1 A | 3 to 35 V | 1.4 to 34 V |
| [`power/switching/AP61300Z6-7`](power/switching/AP61300Z6-7/) | buck, 3 A, 2.2 MHz | 2.4 to 5.5 V | 0.6 to 3.6 V |
| [`power/switching/MAX20408AFOE`](power/switching/MAX20408AFOE/) | buck, 8 A, 2.1 MHz | 3 to 36 V | 0.8 to 6 V |

## Quick start

Python 3.11 or newer, no packages to install. Clone gigalib next to this repository, or set `GIGALIB_DIR` to an existing clone.

```sh
git clone https://github.com/zbigos/kicad-gigalib
cd kicad-template-tools
python3 power/switching/AP61300Z6-7/ap61300_gen.py --vout 1.8 -o buck_1v8.kicad_sch
```

In KiCad, install gigalib's footprint libraries under their folder names. Its README explains how. The symbols are embedded in the generated schematic.

## Layout

```
<domain>/<type>/<part number>/    one template: script, README, example schematic and picture
<domain>/<type>/<package>/        code shared by the templates of that type
common/                           code shared by all templates
tests/                            checks that CI runs
```

Every level has a README. AI agents: read [AGENTS.md](AGENTS.md) first. To add or change a template, see [CONTRIBUTING.md](CONTRIBUTING.md).
