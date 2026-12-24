# TMUX1109 input multiplexer

Four inputs for every channel of an ADS1299. Each input has a TVS diode, a series resistor and a capacitor. Only the P inputs are switched; the N inputs share one reference electrode. One TMUX1109 serves two channels, which share its address. The chips are independent: each has an address bus of its own, or all share one with `--shared-address`.

![Default schematic](tmux1109_input.png)

```sh
python3 tmux1109_gen.py                                        # the example: four chips, 32 inputs to 8 channels, 5 V
python3 tmux1109_gen.py --channels 2 --first-channel 5         # one chip for channels 5 and 6
python3 tmux1109_gen.py --vdd 2.5 --vdd-net +2V5 --vss -2.5 --vss-net=-2V5 --logic 1.8     # bipolar supply
```

```python
from tmux1109_gen import InputMux
mux = InputMux(channels=4, ref_u=2, ref_r=20, ref_c=40)
print(mux.summary())
mux.write("mux.kicad_sch")
```

## With the ADS1299 template

```sh
python3 tmux1109_gen.py --ref-u 2 --ref-r 100 --ref-c 100 --ref-pwr 100 -o mux.kicad_sch
python3 ../../adc/ADS1299/ads1299_gen.py --n-pins ref -o adc.kicad_sch
```

The outputs are the nets `EEG.P1` to `EEG.P8`, the same as on the ADS1299's input bus. `EEG.REF` comes from the reference electrode, past this block. Use the ADS1299's AVDD and AVSS as VDD and VSS.

## Timing

Switch right after a DRDY and use the fourth sample after it, with the ADS1299 running continuously. The first sample period is for settling, the other three are for its sinc3 filter. That gives data rate / 16 for each input: 1000 samples/s at 16 kSPS.

After switching, the capacitor of the new input shares its charge with the switch and the ADS1299 input (58 pF), then recovers through R. The script works out what is left after one sample period, for inputs at opposite rails, and warns above 1 uV. With 1k and 4.7 nF it is 0.12 uV at 16 kSPS. The 4.99k and 4.7 nF of TI's evaluation board only fit slower data rates.

## Options

This is the complete list. In Python the same names are fields of `InputMux`, with underscores. MPN means a gigalib part number.

| Option | Default | Notes |
|---|---|---|
| `--part` | TMUX1109RSVR | |
| `--channels` | 8 | ADS1299 channels: 2, 4, 6 or 8, two for each chip |
| `--first-channel` | 1 | number of the first one |
| `--vdd`, `--vdd-net` | 5, `+5VA` | V against GND |
| `--vss`, `--vss-net` | 0, `GND` | V against GND. Write a negative net as `--vss-net=-2V5` |
| `--logic` | 3.3 | V, high level on the control buses |
| `--data-rate` | 16000 | of the ADS1299, for the settling check |
| `--tvs` | PESD5V0V1BL | MPN of a bidirectional diode with two pins, or `none` |
| `--r` | 1k | value or MPN |
| `--c` | GRM1555C1H472JE01D (4.7 nF C0G) | MPN |
| `--r-case` | 0402 | |
| `--inputs`, `--input-type` | EEG_IN, global | name and label of the input buses: `local`, `hierarchical` or `global` |
| `--electrodes`, `--electrode-type` | EEG, global | the same for the outputs |
| `--control-bus`, `--control-type` | MUX, global | the same for A0 and A1. The chip for channels 1 and 2 gets MUX1, the one for 3 and 4 MUX2, and so on |
| `--shared-address` | off | one bus, MUX, for all chips: 2 signals instead of 2 for each chip |
| `--en` | supply | `supply`: EN is tied to VDD, always on. `bus`: EN is in the control bus of its chip, low opens all switches |
| `--vdd-caps` | 1 uF, 100 nF | MPNs, for each chip |
| `--vss-caps` | 1 uF, 100 nF | for each chip, bipolar supply only |
| `--ref-u`, `--ref-d`, `--ref-r`, `--ref-c` | 1 | first designators |
| `--ref-pwr` | 1 | first `#PWR` symbol |
| `--strict` | off | warnings become errors |

Files (command line only):

| Option | Default | Notes |
|---|---|---|
| `-o`, `--output` | `tmux1109_input.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into an open schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Nets

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `EEG_IN{CH1_[1..4] CH2_[1..4]}` | bus label, `--input-type` | in | one bus for each chip. Nets `EEG_IN.CH1_1` (channel 1, input 1) and so on |
| `EEG{P1 P2}` | bus label, `--electrode-type` | out | one bus for each chip. Nets `EEG.P1` and so on |
| `MUX1{A0 A1}` | bus label, `--control-type` | in | one bus for each chip, `MUX1` to `MUX4`; only `MUX` with `--shared-address`. A1 A0 = 00, 01, 10, 11 select input 1, 2, 3, 4. With `--en bus` also `MUX1.EN`, high to run |
| `+5VA`, `GND` | power symbols | in | and `--vss-net` |

Nets inside the block start with the chip's designator: `U1_S1A` to `U1_S4B`.

## Checks

- **Errors:** VDD - VSS outside of 4.75 to 5.25 V (the ADS1299's range), VSS outside of -2.75 to 0 V, a logic level the mux doesn't take (1.49 to 5.5 V with a single supply, 1.2 to 2.75 V with a bipolar one), a capacitor rated below 1.1 times its voltage, a filter capacitor that isn't C0G, less than 100 nF on a supply, a TVS diode that is unidirectional, has more than two pins or a standoff below the supply.
- **Warnings:** more than 1 uV left after switching, no TVS diodes.

## Not checked

- **Patient safety.** Isolation and leakage current are up to the design around this block.
- **The reference electrode.** It needs its own TVS diode and filter.
- **The clamping voltage of the TVS diode.** gigalib doesn't have it. The summary gives the overvoltage at which R still holds the ADS1299 input to its 10 mA.
- **Leakage of the TVS diode.** It flows through the electrode and adds an offset.
- **Common-mode rejection.** P and N see different impedances, as only P has the filter and the switch.
- **Which input is selected** when the channels start: A0 and A1 have no pull resistors.

## Choices the datasheets leave open

- R is lower than on TI's board (4.99k) so that 1000 samples/s for each input work. The low pass is at 33.9 kHz.
- The filter is in front of the mux, so each capacitor stays charged to its own input. Behind the mux, one would have to recharge at every switch.

## Sources

- TI TMUX1109 datasheet SCDS406A, February 2024: table 4-1 (pins), sections 5.3 (supplies), 5.5 and 5.7 (logic levels, capacitance), table 6-1 (address).
- TI ADS1299 datasheet SBAS499C, January 2017: sections 7.1 (input current), 7.5 (input capacitance), 9.4.1.1 (settling on the fourth DRDY).
- TI ADS1299EEG-FE user's guide SLAU443B, January 2016, figure 59: input filter of the evaluation board.
