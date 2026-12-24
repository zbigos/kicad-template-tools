# RP2040

The RP2040 with everything it needs except the flash: decoupling, core supply, crystal or oscillator, USB resistors, reset pull-up and debug header. You say what the GPIOs are used for. The flash signals leave on a bus, ready for [`qspi_flash`](../../../memory/flash/qspi_flash/).

![Default schematic](rp2040_microcontroller.png)

```sh
python3 rp2040_gen.py                                          # the example in this folder
python3 rp2040_gen.py --gpio 0=UART_RX 1=UART_TX 8-15=DATA 16-19=JTAG:TDI,TDO,TCK,TMS --ref-u 6 -o rp2040.kicad_sch
python3 rp2040_gen.py --core-net +1V1 --clock ASE-12.000MHZ-L-C-T    # external 1.1 V, oscillator
```

```python
from rp2040_gen import Rp2040
mcu = Rp2040(gpio=["0=UART_RX", "1=UART_TX", "16-19=JTAG:TDI,TDO,TCK,TMS"], labels=["JTAG=local"], ref_u=6)
print(mcu.summary())
mcu.write("rp2040.kicad_sch")
```

## GPIOs

`--gpio` takes one entry per use, separated by spaces:

| Entry | Drawn as | Nets |
|---|---|---|
| `20=LED` | a label | `LED` |
| `8-15=DATA` | bus `DATA[0..7]` | `DATA0` on GPIO8 to `DATA7` on GPIO15 |
| `16-19=JTAG:TDI,TDO,TCK,TMS` | bus `JTAG{TDI TDO TCK TMS}` | `JTAG.TDI` on GPIO16, `JTAG.TDO` on GPIO17, ... |

GPIOs without an entry get a cross. Whether a pin can do what its name says (UART, SPI, ADC) is not checked: see the function table in the datasheet, 1.4.3.

## Core supply

DVDD comes from the regulator on the chip, or from an external 1.1 V with `--core-net +1V1` (datasheet, 2.9.7.2):

- VREG_VOUT stays open, and its 1 uF goes away. Each DVDD pin keeps its 100 nF.
- VREG_IN stays on the supply with its 1 uF: it also feeds the power-on reset and the brown-out detector.
- The regulator starts anyway and can be turned off by software. The supplies may come up in any order. With 1.1 V before or together with 3.3 V, ADC_AVDD sees no transient current.
- Use 1.1 V. The chip may not work reliably at another voltage.

## Clock

`--clock` takes a crystal or an oscillator. The script tells them apart by the part number.

| | Crystal | Oscillator |
|---|---|---|
| Example | `--clock ABM8-272-T3` | `--clock ASE-12.000MHZ-L-C-T` |
| Frequency | 5 to 15 MHz | 5 to 50 MHz |
| Drawn with | two load capacitors, 1k at XOUT | one 100 nF, enable tied to the supply, XOUT open |

- **USB bootloader:** only works with 12 MHz. With another clock, the first program goes in over SWD.
- **Firmware** has to know the frequency too. The Pico SDK assumes 12 MHz.
- **USB** needs 48 MHz from a PLL. The script tries every divider: 25 MHz gives exactly 48, 26 MHz doesn't and gets a warning.
- **Other crystals:** Raspberry Pi only recommends the ABM8-272-T3 (50 Ohm ESR). Any other one gets a warning: test that it starts over the temperature range.
- **Load:** both capacitors in series plus 3 pF of the board. 15 pF gives 7.5 + 3 = 10.5 pF for the 10 pF of the ABM8-272-T3.

## Options

This is the complete list. In Python the same names are fields of `Rp2040`, with underscores. MPN means a gigalib part number, and `4xMPN` repeats one.

