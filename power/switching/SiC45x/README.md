# SiC450 / SiC451 / SiC453 / SiC454 PMBus buck

Vishay microBUCK synchronous bucks with PMBus, 4.5 to 20 V in. VOUT, the frequency and the address are set by
resistors, so the part also runs without a host.

| Part | Rated | Default valley current limit (typical) |
|---|---|---|
| SiC450 | 40 A | 56 A |
| SiC451 | 25 A, 30 A below 2.5 V out | 35 A |
| SiC453 | 15 A | 21 A |
| SiC454 | 12 A | 17 A |

![example](sic45x_buck.png)

```sh
python3 sic45x_gen.py                                   # +12V -> +1V0, 15 A
python3 sic45x_gen.py --mpn SiC450ED-T1-GE3 --iout 35 --inductor IHLP5050FDEKR15M01 --cout 12xGRM32EC81C476KE15L
```

## Options

| Flag | Default | Meaning |
|---|---|---|
| `--mpn` | `SiC453ED-T1-GE3` | `SiC450`, `451`, `453` or `454`, then `ED-T1-GE3` |
| `--vout` | 1.0 | one of 0.6, 0.9, 0.95, 1.0, 1.05, 1.2, 1.25, 1.5, 1.8, 2.1, 2.5, 3.3, 5.0, 12.0. Picks the VSET resistor |
| `--iout` | 15 | load current, A |
| `--vin`, `--vin-tol` | 12, 0.05 | input voltage and its tolerance |
| `--fsw` | 600 | kHz: 300, 400, 500, 550, 600 to 1000 in steps of 50, 1250 or 1500. Picks the RT resistor |
| `--address` | 16 | PMBus address, 16 (0x10) to 30. Picks the ADDR resistor |
| `--cin` | `3xGCJ32EC71E226KE02L GRM155R71H104KE14D` | input capacitors (22 uF 25 V and 100 nF) |
| `--cout` | `5xGRM32EC81C476KE15L` | output capacitors (47 uF 16 V) |
| `--inductor` | `IHLP4040DZEKR36M01` | 0.36 uH |
| `--vin-cap` | 100 nF | `GRM155R71H104KE14D`, at the VIN pin |
| `--vdd-cap`, `--pvcc-cap` | 1 uF, 4.7 uF | `GRM155Z71A105KE01D`, `GRM188Z71C475KE21D` |
| `--boot-cap`, `--boot-r` | 100 nF, 0R | in series from BOOT to PHASE |
| `--r-case` | 0402 | case of the resistors |
| `--en-rtop`, `--en-rbot` | 100k, picked | EN divider from VIN, about 3.3 V on EN |
| `--en-signal`, `--en-signal-type` | none, local | EN from a net instead of the divider |
| `--bus`, `--bus-alias`, `--bus-type` | `PMB`, `PMBUS`, local | the group bus of SCL, SDA and SALRT and its label |
| `--pg-type` | local | label of the PG net |
| `--pg-net`, `--pg-rail` | none | rail that PGOOD is pulled up to, and its voltage (at most 5 V) |
| `--pg-r` | 10k | the pull-up, at least 10k |
| `--ff-cap` | `none` | only `none`: there is no outside divider |
| `--vin-net`, `--vout-net` | from the voltage | rail names |
| `--ref-u`, `--ref-l`, `--ref-c`, `--ref-r` | 1 | first designators |
| `--ref-pwr` | 310 | first #PWR symbol |
| `--strict` | off | warnings are errors |
| `-o`, `--output` | `sic45x_buck.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into a schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Nets

| Net | Kind | Direction |
|---|---|---|
| `+12V` (`--vin-net`) | power symbol | in |
| `+1V0` (`--vout-net`) | power symbol | out |
| `GND` | power symbol | AGND, PGND and VSEN- |
| `PMB{PMBUS}`: `PMB.SCL`, `PMB.SDA`, `PMB.SALRT` | group bus | bidirectional. Pull-ups belong to the bus, not this block |
| `PG_1V0` | local label, or `--pg-type` | out, open drain |
| `--en-signal` | label | in |
| the `--pg-net` rail | power symbol | in |
| `U1_SW_1V0`, `U1_EN_1V0`, `U1_BOOT_1V0`, `U1_BR_1V0`, `U1_PH_1V0`, `U1_VDD_1V0`, `U1_PVCC_1V0`, `U1_VSET_1V0`, `U1_RT_1V0`, `U1_ADDR_1V0` | local | stay inside |

VSEN+ senses at the inductor's output and VSEN- goes to GND: in the layout, route both as a pair to the load.
VIN is tied to PVIN and has a capacitor of its own. GH and GL are left open.

## Checks

Errors: VOUT, fsw or address not in the datasheet's tables; the common range checks in [`../README.md`](../README.md);
50 ns minimum on-time and 250 ns minimum off-time; the valley current over the default limit; EN outside 2 to 5 V;
input ripple above 0.5 V pp; output ripple over 1 %; PGOOD above 5 V. Warnings: VIN at or below 10 V or at or above
15 V (the default VIN_ON and over-voltage limits, changed over PMBus); ripple outside 25..50 % (a general guideline,
not Vishay's); a current limit less than 20 % over the valley current; saturation below the current limit.

**Not checked.** Loop stability, load transients, anything set over PMBus, and IC losses or temperature.

## Sources

Vishay [77863](https://www.vishay.com/doc?77863), S23-1166 Rev. D (December 2023), SiC450, 451 and 453;
[63042](https://www.vishay.com/doc?63042), S23-1165 Rev. C (December 2023), SiC454.
