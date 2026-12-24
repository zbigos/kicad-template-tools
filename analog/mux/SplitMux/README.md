# Mux board for split rails

Sixteen inputs for four channels of an ADS1299 that runs on ±2.5 V, controlled from 3.3 V. It works as it is, without options:

- two TMUX1109, each for two channels, with a TVS diode, 1k and 4.7 nF at every input
- an SN74LVC244A that shifts the address and enable lines from 3.3 to 2.5 V. The TMUX1109 must not get 3.3 V on split rails
- a filter for each rail: two LC stages, both damped by a resistor and capacitor

![Default schematic](splitmux_mux.png)

The sheet is A4 and leaves the title block free, with up to three capacitors on each rail of a mux. With more, or with long net names, it takes the next larger page.

```sh
python3 splitmux_gen.py                                                 # the example: channels 1 to 4
python3 splitmux_gen.py --vdd-caps GRM188R61E106KA73D GRM155R71C104KA88D      # other capacitors at the muxes
```

```python
from splitmux_gen import SplitMux
board = SplitMux(ref_u=10)
print(board.summary())
board.write("mux.kicad_sch")
```

## Eight channels

Two sheets and the [ADS1299 template](../../adc/ADS1299/). Only the supplies are joined between the two sheets:

```sh
python3 splitmux_gen.py -o mux_a.kicad_sch
python3 splitmux_gen.py --first-channel 5 --ref-u 4 --ref-d 17 --ref-r 40 --ref-c 60 --ref-l 5 --ref-pwr 100 -o mux_b.kicad_sch
python3 ../../adc/ADS1299/ads1299_gen.py --n-pins ref --avdd 2.5 --avdd-net +2V5 --avss -2.5 --avss-net=-2V5 --ref-u 7 --ref-r 80 --ref-c 120 --ref-pwr 200 -o adc.kicad_sch
```

## Nets

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `EEG_IN{CHANNELS_1_4}` | bus label, `--input-type` | in | nets `EEG_IN.CH1_1` (channel 1, input 1) and so on |
| `EEG{P[1..4]}` | bus label, `--electrode-type` | out | nets `EEG.P1` and so on, those of the ADS1299 template with `--n-pins ref` |
| `CTRL_3V3{MUX1_2}` | bus label, `--control-type` | in | nets `CTRL_3V3.MUX1_A0` and so on. MUX1 is for channels 1 and 2, MUX2 for 3 and 4; with `--first-channel 5` they are MUX3 and MUX4 |
| `+2V5`, `-2V5`, `GND` | power symbols | in | `--pos-net`, `--neg-net` |
| `+2V5_CH1_4`, `-2V5_CH1_4` | local power symbols | inner | behind the filters, `--pos-out`, `--neg-out`. They end at this sheet, so a second copy of it has its own |

**Bus aliases.** `CHANNELS_1_4` stands for `CH1_[1..4] CH2_[1..4] CH3_[1..4] CH4_[1..4]`, `MUX1_2` for `MUX1_A0 MUX1_A1 MUX1_EN MUX2_A0 MUX2_A1 MUX2_EN`; with `--first-channel 5` they are `CHANNELS_5_8` and `MUX3_4`. A fragment from `--paste` doesn't have them, as aliases belong to the project: add them under *Schematic Setup, Bus Alias Definitions* with the members that the summary prints, or use `--long-labels`.

A1 A0 = 00, 01, 10, 11 select input 1, 2, 3, 4 of both channels of a mux. EN high to run; low opens all its switches, which is also the state until the source drives the lines. Inner nets start with a designator, such as `U1_MUX1_A0_2V5` behind the level shifter, or with the name of the filtered rail.

## Options

For everything there is a default. This is the complete list; in Python the same names are fields of `SplitMux`, with underscores. MPN means a gigalib part number.

