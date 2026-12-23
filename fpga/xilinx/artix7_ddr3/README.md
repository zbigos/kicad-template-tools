# Artix-7 DDR3 data bus

The FPGA side of a DDR3 data bus. You say which ball each signal is on, and it draws the data banks with their pins sorted: DQ, DQS and DM of a byte together, in the order of the memory chip's symbol, on a bus of their own. VREF has its capacitors next to the pins. The default is a 16-bit bus on bank 35 of an XC7A100T-2FGG484I.

![Default schematic](artix7_ddr3_data.png)

```sh
python3 artix7_ddr3_gen.py                                         # the example in this folder
python3 artix7_ddr3_gen.py --channel CH1 --pins DQ0=T1 DQ1=U1 ... DM1=W4 -o fpga_ddr3.kicad_sch
```

```python
from artix7_ddr3_gen import DataBanks
data = DataBanks(pins=["DQ0=N4", "DQ1=P1", ...], ref_u=3)
print(data.summary())
data.write("fpga_ddr3.kicad_sch")
```

## Options

This is the complete list. In Python the same names are fields of `DataBanks`, with underscores. MPN means a gigalib part number.

| Option | Default | Notes |
|---|---|---|
| `--part` | XC7A100T-2FGG484I | full part number, any Artix-7 that KiCad has a symbol for |
| `--pins` | 16 bits on bank 35, see below | `signal=ball`, separated by spaces: DQ0, DQS0_P, DQS0_N, DM0 and so on. Whole bytes, on one or more banks |
| `--channel` | CH0 | name of the buses and start of every signal name |
| `--dq-type` | local | label of each byte's bus: `local`, `hierarchical` or `global` |
| `--bus-alias` | DDR3 | short name for the members of a byte's bus, with the byte added: `DDR3_B0`. The same as in [`ddr3_x8`](../../../memory/dram/ddr3_x8/). With `""` the labels list all members and no alias is needed |
| `--netclass` | from `--channel` (`DDR3_CH0`) | gives the classes `DDR3_CH0_B0` and `DDR3_CH0_B0_DQS`. `""` leaves out directives and boxes |
| `--vref-net` | VREF_0V675 | reference, the same name as in the TPS51200 and DDR3 templates |
| `--vref-cap` | GCM155R71C473KA37D (47 nF) | MPN, one is placed per VREF pin. 22 to 470 nF |
| `--open-unused` | off | leaves the other pins of the banks open, to connect them by hand. Otherwise they are marked as unused |
| `--symbol-lib` | the copy in [`artix7/symbols/`](../artix7/symbols/) | KiCad's `FPGA_Xilinx_Artix7` library |
| `--footprint` | `Package_BGA:Xilinx_<package>` | |
| `--ref-u` | 1 | designator of the FPGA |
| `--ref-c` | 1 | first capacitor |
| `--ref-pwr` | 1 | first `#PWR` symbol |

Files (command line only; in Python use `write()`, `clipboard()` and `summary()`):

| Option | Default | Notes |
|---|---|---|
| `-o`, `--output` | `artix7_ddr3_data.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into an open schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

The default pinout:

| Byte | Byte group | DQ, lowest first | DQS_P, DQS_N | DM |
|---|---|---|---|---|
| 0 | T3 of bank 35 | N4 P1 M5 P6 N5 R1 M6 N2 | P5, P4 | P2 |
| 1 | T0 of bank 35 | C2 D2 B2 F3 B1 G1 A1 F1 | E1, D1 | E2 |

## Nets

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `CH0{DDR3_B0}` ... | bus label, `--dq-type` | both | one per byte. Byte 0: `CH0.DQ0` to `CH0.DQ7`, `CH0.DQS0_P`, `CH0.DQS0_N`, `CH0.DM0` |
| `VREF_0V675` | power symbol | in | `--vref-net` |
| `GND` | power symbol | | |

The names match the memory chips' in [`ddr3_x8`](../../../memory/dram/ddr3_x8/). Its README lists the **bus aliases** to add to the project when you paste a block, and explains how the bus labels connect to other sheets. If the chips are on another sheet, set `--dq-type` to the same value, `global` or `hierarchical`, in both.

**Net classes.** Every wire carries a net class directive: `DDR3_CH0_B0`, or `DDR3_CH0_B0_DQS` for the two strobes. The dashed boxes show the same. Define the classes and their rules in the board setup.

## Symbol

`a7_board:<device>-<package>_ddr3`, made from KiCad's own symbol. The data banks are sorted as described above; the rest is as in [`artix7`](../artix7/), with the same unit numbers. Both can be parts of one FPGA if `--part`, `--footprint` and `--ref-u` are the same. The supply pins, VCCO of the data banks included, come from there.

The symbol depends on the pinout. For two channels on one FPGA, run the script once per channel and give the second one another `--ref-c`. Channels can't share a bank.

## Checks

All of these are errors:

- unknown ball or not an I/O, ball or signal given twice, byte not complete
- a byte spread over more than one byte group, or two bytes in one
- DQS not on a DQS pair, or P and N swapped
- signal on a VREF pin
- VREF capacitor outside of 22 to 470 nF

## Not covered

- **Address, control and clock** of the FPGA side.
- **Total capacitance on VREF.** A TPS51200 allows less than 470 nF on it, all capacitors together: its own 100 nF, those at the memory chips and the ones here. The summary prints the amount here.
- **Internal VREF** instead of the pins, which the memory controller offers up to 800 Mb/s.
- **Bank voltage.** Set VCCO of the data banks in [`artix7`](../artix7/).
- **Everything else MIG checks**, such as which banks can work together. Verify the pinout there.

## Sources

AMD UG586, Bank and Pin Selection Guides for DDR3 Designs (byte groups, DQS, VREF); UG483, VREF Stabilization Capacitors; KiCad symbol library 7.0.11.
