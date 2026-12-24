# ADS1299 with 32 multiplexed inputs

One ADS1299 on ±2.5 V with four electrodes on each of its eight channels, as a sheet with four sheets below it, all A4. It works as it is, without options, and is made to be placed several times in one project.

![Top sheet](eegadc_adc.png)

| Sheet | Contents |
|---|---|
| `eegadc_adc` | the four boxes, and a hierarchical label for everything that leaves |
| `eegadc_adc_mux_1_4`, `eegadc_adc_mux_5_8` | a [`SplitMux`](../../mux/SplitMux/) each: 16 inputs with TVS diode, R and C, two TMUX1109, a level shifter, a filter for both rails |
| `eegadc_adc_analog` | the analog half of the [`ADS1299`](../ADS1299/), with a filter for AVDD and one for AVSS |
| `eegadc_adc_digital` | its digital half, with a filter for DVDD |

![Analog half](eegadc_adc_analog.png)

![Digital half](eegadc_adc_digital.png)

```sh
python3 eegadc_gen.py                                           # the example: eegadc_adc.kicad_sch and its four sheets
python3 eegadc_gen.py -o front.kicad_sch                        # front.kicad_sch, front_mux_1_4.kicad_sch and so on
```

```python
from eegadc_gen import EegAdc
front_end = EegAdc(ref_u=10)
print(front_end.summary())
front_end.write("front.kicad_sch")
```

## Several of them

Add the top sheet to your schematic once for each ADS1299 (*Place, Sheets*, the same file each time) and import its pins. Only the supplies `+2V5`, `-2V5`, `+3V3` and `GND` are joined between the copies. The filtered rails are local power symbols, so every copy keeps its own. KiCad has to annotate the copies: they all start with the designators of the file. Check afterwards that the two halves of each ADS1299 still have the same designator: they are on different sheets.

What the chips share is not wired and has no parts here. Each copy has a pin for it:

| Pins | Between the chips |
|---|---|
| `ADS_CLK` | one 2.048 MHz clock for all. CLKSEL is low, the internal oscillator is off |
| `ADS_CTL{ADS1299_CTL}` | START, RESET_N, PWDN_N |
| `EEG_REF` | the reference electrode, on all negative inputs. It needs its own filter and TVS diode |
| `EEG_BIASIN`, `EEG_BIASINV`, `EEG_BIASREF`, `EEG_BIASOUT` | the bias drive |

## Nets

All are hierarchical labels on the top sheet, except for the supplies.

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `EEG_IN{CHANNELS_1_4}`, `EEG_IN{CHANNELS_5_8}` | bus | in | nets `EEG_IN.CH1_1` (channel 1, input 1) to `EEG_IN.CH8_4` |
| `CTRL_3V3{MUX1_2}`, `CTRL_3V3{MUX3_4}` | bus | in | nets `CTRL_3V3.MUX1_A0`, `_A1`, `_EN` and so on, at the level of DVDD. MUX1 is for channels 1 and 2, MUX4 for 7 and 8 |
| `ADS{ADS1299}` | bus | both | nets `ADS.CS_N`, `ADS.SCLK`, `ADS.DIN`, `ADS.DOUT`, `ADS.DRDY_N`, one bus for each chip |
| `ADS_CTL{ADS1299_CTL}`, `ADS_CLK` | bus, net | in | shared, see above |
| `EEG_REF`, `EEG_BIASIN`, `EEG_BIASINV`, `EEG_BIASREF`, `EEG_BIASOUT` | nets | both | shared, see above |
| `EEG{P[1..4]}`, `EEG{P[5..8]}` | bus | inner | from the muxes to the ADS1299. Two buses, as KiCad joins only equal names between sheets |
| `+2V5`, `-2V5`, `+3V3`, `GND` | power symbols | in | `--pos-net`, `--neg-net`, `--dvdd-net` |
| `+2V5_ADC`, `-2V5_ADC`, `+3V3_ADC`, `+2V5_CH1_4` and so on | local power symbols | inner | behind the filters |

**Bus aliases.** `ADS1299`, `ADS1299_CTL`, `CHANNELS_1_4`, `CHANNELS_5_8`, `MUX1_2` and `MUX3_4` stand for lists of members, which the summary prints. The files have them. `--long-labels` does without.

## Options

For everything there is a default. This is the complete list; in Python the same names are fields of `EegAdc`, with underscores. MPN means a gigalib part number, and `2xMPN` repeats one.

| Option | Default | Notes |
|---|---|---|
| `--pos-net`, `--neg-net` | `+2V5`, `-2V5` | write a negative net as `--neg-net=-2V5` |
| `--dvdd`, `--dvdd-net` | 3.3, `+3V3` | V. Also the high level of the control lines of the muxes |
| `--inputs` | EEG_IN | name of the input bus |
| `--electrodes` | EEG | bus between the muxes and the chip, and prefix of REF and the BIAS pins |
| `--control` | CTRL_3V3 | control bus of the muxes |
| `--bus`, `--control-bus`, `--clk-net` | ADS, ADS_CTL, ADS_CLK | |
| `--long-labels` | off | writes the members out in the bus labels |
| `--data-rate` | 16000 | for the settling check of the muxes |
| `--tvs` | PESD5V0V1BL | bidirectional, two pins, or `none` |
| `--r`, `--c` | 1k, GRM1555C1H472JE01D (4.7 nF C0G) | at every input |
| `--pull` | 10k | from every control line of the muxes to GND, or `none` |
| `--stages` | two of 4.7 uH and 22 uF, damped | of all seven filters, written as for [`filter_gen.py`](../../../power/filter/passive/#options). Ceramics only |
| `--vdd-caps`, `--vss-caps` | 1 uF, 100 nF | MPNs at **each** mux |
| `--avdd-caps`, `--avss-caps` | 10 uF, 6x 100 nF | MPNs at the ADS1299 |
| `--dvdd-caps` | 10 uF, 2x 100 nF | |
| `--ref-u` | 1 | the ADS1299; the parts of the two mux boards follow |
| `--ref-d`, `--ref-r`, `--ref-c`, `--ref-l`, `--ref-fb` | 1 | first designators |
| `--ref-pwr` | 1 | first `#PWR` symbol. Each sheet starts 100 further |
| `--strict` | off | warnings become errors |

Files (command line only): `-o`/`--output` (`eegadc_adc.kicad_sch`; the other names follow from it), `--paste` (none; only the top sheet), `--gigalib` (`$GIGALIB_DIR`).

## The filters

All seven are the two-stage damped LC filter of [`SplitMux`](../../mux/SplitMux/#the-filters), made for 50 mA. With the capacitors at the ADS1299 the model gives 124 dB at 500 kHz and no resonance peak. On a board, expect less.

## Checks

Those of [`ADS1299`](../ADS1299/#checks), [`SplitMux`](../../mux/SplitMux/#checks) and the [supply filter](../../../power/filter/passive/#checks). Each filter must reach 90 dB at 500 kHz and 80 dB at 30 MHz over the tolerances of L and C, and a damping factor of 0.7 together with the capacitors behind it.

## Not checked

What the other templates don't check, above all **patient safety**, and what is behind the shared pins. The filter model leaves out the 100 uF at VCAP1 and the reference capacitors, which stand on AVSS. In ERC, a top sheet that is opened on its own gives `pin_not_connected` for its hierarchical labels, and the VSS pins of the muxes give `ground_pin_not_ground`.

## Sources

The datasheets named by the other templates.
