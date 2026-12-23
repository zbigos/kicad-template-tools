# QSPI flash

A quad SPI flash in an 8-pin package with its capacitor. Give the part number: the script reads the size, supply range, package and footprint from it.

![Default schematic](qspi_flash.png)

```sh
python3 qspi_flash_gen.py                                                   # the example in this folder
python3 qspi_flash_gen.py --part W25Q128JVPIQ --ref-u 7 -o flash.kicad_sch
python3 qspi_flash_gen.py --bus QSPI --signals CS_N CCLK DQ0 DQ1 DQ2 DQ3 --label global    # for artix7_io
```

```python
from qspi_flash_gen import QspiFlash
flash = QspiFlash(part="W25Q128JVPIQ", bus="RP_QSPI", ref_u=7)
print(flash.summary())
flash.write("flash.kicad_sch")
```

The defaults fit [`rp2040`](../../../mcu/raspberry-pi/rp2040/) and [`rp2350`](../../../mcu/raspberry-pi/rp2350/) on the same sheet. For [`artix7_io`](../../../fpga/xilinx/artix7_io/) use the third command.

## Part numbers

The complete number is needed, as it is ordered. A suffix for tape is fine.

| Series | Sizes | Packages | Supply | Quad enable bit as delivered |
|---|---|---|---|---|
| Winbond W25Q..JV | 16, 32, 64, 128, 256 Mbit | 16: SN SS UX UU XG ZP. 32: SN SS ST UU XG ZP ZE. 64: SS XG ZP ZE. 128: S P E. 256: E | 2.7 to 3.6 V | ends in Q or N: set. M: not set |
| GigaDevice GD25Q..E | 16, 32, 64, 128 Mbit | 16: T S E N Q W. 32: T S E N W. 64: T S N Q W Y. 128: S Q W Y | 2.7 to 3.6 V | not set |
| ISSI IS25LP | 016D, 032D, 064D, 128F | 016D: B N K U T. 032D: B N T E K L. 064D: B E K L. 128F: B K L | 2.3 to 3.6 V | Q: set. J: not set on 064D and 128F, not documented on the others |
| Macronix MX25L..F | 3233, 6433, 12833 | 3233: M1 M2 ZB ZN ZC. 6433: M2 ZB ZN ZC Z2. 12833: M2 ZN Z2 | 2.65 to 3.6 V, 12833: 2.7 to 3.6 V | not set |

- **Not set** means that IO2 and IO3 are /WP and /HOLD until software sets the bit.
- **Speed:** most of them reach their highest clock only above 3.0 V.
- **Footprints:** SOIC, the WSON of all makers, and Winbond's USON have one in KiCad. For other small packages give `--footprint`, with the exposed pad as pad 9.
- **Another series** is one more `Family` in [`flash_parts.py`](flash_parts.py). Take the packages from the ordering information in its datasheet.

## Options

This is the complete list. In Python the same names are fields of `QspiFlash`, with underscores. MPN means a gigalib part number, and `2xMPN` repeats one.

| Option | Default | Notes |
|---|---|---|
| `--part` | W25Q16JVSNIQ | complete part number, see above |
| `--bus` | RP_QSPI | name of the bus and its net class. The nets are `RP_QSPI.SS` and so on |
| `--signals` | `SS SCLK SD0 SD1 SD2 SD3` | names in the bus, for CS, CLK and IO0 to IO3 |
| `--label` | local | label of the bus: `local`, `hierarchical` or `global` |
| `--vdd` | 3.3 | V, compared with the range of the part |
| `--vdd-net` | `+3V3` | supply |
| `--vdd-caps` | GRM155R71C104KA88D (100 nF) | MPNs |
| `--r-cs` | none | MPN or value, pull-up of CS. Raspberry Pi leaves it out with the W25Q128JVS, but says that other flashes may need it |
| `--footprint` | from the part number | |
| `--no-netclasses` | off | leaves out the net class directives. The box stays |
| `--strict` | off | warnings become errors |
| `--ref-u` | 2 | designator of the flash |
| `--ref-r` | 1 | pull-up of CS |
| `--ref-c` | 1 | first capacitor |
| `--ref-pwr` | 1 | first `#PWR` symbol |

Files (command line only; in Python use `write()`, `clipboard()` and `summary()`):

| Option | Default | Notes |
|---|---|---|
| `-o`, `--output` | `qspi_flash.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into an open schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Nets

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `RP_QSPI{SS SCLK SD[0..3]}` | bus label, `--label` | both | nets `RP_QSPI.SS`, `RP_QSPI.SCLK`, `RP_QSPI.SD0` to `RP_QSPI.SD3`. Net class `RP_QSPI` |
| `+3V3` | power symbol | in | `--vdd-net` |
| `GND` | power symbol | | also the exposed pad, if the package has one |

The bus needs no bus alias. It connects to a bus with an alias too, such as the `QSPI{FLASH}` of `artix7_io`, because the nets have the same names.

## Checks

- **Errors:** part number not known, package that the datasheet doesn't list for the size, supply out of the part's range, package without a footprint, no 100 nF capacitor, capacitor rated below the supply, CS pull-up outside of 1k to 100k, signal names not six or not different, unknown label type.
- **Warnings:** WSON of another maker on KiCad's Winbond footprint: compare the size of the exposed pad.

## Not checked

- **Whether the host can use the part.** The boot ROM or the loader has to know how to set the quad enable bit, and parts over 128 Mbit need 4-byte addresses.
- **The exposed pad of ISSI and Macronix.** It goes to GND here, as Winbond and GigaDevice allow. Look it up for the others.
- **16-pin and BGA packages, 1.8 V series.**

## Sources

Datasheets: Winbond W25Q16JV Rev. G, W25Q32JV Rev. I, W25Q64JV Rev. I, W25Q128JV Rev. J, W25Q256JV Rev. Q. GigaDevice GD25Q16E Rev. 1.3, GD25Q32E Rev. 1.3, GD25Q64E Rev. 1.4, GD25Q128E Rev. 1.2. ISSI IS25LP016D Rev. B12, IS25LP032D Rev. A16, IS25LP064D Rev. A5, IS25LP128F Rev. A1. Macronix MX25L3233F Rev. 1.7, MX25L6433F Rev. 1.9, MX25L12833F Rev. 1.1. Newer revisions can list more packages. The 100 nF is Macronix's value; the others give none.

The symbols `a7_board:QSPI_Flash_8` and `a7_board:QSPI_Flash_8_EP` are embedded in the schematic. The pinout is the one of KiCad's symbols for the W25Q16JV, W25Q128JV, GD25Q and MX25L3233F.
