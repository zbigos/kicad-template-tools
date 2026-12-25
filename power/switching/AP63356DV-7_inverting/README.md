# AP63356 negative supply (inverting buck-boost)

The [AP63356 buck](../AP63356DV-7/) with two nodes renamed: what was its output is system ground, and what was its
ground is the negative rail. Datasheet constants come from the buck's script; the formulas here are different.

![example](ap63356_inv_supply.png)

```sh
python3 ap63356_inv_gen.py                               # +16V -> -5V, 0.1 A
python3 ap63356_inv_gen.py --vin 12 --vin-tol 0.1 --vout -3.3 --inductor IHLP2525CZEK4R7M01
```

## Before you lay it out

- **The chip's GND pin and its copper area are the negative rail, not ground.** Vias go to an area of that net.
- **Input surges must stay below 35 V - |VOUT|** at VIN. A cable plugged into ceramic capacitors can overshoot to
  twice its voltage.
- **It can't be switched from a 3.3 V signal** without a level shifter, and PG is referred to the negative rail.
  So there is no EN input and PG is not connected.

## Options

| Flag | Default | Meaning |
|---|---|---|
| `--mpn` | `AP63356DV-7` | or `AP63357DV-7` (PFM at light load) |
| `--vout` | -5.0 | output voltage, negative |
| `--iout` | 0.1 | load current, A |
| `--vin`, `--vin-tol` | 16, 0.3125 | input voltage and tolerance (11 to 21 V) |
| `--cin` | `GRM31CD71H106KE11L GRM155R61H104KE14D` | VIN to the negative rail, at the chip |
| `--bulk-caps` | `GRM31CD71H106KE11L` | VIN to system ground |
| `--cout` | `2xGRM32ER71E226KE15L` | system ground to the negative rail |
| `--inductor` | `IHLP2525CZEK100M5A` | 10 uH |
| `--clamp` | `PMEG2010ER` | Schottky, anode on the negative rail, cathode on ground; `none` to leave out |
| `--boot-cap` | `GRM155R71H104KE14D` | BST to SW |
| `--r-case` | 0402 | case of resistors given as values or picked |
| `--rtop`, `--rbot` | picked, 30k | feedback divider: ground to FB, FB to the negative rail |
| `--vout-tol` | 0.015 | allowed nominal setpoint error |
| `--ff-cap` | auto | across Rtop: `auto` (Table 1), `none` or a part number |
| `--vin-on`, `--vin-off` | none | UVLO divider, VIN to the negative rail. Both in volts from VIN to ground |
| `--en-rtop`, `--en-rbot` | picked | the UVLO resistors, if you want to choose |
| `--ambient` | 25 | C, for the thermal estimate |
| `--vin-net`, `--vout-net` | from the voltage | rail names |
| `--ref-u`, `--ref-l`, `--ref-c`, `--ref-r`, `--ref-d` | 1 | first designators |
| `--ref-pwr` | 310 | first #PWR symbol |
| `--strict` | off | warnings are errors |
| `-o`, `--output` | `ap63356_inv_supply.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into a schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Nets

| Net | Kind | Direction |
|---|---|---|
| `+16V` (`--vin-net`) | power symbol | in |
| `-5V` (`--vout-net`) | power symbol | out; also the chip's ground |
| `GND` | power symbol | |
| `U1_SW_-5V`, `U1_FB_-5V`, `U1_BST_-5V` | local | stay inside |
| `EN_-5V` | local, with the UVLO divider | stays inside |

## Formulas

Vo is the size of the output voltage. D = Vo / (VIN + Vo), average coil current Iout / (1 - D), ripple
VIN x D / (fSW x L), output ripple Iout x D / (fSW x Cout), right half plane zero
(1 - D)^2 x (Vo / Iout) / (2 pi x D x L).

## Checks

Errors: VIN + Vo above 32 V, VIN below 3.8 V, on-time below 120 ns at 500 kHz, peak above 4.0 A at 400 kHz or valley above 3.2 A,
the coil's saturation and DC ratings, capacitor and clamp voltages, less than 10 uF in either input group, the output
ripple, and UVLO thresholds that can't be met. Warnings: right half plane zero below 100 kHz (a rule of thumb, not
from the datasheet), L outside 2.2 to 10 uH, a coil that saturates below the 5 A typical limit, no clamp.

## Not verified

- **Loop stability.** Diodes' internal compensation, Table 1 and the feedforward capacitor are for a buck. The
  datasheet says nothing about an inverting circuit. Measure it.
- **Start-up into a load,** and how much current the clamp takes.
- **Efficiency and switching losses.** The thermal figure is conduction only.

## Sources

- Diodes DS41949 Rev. 3-2: pins p. 3, limits p. 5 and 6, Table 1 p. 17.
- Texas Instruments SNVA856, *Working With Inverting Buck-Boost Converters*: duty cycle, currents, ripple, right
  half plane zero, voltage stress and the clamp.
- Vishay 76946, *Creating a negative output voltage using a buck*: the wiring, duty cycle and voltage stress. It is
  written for another chip (SiP12116).
