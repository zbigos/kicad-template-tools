# TPS25730S USB PD sink

Asks a USB-C adapter for up to 20 V and 5 A and switches it to the board. Everything is set by resistors, so there is nothing to program. The switch is two N-MOSFETs outside of the chip, which also block current back into the cable.

![Default schematic](tps25730_sink.png)

```sh
python3 tps25730_gen.py                                     # the example in this folder: 20 V, needs 1.5 A
python3 tps25730_gen.py --i-op 3 --i-max 3 --ref-u 7 -o pd.kicad_sch
python3 tps25730_gen.py --vmin 9 --vmax 15 --signals SINK_EN_N CAP_MIS
python3 tps25730_gen.py --signals VBUS_GOOD -o pd.kicad_sch          # for the FT232H template
```

```python
from tps25730_gen import PdSink
pd = PdSink(i_op=3, i_max=3, ref_u=7)
print(pd.summary())
pd.write("pd.kicad_sch")
```

**The output is not always 20 V.** It has 5 V first, then the voltage that was agreed. An adapter without 20 V gives less, and the chip still switches it on. The signal `CAP_MIS` toggles when this happens.

## Signals

`--signals` takes any of these, and they leave the block as one bus. What is not named stays out of it.

| Signal | Direction | Meaning | Without it |
|---|---|---|---|
| `VBUS_GOOD` | out | 3.4 V while VBUS is there. It is the net of LDO_3V3, so draw little from it. Not together with `--vin-3v3-net` | LDO_3V3 stays inside |
| `SINK_EN_N` | out, open drain | low while the switch is on | open |
| `CAP_MIS` | out, open drain | **toggles** when the adapter can't give what was asked for. It is not a level | open |
| `DBG_ACC` | out, open drain | high while a debug accessory is plugged in | open |
| `PLUG_EVENT` | out, open drain | high while something is plugged in | open |
| `PLUG_FLIP` | out, open drain | high when the plug is in upside down (CC2) | open |
| `FAULT_IN_N` | in | low disconnects | tied to LDO_3V3 |
| `SCL`, `SDA` | in, both | I2C, always both | tied to GND |

The members are in the bus alias `USB_PD`. A fragment from `--paste` doesn't have it, as aliases belong to the project: add it under *Schematic Setup, Bus Alias Definitions* with the members that the summary prints. Two of these blocks with different signals need aliases of their own.

Each open-drain signal, and SCL and SDA, need a pull-up where they are read. There is none in the block.

## Options

This is the complete list. In Python the same names are fields of `PdSink`, with underscores. MPN means a gigalib part number, and `2xMPN` repeats one.

