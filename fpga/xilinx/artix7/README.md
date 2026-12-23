# Artix-7 supply section

Every supply pin of an Artix-7 grouped onto its rail, plus the decoupling capacitors that UG483 asks for. You say which FPGA it is and what each VCCO bank runs at. The default is an XC7A100T-2FGG484I with DDR3L on banks 34 and 35 and 3.3 V on the others.

Supported:

- every Artix-7 KiCad has a symbol for (XC7A15T to XC7A200T, 27 symbols)
- VCCO set per bank; banks on the same net share a rail and its capacitors
- **GTP transceivers:** MGTAVCC and MGTAVTT with their capacitors, or tied to GND if unused
- **Line breaks:** a rail with more capacitors than fit in one line continues on the next, as often as needed

![Default schematic](artix7_power.png)

```sh
python3 artix7_gen.py                                          # the example in this folder
python3 artix7_gen.py --part XC7A35T-1CPG236C --vcco 0,14,16=3.3 34,35=1.8 -o fpga.kicad_sch
python3 artix7_gen.py --vcco 0,13,14,15,16=3.3 34,35=1.35@+1V35_DDR --extra 0.25 -o fpga.kicad_sch
python3 artix7_gen.py --mgtavcc-net +1V0_MGT --mgtavtt-net +1V2_MGT -o fpga.kicad_sch      # with GTPs
```

```python
from artix7_gen import Supplies
fpga = Supplies(part="XC7A35T-1CPG236C", vcco=["0,14,16=3.3", "34,35=1.8"], ref_u=3)
print(fpga.summary())
fpga.write("fpga.kicad_sch")
```

## Options

This is the complete list. In Python the same names are fields of `Supplies`, with underscores. MPN means a gigalib part number.

| Option | Default | Notes |
|---|---|---|
| `--part` | XC7A100T-2FGG484I | full part number. Device and package pick the symbol, the footprint and the capacitor counts |
| `--vcco` | `0,13,14,15,16=3.3 34,35=1.35` | `banks=volts` or `banks=volts@net`, separated by spaces. Every bank of the package must be there; the error names the missing ones. 1.2, 1.35, 1.5, 1.8, 2.5 or 3.3 V; bank 0 from 1.5 V |
| `--vccint`, `--vccbram` | 1.0, 1.0 | V |
| `--vccaux` | 1.8 | V. Also feeds VCCADC |
| `--vccint-net`, `--vccbram-net`, `--vccaux-net` | from the voltage (`+1V0`) | rail names |
| `--vccbatt-net` | GND | key memory battery |
| `--mgtavcc-net`, `--mgtavtt-net` | GND | GTP supplies, 1.0 V and 1.2 V. GND means that no transceiver is used. Give both nets to use them; their capacitors are then placed too |
| `--extra` | 0 | 0.25 places 25 % more of each value, rounded up |
| `--cap-680u` | 6TPE680MI | MPN, tantalum. XC7A200T only |
| `--cap-330u` | 4TPE330M | MPN, tantalum |
| `--cap-100u` | 6TPE100MPB | MPN, tantalum |
| `--cap-47u` | GRM32ER70J476KE20L | MPN, 1210 X7R |
| `--cap-4u7` | GRM188Z71A475KE15D | MPN, 0603 X7R |
| `--cap-0u47` | GRM155R71A474KE01D | MPN, 0402 X7R |
| `--cap-0u1` | GRM155R71C104KA88D | MPN, 0402 X7R. GTP supplies only |
| `--io-units` | off | also place the units with the I/O, GTP and configuration pins, below the supplies |
| `--symbol-lib` | the copy in [`symbols/`](symbols/) | KiCad's `FPGA_Xilinx_Artix7`: the `.kicad_sym` file, a `.kicad_symdir` folder, or the folder that holds either |
| `--footprint` | `Package_BGA:Xilinx_<package>` | |
| `--strict` | off | warnings become errors |
| `--ref-u` | 1 | designator of the FPGA |
| `--ref-c` | 1 | first capacitor |
| `--ref-pwr` | 1 | first `#PWR` symbol |

