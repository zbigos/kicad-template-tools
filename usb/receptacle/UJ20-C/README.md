# USB-C receptacle

An upright USB-C connector for USB 2.0 with the protection diodes that belong right behind it: a TVS at VBUS and ESD diodes at CC1, CC2, D+ and D-. The default is for a port with USB power delivery up to 20 V.

![Default schematic](usb_c_receptacle.png)

```sh
python3 usb_c_gen.py                                          # the example in this folder
python3 usb_c_gen.py --vbus-max 5.5 --tvs PTVS6V0P1UP --rd 5k1   # 5 V only, without a PD controller
python3 usb_c_gen.py --ref-j 3 --ref-d 5 -o port.kicad_sch
```

```python
from usb_c_gen import UsbC
port = UsbC(ref_j=3, ref_d=5)
print(port.summary())
port.write("port.kicad_sch")
```

The default net names fit the [TPS25730S](../../pd/TPS25730S/) and the [FT232H](../../bridge/FT232H/).

## Which diodes

| At | Default | Why |
|---|---|---|
| VBUS | SMBJ22A, 600 W | TI asks for a breakdown voltage between 22 and 28 V. This one has 24.4 to 26.9 V |
| CC1, CC2 | PESD24VS2UT, a pair of 24 V | a bad plug can put VBUS on CC. A 5 V diode would short that until it burns |
| D+, D- | PESD5V0X2UT, a pair of 5 V, 0.76 pF | little capacitance for 480 Mb/s |

**The TVS does not hold VBUS under 28 V in a strong surge.** At its full 16.9 A it lets 35.5 V through, and the PD controller stands 28 V. That is the case for every plain TVS of 22 V. TI names the TVS2200, which clamps flatter; gigalib doesn't have it. ESD and unplugging are far weaker.

## Options

This is the complete list. In Python the same names are fields of `UsbC`, with underscores. MPN means a gigalib part number.

| Option | Default | Notes |
|---|---|---|
| `--part` | UJ20-C-R-G-TH-P14 | MPN of the receptacle |
| `--vbus-net` | VBUS | |
| `--vbus-max` | 21 | V, the highest in normal use: 21 with 20 V of USB PD, 5.5 without PD |
| `--cc` | `USB_CC1 USB_CC2` | nets to the PD controller |
| `--cc-type` | global | their label: `local`, `hierarchical` or `global` |
| `--usb-nets` | `USB_DP USB_DN` | nets of the pair |
| `--usb-type` | global | their label |
| `--usb-class` | USB_90R | net class of the pair |
| `--shield-net` | GND | net of the shell. Another name gets a power symbol of its own, and you connect it to GND somewhere |
| `--tvs` | SMBJ22A | MPN, or `none` |
| `--cc-esd` | PESD24VS2UT | MPN of a pair in one package, pins 1 and 2 cathodes, 3 anode, or `none` |
| `--usb-esd` | PESD5V0X2UT | the same |
| `--rd` | none | `5k1` puts 5.1 kOhm from each CC to GND, so that the adapter gives 5 V. **Only without a PD controller**, which has its own |
| `--r-case` | 0402 | size of these resistors |
| `--no-netclasses` | off | leaves out the net class directives. The box stays |
| `--strict` | off | warnings become errors |
| `--ref-j` | 1 | the receptacle |
| `--ref-d` | 1 | first diode |
| `--ref-r` | 1 | first resistor, with `--rd` |
| `--ref-pwr` | 1 | first `#PWR` symbol |

Files (command line only; in Python use `write()`, `clipboard()` and `summary()`):

| Option | Default | Notes |
|---|---|---|
| `-o`, `--output` | `usb_c_receptacle.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into an open schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Nets

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `VBUS` | power symbol | out | 5 V, up to 20 V once a PD controller has asked for it |
| `USB_CC1`, `USB_CC2` | label, `--cc-type` | both | |
| `USB_DP`, `USB_DN` | label, `--usb-type` | both | net class `USB_90R`: 90 ohm pair. A6 and B6 are joined at the connector, as are A7 and B7 |
| `GND` | power symbol | | |
| `--shield-net` | power symbol | | only if it is not GND |

## Checks

- **Errors:** receptacle, TVS or CC diodes that stand less than `--vbus-max`, TVS that only conducts above 28 V, more than 2 pF at D+ or D- (an assumption), more than 100 pF at CC, diodes with other pins, `--rd` other than 5.1 kOhm +-10 %, names that are missing, equal or not allowed.
- **Warnings:** no Schottky diode, a diode left out.

## Not included

- **The Schottky diode from VBUS to GND** that TI recommends against the negative swing when a loaded cable is pulled. gigalib has none yet.
- **The clamping voltage of the TVS** is printed, not checked, see above.
- **USB 3 and the SBU pins.** This receptacle has neither.

## Sources

Same Sky UJ20-C-R-G-TH-P14 datasheet, 09/12/2024. TI TPS25730, SLVSGP9: 6.1.1 and its note 4 (TVS), 8.5 (Schottky). Values of the diodes are Nexperia's, from gigalib. USB Type-C specification for the 5.1 kOhm, from memory: not checked against the document.
