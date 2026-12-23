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

Options shared by all bucks are explained [one level up](../README.md).

| Option | Default | Notes |
|---|---|---|
| `--vout` | 3.3 | above 0.6, up to 3.6 V |
| `--vin`, `--vin-tol` | 5, 0.05 | the whole range must stay within 2.4 to 5.5 V |
| `--iout` | 3 | A |
| `--cin` | GRM21BR61A226ME44L (22 uF), GRM155R71C104KA88D (100 nF) | at least 10 uF in total |
| `--cout` | 2x GRM21BR61A226ME44L (22 uF) | at least 22 uF in total |
| `--inductor` | IHLP2020BZEK1R0M01 (1 uH) | 0.47 to 2.2 uH |
| `--rtop`, `--rbot` | picked, 100k | feedback, VREF 0.6 V |
| `--vout-tol` | 0.015 | allowed setpoint error |
| `--en-signal` | none | net that drives EN. Replaces the enable divider and its rail |
| `--en-signal-type` | local | label type: `local`, `hierarchical` or `global` |
| `--en-rail`, `--en-net` | 1.35, from voltage | rail that enables the converter |
| `--en-on` | 0.9 | start when that rail reaches this fraction |
| `--en-rtop`, `--en-rbot` | picked, 10k | enable divider |
| `--en-rail-tol`, `--en-on-tol` | 0.05, 0.02 | |
| `--ref-u`, `--ref-l`, `--ref-c`, `--ref-fb`, `--ref-en`, `--ref-pwr` | 12, 8, 176, 38, 42, 210 | first designators. Capacitors count output first, then input |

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
