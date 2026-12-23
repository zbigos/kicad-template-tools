# RP2350

The RP2350A, RP2350B, RP2354A or RP2354B with everything it needs except the flash: decoupling, core regulator with its inductor, crystal or oscillator, USB resistors, reset pull-up and debug header. You say what the GPIOs are used for. The flash signals leave on a bus, ready for [`qspi_flash`](../../../memory/flash/qspi_flash/).

![Default schematic](rp2350_microcontroller.png)

```sh
python3 rp2350_gen.py                                          # the example in this folder
python3 rp2350_gen.py --part RP2354B --gpio 0=UART_TX 1=UART_RX 32-47=DATA --ref-u 6 -o rp2354b.kicad_sch
python3 rp2350_gen.py --core-net +1V1 --clock ASE-12.000MHZ-L-C-T    # external 1.1 V, oscillator
```

```python
from rp2350_gen import Rp2350
mcu = Rp2350(part="RP2350A", gpio=["0=UART_RX", "1=UART_TX", "16-19=JTAG:TDI,TDO,TCK,TMS"], labels=["JTAG=local"], ref_u=6)
print(mcu.summary())
mcu.write("rp2350.kicad_sch")
```

## Parts

| Part | Package | GPIOs | ADC inputs | Flash inside |
|---|---|---|---|---|
| RP2350A | QFN-60, 7x7 mm | 30 | GPIO26 to 29 | none |
| RP2354A | QFN-60, 7x7 mm | 30 | GPIO26 to 29 | 2 MB |
| RP2350B | QFN-80, 10x10 mm | 48 | GPIO40 to 47 | none |
| RP2354B | QFN-80, 10x10 mm | 48 | GPIO40 to 47 | 2 MB |

The RP2354 have the flash on the same pins as the bus. They still need `RP_QSPI.SS` for BOOTSEL, and a second chip can go on the bus with a GPIO as its chip select.

## GPIOs

`--gpio` takes one entry per use, separated by spaces:

| Entry | Drawn as | Nets |
|---|---|---|
| `20=LED` | a label | `LED` |
| `8-15=DATA` | bus `DATA[0..7]` | `DATA0` on GPIO8 to `DATA7` on GPIO15 |
| `16-19=JTAG:TDI,TDO,TCK,TMS` | bus `JTAG{TDI TDO TCK TMS}` | `JTAG.TDI` on GPIO16, `JTAG.TDO` on GPIO17, ... |

GPIOs without an entry get a cross. Whether a pin can do what its name says (UART, SPI, ADC) is not checked: see the function table in the datasheet, 1.2.3.

## Core supply

DVDD comes from the regulator on the chip, or from an external 1.1 V with `--core-net +1V1` (datasheet, 6.3.7 and Figure 24):

- The inductor, its 4.7 uF and the filter of VREG_AVDD go away. VREG_LX stays open and VREG_FB goes to GND.
- VREG_VIN and VREG_AVDD stay on the supply, with 4.7 uF: they also feed the power-on reset and the brown-out detector. Each DVDD pin gets 100 nF.
- **Compare with the figure before you order boards.** The datasheet's text covers VREG_FB, VREG_VIN and DVDD. That VREG_LX is open and VREG_AVDD has no filter follows from the labels of Figure 24, which was read as text only.
- The regulator draws about 400 uA until software sets `HIZ` in the `VREG` register.
- The supplies may come up in any order. With 1.1 V before or together with 3.3 V, ADC_AVDD sees no transient current.

## Clock

`--clock` takes a crystal or an oscillator. The script tells them apart by the part number.

| | Crystal | Oscillator |
|---|---|---|
| Example | `--clock ABM8-272-T3` | `--clock ASE-12.000MHZ-L-C-T` |
| Frequency | 5 to 50 MHz | 5 to 50 MHz |
| Drawn with | two load capacitors, 1k at XOUT | one 100 nF, enable tied to the supply, XOUT open |