| Option | Default | Notes |
|---|---|---|
| `--vmax` | 20 | V, the highest to ask for: 9, 12, 15 or 20 |
| `--vmin` | 20 | V, the lowest that is good enough: 5, 9, 12, 15 or 20 |
| `--i-op` | 1.5 | A that the board needs, 0 to 5 in steps of 0.5 |
| `--i-max` | 5 | A that it may draw: 1.5, 3, 4 or 5 |
| `--vbus-net` | VBUS | from the receptacle |
| `--vout-net` | from `--vmax` (`+20V`) | behind the switch |
| `--vin-3v3-net` | `+3V3`; none with `VBUS_GOOD` | the board's 3.3 V, 3.0 to 3.6 V. The chip starts from VBUS without it, so it may come from `+20V`. `none` leaves only the capacitor |
| `--cc` | `USB_CC1 USB_CC2` | nets to the receptacle |
| `--cc-type` | global | their label |
| `--signals` | none | what goes to the board, see [Signals](#signals) |
| `--bus` | PD | name of the bus with these signals. The nets are `PD.SINK_EN_N` and so on |
| `--bus-alias` | USB_PD | short name for the members of the bus: `PD{USB_PD}`. With `""` the label lists them and no alias is needed |
| `--label` | global | label of the bus: `local`, `hierarchical` or `global` |
| `--fet` | PSMN6R4-30MLD | MPN of both MOSFETs. N-channel, 30 V, logic level, pins 1 to 3 S, 4 G, tab D |
| `--vbus-caps` | GRM31CR71H475KA12L (4.7 uF), GRM155R71H103KA88D (10 nF) | MPNs, in front of the switch. 1 to 10 uF |
| `--vout-caps` | EEHZA1V470P (47 uF polymer), GRM31CD71H106KE11L (10 uF) | MPNs, behind the switch |
| `--c-downstream` | 0 | uF that the rest of the board has on the output, for the check of 100 uF |
| `--cc-cap` | GRM1555C1H331JA01D (330 pF) | MPN, one per CC line |
| `--ldo-3v3-cap` | GRM188R61A106ME69D (10 uF) | MPN |
| `--ldo-1v5-cap` | the same | MPN |
| `--vin-3v3-cap` | the same | MPN |
| `--r-case` | 0402 | size of the resistors |
| `--protected` | off | VBUS has its TVS and Schottky diode elsewhere. Without it a warning asks for them |
| `--strict` | off | warnings become errors |
| `--ref-u` | 1 | the chip |
| `--ref-q` | 1 | first MOSFET |
| `--ref-r` | 1 | first of 8 resistors |
| `--ref-c` | 1 | first capacitor |
| `--ref-pwr` | 1 | first `#PWR` symbol |

Files (command line only; in Python use `write()`, `clipboard()` and `summary()`):

| Option | Default | Notes |
|---|---|---|
| `-o`, `--output` | `tps25730_sink.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into an open schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Nets

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `VBUS` | power symbol | in | `--vbus-net`, 5 to 20 V |
| `+20V` | power symbol | out | `--vout-net` |
| `USB_CC1`, `USB_CC2` | label, `--cc-type` | both | |
| `PD{USB_PD}` | bus label, `--label` | both | only with `--signals`, which lists the directions |
| `+3V3` | power symbol | in | `--vin-3v3-net`, up to 6 mA |
| `GND` | power symbol | | |
| `U1_DRAIN`, `U1_GATE_VBUS`, `U1_GATE_VSYS`, `U1_LDO_3V3`, `U1_LDO_1V5`, `U1_VIN_3V3`, `U1_ADCIN1` to `U1_ADCIN4` | local label | inside | |

## Checks

- **Errors:** voltage or current that the resistors can't ask for, a divider that leaves its window with the tolerance of the resistors, MOSFET under 28 V, with a threshold over 2.5 V, a gate that stands less than 12 V, over 40 nC or with other pins, capacitor in front of the switch under 25 V, less than 1 uF left at `--vmax` or more than 10 uF, more than 100 uF behind the switch with `--c-downstream`, wrong capacitor at an LDO or at CC, equal or wrong names, SCL without SDA, `VBUS_GOOD` together with `--vin-3v3-net`.
- **Warnings:** VBUS has no TVS and Schottky diode, capacitor at CC under 25 V.

## Not included

- **Vias under the chip's pad.** The footprint has none: place your own, to GND. TI draws five of 0.2 mm.
- **TVS and Schottky diode at VBUS.** TI asks for both. The [receptacle](../../receptacle/UJ20-C/) block has the TVS, right at the connector. gigalib has no Schottky diode yet.
- **The heat of the MOSFETs** is printed, not checked: 1.6 times the 25 C resistance, which is an assumption.
- **D+ and D-** go past this block, straight to the [bridge](../../bridge/FT232H/).

## Why this chip

- **Set by resistors.** Voltage and current can be read off the schematic, and every board works without a programming step.
- **It drives N-MOSFETs itself**, and protects against overvoltage and current back into the cable.
- **A plain 4 x 4 mm QFN**, active and in stock on 24 December 2026.

The TPS25730D is the same chip with the switch inside.

## Sources

TI TPS25730 datasheet, SLVSGP9, October 2023: tables 8-1 to 8-6 for the resistors, 6.1 to 6.9 for the limits.
