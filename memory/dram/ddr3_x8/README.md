# DDR3 x8

One to four DDR3 or DDR3L x8 chips (78 balls) on one channel. The chips share clock, address and control. Each has its own byte of DQ, with DQS and DM. The default is a 16-bit channel: U2 on DQ0-7 and U3 on DQ8-15.

![Default schematic](ddr3_memory.png)

```sh
python3 ddr3_gen.py                                                # the example in this folder
python3 ddr3_gen.py --dq 8-15 -o ddr3.kicad_sch                    # one chip, on the second byte
python3 ddr3_gen.py --dq 0-7 8-15 16-23 24-31 --address-type hierarchical -o ddr3_x32.kicad_sch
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
| `--channel` | CH0 | start of every signal name |
| `--address-bits` | 16 | 16 for 4 and 8 Gb, 15 for 2 Gb, 14 for 1 Gb. The other pins are left open |
| `--address-type` | global | label of the A and BA buses: `local`, `hierarchical` or `global` |
| `--control-type` | global | the same for clock, commands, CKE, CS, ODT and reset |
| `--dq-type` | local | the same for DQ, DQS and DM |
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

Names start with `--channel`.

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `CH0_A[0..15]`, `CH0_BA[0..2]` | bus label, `--address-type` | in | members are `CH0_A0`, `CH0_A1`, ... |
| `CH0_CK_P`, `CH0_CK_N`, `CH0_CKE`, `CH0_CS_N`, `CH0_ODT`, `CH0_RAS_N`, `CH0_CAS_N`, `CH0_WE_N`, `CH0_RESET_N` | label, `--control-type` | in | shared by all chips |
| `CH0_DQ0` ..., `CH0_DQS0_P`, `CH0_DQS0_N`, `CH0_DM0` | label, `--dq-type` | both | one byte per chip |
| `+1V35` | power symbol | in | `--vdd-net` |
| `VREF_0V675` | power symbol | in | `--vref-net` |
| `GND` | power symbol | | |
| `U2_ZQ` | local label | inner | |

How the bus labels connect to other sheets:

- **global:** also connects to single global labels. `CH0_A[0..15]` here and `CH0_A0` on the FPGA's sheet are one net.
- **hierarchical:** add the sheet pin `CH0_A[0..15]`, and give the bus between the sheets a label in the parent sheet.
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
