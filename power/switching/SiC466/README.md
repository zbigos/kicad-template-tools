# SiC466 / SiC47x buck (internal ripple)

Vishay microBUCK synchronous bucks with one pinout, up to 55 or 60 V in and 15 V out. Ripple and compensation are
inside the part.

| Part | Rated | VIN max |
|---|---|---|
| SiC466, 467, 468, 469 | 10, 6, 4, 2 A | 60 V |
| SiC476, 477, 478, 479 | 12, 8, 5, 3 A | 55 V |

![example](sic466_buck.png)

```sh
python3 sic466_gen.py                                   # +24V -> +5V, 6 A
python3 sic466_gen.py --mpn SiC476ED-T1-GE3 --iout 10 --inductor IHLP6767GZEK4R7M01
```

## Options

| Flag | Default | Meaning |
|---|---|---|
| `--mpn` | `SiC467ED-T1-GE3` | `SiC466` to `469` or `SiC476` to `479`, then `ED-T1-GE3` |
| `--mode` | `ccm` | `ccm`: forced PWM. `skip`: power save |
| `--ilimit` | lowest that fits | current limit, %: 50 (ILIMIT to GND), 75 (open) or 100 (to VDD) |
| `--vin`, `--vin-tol` | 24, 0.1 | input voltage and its tolerance; it must stay above 5 V |
| `--vout` | 5.0 | output voltage, 0.8 V up to 15 V and 92 % of VIN |
| `--iout` | 6 | load current, A |
| `--fsw` | 500 | kHz, 200 to 2000. Picks the fSW resistor |
| `--fsw-r` | from vout and fsw | the fSW resistor, to override |
| `--ss-cap` | `GCM155R71C333KA37D` | 33 nF, 5.3 ms soft-start (C x 0.8 V / 5 uA) |
| `--cin` | `2xGCM32DC72A475KE02L GRM188R72A104KA35D` | input capacitors (4.7 uF and 100 nF, 100 V) |
| `--cout` | `3xGRM32EC81C476KE15L` `GRM188R72A104KA35D` | output capacitors (47 uF 16 V, and 100 nF as Vishay draws) |
| `--inductor` | `IHLP5050EZEK4R7M01` | 4.7 uH |
| `--vdd-cap` | `GRM155Z71A105KE01D` | 1 uF from VDD |
| `--vdrv-cap` | `GRM188Z71C475KE21D` | 4.7 uF from VDRV |
| `--vcin-r`, `--vcin-cap` | 0R, 100 nF | VIN to VCIN, and `GRM188R72A104KA35D` at the pin. Vishay asks for an RC filter and fits 0R |
| `--boot-cap`, `--boot-r` | 100 nF; 3.3R or 4.7R | in series from BOOT to PHASE; 4.7R on the two smallest of each family |
| `--r-case` | 0402 | case of resistors given as values or picked |
| `--rtop`, `--rbot` | picked, 10k | feedback divider, Rbot at most 10k |
| `--vout-tol` | 0.015 | allowed nominal setpoint error |
| `--ff-cap` | `none` | part number of a capacitor across Rtop |
| `--en-signal`, `--en-signal-type` | none, local | EN from a net, on a local, hierarchical or global label. Without it EN is on VIN |
| `--pg-type` | local | label of the PG net |
| `--pg-net`, `--pg-rail` | none | rail that PGOOD is pulled up to, and its voltage (at most 5 V) |
| `--pg-r` | 100k | the pull-up, at least 10k |
| `--vin-net`, `--vout-net` | from the voltage | rail names |
| `--ref-u`, `--ref-l`, `--ref-c`, `--ref-r` | 1 | first designators |
| `--ref-pwr` | 310 | first #PWR symbol |
| `--strict` | off | warnings are errors |
| `-o`, `--output` | `sic466_buck.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into a schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Nets

| Net | Kind | Direction |
|---|---|---|
| `+24V` (`--vin-net`) | power symbol | in |
| `+5V` (`--vout-net`) | power symbol | out |
| `GND` | power symbol | AGND and PGND |
| `PG_5V` | local label, or `--pg-type` | out, open drain |
| `--en-signal` | label | in |
| the `--pg-net` rail | power symbol | in |
| `U1_SW_5V`, `U1_FB_5V`, `U1_VCIN_5V`, `U1_BOOT_5V`, `U1_BR_5V`, `U1_PH_5V`, `U1_VDD_5V`, `U1_VDRV_5V`, `U1_SS_5V`, `U1_FSW_5V`, `U1_MODE_5V` | local | stay inside |

VCIN is tied straight to VIN (Vishay's example fits 0 ohm in the RC filter); the 100 nF in `--cin` is its capacitor, so
place it at VCIN. GL is left open. The internal VDRV regulator is always used.

## Checks

Errors: the common ones in [`../README.md`](../README.md), with the on-time and ripple at the frequency +/-10 %; the
100 ns minimum on-time, 8 us maximum; 250 ns off-time (typical) and 92 % duty;
the valley current above the typical current limit; ripple above 50 % of the rated current;
input ripple above 0.5 V pp; VIN below 5 V (VCIN would need its own supply); Rbot over 10k; PGOOD above 5 V.
Warnings: ripple below 25 % of the rated current; saturation below the highest
current limit; a current limit less than 20 % over the valley current.

**Current limit.** The datasheets give typical values only. The automatic pick keeps 20 % below them, the tolerance
that the SiC46x datasheet states for its own limit.

**Not checked.** Loop stability, load transients, and IC losses or temperature (the datasheets give no on-resistance).

## Sources

Vishay [76044](https://www.vishay.com/doc?76044) Rev. J (November 2025), SiC466 to 469;
[77113](https://www.vishay.com/doc?77113) Rev. I (November 2025), SiC476 to 479. Circuit from the example schematics.