Files (command line only; in Python use `write()`, `clipboard()` and `summary()`):

| Option | Default | Notes |
|---|---|---|
| `-o`, `--output` | `artix7_power.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into an open schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Symbol

The script starts from KiCad's own symbol and rearranges its units:

1. one unit per I/O bank, in order of the bank number (KiCad puts two banks in one unit)
2. KiCad's transceiver and configuration units, without their supply pins. MGTRREF joins its transceivers
3. all supply pins on the last unit. Balls with the same name become one stacked pin

For the XC7A100T-2FGG484I that is banks 13, 14, 15, 16, 34 and 35 on units 1 to 6, the GTPs on 7, configuration on 8 and the supplies on 9. The result is called `a7_board:<device>-<package>_split` and is embedded in the schematic.

[`artix7_io`](../artix7_io/) draws the other units with their signals. It numbers them the same way, so both are parts of one FPGA: give them the same `--part`, `--footprint` and `--ref-u`, and don't use `--io-units` here.

The supply pins sit level with their capacitors, so their order follows `--vcco`. Use one generated symbol per board.

## Nets

All nets are power symbols, so they connect across the whole design. Supplies with the same net name share a rail and its capacitors; to split them, give one another name.

| Net | Feeds | Name |
|---|---|---|
| `+1V0` | VCCINT, VCCBRAM | `--vccint-net`, `--vccbram-net` |
| `+1V8` | VCCAUX, VCCADC, and VCCO banks at 1.8 V | `--vccaux-net` |
| `+3V3`, `+1V35`, ... | VCCO banks | `@net` in `--vcco` |
| `GND` | GND, GNDADC, and by default VCCBATT, MGTAVCC and MGTAVTT | |

Names must match the regulators': `--vccint-net` here is `--vout-net` in [`power/`](../../../power/).

## Capacitors

Counts are from UG483 v1.14, Table 2-2. VCCINT and VCCBRAM depend on the device, VCCAUX on device and package. Each VCCO bank gets 2x 4.7 uF and 4x 0.47 uF, and up to four banks on one rail share a 47 uF. Bank 0 gets its own 47 uF.

The 100 uF and larger are tantalums, as Table 2-5 specifies, and their ESR is checked against its range. They show their part number on the sheet. The ceramics are one case size smaller than in the table, which UG483 allows.

GTP supplies follow UG482 v1.9, Table 5-14: 1x 4.7 uF and 2x 0.1 uF on each of MGTAVCC and MGTAVTT, per power supply group. Unused ones go to GND, as in Table 5-4.

Place the 0.47 uF first and closest to the balls, then the 4.7 uF. The bulk capacitors can sit further out.

## Checks

- **Errors:** not an Artix-7 part number, no KiCad symbol or no UG483 counts for it, VCCO bank missing, unknown or given twice, VCCO voltage the banks don't support, one rail name with two voltages, capacitor rated below its rail or smaller than UG483 asks for, tantalum ESR out of range.
- **Warnings:** banks 14 or 15 on the other side of the CFGBVS limit than bank 0, GTP supply shared with another rail, low-voltage speed grade, ceramic in place of a 330 or 680 uF tantalum.

## Not covered

- **VCCINT and VCCAUX voltages** are not checked against the speed grade. See DS181.
- **CFGBVS** is not wired. The summary and the sheet say where to tie it.
- **MGTRREF** is not wired either. It goes to GND if no GTP is used, otherwise through 100 Ohm 1 % to MGTAVTT; the summary says which.
- **GTP signals, XADC reference and configuration pins** are left open. See UG482, UG480 and UG470.
- **Unused banks** still need an entry in `--vcco`. UG483 recommends tying them to a supply.
- **XC7A12T and XC7A25T**: KiCad has no symbols for them. Other families have other tables and are refused.
- **Memory chips** and other loads on a VCCO rail need their own capacitors.

## Sources

AMD UG483 v1.14 (Tables 2-2 and 2-5), UG482 v1.9 (Tables 5-4 and 5-14), KiCad symbol library 7.0.11.
