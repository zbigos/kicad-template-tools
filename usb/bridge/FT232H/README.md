# FT232H USB bridge

USB 2.0 Hi-Speed to a synchronous or asynchronous FIFO, a UART or JTAG, with its EEPROM, crystal and supply filters. The default is a synchronous FIFO for an FPGA, on a board with USB power delivery.

![Default schematic](ft232h_bridge.png)

```sh
python3 ft232h_gen.py                                    # the example in this folder
python3 ft232h_gen.py --power 5v                         # from a 5 V supply, makes its own 3.3 V
python3 ft232h_gen.py --power bus --vbus-max 5.5         # from a VBUS that is never more than 5 V
python3 ft232h_gen.py --mode mpsse --bus JTAG --ref-u 7 -o jtag.kicad_sch
```

```python
from ft232h_gen import Ft232h
bridge = Ft232h(mode="mpsse", bus="JTAG", ref_u=7)
print(bridge.summary())
bridge.write("jtag.kicad_sch")
```

## Which supply

| `--power` | VREGIN | 3.3 V | USB plugged in |
|---|---|---|---|
| `3v3` | 3.3 V of the board | the same net | ACBUS7 senses `--sense-net` |
| `5v` | 5 V of the board | made by the chip, `+3V3_USB` | ACBUS7 senses `--sense-net` |
| `bus` | VBUS through a ferrite bead | made by the chip, `+3V3_USB` | not needed |

**With USB PD use `3v3` or `5v`.** VBUS then goes to 20 V and the chip takes 5.5 V.

A chip with its own supply must not pull D+ up while no cable is in, so ACBUS7 has to know about VBUS. Three ways:

- **With the [TPS25730S](../../pd/TPS25730S/) template:** give that one `--signals VBUS_GOOD` and whatever else you need. This is the default here.
- **VBUS that is always 5 V:** `--sense-net VBUS --sense-type power --r-sense 39k --vbus-max 5.5`, as FTDI draws it.
- **Any other signal** that is high while VBUS is there: `--sense-net`, `--sense-min` and `--sense-max`.

## Which mode

| `--mode` | Names in the bus | EEPROM | Set by the software |
|---|---|---|---|
| `fifo` | `D0` to `D7`, `RXF_N`, `TXE_N`, `RD_N`, `WR_N`, `SIWU_N`, `CLK`, `OE_N` | hardware: 245 FIFO | bit mode 0x40 |
| `async-fifo` | the same without `CLK` and `OE_N` | hardware: 245 FIFO | |
| `uart` | `TXD`, `RXD`, `RTS_N`, `CTS_N` | hardware: RS232 UART | |
| `mpsse` | `TCK`, `TDI`, `TDO`, `TMS` | hardware: RS232 UART | bit mode 0x02 |

**The EEPROM is empty when new.** Program it once over USB with FTDI's FT_PROG. The schematic has a note with the settings. With an empty one the chip is a bus powered UART.

`SIWU_N` must be high when it is not used. Drive it from the FPGA.

## Options

This is the complete list. In Python the same names are fields of `Ft232h`, with underscores. MPN means a gigalib part number, and `4xMPN` repeats one.

| Option | Default | Notes |
|---|---|---|
| `--part` | FT232HL-REEL | FT232HL (LQFP-48) or FT232HQ (VQFN-48), `-REEL` or `-TRAY` |
| `--mode` | fifo | see above |
| `--signals` | from the mode | 18 names, for ADBUS0 to 7 and ACBUS0 to 9. `-` leaves a pin open. ACBUS7 is only free with `--power bus` |
| `--bus` | FT | name of the bus and its net class. The nets are `FT.D0` and so on |
| `--bus-alias` | by the mode: `FT_FIFO`, `FT_FIFO_ASYNC`, `FT_UART`, `FT_MPSSE`; `FT_SIGNALS` with `--signals` | short name for the members of the bus: `FT{FT_FIFO}`. With `""` the label lists them and no alias is needed |
| `--label` | global | label of the bus: `local`, `hierarchical` or `global` |
| `--power` | 3v3 | see above |
| `--supply-net` | `+3V3`, `+5V` or `VBUS` | supply |
| `--vcc-net` | `+3V3_USB` | the 3.3 V that the chip makes, with `5v` and `bus` |
| `--vbus-max` | 21 | V, the highest that VBUS can be |
| `--sense-net` | `PD.VBUS_GOOD` | high while USB is plugged in |
| `--sense-type` | global | `power` for VBUS itself, or a label |
| `--sense-min` | 3.0 | V of `--sense-net` when plugged in, lowest. With `power` 4.4 V is used |
| `--sense-max` | 3.6 | V, highest. With `power` `--vbus-max` is used |
| `--r-sense` | 10k | MPN or value, in front of ACBUS7 |
| `--usb-nets` | `USB_DP USB_DN` | nets to the receptacle |
| `--usb-type` | global | their label |
| `--usb-class` | USB_90R | net class of the pair |
| `--reset-net` | none | brings RESET# out, with its pull-up |
| `--eeprom` | 93LC56BT-I/OT | MPN of a 93xx56B in SOT-23-6 or an 8-pin package. `none` leaves it out, for `uart` and `mpsse` |
| `--crystal` | ABM8-12.000MHZ-12-B1U-T | MPN, 12 MHz |
| `--xtal-caps` | picked (18 pF) | two MPNs |
| `--c-stray` | 3 | pF of the board, across the crystal. An assumption |
| `--bead` | BLM18SP601SN1D (600 Ohm) | MPN, at VPHY, VPLL and, with `bus`, VBUS |
| `--supply-caps` | GRM155R61C475ME01D (4.7 uF), GRM155R71C104KA88D (100 nF) | MPNs, VREGIN. Not used with `3v3` |
| `--vcc-caps` | GRM155R61A475ME01D (4.7 uF), 4x GRM155R71C104KA88D (100 nF) | MPNs, VCCD and VCCIO |
| `--cap-100n` | GRM155R71C104KA88D | MPN, for VPHY, VPLL, VCCA, VCORE and the EEPROM |
| `--r-clk` | 27R | MPN or value, in series with `CLK` in mode `fifo` |
| `--r-case` | 0402 | size of resistors given by value |
| `--no-netclasses` | off | leaves out the net class directives. The boxes stay |
| `--strict` | off | warnings become errors |
| `--ref-u` | 1 | the bridge. The EEPROM is the next one |
| `--ref-y` | 1 | crystal |
| `--ref-fb` | 1 | first ferrite bead |
| `--ref-r` | 1 | first resistor |
| `--ref-c` | 1 | first capacitor |
| `--ref-pwr` | 1 | first `#PWR` symbol |

