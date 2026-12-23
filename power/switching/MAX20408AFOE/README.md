# MAX20408AFOE

Buck converter with the Analog Devices MAX20408AFOE/VY+ (17-pin FC2QFN): up to 8 A, 2.1 MHz. The folder name leaves out `/VY+`, because folder names can't hold a slash. The default is +5V to +1V0 at 8 A, for an FPGA core rail.

![Default schematic](max20408_buck.png)

```sh
python3 max20408_gen.py                                        # the example in this folder
python3 max20408_gen.py --cout 6xGRM32ER70J476KE20L -o core.kicad_sch
python3 max20408_gen.py --vout 1.8 --iout 6 --mode skip --pg-net +3V3 --pg-rail 3.3 -o buck_1v8.kicad_sch
```

## Options

This is the complete list. In Python the same names are fields of `Buck`, with underscores (`--en-rail` is `en_rail`); `--cin` and `--cout` are the lists `input_caps` and `output_caps`. MPN means a gigalib part number. R means a part number or a value such as `453k`, `4k53` or `100R`.

| Option | Default | Notes |
|---|---|---|
| `--vout` | 1.0 | above 0.8, up to 6 V |
| `--vin`, `--vin-tol` | 5, 0.05 | the whole range must stay within 3 to 36 V |
| `--iout` | 8 | A |
| `--cin` | 2x GRM155R71C104KA88D (100 nF), 2x GRM21BR71A475KE51L (4.7 uF), 2x GRM21BR61A226ME44L (22 uF) | MPNs, `2xMPN` repeats one. At least two 100 nF and two of 4.7 uF or more: one pair for each side of the IC |
| `--cout` | 4x GRM32ER70J476KE20L (47 uF) | MPNs. At least 70 uF in total |
| `--inductor` | IHLP2020BZEKR47M01 (0.47 uH) | MPN. 0.235 to 0.705 uH |
| `--rtop`, `--rbot` | picked, 10k | R. Feedback, VREF 0.8 V. Rbot must stay below 20k |
| `--vout-tol` | 0.015 | allowed setpoint error |
| `--en-r`, `--en-cap` | ERJ2RKF1003X (100k), GRM155R61C105KA12D (1 uF) | R and MPN. Start-up delay from VIN |
| `--pg-r` | ERJ2RKF1002X (10k) | R. PGOOD pull-up |
| `--pg-net`, `--pg-rail` | the input rail | pull-up rail: name, and voltage up to 6 V. Set both or neither |
| `--boot-cap`, `--bias-cap` | GRM155R71C104KA88D (100 nF), GRM188C71E225KE11D (2.2 uF) | MPNs. 0.1 uF, and at least 2.2 uF |
| `--mode` | fpwm | `fpwm` ties SYNC to BIAS, `skip` ties it to GND |
| `--load-step` | half of `--iout` | A, for the droop estimate |
| `--r-case` | 0402 | case size of resistors that are picked or given as values: `0402`, `0603`, `0805`, ... |
| `--vin-net` | from `--vin` (`+5V`) | input rail name |
| `--vout-net` | from `--vout` (`+1V0`) | output rail name. Also the ending of the block's net names |
| `--ambient` | 25 | C, for the thermal estimate |
| `--strict` | off | warnings become errors |
| `--ref-u` | 9 | designator of the IC. Also starts the names of the inner nets |
| `--ref-l` | 1 | inductor |
| `--ref-c` | 155 | first capacitor: boot, outputs, inputs, BIAS, EN |
| `--ref-r` | 30 | first resistor: Rtop, Rbot, EN, PGOOD |
| `--ref-pwr` | 164 | first `#PWR` symbol |

Files (command line only; in Python use `write()`, `clipboard()` and `summary()`):

| Option | Default | Notes |
|---|---|---|
| `-o`, `--output` | `max20408_buck.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into an open schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Nets

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `+5V` | power symbol | in | `--vin-net` |
| `+1V0` | power symbol | out | `--vout-net` |
| `GND` | power symbol | | |
| PGOOD pull-up rail | power symbol | in | `--pg-net`; the input rail by default |
| `PG_1V0` | local label | out | open drain with pull-up, high when the output is good |
| `EN_1V0` | local label | in | RC delay from the input. Pull it low to switch the converter off |
| `U9_SW_1V0`, `U9_FB_1V0`, `U9_BST_1V0`, `U9_BIAS_1V0` | local label | inner | |

## Checks specific to this part

- **Errors:** missing capacitors for either SUP side, Rbot of 20k or more, boot capacitor other than 0.1 uF, BIAS capacitor below 2.2 uF, PGOOD pulled above 6 V.
- **Warnings:** inductor more than 50 % away from 0.47 uH, VIN close to the UVLO threshold, input ripple above 3 % of VIN, load-step droop above 5 % of VOUT, PGOOD sink current above 1 mA.

## Good to know

- **High VIN with low VOUT fails on minimum on-time** (60 ns). 12 V to 1.0 V is rejected, for example.
- **The default capacitors are for 5 V input.** For a higher VIN, also set `--cin`, `--en-cap` and the PGOOD rail.
- **The input capacitors are drawn largest first**, so the 100 nF ones sit next to the IC. Designators follow the order of the list, not the drawing.
- VEA and SYNCOUT are left open: this template is single-phase.

## Sources

Limits come from the Analog Devices MAX20408/MAX20410 datasheet, for the non-E part with the 2.1 MHz option. RDS(on) and switching frequency are typical values.

The IC symbol is `a7_board:MAX20408`, embedded in the schematic. Its footprint is `libs:Maxim_FC2QFN-17_3.5x3.75mm_F173A3FY-4`, which is **not in this repository**: supply it yourself until the part is in gigalib.
