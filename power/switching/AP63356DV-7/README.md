# AP63356 / AP63357 buck

Diodes AP63356 and AP63357: synchronous buck, 3.8 to 32 V in, 0.8 to 31 V out, 3.5 A, 450 kHz. The AP63356 stays in
PWM at any load; the AP63357 drops into PFM at light load. The checks are the same. Both are in gigalib.

![example](ap63356_buck.png)

```sh
python3 ap63356_gen.py                                   # +12V -> +5V, 3 A
python3 ap63356_gen.py --vin 24 --vout 3.3 --inductor IHLP4040DZEK4R7M01 -o buck_3v3.kicad_sch
```

## Options

| Flag | Default | Meaning |
|---|---|---|
| `--mpn` | `AP63356DV-7` | or `AP63357DV-7` |
| `--vout` | 5.0 | output voltage |
| `--iout` | 3.0 | load current, A. See "3.5 A" below |
| `--vin`, `--vin-tol` | 12, 0.05 | input voltage and its tolerance |
| `--cin` | `GRM31CD71H106KE11L GRM155R71H104KE14D` | input capacitors (10 uF, 100 nF, 50 V) |
| `--cout` | `2xGRM32ER71E226KE15L` | output capacitors (22 uF 25 V) |
| `--inductor` | `IHLP4040DZEK6R8M01` | 6.8 uH, the value for 5 V out |
| `--boot-cap` | `GRM155R71H104KE14D` | 100 nF from BST to SW |
| `--r-case` | 0402 | case of resistors given as values or picked |
| `--rtop`, `--rbot` | picked, 30k | feedback divider |
| `--vout-tol` | 0.015 | allowed nominal setpoint error |
| `--ff-cap` | auto | across Rtop: `auto`, `none` or a part number. `auto` fits 27, 33 or 47 pF at 2.5, 3.3 or 5 V with internal compensation |
| `--r-comp`, `--c-comp` | none | external compensation: series R and C from COMP. Without them COMP is on GND |
| `--c-comp-hf` | none | capacitor from COMP to GND, beside them |
| `--vin-on`, `--vin-off` | none | UVLO divider on EN. Without them EN is tied to VIN |
| `--en-rtop`, `--en-rbot` | picked | the UVLO resistors, if you want to choose |
| `--en-signal`, `--en-signal-type` | none, local | EN from a net, on a local, hierarchical or global label |
| `--pg-type` | local | label of the PG net |
| `--pg-net`, `--pg-rail` | none | rail that PG is pulled up to, and its voltage (at most 6 V) |
| `--pg-r` | 100k | the pull-up |
| `--ambient` | 25 | C, for the thermal estimate |
| `--vin-net`, `--vout-net` | from the voltage | rail names |
| `--ref-u`, `--ref-l`, `--ref-c`, `--ref-r` | 1 | first designators |
| `--ref-pwr` | 310 | first #PWR symbol |
| `--strict` | off | warnings are errors |
| `-o`, `--output` | `ap63356_buck.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into a schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Nets

| Net | Kind | Direction |
|---|---|---|
| `+12V` (`--vin-net`) | power symbol | in |
| `+5V` (`--vout-net`) | power symbol | out |
| `GND` | power symbol | |
| `PG_5V` | local label, or `--pg-type` | out, open drain |
| `--en-signal` | label | in |
| the `--pg-net` rail | power symbol | in |
| `U1_SW_5V`, `U1_FB_5V`, `U1_BST_5V`, `U1_CC_5V` | local | stay inside |
| `EN_5V` | local, with the UVLO divider | stays inside |

## Checks

Errors: the common ones in [`../README.md`](../README.md), with the on-time at 500 kHz and the peak
current and output ripple at 400 kHz, the datasheet's limits; the low-side valley limit (3.2 A), inductor DC rating of
135 % of load, ripple above 50 % of 3.5 A, UVLO thresholds more than 5 % off or above the lowest VIN, PG pulled above
6 V. Warnings: inductance outside 2.2 to 10 uH, ripple below 30 % with more inductance than Table 1, DCR over 30 mOhm.

**3.5 A.** The guaranteed high-side current limit is 4.0 A. With the default 6.8 uH from 12 V the worst peak at
3.5 A is over 4.0 A, so the script refuses it. Use more inductance, if the other checks allow it.

**Not checked.** Loop stability, with either compensation, and the AP63357's output ripple in PFM. The external values are yours: datasheet Table 2 gives
27k and 3.9 nF at 2.5 V, 27k and 3.3 nF at 3.3 V, 38k and 3.3 nF at 5 V, 47k and 6.8 nF at 12 V, with 3 or 4 x 22 uF.

**Not drawn.** A start delay capacitor on EN.

## Sources

Diodes DS41949 Rev. 3-2 (August 2019). Thresholds and current limits are from the electrical table, the UVLO divider
from equations 2 and 3, the capacitors and inductance per output from Table 1. The 100k PG pull-up is our choice.