Files (command line only; in Python use `write()`, `clipboard()` and `summary()`):

| Option | Default | Notes |
|---|---|---|
| `-o`, `--output` | `ft232h_bridge.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into an open schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Nets

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `FT{FT_FIFO}` | bus label, `--label` | both | `FT.D0` to `FT.D7` both; `FT.RXF_N`, `FT.TXE_N`, `FT.CLK` out; `FT.RD_N`, `FT.WR_N`, `FT.OE_N`, `FT.SIWU_N` in. UART: `TXD`, `RTS_N` out. JTAG: `TDO` in, the others out. Net class `FT` |
| `USB_DP`, `USB_DN` | label, `--usb-type` | both | net class `USB_90R`: 90 ohm pair |
| `PD.VBUS_GOOD` | label or power symbol, `--sense-type` | in | not with `--power bus` |
| `+3V3`, `+5V` or `VBUS` | power symbol | in | `--supply-net` |
| `+3V3_USB` | power symbol | out | with `5v` and `bus` |
| `GND` | power symbol | | |
| name of `--reset-net` | global label | in | open drain, please: the pull-up is here |
| `U1_VPHY`, `U1_VPLL`, `U1_VCCA`, `U1_VCORE`, `U1_VREGIN`, `U1_REF`, `U1_RESET_N`, `U1_OSCI`, `U1_OSCO`, `U1_CLK`, `U1_ACBUS7`, `U1_EECS`, `U1_EECLK`, `U1_EEDATA`, `U1_EEDO` | local label | inside | |

**`FT_FIFO` and the others are bus aliases.** A fragment from `--paste` doesn't have them, as aliases belong to the project: add the one that the summary prints under *Schematic Setup, Bus Alias Definitions*.

In and out are seen from the bridge. The I/O is 3.3 V and stands 5 V at its inputs.

## Checks

- **Errors:** VBUS that can be over 5.5 V with `--power bus`, less than 2 V or more than 5.5 V at ACBUS7 (with its pull-down of 40 to 190 kOhm), a FIFO mode without EEPROM, an EEPROM of another size, supply or pinout, a crystal of other than 12 MHz or with a load more than 15 % off, capacitor rated less than 10 % above its rail, more than 10 uF on VBUS, less than half of the 100 nF left at 3.3 V, names that are missing, equal or not allowed.
- **Warnings:** crystal over 30 ppm, less capacitance than FTDI draws, no EEPROM on a board with its own supply.

## Not included

- **Vias under the FT232HQ's pad.** The footprint has none: place your own, to GND.
- **ESD protection of D+ and D-.** It is in the [receptacle](../../receptacle/UJ20-C/) block.
- **The drive level of the crystal** and its start-up margin.
- **Timing of the FIFO.** 60 MHz, see chapter 4.4 of the datasheet.
- **The current that others draw** from `+3V3_USB`.

## Sources

FTDI DS_FT232H, version 2.3: tables 3.2 to 3.10 (pins), 5.1 to 5.3 (limits), figures 6.1 to 6.4 (supplies and crystal). Microchip DS21794G for the EEPROM. USB 2.0, 7.2.4.1, for the 10 uF.
