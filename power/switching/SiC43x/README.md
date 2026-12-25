# SiC431 / SiC437 / SiC438 buck

Vishay microBUCK synchronous bucks: 24 A (SiC431), 12 A (SiC437) or 8 A (SiC438), 0.6 V out and up, 300 kHz to 1 MHz.
All three share one pinout, symbol and footprint in gigalib. The version letter picks light load behaviour and bias:

| Version | In `--mode skip` | VDD, VDRV | VIN |
|---|---|---|---|
| A | ultrasonic (stays above 20 kHz) | internal | 4.5 V up |
| B | power save | internal | 4.5 V up |
| C | ultrasonic | external 5 V | 3 V up |
| D | power save | external 5 V | 3 V up |

VIN goes up to 24 V on the SiC431 and 28 V on the others.

![example](sic43x_buck.png)

```sh
python3 sic43x_gen.py                                   # +12V -> +3V3, 12 A
python3 sic43x_gen.py --mpn SiC431BED-T1-GE3 --vout 1.2 --iout 20 --inductor IHLP5050EZEKR33M01 \
    --cout 8xGRM32ER71A476KE15L
```

## Options

| Flag | Default | Meaning |
|---|---|---|
| `--mpn` | `SiC437AED-T1-GE3` | `SiC431`, `SiC437` or `SiC438`, version `A` to `D`, then `ED-T1-GE3` |
| `--vout` | 3.3 | output voltage |
| `--iout` | 12 | load current, A |
| `--vin`, `--vin-tol` | 12, 0.05 | input voltage and its tolerance |
| `--fsw` | 500 | kHz: 300, 500, 750 or 1000. Sets the MODE1 resistor |
| `--mode` | `ccm` | `ccm`: forced PWM, MODE1 resistor to VDD. `skip`: to AGND |
| `--soft-start` | 6 | ms: 3 (MODE2 resistor to AGND) or 6 (to VDD) |
| `--ilimit` | lowest that fits | current limit, %: 30, 54, 78 or 100. Sets the MODE2 resistor |
| `--cin` | `3xGRM31CD71H106KE11L GRM155R71H104KE14D` | input capacitors (10 uF and 100 nF, 50 V) |
| `--cout` | `4xGRM32ER71A476KE15L` | output capacitors (47 uF 10 V) |
| `--inductor` | `IHLP4040DZEK1R5M01` | 1.5 uH |
| `--vdd-cap` | `GRM155Z71A105KE01D` | 1 uF from VDD |
| `--vdrv-cap` | `GRM188Z71C475KE21D` | 4.7 uF from VDRV |
| `--boot-cap`, `--boot-r` | 100 nF; 1R or 2.2R | in series from BOOT to PHASE |
| `--bias-net`, `--bias-volts` | `+5V`, 5.0 | versions C and D: the rail on VDD and VDRV, 4.5 to 5.5 V |
| `--r-case` | 0402 | case of resistors given as values or picked |
| `--rtop`, `--rbot` | picked, 10k | feedback divider, Rbot at most 10k |
| `--vout-tol` | 0.015 | allowed nominal setpoint error |
| `--ff-cap` | `none` | part number of a capacitor across Rtop |
| `--en-signal`, `--en-signal-type` | none, local | EN from a net, on a local, hierarchical or global label. Without it EN is on VIN |
| `--pg-type` | local | label of the PG net |
| `--pg-net`, `--pg-rail` | none | rail that PGOOD is pulled up to, and its voltage (at most 6 V) |
| `--pg-r` | 100k | the pull-up, at least 10k |
| `--ambient` | 25 | C, for the thermal estimate |
| `--vin-net`, `--vout-net` | from the voltage | rail names |
| `--ref-u`, `--ref-l`, `--ref-c`, `--ref-r` | 1 | first designators |
| `--ref-pwr` | 310 | first #PWR symbol |
| `--strict` | off | warnings are errors |
| `-o`, `--output` | `sic43x_buck.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into a schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Nets

| Net | Kind | Direction |
|---|---|---|
| `+12V` (`--vin-net`) | power symbol | in |
| `+3V3` (`--vout-net`) | power symbol | out |
| `GND` | power symbol | AGND and PGND, which are tied inside the part |
| `+5V` (`--bias-net`) | power symbol | in, versions C and D only |
| `PG_3V3` | local label, or `--pg-type` | out, open drain |
| `--en-signal` | label | in |
| the `--pg-net` rail | power symbol | in |
| `U1_SW_3V3`, `U1_FB_3V3`, `U1_BOOT_3V3`, `U1_BR_3V3`, `U1_PH_3V3`, `U1_MODE1_3V3`, `U1_MODE2_3V3` | local | stay inside |
| `U1_VDD_3V3`, `U1_VDRV_3V3` | local, versions A and B | stay inside |

GL is left open, as Vishay draws it.

## Checks

Errors: the common ones in [`../README.md`](../README.md), with the on-time and ripple at the frequency +/-10 %; the
2250 ns maximum on-time; 305 ns minimum off-time and 90 % duty; the valley current against the current limit minus
20 %; ripple above 50 % of the rated current; input ripple above 0.5 V pp; Rbot over 10k; bias rail outside 4.5 to
5.5 V; PGOOD above 6 V. Warnings: ripple below 25 % of the rated current, and a saturation current below the highest
current limit.

**Not checked.** Loop stability (the datasheet calls the internal compensation stable over a wide range of output
filters), load transients, and the value of a feedforward capacitor. The thermal estimate leaves out switching loss.

## Sources

Vishay [74589](https://www.vishay.com/doc?74589), S18-0866 Rev. D (August 2018), SiC431;
[75921](https://www.vishay.com/doc?75921), S20-0679 Rev. D (August 2020), SiC437 and SiC438. Circuit from the example
schematics, MODE resistors from Tables 1 and 2, CIN from the input capacitance formula.

Two places where they disagree with themselves: 75921 lists VDD and VDRV for C and D as "4.5 to 28 V", but their
absolute maximum is 6 V, so 4.5 to 5.5 V as in 74589 is used. VDRV gets 4.7 uF as in the schematics; the pin table
says 2.2 uF.
