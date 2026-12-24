# DDR3 x8

One to four DDR3 or DDR3L x8 chips (78 balls) on one channel. The chips stand side by side and share one bus of clock, address and control. Each has a bus of its own for one byte of DQ, with DQS and DM. The default is a 16-bit channel: U2 on DQ0-7 and U3 on DQ8-15.

![Default schematic](ddr3_memory.png)

```sh
python3 ddr3_gen.py                                                # the example in this folder
python3 ddr3_gen.py --dq 8-15 -o ddr3.kicad_sch                    # one chip, on the second byte
python3 ddr3_gen.py --dq 0-7 8-15 16-23 24-31 --bus-type hierarchical -o ddr3_x32.kicad_sch
```

```python
from ddr3_gen import Ddr3
memory = Ddr3(dq=["0-7", "8-15"], channel="CH1", ref_u=7)
print(memory.summary())
memory.write("ddr3.kicad_sch")
```

## Options

This is the complete list. In Python the same names are fields of `Ddr3`, with underscores. MPN means a gigalib part number, and `4xMPN` repeats one.

| Option | Default | Notes |
|---|---|---|
| `--dq` | `0-7 8-15` | one range per chip, for 1 to 4 chips. Each is a whole byte: 0-7, 8-15, 16-23, ... Any order, gaps allowed. DQS and DM get the number of the byte |
| `--part` | MT41K512M8DA-107:P (4Gb x8 DDR3L) | text shown as the part number |
| `--channel` | CH0 | name of the buses and start of every signal name |
| `--address-bits` | 16 | 16 for 4 and 8 Gb, 15 for 2 Gb, 14 for 1 Gb. The other pins are left open |
| `--bus-type` | global | label of the shared bus: `local`, `hierarchical` or `global` |
| `--dq-type` | local | the same for the DQ bus of each chip |
| `--bus-alias` | DDR3 | short name for the members of the shared bus. A chip's DQ bus adds its byte: `DDR3_B0`. With `""` the labels list all members and no alias is needed |
| `--vdd` | 1.35 | V. 1.35 for DDR3L, 1.5 for DDR3 |
| `--vdd-net` | from `--vdd` (`+1V35`) | supply of VDD and VDDQ |
| `--vref-net` | from `--vdd` (`VREF_0V675`) | reference, the same name as in the TPS51200 template |
| `--vdd-caps` | 4x GRM155R61C105KA12D (1 uF), 8x GRM155R71C104KA88D (100 nF) | MPNs, per chip |
| `--vref-caps` | 2x GRM155R71C104KA88D (100 nF) | MPNs, per chip |
| `--zq` | ERJ2RKF2400X (240R) | MPN or value. 240 Ohm, 1 % |
| `--footprint` | `libs:FBGA-78_8.0x10.5mm_Layout2x3x13_P0.8mm_NSMD0.33mm` | KiCad's own is `Package_BGA:Micron_FBGA-78_8x10.5mm_Layout9x13_P0.8mm` |
| `--strict` | off | warnings become errors |
| `--ref-u` | 2 | first chip; the others count up |
| `--ref-r` | 1 | ZQ resistor of the first chip |
| `--ref-c` | 1 | first capacitor. Chip by chip: VREF, then VDD |
| `--ref-pwr` | 1 | first `#PWR` symbol |

Files (command line only; in Python use `write()`, `clipboard()` and `summary()`):

| Option | Default | Notes |
|---|---|---|
| `-o`, `--output` | `ddr3_memory.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into an open schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Nets

Buses are KiCad group buses, so their nets are named `CH0.A0`, with a dot.

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `CH0{DDR3}` | bus label, `--bus-type` | in | `CH0.A0` ..., `CH0.BA0` ..., `CH0.CK_P`, `CH0.CK_N`, `CH0.CKE`, `CH0.CS_N`, `CH0.ODT`, `CH0.RAS_N`, `CH0.CAS_N`, `CH0.WE_N`, `CH0.RESET_N`. Shared by all chips |
| `CH0{DDR3_B0}` ... | bus label, `--dq-type` | both | one per chip. Byte 0: `CH0.DQ0` to `CH0.DQ7`, `CH0.DQS0_P`, `CH0.DQS0_N`, `CH0.DM0` |
| `+1V35` | power symbol | in | `--vdd-net` |
| `VREF_0V675` | power symbol | in | `--vref-net` |
| `GND` | power symbol | | |
| `U2_ZQ` | local label | inner | |

**Bus aliases.** `DDR3` and `DDR3_B0` stand for lists of members. KiCad 10 keeps them in the project, so a pasted block (`--paste`) comes without them, and its buses then don't connect to other sheets. Add them once per project, under Schematic Setup > Bus Alias Definitions. All channels use the same ones:

| Alias | Members |
|---|---|
| `DDR3` | `A[0..15] BA[0..2] CK_P CK_N CKE CS_N ODT RAS_N CAS_N WE_N RESET_N` |
| `DDR3_B0` | `DQ[0..7] DQS0_P DQS0_N DM0` |
| `DDR3_B1` | `DQ[8..15] DQS1_P DQS1_N DM1` |
| `DDR3_B2` | `DQ[16..23] DQS2_P DQS2_N DM2` |
| `DDR3_B3` | `DQ[24..31] DQS3_P DQS3_N DM3` |

The summary prints the ones a design needs. A written `.kicad_sch` includes them.

[`artix7_io`](../../../fpga/xilinx/artix7_io/) draws the FPGA side of all these buses, with the same names. Its labels are global unless told otherwise, so use `--dq-type global` here.

How the bus labels connect to other sheets:

- **global:** also connects to single global labels. `CH0{DDR3}` here and `CH0.A0` on the FPGA's sheet are one net.
- **hierarchical:** add the sheet pin `CH0{DDR3}`, and give the bus between the sheets a label in the parent sheet.
- **local:** only on the same sheet.

## Checks

- **Errors:** more than 4 chips, a DQ range that is not a whole byte or given twice, VDD other than 1.35 or 1.5 V, unknown label type, ZQ resistor not 240 Ohm 1 %, capacitor rated below its rail, supplies with the same name.
- **Warnings:** 370 nF or more on VREF in total. A TPS51200 allows less than 470 nF, and 100 nF of that sits at the regulator. **The default of two chips has 400 nF and prints this warning.** 47 nF parts solve it: `--vref-caps 2xGCM155R71C473KA37D`.

## Not included

- **Termination.** Clock, address and control end in resistors after the last chip, to VTT. Values and order depend on the routing.
- **A second rank.** All chips share CS, CKE and ODT.
- **DQ swapping within a byte.** DQ0 of the chip goes to the lowest DQ of its range. Swap by hand once the board is routed.
- **TDQS.** The NF/TDQS# pin is left open.

## Sources

Micron 4Gb x4, x8, x16 DDR3L SDRAM, Rev. H 4/13 (supply, addressing, ZQ, ballout). The limit on VREF capacitance is from TI SLUS812E. The amount of decoupling is not from a datasheet: it is what the original board uses.

The symbol is `a7_board:DDR3_x8_FBGA78`, embedded in the schematic. KiCad has none for this package. Replace an older one of the same name in your library, or KiCad's ERC will report a mismatch.
