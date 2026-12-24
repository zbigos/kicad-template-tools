# ADS1299 EEG front end

An ADS1299, ADS1299-4 or ADS1299-6 with its capacitors, inputs as a bus, bias drive, clock strap and SPI bus. Input filters, ESD protection, supply rails, an external reference and an oscillator are separate blocks.

![Default schematic](ads1299_front.png)

```sh
python3 ads1299_gen.py                                                     # the example: 8 channels, P and N of each, one 5 V supply
python3 ads1299_gen.py --avdd 2.5 --avdd-net +2V5 --avss -2.5 --avss-net=-2V5   # bipolar supply
python3 ads1299_gen.py --part ADS1299-4PAG --n-pins ref -o eeg4.kicad_sch
```

```python
from ads1299_gen import Ads1299
front_end = Ads1299(channels=6, bus="ADS_A", clock="output", ref_u=3)
print(front_end.summary())
front_end.write("eeg.kicad_sch")
```

## Several chips that sample together

They share START and one clock, and each has a bus of its own. There are two ways to get the clock.

One chip drives it:

```sh
python3 ads1299_gen.py --bus ADS_A --clock output   --ref-u 1 -o a.kicad_sch
python3 ads1299_gen.py --bus ADS_B --clock external --ref-u 2 --ref-r 30 --ref-c 30 -o b.kicad_sch
```