- **USB bootloader:** expects 12 MHz. For another clock, program `BOOTSEL_XOSC_CFG` and `BOOTSEL_PLL_CFG` in OTP over SWD, then `ENABLE_BOOTSEL_NON_DEFAULT_PLL_XOSC_CFG`. The same goes for the UART bootloader.
- **Firmware** has to know the frequency too. The Pico SDK assumes 12 MHz.
- **USB** needs 48 MHz from a PLL. The script tries every divider: 25 MHz gives exactly 48, 26 MHz doesn't and gets a warning.
- **Other crystals:** Raspberry Pi only recommends the ABM8-272-T3 (50 Ohm ESR). Any other one gets a warning: test that it starts over the temperature range.
- **Load:** both capacitors in series plus 3 pF of the board. 15 pF gives 7.5 + 3 = 10.5 pF for the 10 pF of the ABM8-272-T3.

## Options

This is the complete list. In Python the same names are fields of `Rp2350`, with underscores. MPN means a gigalib part number, and `4xMPN` repeats one.

| Option | Default | Notes |
|---|---|---|
| `--part` | RP2350A | see [Parts](#parts) |
| `--gpio` | none | see above |
| `--labels` | none | another label type for some of the GPIO entries, by their name: `JTAG=local LED=hierarchical` |
| `--label` | global | label type of the GPIOs, of RUN, and of SWD without header: `local`, `hierarchical` or `global` |
| `--qspi-type` | local | the same for the flash bus |
| `--usb-type` | global | the same for the two USB nets |
| `--name` | RP | start of the nets `RP_QSPI`, `RP_RUN`, `RP_SWCLK`, `RP_SWDIO` and of the net classes |
| `--usb-nets` | `USB_DP USB_DN` | the side of the connector, D+ first. KiCad only routes two nets as a pair if they end in P and N, or in + and - |
| `--vdd-net` | `+3V3` | supply of IOVDD, QSPI_IOVDD, USB_OTP_VDD, ADC_AVDD, VREG_VIN and, filtered, VREG_AVDD |
| `--core-net` | none | an external 1.1 V supply for DVDD, such as `+1V1`, instead of the regulator on the chip. See [Core supply](#core-supply) |
| `--run-tied` | off | RUN straight to the supply. No pull-up, no `RP_RUN` |
| `--no-usb` | off | leaves out the USB resistors and crosses out the pins |
| `--no-swd-header` | off | labels `RP_SWCLK` and `RP_SWDIO` instead of the header |
| `--no-netclasses` | off | leaves out the net class directives. The boxes stay |
| `--vdd-caps` | one GRM155R71C104KA88D (100 nF) per pin | MPNs. QFN-60: 9, for 6 IOVDD, QSPI_IOVDD, USB_OTP_VDD and ADC_AVDD. QFN-80: 11 |
| `--inductor` | AOTA-B201610S3R3-101-T | MPN. 3.3 uH, with its dot at pin 1. See [Core regulator](#core-regulator) |
| `--vreg-in-cap` | GRM155R61A475MEAAD (4.7 uF) | MPN, at VREG_VIN |
| `--vreg-out-cap` | GRM155R61A475MEAAD (4.7 uF) | MPN, at the inductor's output |
| `--dvdd-caps` | 2x GRM155R71C104KA88D (100 nF), GRM155R61A475MEAAD (4.7 uF). With `--core-net`: 3x 100 nF | MPNs. The 4.7 uF goes to the DVDD pin furthest from the regulator |
| `--avdd-cap` | GRM155R61A475MEAAD (4.7 uF) | MPN, filter of VREG_AVDD |
| `--r-avdd` | ERJ2RKF33R0X (33R) | MPN or value, filter of VREG_AVDD |
| `--clock` | ABM8-272-T3 (12 MHz crystal) | MPN of a crystal or of an oscillator with a CMOS output. See [Clock](#clock) |
| `--xtal-caps` | from the crystal's load capacitance: 2x GRM1555C1H150JA01D (15 pF) | MPNs, for XIN and XOUT |
| `--osc-cap` | GRM155R71C104KA88D (100 nF) | MPN, at the supply of an oscillator |
| `--r-xtal` | ERJ2RKF1001X (1k) | MPN or value. Between XOUT and the crystal |
| `--r-usb` | ERJ2RKF27R0X (27R) | MPN or value, used twice |
| `--r-run` | ERJ2RKF1002X (10k) | MPN or value, pull-up of RUN |
| `--footprint` | from `--part` | KiCad's `QFN-60-1EP_7x7mm_P0.4mm_EP3.4x3.4mm` or `QFN-80-1EP_10x10mm_P0.4mm_EP3.4x3.4mm` |
| `--swd-footprint` | `Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical` | |
| `--strict` | off | warnings become errors |
| `--ref-u` | 1 | designator of the RP2350. The inner nets start with it |
| `--ref-r` | 1 | first resistor: RUN, crystal, USB D+, USB D-, VREG_AVDD |
| `--ref-c` | 1 | first capacitor: supply, VREG_VIN, core output, DVDD, VREG_AVDD, then XIN and XOUT or the oscillator |
| `--ref-l` | 1 | inductor |
| `--ref-y` | 1 | crystal `Y1`, or oscillator `X1` |
| `--ref-j` | 1 | debug header |
| `--ref-pwr` | 1 | first `#PWR` symbol |

`--inductor`, `--vreg-out-cap`, `--avdd-cap` and `--r-avdd` are not used with `--core-net`.

Files (command line only; in Python use `write()`, `clipboard()` and `summary()`):

| Option | Default | Notes |
|---|---|---|
| `-o`, `--output` | `rp2350_microcontroller.kicad_sch` | schematic to write |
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
| `U1_1V1`, `U1_LX`, `U1_AVDD`, `U1_XIN`, `U1_XOUT`, `U1_XTAL`, `U1_USB_DP`, `U1_USB_DN`, `U1_SWCLK`, `U1_SWDIO` | local labels | inner | |

The buses need no bus aliases.

## Checks

- **Errors:** GPIO used twice or not there, name count that doesn't fit the range, net on several pins, less than 4.7 uF at VREG_VIN or VREG_AVDD, regulator output not 4.7 uF +/-20 %, inductor not 3.3 uH +/-20 %, saturating below 1.5 A or above 250 mOhm, capacitor rated below its rail, clock outside the range above, no USB possible from it, oscillator for another supply voltage, crystal load more than 10 % off, load capacitors not C0G, resistors at the crystal (1k), USB (27R) or VREG_AVDD (33R) of another value, unknown label type.
- **Warnings:** fewer 100 nF capacitors than supply pins, no 4.7 uF for DVDD, inductor without a polarity mark, clock that is not 12 MHz or can't make exactly 48 MHz for USB, crystal other than the ABM8-272-T3.

## Core regulator

It is a switching regulator, and Raspberry Pi asks to use their parts and their layout.

- **The inductor has a direction.** The AOTA-B201610S3R3-101-T has a dot. It is pin 1 here, on the 1.1 V side; pin 2 goes to VREG_LX. That is how the guide's layout has it (Figure 4). The wrong way round disturbs the regulator.
- **Use gigalib's footprint.** It has the dot at pad 1. KiCad's own `L_Abracon_AOTA-B201610S` doesn't mark it.
- **Layout:** copy the guide's. VREG_FB comes from the output capacitor, and VREG_PGND goes straight to the GND of both capacitors.

## Not included

- **The flash.** The RP2350A and B need one on `RP_QSPI`: see [`qspi_flash`](../../../memory/flash/qspi_flash/). BOOTSEL is not included either: 1k from `RP_QSPI.SS` to a button to GND.
- **VREG_VIN from up to 5.5 V.** It is on the 3.3 V here.
- **IOVDD other than 3.3 V.** The crystal circuit would need tuning.
- **A clock from elsewhere on the board.** The oscillator is part of the block.
- **A filter for ADC_AVDD.** It is on the supply directly.
- **USB connector and ESD protection.**

## Sources

RP2350 datasheet, Release 9 (pins 1.2, supplies 6.1, regulator 6.3, clocks 8.1, crystal 8.2, PLL 8.6). Hardware design with RP2350, Release 3 (regulator 2.1, decoupling 2.2, crystal 4, USB 5.1). The pins are the same as in KiCad 10's symbols. Where the two documents differ on DVDD, the datasheet is used: it asks for 4.7 uF at the furthest pin, the guide has 100 nF there. The 10 % on the crystal's load is an assumption. The 0.25 % for USB is from the USB 2.0 specification, 7.1.11.

The symbols `a7_board:RP2350_QFN60` or `_QFN80` and `a7_board:SWD_1x03` are embedded in the schematic. The rows of the RP2350's symbol depend on the buses on its GPIOs.