| Option | Default | Notes |
|---|---|---|
| `--first-channel` | 1 | of the four, 1 to 5 |
| `--vdd-caps`, `--vss-caps` | 1 uF, 100 nF | MPNs at **each** mux, any number and size. The filters are checked with them |
| `--vcc-caps` | 100 nF | MPNs at the level shifter |
| `--stages` | see below | of both filters, written as for [`filter_gen.py`](../../../power/filter/passive/#options). Ceramics only |
| `--pos-net`, `--neg-net` | `+2V5`, `-2V5` | write a negative net as `--neg-net=-2V5` |
| `--pos-out`, `--neg-out` | `+2V5_CH1_4`, `-2V5_CH1_4` | from the input net and the channels |
| `--inputs`, `--input-type` | EEG_IN, global | name and label: `local`, `hierarchical` or `global` |
| `--electrodes`, `--electrode-type` | EEG, global | |
| `--control`, `--control-type` | CTRL_3V3, global | |
| `--long-labels` | off | writes the members out in the bus labels, so that no aliases are needed |
| `--logic` | 3.3 | V, high level on the control bus, 1.7 to 5.5 |
| `--data-rate` | 16000 | of the ADS1299, for the settling check |
| `--tvs` | PESD5V0V1BL | bidirectional, two pins, or `none` |
| `--r`, `--c` | 1k, GRM1555C1H472JE01D (4.7 nF C0G) | at every input |
| `--pull` | 10k | from every control line to GND, or `none` |
| `--r-case` | 0402 | of the resistors except those in the filters |
| `--mux-part`, `--buffer-part` | TMUX1109RSVR, SN74LVC244ARKSR | |
| `--ref-u` | 1 | the level shifter; the muxes follow |
| `--ref-d`, `--ref-r`, `--ref-c`, `--ref-l`, `--ref-fb` | 1 | first designators |
| `--ref-pwr` | 1 | first `#PWR` symbol |
| `--strict` | off | warnings become errors |

Files (command line only): `-o`/`--output` (`splitmux_mux.kicad_sch`), `--paste` (none), `--gigalib` (`$GIGALIB_DIR`).

## The filters

From the [calculator](../../../power/filter/passive/#calculator), for 50 mA and with a margin that asks for two stages:

```sh
python3 filter_calc.py --vin 2.5 --iout 0.05 --freq 500k --atten 90 --freq2 30M --atten2 80 --topology lc-lc
```

Each stage is 4.7 uH and 22 uF, with 0.43R and 22 uF as damping, behind a 22 uF input capacitor. It has no resonance peak, a damping factor of 0.77 and its -3 dB at 2.15 kHz. The model gives 122 dB at 500 kHz, with L and C at their nominal values. **On a board, expect less**: coupling between the coils and the ground impedance set the limit, which the model doesn't have. Place the two stages in a line, away from the source of the noise.

The negative rail has the same filter. Seen from its parts nothing changes, as ceramics have no polarity.

The muxes draw next to nothing, so the filtered rails are as good as equal to the ones in front. The level shifter runs from `+2V5` in front of the filter: its switching stays off the filtered rail, and its outputs still never exceed the supply of the muxes by more than the drop of the filter.

## Checks

Those of [`TMUX1109`](../TMUX1109/#checks), [`SN74LVC244A`](../../../logic/buffer/SN74LVC244A/#checks) and the [supply filter](../../../power/filter/passive/#checks), all with ±2.5 V. The filters must also reach 90 dB at 500 kHz and 80 dB at 30 MHz over the tolerances of L and C, and a damping factor of 0.7 together with the capacitors at the muxes.

## Not checked

What the three templates don't check, above all **patient safety**, the **reference electrode** (it needs its own TVS diode and filter) and the leakage of the TVS diodes. In ERC, KiCad notes `ground_pin_not_ground` for both VSS pins: they are on the negative rail on purpose.

## Sources

The datasheets named by the three templates. The settling and the timing of the inputs are explained in [`TMUX1109`](../TMUX1109/#timing).
