# AP61300Z6-7

Buck converter with the Diodes AP61300Z6-7 (SOT-563): up to 3 A, 2.2 MHz. The default is +5V to +3V3 at 3 A, enabled once +1V35 is up.

![Default schematic](ap61300_buck.png)

```sh
python3 ap61300_gen.py                                         # the example in this folder
python3 ap61300_gen.py --vout 1.8 --iout 2 -o buck_1v8.kicad_sch
python3 ap61300_gen.py --en-rail 3.3 --vout 1.2 -o buck_1v2.kicad_sch
python3 ap61300_gen.py --en-signal PG_1V0 --en-signal-type global -o buck_3v3.kicad_sch
```

## Options

This is the complete list. In Python the same names are fields of `Buck`, with underscores (`--en-rail` is `en_rail`); `--cin` and `--cout` are the lists `input_caps` and `output_caps`. MPN means a gigalib part number. R means a part number or a value such as `453k`, `4k53` or `100R`.

| Option | Default | Notes |
|---|---|---|
| `--vout` | 3.3 | above 0.6, up to 3.6 V |
| `--vin`, `--vin-tol` | 5, 0.05 | the whole range must stay within 2.4 to 5.5 V |
| `--iout` | 3 | A |
| `--cin` | GRM21BR61A226ME44L (22 uF), GRM155R71C104KA88D (100 nF) | MPNs, `2xMPN` repeats one. At least 10 uF in total |
| `--cout` | 2x GRM21BR61A226ME44L (22 uF) | MPNs. At least 22 uF in total |
| `--inductor` | IHLP2020BZEK1R0M01 (1 uH) | MPN. 0.47 to 2.2 uH |
| `--rtop`, `--rbot` | picked, 100k | R. Feedback, VREF 0.6 V |
| `--vout-tol` | 0.015 | allowed setpoint error |
| `--en-signal` | none | net that drives EN. Replaces the enable divider and its rail |
| `--en-signal-type` | local | label type: `local`, `hierarchical` or `global` |
| `--en-rail` | 1.35 | V, rail that enables the converter through the divider |
| `--en-net` | from `--en-rail` (`+1V35`) | name of that rail |
| `--en-on` | 0.9 | start when that rail reaches this fraction |
| `--en-rtop`, `--en-rbot` | picked, 10k | R. Enable divider |
| `--en-rail-tol` | 0.05 | how far that rail may sag and still enable the converter |
| `--en-on-tol` | 0.02 | allowed error of the start point |
| `--r-case` | 0402 | case size of resistors that are picked or given as values: `0402`, `0603`, `0805`, ... |
| `--vin-net` | from `--vin` (`+5V`) | input rail name |
| `--vout-net` | from `--vout` (`+3V3`) | output rail name. Also the ending of the block's net names |
| `--ambient` | 25 | C, for the thermal estimate |
| `--strict` | off | warnings become errors |
| `--ref-u` | 12 | designator of the IC. Also starts the names of the inner nets |
| `--ref-l` | 8 | inductor |
| `--ref-c` | 176 | first capacitor: outputs, then inputs |
| `--ref-fb` | 38 | Rtop; Rbot is the next one |
| `--ref-en` | 42 | enable Rtop; Rbot is the next one |
| `--ref-pwr` | 210 | first `#PWR` symbol |

Files (command line only; in Python use `write()`, `clipboard()` and `summary()`):

| Option | Default | Notes |
|---|---|---|
| `-o`, `--output` | `ap61300_buck.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into an open schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Nets

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `+5V` | power symbol | in | `--vin-net` |
| `+3V3` | power symbol | out | `--vout-net` |
| `GND` | power symbol | | |
| `+1V35` | power symbol | in | `--en-net`. Not there with `--en-signal` |
| `EN_3V3` | local label | inner | EN pin, at the divider. Not there with `--en-signal` |
| name given with `--en-signal` | `--en-signal-type` label | in | drives the EN pin directly |
| `U12_SW_3V3`, `U12_FB_3V3` | local label | inner | switch and feedback nodes |

## Checks specific to this part

- **Errors:** inductor outside 0.47 to 2.2 uH, ripple above 50 % of 3 A, inductor DC rating below 135 % of the load, EN might never reach its threshold, EN above VIN + 0.3 V, converter enabled by its own output, `--en-signal` together with divider resistors.
- **Warnings:** ripple below 30 % with more than 1 uH, DCR above 30 mOhm, minimum off-time, EN within 100 mV of the PFM/PWM boundary (VIN - 200 mV), feedback divider above 121k in parallel.

## Good to know

- **The default prints a thermal warning.** At 3 A, conduction loss alone puts the junction at 105 C in 25 C ambient (limit 125 C). Copper area matters.
- **Light load mode follows from the EN voltage.** With the default divider it is forced PWM. A signal within 200 mV of VIN, such as a PGOOD pulled up to VIN, gives PFM instead.
- **The level of `--en-signal` is not checked.** It must rise above 0.91 V (typical) and stay below VIN + 0.3 V.
- **1 uH gives 19 % ripple**, below the datasheet's 30 to 50 % guideline, but it is the value in the datasheet's component table.

## Sources

Limits come from Diodes DS43404 Rev. 1, except the 3.6 V output maximum, which is from Rev. 5. Rev. 5 has not been compared in full. EN thresholds, minimum on and off times and switching frequency are typical values.

The IC symbol is `a7_board:AP61300`, embedded in the schematic, with KiCad's stock SOT-563 footprint. Move it to gigalib once the part is there.