Or all take it from outside, such as a 2.048 MHz oscillator (gigalib's ASE-2.048MHZ-L-C-T, with [`CMOS`](../../../clock/oscillator/CMOS/)): give every chip `--clock external`.

`ADS_CLK` and the `ADS_CTL` bus (START, RESET_N, PWDN_N) are global labels. Software sets `CLK_EN` on the chip that drives the clock, and starts all chips with the shared START pin. The template does not wire daisy-chaining: DAISY_IN goes to GND.

## Inputs

The inputs leave the block as one bus, `EEG{P[1..8] N[1..8]}`, with nothing in between. `--n-pins` sets what happens to the INxN pins:

| `--n-pins` | Bus | INxN | SRB1 |
|---|---|---|---|
| `bus` | `P[1..8] N[1..8]` | in the bus | open |
| `ref` | `P[1..8] REF` | tied together, to REF | open |
| `avdd` | `P[1..8] REF` | tied to AVDD | REF. Software sets `MISC1.SRB1`, which connects it to every negative input and switches the pins out |

For four electrodes on each channel, put [`TMUX1109`](../../mux/TMUX1109/) in front. It has the input filters and TVS diodes too, and drives `EEG.P1` to `EEG.P8`; use `--n-pins ref` here.

Inputs of channels that are not used go to AVDD, as the datasheet asks.

## Options

This is the complete list. In Python the same names are fields of `Ads1299`, with underscores. MPN means a gigalib part number, and `2xMPN` repeats one.

| Option | Default | Notes |
|---|---|---|
| `--part` | ADS1299IPAG | also ADS1299-4PAG, ADS1299-6PAG, and each with R for reels |
| `--channels` | all of the part's | channels with electrodes. The inputs of the others go to AVDD |
| `--n-pins` | bus | or `ref`, `avdd`, see [Inputs](#inputs) |
| `--clock` | internal | `external`: CLK is an input. `output`: CLK drives other chips |
| `--reference` | internal | `external`: VREFP comes from `--vref-net`, VREFN stays on AVSS |
| `--avdd`, `--avdd-net` | 5, `+5VA` | V against GND |
| `--avss`, `--avss-net` | 0, `GND` | V against GND. Write a negative net as `--avss-net=-2V5` |
| `--dvdd`, `--dvdd-net` | 3.3, `+3V3` | |
| `--vref`, `--vref-net` | 4.5, `VREF4V5` | external reference only, V from AVSS to VREFP |
| `--electrodes` | EEG | name of the input bus and prefix of the bias label |
| `--electrode-type` | global | label of the input bus and the bias electrode: `local`, `hierarchical` or `global` |
| `--input-buses` | 1 | the channels leave as this many buses, such as 2 for `EEG{P[1..4]}` and `EEG{P[5..8]}`. Between sheets KiCad only joins buses with the same members. REF needs a label of its own then, see `--shared-analog` |
| `--bus`, `--bus-type` | ADS, local | name and label of the SPI bus |
| `--control-bus` | ADS_CTL | START, RESET_N and PWDN_N |
| `--clk-net` | ADS_CLK | not used with the internal clock |
| `--control-type` | global | label of the control bus, CLK and the GPIO bus |
| `--bus-aliases` | off | short labels, `ADS{ADS1299}` and `ADS_CTL{ADS1299_CTL}`. A fragment from `--paste` doesn't have the bus aliases: add them under *Schematic Setup, Bus Alias Definitions* with the members that the summary prints |
| `--gpio-bus` | none | label that brings GPIO1 to 4 out, as `NAME[1..4]`. Without it each has a 10k to GND |
| `--no-bias` | off | leaves out the bias drive and its electrode |
| `--shared-analog` | off | for a reference electrode and a bias drive that several chips share: REF and the four BIAS pins leave as labels of `--control-type`, without parts |
| `--r-bias` | 4.99k | in series with the bias electrode |
| `--r-fb`, `--c-fb` | 1M, GRM1555C1H152JA01D (1.5 nF C0G) | from BIASOUT to BIASINV |
| `--avdd-caps` | 10 uF, 6x 100 nF | MPNs; a 100 nF for each supply pin |
| `--avss-caps` | 10 uF, 6x 100 nF | bipolar supply only |
| `--dvdd-caps` | 10 uF, 2x 100 nF | |
| `--vref-caps` | 10 uF, 100 nF | VREFP to VREFN |
| `--vcap1`, `--vcap2`, `--vcap4` | 100 uF, 1 uF, 1 uF | to AVSS |
| `--vcap3` | 1 uF, 100 nF | to AVSS |
| `--ref-u`, `--ref-r`, `--ref-c` | 1 | first designators |
| `--ref-pwr` | 1 | first `#PWR` symbol |
| `--strict` | off | warnings become errors |

Files (command line only):

| Option | Default | Notes |
|---|---|---|
| `-o`, `--output` | `ads1299_front.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into an open schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Nets

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `EEG{P[1..8] N[1..8]}` | bus label, `--electrode-type` | in | nets `EEG.P1`, `EEG.N1` and so on. With `--n-pins ref` or `avdd`: `EEG{P[1..8] REF}` |
| `EEG_BIAS` | `--electrode-type` | out | not with `--no-bias` or `--shared-analog` |
| `EEG_REF`, `EEG_BIASIN`, `EEG_BIASINV`, `EEG_BIASREF`, `EEG_BIASOUT` | `--control-type` | both | with `--shared-analog`. The input bus is then `EEG{P[1..8]}` |
| `ADS{CS_N SCLK DIN DOUT DRDY_N}` | bus label, `--bus-type` | both | nets `ADS.CS_N` and so on. It is drawn twice, left and right of the chip |
| `ADS_CTL{START RESET_N PWDN_N}` | bus label, `--control-type` | in | nets `ADS_CTL.START` and so on |
| `ADS_CLK` | `--control-type` | in or out | follows `--clock` |
| `NAME[1..4]` | bus label, `--control-type` | both | with `--gpio-bus NAME`; nets `NAME1` to `NAME4` |
| `+5VA`, `GND`, `+3V3` | power symbols | in | and `--avss-net`, `--vref-net` |

Nets inside the block start with `U1_`.

## Checks

- **Errors:** AVDD - AVSS outside of 4.75 to 5.25 V, AVSS outside of -3 to 0 V, DVDD outside of 1.8 to 3.6 V, AVDD - DVDD outside of -2.1 to 3.6 V, a negative AVSS on `GND`, a capacitor rated below 1.1 times its voltage, less capacitance than the datasheet asks on AVDD, DVDD, VREFP or VCAP1 to 4, more channels than the part has.

## Not checked

- **Patient safety.** Isolation, leakage current and defibrillator protection are up to the design around this block.
- **ESD protection** of the electrodes.
- **Capacitance lost to DC bias.** The values are compared as printed.
- **The inputs.** There is no filter. The datasheet asks for a C0G capacitor across differential inputs; put it in the block in front.

## Choices the datasheet leaves open

- Section 11 asks for 10 uF and 0.1 uF on each device supply. The default adds a 0.1 uF for every supply pin.
- `r_bias` only limits the current into the bias electrode. The datasheet gives no value.
- BIASIN, BIASREF and SRB2 are left open. Software uses the internal bias reference (`BIASREF_INT`).

## Sources

TI ADS1299 datasheet SBAS499C, January 2017: pin table, sections 7.3 (limits), 10.1 (unused pins, multiple devices), 11 (supplies and their capacitors). Symbol and footprint are gigalib's.
