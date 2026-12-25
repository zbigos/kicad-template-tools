# SiC448 / SiC46x / SiC47x buck (external ripple injection)

Vishay microBUCK synchronous bucks with one pinout, up to 45 to 60 V in. The ripple the loop needs is injected from
outside (Rx, Cx, Cy) and the error amplifier is compensated on the COMP pin.

| Part | Rated | VIN max |
|---|---|---|
| SiC448 | 6 A | 45 V |
| SiC461, 462, 463, 464 | 10, 6, 4, 2 A | 60 V |
| SiC471, 472, 473, 474 | 12, 8, 5, 3 A | 55 V |

![example](sic46x_buck.png)

```sh
python3 sic46x_gen.py                                   # +24V -> +5V, 6 A
python3 sic46x_gen.py --mpn SiC471ED-T1-GE3 --iout 10 --inductor IHLP6767GZEK4R7M01
```

## Options

| Flag | Default | Meaning |
|---|---|---|
| `--mpn` | `SiC462ED-T1-GE3` | `SiC448`, `SiC461` to `464` or `SiC471` to `474`, then `ED-T1-GE3` |
| `--mode` | `ccm` | `ccm`: forced PWM. `skip`: power save. `ultrasonic`: power save above 20 kHz |
| `--ocp` | 1.3 x iout | DC current at which the limit should act, A |
| `--ilim-r` | from ocp | the ILIMIT resistor, to override |
| `--rx` | picked | ripple resistor (0603) |
| `--cx`, `--cy` | 1.8 nF, 2.2 nF 100 V | ripple capacitors, `GCM155R72A182KA37D` and `GCM155R72A222KA37D` |
| `--crossover` | fsw/10 | loop crossover in kHz, above the LC resonance and at most fsw/5 |
| `--rcomp`, `--ccomp` | calculated | compensation; `--ccomp` takes a part number |
| `--vin`, `--vin-tol` | 24, 0.1 | input voltage and its tolerance; it must stay above 5 V |
| `--vout` | 5.0 | output voltage, 0.8 V up to 92 % of VIN |
| `--iout` | 6 | load current, A |
| `--fsw` | 500 | kHz, 100 to 2000. Picks the fSW resistor |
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
| `-o`, `--output` | `sic46x_buck.kicad_sch` | schematic to write |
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
| `U1_SW_5V`, `U1_FB_5V`, `U1_VCIN_5V`, `U1_BOOT_5V`, `U1_BR_5V`, `U1_PH_5V`, `U1_VDD_5V`, `U1_VDRV_5V`, `U1_SS_5V`, `U1_FSW_5V`, `U1_MODE_5V`, `U1_ILIM_5V`, `U1_VSNS_5V`, `U1_RN_5V`, `U1_COMP_5V`, `U1_CC_5V` | local | stay inside |

VCIN is tied straight to VIN (Vishay's example fits 0 ohm in the RC filter); the 100 nF in `--cin` is its capacitor, so
place it at VCIN. GL is left open. The internal VDRV regulator is always used.

## Checks

Errors: the common ones in [`../README.md`](../README.md), with the on-time and ripple at the frequency +/-10 %; the
110 ns minimum on-time, 8 us maximum; 310 ns minimum off-time and 92 % duty;
the valley current against the current limit minus 20 %; on the SiC47x an ILIMIT resistor below 30k or above the
K value; injected ripple outside 100 to 900 mV over the VIN range; ripple above 50 % of the rated current;
input ripple above 0.5 V pp; VIN below 5 V (VCIN would need its own supply); Rbot over 10k; PGOOD above 5 V.
Warnings: ripple below 25 % of the rated current; saturation below the highest
current limit; ocp over twice the rating; more than 25 mW in Rx; a phase margin under 60 degrees. A crossover at or below
the LC resonance or above fsw/5 is an error.

**Not checked.** The measured loop, load transients, and IC losses or temperature (the datasheets give no
on-resistance).

## Compensation

Rcomp and Ccomp follow "Error Amplifier Compensation Value Selection" in the datasheets: Rcomp sets the crossover
on the control-to-output function H(s), and Ccomp puts the zero at a fifth of the LC pole. The output capacitance is
what is left under bias, and its ESR is taken as zero. The phase margin is worked out at the lowest and highest VIN,
at full load and a tenth of it. It is for continuous conduction. Vishay calls the procedure "for reference only", so
measure the loop or a load step on the real board. For Vishay's example board (5 V, 4.7 uH, 128 uF, 500 kHz) the
equations give about 250k and 490 pF; the board has 232k and 470 pF.

## Sources

Vishay [77185](https://www.vishay.com/doc?77185) Rev. B (November 2022), SiC448; [65124](https://www.vishay.com/doc?65124)
Rev. S (November 2025), SiC461 to 464; [75786](https://www.vishay.com/doc?75786) Rev. J (November 2025), SiC471 to 474.
Circuit from the example schematics, ripple network, compensation and current limit from their design procedures.