| Option | Default | Notes |
|---|---|---|
| `--gpio` | none | see above |
| `--labels` | none | another label type for some of the GPIO entries, by their name: `JTAG=local LED=hierarchical` |
| `--label` | global | label type of the GPIOs, of RUN, and of SWD without header: `local`, `hierarchical` or `global` |
| `--qspi-type` | local | the same for the flash bus |
| `--usb-type` | global | the same for the two USB nets |
| `--name` | RP | start of the nets `RP_QSPI`, `RP_RUN`, `RP_SWCLK`, `RP_SWDIO` and of the net classes |
| `--usb-nets` | `USB_DP USB_DN` | the side of the connector, D+ first. KiCad only routes two nets as a pair if they end in P and N, or in + and - |
| `--vdd-net` | `+3V3` | supply of IOVDD, USB_VDD, ADC_AVDD and VREG_IN |
| `--core-net` | none | an external 1.1 V supply for DVDD, such as `+1V1`, instead of the regulator on the chip. See [Core supply](#core-supply) |
| `--run-tied` | off | RUN straight to the supply. No pull-up, no `RP_RUN` |
| `--no-usb` | off | leaves out the USB resistors and crosses out the pins |
| `--no-swd-header` | off | labels `RP_SWCLK` and `RP_SWDIO` instead of the header |
| `--no-netclasses` | off | leaves out the net class directives. The boxes stay |
| `--vdd-caps` | 8x GRM155R71C104KA88D (100 nF) | MPNs. One each for 6 IOVDD, USB_VDD and ADC_AVDD |
| `--vreg-in-cap` | GRM155R61C105KA12D (1 uF) | MPN |
| `--vreg-out-cap` | GRM155R61C105KA12D (1 uF) | MPN. Not used with `--core-net` |
| `--dvdd-caps` | 2x GRM155R71C104KA88D (100 nF) | MPNs, one per DVDD pin |
| `--clock` | ABM8-272-T3 (12 MHz crystal) | MPN of a crystal or of an oscillator with a CMOS output. See [Clock](#clock) |
| `--xtal-caps` | from the crystal's load capacitance: 2x GRM1555C1H150JA01D (15 pF) | MPNs, for XIN and XOUT |
| `--osc-cap` | GRM155R71C104KA88D (100 nF) | MPN, at the supply of an oscillator |
| `--r-xtal` | ERJ2RKF1001X (1k) | MPN or value. Between XOUT and the crystal |
| `--r-usb` | ERJ2RKF27R0X (27R) | MPN or value, used twice |
| `--r-run` | ERJ2RKF1002X (10k) | MPN or value, pull-up of RUN |
| `--footprint` | `Package_DFN_QFN:QFN-56-1EP_7x7mm_P0.4mm_EP3.2x3.2mm` | KiCad's |
| `--swd-footprint` | `Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical` | |
| `--strict` | off | warnings become errors |
| `--ref-u` | 1 | designator of the RP2040. The inner nets start with it |
| `--ref-r` | 1 | first resistor: RUN, crystal, USB D+, USB D- |
| `--ref-c` | 1 | first capacitor: supply, VREG_IN, VREG_VOUT, DVDD, then XIN and XOUT or the oscillator |
| `--ref-y` | 1 | crystal `Y1`, or oscillator `X1` |
| `--ref-j` | 1 | debug header |
| `--ref-pwr` | 1 | first `#PWR` symbol |

Files (command line only; in Python use `write()`, `clipboard()` and `summary()`):

| Option | Default | Notes |
|---|---|---|
| `-o`, `--output` | `rp2040_microcontroller.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into an open schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Nets

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `RP_QSPI{SS SCLK SD[0..3]}` | bus label, `--qspi-type` | both | nets `RP_QSPI.SS`, `RP_QSPI.SCLK`, `RP_QSPI.SD0` to `RP_QSPI.SD3`. Net class `RP_QSPI` |
| `USB_DP`, `USB_DN` | labels, `--usb-type` | both | to the connector. Net class `RP_USB`, also on the chip's side of the resistors: 90 Ohm differential |
| `RP_RUN` | label, `--label` | in | low resets the chip. A button to GND can go here |
| `RP_SWCLK`, `RP_SWDIO` | labels, `--label` | in, both | only with `--no-swd-header` |
| the GPIOs | labels, `--label` or `--labels` | both | |
| `+3V3` | power symbol | in | `--vdd-net` |
| `+1V1` | power symbol | in | only with `--core-net` |
| `GND` | power symbol | | |
| `U1_1V1`, `U1_XIN`, `U1_XOUT`, `U1_XTAL`, `U1_USB_DP`, `U1_USB_DN`, `U1_SWCLK`, `U1_SWDIO` | local labels | inner | |

The buses need no bus aliases.

## Checks

- **Errors:** GPIO used twice or not there, name count that doesn't fit the range, net on several pins, less than 1 uF at VREG_IN or VREG_VOUT, capacitor rated below its rail, clock outside the range above, no USB possible from it, oscillator for another supply voltage, crystal load more than 10 % off, load capacitors not C0G, resistors at the crystal (1k) or USB (27R) of another value, unknown label type.
- **Warnings:** fewer 100 nF capacitors than supply pins, clock that is not 12 MHz or can't make exactly 48 MHz for USB, crystal other than the ABM8-272-T3.

## Not included

- **The flash.** The RP2040 has none inside, so it needs one on `RP_QSPI`: see [`qspi_flash`](../../../memory/flash/qspi_flash/). BOOTSEL is not included either: 1k from `RP_QSPI.SS` to a button to GND.
- **IOVDD other than 3.3 V.** The crystal circuit would need tuning.
- **A clock from elsewhere on the board.** The oscillator is part of the block.
- **A filter for ADC_AVDD.** It is on the supply directly.
- **USB connector and ESD protection.**

## Sources

RP2040 datasheet, Release 14 (pins 1.4, supplies 2.9 and 2.10, crystal 2.16, PLL 2.18). Hardware design with RP2040, Release 2 (crystal 2.3, USB 2.4). The 10 % on the crystal's load is an assumption. The 0.25 % for USB is from the USB 2.0 specification, 7.1.11.

The symbols `a7_board:RP2040_QFN56` and `a7_board:SWD_1x03` are embedded in the schematic. The rows of the RP2040's symbol depend on the buses on its GPIOs.
