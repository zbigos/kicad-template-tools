# Passive supply filter

Takes ripple off a rail: RC, LC and ferrite bead filters, with or without damping, in one or more stages. The default is 5 V, 1 A, 53 dB at 500 kHz, damping factor 0.77.

![Default schematic](filter_supply.png)

![Gain and output impedance of the default](filter_supply.svg)

There are two scripts:

| You have | Use |
|---|---|
| a rail and a requirement, such as "5 V, 1 A, 40 dB at 500 kHz" | [`filter_calc.py`](#calculator). Picks topology and parts from gigalib, compares them, writes schematic and plot |
| a preset or your own parts | [`filter_gen.py`](#options). Checks them, writes schematic and plot |

```sh
python3 filter_calc.py --vin 5 --iout 1 --atten 40 --freq 500k --vout-net +5VA
python3 filter_gen.py                                                        # the example in this folder
python3 filter_gen.py --preset lc-3a-z1.0 --vin 3.3 --vout-net +3V3A -o filter_3v3a.kicad_sch
python3 filter_gen.py --vin 3.3 --iout 0.5 --stages "L=IHLP2020BZEK1R0M01 C=GRM21BR61A226ME44L RD=0R18 CD=4xGRM21BR61A226ME44L"
```

Both save the plot next to the schematic, as `.svg`. It shows the gain and the output impedance, and in orange what they would be without the damping.

| Folder | Contents |
|---|---|
| [`examples/`](examples/) | the filters shown below, each as schematic, picture and plot |
| `kicad_filter/` | code of `filter_gen.py`: model, parts, checks, drawing, plot, presets |
| `filter_search/` | code of `filter_calc.py`: requirements, part pool, topologies |

## Which topology

An L and a C resonate. At that frequency an undamped filter makes noise larger, often by 20 dB, and rings after every load step. Something with resistance has to take the energy out.

| Topology | Stage | Good for | Price |
|---|---|---|---|
| `rc` | `R C` | up to some 50 mA: PLL, reference and sensor supplies. Can't resonate | drop |
| `rc-rc` | `R C`, twice | the same, twice the slope | drop |
| `lc` | `L C` | only where the losses of the parts are enough. Rare | resonance |
| `lc-rs` | `R L C` | up to some 100 mA. Fewest parts for a damped LC | drop |
| `lc-rp` | `L RP C` | when there is no room for a large capacitor | filters like an RC at high frequency |
| `lc-rl` | `L RP LP C` | damping without a large capacitor. LP is a second coil of 0.1 to 1 times L | some of the attenuation; a second coil |
| `lc-rcd` | `L C RD CD` | **the usual choice**, any current | CD is 2 to 10 times C |
| `lc-esr` | `L C`, one capacitor of polymer or aluminium | the same with fewer parts, high currents | height; the ESR of wet aluminium rises in the cold |
| `lc-notch` | `L RN CN C RD CD` | some 5 to 10 dB more at one fixed switching frequency | nothing at others, less at high frequency. Not for converters that change their frequency |
| `lc-lc` | `L C RD CD`, twice | more than about 60 dB | parts |
| `lc-lc-uneven` | two different `L C` | the same, often smaller: one branch can damp both | |
| `lc-rc` | `L C RD CD`, then `R C` | sensitive rails of small current | drop |
| `lc-fb` | `L C RD CD`, then `FB C` | the same with less drop, and more at high frequency | see [beads](#ferrite-beads) |
| `fb` | `FB C` | noise above some MHz at small currents | little below 1 MHz, see [beads](#ferrite-beads) |
| `fb-rcd` | `FB C RD CD` | a bead with enough current through it to resonate | |

Any other chain can be written with `--stages`.

| RC, two stages | Ferrite bead, damped |
|---|---|
| ![RC](examples/filter_rc.png) | ![Bead](examples/filter_bead.png) |
| ![RC plot](examples/filter_rc.svg) | ![Bead plot](examples/filter_bead.svg) |

| Damped by the ESR of a polymer capacitor | Two LC stages |
|---|---|
| ![ESR](examples/filter_esr.png) | ![Two stages](examples/filter_two_stage.png) |
| ![ESR plot](examples/filter_esr.svg) | ![Two stages plot](examples/filter_two_stage.svg) |

| Resistor and small coil across the coil | Notch at 500 kHz |
|---|---|
| ![LC with RP and LP](examples/filter_rl.png) | ![Notch](examples/filter_notch.png) |
| ![RL plot](examples/filter_rl.svg) | ![Notch plot](examples/filter_notch.svg) |

**About the notch:** CN is tuned with L to `--freq`. The 20 % tolerance of L moves it, so the calculator counts what is left at the worst corner. RN is there on purpose: without it CN resonates with the ESL of C and *amplifies* noise by some 10 dB near 30 MHz.

## Common mode choke

At the input of a board, noise also leaves on both wires at once, and no L or C between them sees it. A common mode choke does. `--cm-ohms 500` (calculator) or `--cm-choke <mpn>` puts one in front of **any** topology:

![Common mode choke, then LC](examples/filter_choke.png)

- One winding is in the supply, one in its return. In front of it the ground is `GND_IN`, behind it `GND`. **They must not meet anywhere else on the board**, connector shells and mounting holes included, or the return current goes around the choke.
- The input capacitor sits in front of the choke, from supply to `GND_IN`. Behind it, it would resonate with the leakage inductance, undamped. Like this the leakage adds to L, and RD damps both. `--cin` parts go to the same place.
- The model counts its resistance (both windings) and its leakage inductance. TDK, WE-CNSW and WE-SLSP don't give the leakage: it is left out, so the real filter attenuates a little more, and its damping factor is somewhat off.
- The calculator takes the smallest choke that carries the current and has its impedance given at 100 MHz. The choke may use at most 60 % of `--max-drop`.
- Common mode attenuation itself is not worked out: it depends on the cable and on what the board radiates against. There are no Y capacitors.

## Damping factor

The scripts work out the poles of the whole filter, with ESR and DCR, and report the damping factor (zeta) of the least damped pair:

| Factor | Behaviour |
|---|---|
| 0.05 | undamped LC: peak of about 20 dB |
| 0.5 | small peak. Fine for a quiet source and a steady load |
| 0.7 | a good default, and the minimum that TI's SNVA538 asks for |
| 1.0 | all poles real, nothing rings |

`lc-rcd` keeps a peak of 1 to 2 dB at 0.7, because RD and CD add a zero to the gain. The plot and the summary give the peak itself.

## Presets

At 500 kHz, with nominal L and C. The second damping factor is that at 3.3 V, where the ceramics keep more capacitance. Those for 5 V drop under 100 mV, so they suit 3.3 V as well. At other voltages the script works everything out again, and refuses what no longer fits.

| Preset | L, C, damping | At 500 kHz | -3 dB | Damping factor | Peak | Drop |
|---|---|---|---|---|---|---|
| `lc-500ma-z0.5` | 3.3 uH, 22 uF, 0.43R with 47 uF | −57 dB | 23.3 kHz | 0.64 / 0.65 | 1.3 dB | 70 mV |
| `lc-500ma-z0.7` | 4.7 uH, 4.7 uF, 0.75R with 22 uF | −46 dB | 34.1 kHz | 0.88 / 0.87 | 1.1 dB | 90 mV |
| `lc-500ma-z1.0` | 4.7 uH, 4.7 uF, 0.56R with 47 uF | −46 dB | 24.2 kHz | 1.00 / 1.00 | 0.2 dB | 90 mV |
| `lc-1a-z0.5` | 2.2 uH, 22 uF, 0.36R with 47 uF | −53 dB | 29.3 kHz | 0.56 / 0.58 | 2.3 dB | 84 mV |
| `lc-1a-z0.7` | 2.2 uH, 22 uF, 0.27R with 100 uF | −53 dB | 25.1 kHz | 0.77 / 0.78 | 1.1 dB | 84 mV |
| `lc-1a-z1.0` | 2.2 uH, 22 uF, 0.22R with 5x 22 uF | −53 dB | 20 kHz | 1.00 / 0.94 | 0.2 dB | 84 mV |
| `lc-3a-z0.5` | 1.5 uH, 22 uF, 0.24R with 100 uF | −50 dB | 34.1 kHz | 0.62 / 0.67 | 2.7 dB | 93 mV |
| `lc-3a-z0.7` | 1.5 uH, 22 uF, 0.22R with 2x 47 uF | −50 dB | 31.6 kHz | 0.71 / 0.74 | 2.2 dB | 93 mV |
| `lc-3a-z1.0` | 1.5 uH, 22 uF, 0.16R with 3x 100 uF | −50 dB | 23.3 kHz | 1.00 / 0.96 | 0.6 dB | 93 mV |
| `lc-6a-z0.5` | 0.47 uH, 47 uF, 0.11R with 5x 22 uF | −46 dB | 46.4 kHz | 0.55 / 0.54 | 3.2 dB | 66 mV |
| `lc-6a-z0.7` | 0.47 uH, 47 uF, 0.091R with 4x 47 uF | −46 dB | 41.4 kHz | 0.72 / 0.71 | 2.2 dB | 66 mV |
| `lc-6a-z1.0` | 0.47 uH, 47 uF, 0.068R with 5x 100 uF | −46 dB | 32.9 kHz | 1.00 / 0.91 | 1.0 dB | 66 mV |
| `lc-10a-z0.5` | 0.68 uH, 47 uF, 0.13R with 5x 22 uF | −49 dB | 38.3 kHz | 0.52 / 0.51 | 3.8 dB | 89.6 mV |
| `lc-10a-z0.7` | 0.68 uH, 47 uF, 0.1R with 3x 100 uF | −49 dB | 32.9 kHz | 0.78 / 0.77 | 2.3 dB | 89.6 mV |
| `lc-10a-z1.0` | 1 uH, 22 uF, 0.13R with 4x 100 uF | −46 dB | 29.3 kHz | 1.00 / 0.96 | 1.2 dB | 84.5 mV |
| `esr-3a` | 0.47 uH, 47 uF + 330 uF | −47 dB | 17.8 kHz | 0.84 / 0.84 | 0.1 dB | 75 mV |
| `esr-6a` | 0.15 uH, 2x 100 uF + 220 uF | −45 dB | 38.3 kHz | 0.74 / 0.70 | 0.4 dB | 90 mV |
| `lc2-1a` | 2.2 uH, 4.7 uF, 0.33R with 2x 47 uF, twice | −79 dB | 14.1 kHz | 0.72 / 0.70 | 1.0 dB | 92 mV |
| `lc2-3a` | 0.68 uH, 22 uF, 0.091R with 4x 100 uF, twice | −86 dB | 13.6 kHz | 0.70 / 0.67 | 1.0 dB | 94.8 mV |
| `12v-lc-1a` | 3.3 uH, 22 uF, 0.39R with 3x 22 uF | −53 dB | 24.2 kHz | 0.79 | 0.8 dB | 140 mV |
| `12v-lc-3a` | 3.3 uH, 22 uF, 0.39R with 4x 22 uF | −53 dB | 25.1 kHz | 0.78 | 1.7 dB | 210 mV |
| `12v-lc-6a` | 1.5 uH, 22 uF, 0.24R with 5x 22 uF | −46 dB | 36.9 kHz | 0.77 | 2.3 dB | 124 mV |
| `rc-20ma` | 4.7R, 22 uF | −50 dB | 1.92 kHz | 1.00 / 1.00 | 0.0 dB | 94 mV |
| `rc2-20ma` | 2.4R, 22 uF, twice | −87 dB | 1.41 kHz | 1.00 / 1.00 | 0.0 dB | 96 mV |
| `lcrs-100ma` | 0.47R, 3.3 uH, 22 uF | −56 dB | 20.7 kHz | 0.72 / 0.75 | 0.0 dB | 61 mV |
| `fb-100ma` | 600 Ohm bead, 22 uF | −36 dB | 52.1 kHz | 0.90 / 0.93 | 0.0 dB | 23 mV |
| `fbd-100ma` | 600 Ohm bead, 22 uF, 0.11R with 22 uF | −37 dB | 20.7 kHz | 0.95 / 0.94 | 0.0 dB | 23 mV |
| `lcrl-1a` | 2.2 uH, 0.13R with 0.33 uH across it, 100 uF | −45 dB | 36.9 kHz | 0.74 / 0.68 | 1.5 dB | 84 mV |
| `lcrl-3a` | 2.2 uH, 0.13R with 0.33 uH across it, 100 uF | −45 dB | 36.9 kHz | 0.74 / 0.65 | 2.2 dB | 87.6 mV |
| `notch-1a` | 2.2 uH, 1.3R with 47 nF across it, 4.7 uF, 0.56R with 22 uF | −53 dB | 54.1 kHz | 0.78 / 0.76 | 1.7 dB | 84 mV |
| `notch-3a` | 1.5 uH, 0.91R with 68 nF across it, 4.7 uF, 0.47R with 22 uF | −50 dB | 68.1 kHz | 0.72 / 0.71 | 2.6 dB | 93 mV |
| `lc2u-1a` | 1.5 uH, 4.7 uF, 0.15R with 2x 100 uF; 0.47 uH, 47 uF | −82 dB | 21.5 kHz | 0.80 / 0.73 | 0.9 dB | 85 mV |
| `lcrc-100ma` | 3.3 uH, 1 uF, 0.68R with 22 uF; 0.82R, 4.7 uF | −53 dB | 29.3 kHz | 0.75 / 0.76 | 0.6 dB | 96 mV |
| `lcfb-100ma` | 3.3 uH, 1 uF, 0.43R with 47 uF; 1kOhm bead, 4.7 uF | −58 dB | 29.3 kHz | 0.83 / 0.81 | 0.5 dB | 32.5 mV |
| `lc-100ma-z0.7` | 6.8 uH, 4.7 uF, 1.6R with 4.7 uF | −49 dB | 30.4 kHz | 0.71 / 0.72 | 0.1 dB | 86.4 mV |
| `cm-5v-1a` | choke 530 Ohm 4 A, 2.2 uH, 22 uF, 0.33R with 47 uF | −53 dB | 26.1 kHz | 0.72 | 0.5 dB | 144 mV |
| `cm-12v-2a` | choke 530 Ohm 4 A, 2.2 uH, 22 uF, 0.3R with 3x 22 uF | −50 dB | 26.1 kHz | 0.85 | 0.3 dB | 288 mV |
| `cm-12v-5a` | choke 700 Ohm 5.5 A, 1.5 uH, 22 uF, 0.24R with 4x 22 uF | −46 dB | 34.1 kHz | 0.79 | 1.3 dB | 305 mV |
| `cm-24v-1a` | choke 600 Ohm 1.2 A, 3.3 uH, 10 uF, 0.68R with 2x 10 uF | −46 dB | 35.5 kHz | 0.79 | 0.2 dB | 340 mV |

![12v-lc-3a](examples/filter_12v.png)

## Calculator

```sh
python3 filter_calc.py --vin 3.3 --iout 0.3 --ripple-in 30m --ripple-out 100u --freq 2.2M --vout-net +3V3A
python3 filter_calc.py --vin 12 --iout 2 --atten 50 --freq 400k --load switching          # in front of a converter
python3 filter_calc.py --vin 5 --iout 1 --atten 40 --topology lc-esr lc-rcd --json
```

It takes 10 to 30 seconds. For each topology it looks for the smallest filter that meets **every** requirement, counts the attenuation with all L and C at the low end of their tolerances, and prints a table of them. The first one is written. Its order: ferrite beads last, because their inductance is an estimate; designs with warnings after those without; then by board area. Pick another with `--topology`. Topologies that can't do it are missing from the table.

Every row passed the same checks as `filter_gen.py`, and the last line, `Again:`, is the command that makes the filter from its part numbers. Keep that command with the board: a newer gigalib can lead to other parts.

| Option | Default | Notes |
|---|---|---|
| `--vin`, `--iout` | required | V and A. Numbers can end in `u`, `m`, `k` or `M` |
| `--atten` | 40 | dB at `--freq`, worst case |
| `--freq2`, `--atten2` | none | a second requirement, such as `30M` and 50 dB for the noise of the switching edges. Without it, only `--freq` counts, and an RC can win that lets high frequencies through |
| `--ripple-in`, `--ripple-out` | none | V, instead of `--atten` |
| `--freq` | 500k | Hz, usually the switching frequency |
| `--damping` | 0.7 | lowest damping factor, 0 to 1, nominal |
| `--max-drop` | 3 | % of `--vin` |
| `--load` | linear | `switching`: a converter comes behind the filter, see [checks](#checks) |
| `--cm-ohms` | none | add a [common mode choke](#common-mode-choke) with at least this impedance at 100 MHz |
| `--cm-choke` | none | add this choke |
| `--gnd-in-net` | `GND_IN` | as below |
| `--topology` | all | one or more names from the table above |
| `--ambient` | 25 | C. Above 85 the 125 C rating of beads counts |
| `--r-case` | 0603 | case of the resistors. A series resistor gets a larger one if its power needs it |
| `--vin-net`, `--vout-net` | `+5V`, `+5V_FILT` | from `--vin` |
| `--ref-l`, `--ref-fb`, `--ref-fl`, `--ref-r`, `--ref-c` | 1 | first designators |
| `-o`, `--paste`, `--gigalib` | | as below |
| `--json` | off | print all results as JSON, write no files |

Exit codes are those in [AGENTS.md](../../../AGENTS.md). In Python: `search(Need(vin=5, iout=1, atten=40))` from `filter_calc` and `filter_need` returns the same list; `.design` is a `RailFilter`.

It picks from Murata GRM (X5R to X7R, rated 1.5 times the rail or more, 0402 to 1210), all inductors, beads and polarized capacitors with a rating, and 1 % resistors.

## Options

Of `filter_gen.py`. This is the complete list. In Python the same names are fields of `RailFilter`, with underscores; `--cin` is the list `input_caps`.

| Option | Default | Notes |
|---|---|---|
| `--preset` | lc-1a-z0.7 | a name from the table above |
| `--stages` | none | replaces the preset. One text per stage, see below. Needs `--vin` and `--iout` |
| `--vin`, `--iout` | those of the preset | V and A |
| `--freq` | 500e3 | Hz, where the attenuation is reported |
| `--atten` | none | dB needed at `--freq`, with L and C at their low end |
| `--freq2`, `--atten2` | none | the same at a second frequency |
| `--max-drop` | 3 | % of `--vin` |
| `--min-damping` | 0.45 | 0 allows an undamped filter |
| `--load` | linear | or `switching` |
| `--source-r`, `--source-l` | 0 | ohm and H of what feeds the filter, such as `1e-6` for a metre of cable |
| `--cin` | one like C | MPNs in front of the filter. The default is there when the filter starts with L, FB or a choke, not with R. `none` leaves it out, for a filter right at the output capacitors of its regulator |
| `--cm-choke` | that of the preset | MPN of a [common mode choke](#common-mode-choke) at the input. `none` leaves it out |
| `--gnd-in-net` | `GND_IN` | the return in front of the choke. Starts with `GND_` |
| `--ref-fl` | 1 | the choke |
| `--r-case` | 0603 | for resistors given as values |
| `--ambient` | 25 | C |
| `--vin-net`, `--vout-net` | `+5V`, `+5V_FILT` | from `--vin` |
| `--ref-l`, `--ref-fb`, `--ref-r`, `--ref-c` | 1 | first inductor, bead, resistor and capacitor. Input capacitors come first, then stage by stage |
| `--ref-pwr` | 1 | first `#PWR` symbol |
| `--no-plot` | off | don't write the `.svg` |
| `--strict` | off | warnings become errors |
| `-o`, `--output` | `filter_supply.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into an open schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

A stage is a list of `KEY=value`:

| Key | Part |
|---|---|
| `R` | resistor in series, before L |
| `L` or `FB` | inductor or ferrite bead, MPN |
| `RP` | resistor across L or FB |
| `LP` | inductor in series with RP |
| `RN`, `CN` | resistor and capacitor in series, across L: a notch |
| `C` | capacitors to GND, MPNs: `C=2xGRM...,EEH...` |
| `RD`, `CD` | damping branch: one resistor, then its capacitors to GND |

C and one of R, L and FB are required. Resistors are MPNs or values such as `0R22` or `4k7`.

## Nets

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `+5V` | power symbol | in | `--vin-net` |
| `+5V_FILT` | power symbol | out | `--vout-net` |
| `GND` | power symbol | | |
| `GND_IN` | power symbol | in | only with a choke: the return in front of it, `--gnd-in-net` |
| `5V_FILT_CM` | local label | inner | behind the choke |
| `5V_FILT_D1` | local label | inner | between RD and CD of stage 1 |
| `5V_FILT_M1` | local label | inner | between stage 1 and 2 |
| `5V_FILT_S1` | local label | inner | between R and L of stage 1 |
| `5V_FILT_P1` | local label | inner | between RP and LP of stage 1 |
| `5V_FILT_N1` | local label | inner | between RN and CN of stage 1 |

Inner nets are named after `--vout-net`, so give every filter its own.

## Checks

- **Errors:** inductor above its heating or saturation current; bead above its rated current; capacitor above its voltage; series resistor above its power; drop above `--max-drop`; attenuation below `--atten` or `--atten2`; LP above its current; choke above its voltage, or above its current at `--ambient`; damping factor below `--min-damping`; input and output rail with the same name. With `--load switching`: a peak output impedance above VIN / IOUT up to 1 MHz. A converter's input is a negative resistance of that size and can oscillate with the filter.
- **Warnings:** gain above 0 dB far above the corner, from the ESL of the capacitors; under 30 % margin to saturation; a bead with under 25 % of its inductance left; ceramics rated under 1.5 times the rail, others under 1.2 times; resistor above half its power; overshoot above a capacitor's rating when plugged into a live supply, at the input also through `--source-l`; under 6 dB between output impedance and converter.

## What the model assumes

The arithmetic agrees with ngspice within 0.001 dB. The parts are the weak spot, because gigalib and most datasheets don't have these values:

| Assumption | Value |
|---|---|
| Ceramics under DC bias | the rough formula of all templates here, `biased()`: 55 % left at half the rated voltage. It doesn't know the case size. The calculator therefore stays off the densest parts: at most 1 uF in 0402, 4.7 uF in 0603, 22 uF in 0805, 47 uF in 1206 |
| ESR of ceramics | 5 mOhm |
| ESL, on the board | 0.6 nH for 0402 to 1.2 nH for 1210, 2 nH for moulded parts, 4 nH for cans |
| Inductors | constant L at any current; winding capacitance from the SRF. No core loss |
| Aluminium parts without an ESR in the datasheet | their impedance at 100 kHz |

Above some 10 MHz the layout decides, not this plot.

### Ferrite beads

A bead's datasheet gives its impedance at 100 MHz and nothing about its inductance. The model takes 1.2 nH per ohm, and L / (1 + 12 I / Irated) with a DC current. Both are fitted to the beads that Analog Devices measured in AN-1368, which lose 70 to 85 % of their inductance at 20 % of the rated current. **Take the results as a guess within a factor of two**, and choose a bead rated five times the current.

## Not checked

- Common mode attenuation, also with a choke.
- Ripple current in the capacitors, and pulse power in RD when a supply is plugged in.
- Whether the regulator that feeds the filter is stable with it. Keep its feedback in front of the filter.
- DC bias curves, temperature and ageing.
- Negative rails.

## Good to know

- **The capacitor in front of L** keeps the ripple current in a short loop, and the inductance of the supply's wiring out of the filter. With the ideal source that the plot assumes it changes nothing; `--source-l` and `--source-r` show what it does on a board. It resonates with that inductance: keep this away from `--freq` (20 nH and 3 uF are at 650 kHz). The damping factor leaves this resonance out, the plot has it.
- **It works in both directions.** The gain from rail to load is also the share of a converter's input ripple current that reaches the source. For the filter in front of a converter, put the converter's own input capacitors behind it into `C`.
- **More ceramics behind the filter change the damping.** Capacitors at the load are in parallel with C. Add them to the stage and check again.
- **RD needs no power rating to speak of**: CD keeps the DC away from it.

## Sources

- Damping branches and their optimum: Erickson and Maksimovic, *Fundamentals of Power Electronics*, chapter 10. The tests compare the model with its formula for the peak output impedance.
- Damping factor and converter stability: Texas Instruments SNVA538, *Input Filter Design for Switching Power Supplies*, read as an extract.
- Ferrite beads: Analog Devices AN-1368 Rev. 0, *Ferrite Bead Demystified*, read as an extract.
- Ratings of all parts: gigalib.
