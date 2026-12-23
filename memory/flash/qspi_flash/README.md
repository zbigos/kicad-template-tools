# QSPI flash

A quad SPI flash in an 8-pin package with its capacitor. Give the part number: size, supply range, symbol and footprint come from gigalib.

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

Every 8-pin quad flash in gigalib works, by its complete part number:

| Maker | 3.3 V | 1.8 V, with `--vdd 1.8 --vdd-net +1V8` |
|---|---|---|
| Winbond | W25Q16JV to W25Q128JV | W25Q16JW to W25Q128JW |
| GigaDevice | GD25Q16E to GD25Q128E | GD25LQ16E to GD25LQ128E |
| ISSI | IS25LP016D to 064D, 128F | IS25WP016D to 064D, 128F |
| Macronix | MX25L3233F, 6433F, 12833F | MX25U1632F to MX25U12832F |

To list them, with package and supply: `db.search(category="ic", filters={"Function": "QSPI NOR flash"}, limit=300)`, see [AGENTS.md](../../../AGENTS.md#finding-parts).

- **Quad enable bit:** the summary says how the part is delivered. If it is not set, IO2 and IO3 are /WP and /HOLD until software sets it.
- **Speed:** most of them reach their highest clock only above 3.0 V.

## Options

This is the complete list. In Python the same names are fields of `QspiFlash`, with underscores. MPN means a gigalib part number, and `2xMPN` repeats one.

| Option | Default | Notes |
|---|---|---|
| `--part` | W25Q16JVSNIQ | MPN, see above |
| `--bus` | RP_QSPI | name of the bus and its net class. The nets are `RP_QSPI.SS` and so on |
| `--signals` | `SS SCLK SD0 SD1 SD2 SD3` | names in the bus, for CS, CLK and IO0 to IO3 |
| `--label` | local | label of the bus: `local`, `hierarchical` or `global` |
| `--vdd` | 3.3 | V, compared with the range of the part |
| `--vdd-net` | `+3V3` | supply |
| `--vdd-caps` | GRM155R71C104KA88D (100 nF) | MPNs |
| `--r-cs` | none | MPN or value, pull-up of CS. Raspberry Pi leaves it out with the W25Q128JVS, but says that other flashes may need it |
| `--footprint` | gigalib's | |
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

- **Errors:** part number not in gigalib, no quad mode (MX25L1606E), supply out of the part's range, no 100 nF capacitor, capacitor rated below the supply, CS pull-up outside of 1k to 100k, signal names not six or not different, unknown label type.

## Not checked

- **Whether the host can use the part.** The boot ROM or the loader has to know how to set the quad enable bit, and parts over 128 Mbit need 4-byte addresses.
- **The exposed pad of ISSI and Macronix.** It goes to GND here, as Winbond and GigaDevice allow. Look it up for the others.

## Sources

Sizes, supply ranges, packages, quad enable bits, symbols and footprints are gigalib's, which has them from the datasheets. 71 of the 3.3 V parts were compared with the makers' ordering tables and agree, with one open point: gigalib gives the quad enable bit of IS25LP016D-J and IS25LP032D-J as not set, and no statement on it was found in the datasheet. The 100 nF is the value in Macronix's MX25L6433F datasheet, Rev. 1.9; the others give none.
