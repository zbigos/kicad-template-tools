# Differential

Connects a differential clock of one standard to an input of another. Always AC coupled: the capacitors separate the two common mode voltages, and the resistors behind them give the receiver the one it wants.

| | to LVPECL | to LVDS | to HCSL | to CML |
|---|---|---|---|---|
| **from LVPECL** | yes, for another supply | yes | yes | yes |
| **from LVDS** | yes | yes, for another common mode | yes | low swing, warning |
| **from HCSL or LP-HCSL** | yes | yes | yes | low swing, warning |
| **from CML** | yes | yes | yes | yes |

HCSL to LVDS, the example:

![HCSL to LVDS](diffconv_hcsl_lvds.png)

LVPECL to LVDS, `--source lvpecl`:

![LVPECL to LVDS](diffconv_lvpecl_lvds.png)

LVDS to LVPECL, `--source lvds --sink lvpecl`:

![LVDS to LVPECL](diffconv_lvds_lvpecl.png)

LVDS to HCSL, `--source lvds --sink hcsl`:

![LVDS to HCSL](diffconv_lvds_hcsl.png)

LVPECL to CML, `--source lvpecl --sink cml`:

![LVPECL to CML](diffconv_lvpecl_cml.png)

LVPECL to a receiver with termination and bias inside, `--source lvpecl --receiver complete`:

![LVPECL to a complete receiver](diffconv_lvpecl_complete.png)

```sh
python3 diffconv_gen.py                                         # the example
python3 diffconv_gen.py --source lvpecl --sink hcsl --in-net SYNTH_CK --out-net PCIE_CK -o conv.kicad_sch
python3 diffconv_gen.py --source lvds --receiver complete --in-net CK --out-net MGTREFCLK0 -o mgt.kicad_sch
```

```python
from diffconv_gen import DiffConverter
c = DiffConverter(source="cml", vcc_source=1.8, sink="lvpecl", vcc=2.5, in_net="CK", out_net="PLL_REF")
print(c.summary())
c.write("conv.kicad_sch")
```

## How to choose the options

1. **`--source`:** the standard of the driver's outputs. `hcsl` and `lphcsl` are different circuits: classic HCSL needs resistors to GND, low-power HCSL must not have them. The driver's datasheet shows which.
2. **`--sink`:** the standard the receiver's input is specified for. If it accepts several, take the driver's own; then you may not need a converter at all.
3. **`--receiver`:** what the input already has inside.

   | Value | Behind the capacitors you get |
   |---|---|
   | `bare` | termination and bias, everything the input needs |
   | `biased` | 100R between the lines; the input sets its own common mode |
   | `complete` | nothing. `--sink` then only sets the swing it is adjusted to |

4. **`--vcc`:** supply of the **receiver**. `--vcc-source`: supply of the driver, only needed if it differs and the driver is LVPECL or CML.
5. **CML drivers:** many have their 50 ohm pull-ups inside. If the datasheet shows them outside, add `--r-pullup 49R9`.

## What each option draws

From left to right, for the P and the N line:

| Part | Drawn if | Value |
|---|---|---|
| Rs in series | source `hcsl` or `lphcsl` | 33R, `--r-series` |
| pull-up to the driver's supply | source `cml` and `--r-pullup` | |
| resistor to GND | source `lvpecl` or `hcsl` | 150R (84R5 at 2.5 V), or 49R9; `--r-load` |
| attenuator in series | source `lvpecl` into a smaller swing | 50 ohm x (800 mV / swing of the sink - 1); `--r-atten` |
| 100R between the lines | source `lvds`, receiver not `complete`, unless a 50 ohm divider follows | `--r-diff` |
| capacitor in series | always | 100 nF, `--coupling-cap` |
| divider to the receiver's supply and GND | receiver `bare`, sink `lvpecl`, `lvds` or `hcsl` | worked out from `--vcc`; `--r-top`, `--r-bot` |
| resistor to the receiver's supply | receiver `bare`, sink `cml` | 49R9, `--r-top` |
| 100R between the lines | other sources, sink `lvds` or receiver `biased` | `--r-diff` |

For LVPECL and HCSL the divider is also the 50 ohm termination. For LVDS it is a weak bias, and the 100R terminates.

## Options

This is the complete list. In Python the same names are fields of `DiffConverter`, with underscores. MPN means a gigalib part number. R means a part number or a value such as `100R`.

| Option | Default | Notes |
|---|---|---|
| `--source` | hcsl | `lvpecl`, `lvds`, `hcsl`, `lphcsl` or `cml` |
| `--sink` | lvds | `lvpecl`, `lvds`, `hcsl` or `cml` |
| `--receiver` | bare | `bare`, `biased` or `complete`. See above |
| `--vcc` | 3.3 | V, supply of the receiver |
| `--vcc-net` | from `--vcc` (`+3V3`) | its rail name |
| `--vcc-source` | same as `--vcc` | V, supply of the driver. Used for LVPECL and CML |
| `--vcc-source-net` | from `--vcc-source` | its rail name, for `--r-pullup` |
| `--r-series` | 33R | R, HCSL and LP-HCSL, in each line. 27R for 85 ohm pairs. `none`: left out |
| `--r-load` | 150R, 84R5 or 49R9 | R, LVPECL and HCSL, from each line to GND |
| `--r-pullup` | none | R, CML, from each line to the driver's supply |
| `--r-atten` | worked out for LVPECL, else none | R, in each line. `none`: left out |
| `--r-diff` | 100R | R, between the lines |
| `--r-top`, `--r-bot` | worked out | R, at the receiver, to its supply and to GND |
| `--coupling-cap` | GRM155R71C104KA88D (100 nF) | MPN |
| `--rc-case` | 0402 | case size of resistors that are picked or given as values |
| `--in-net` | CLK_IN | name of the clock from the driver, without `_P` and `_N` |
| `--in-type` | local | label type: `local`, `hierarchical` or `global` |
| `--out-net` | CLK_OUT | name of the clock to the receiver, without `_P` and `_N`. Also starts the inner net names |
| `--out-type` | local | its label type |
| `--net-class` | DIFF_100R | net class of the lines. `none`: no directives and no box |
| `--strict` | off | warnings become errors |
| `--ref-r` | 1 | first resistor, from left to right, P before N |
| `--ref-c` | 1 | coupling capacitors, P then N |
| `--ref-pwr` | 101 | first `#PWR` symbol |

Files (command line only; in Python use `write()`, `clipboard()` and `summary()`):

| Option | Default | Notes |
|---|---|---|
| `-o`, `--output` | `diffconv_hcsl_lvds.kicad_sch` | schematic to write, whatever is converted |
| `--paste` | none | also write a fragment to paste into an open schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Nets

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `CLK_IN_P`, `CLK_IN_N` | `--in-type` labels | in, from the driver | `--in-net` |
| `CLK_OUT_P`, `CLK_OUT_N` | `--out-type` labels | out, to the receiver | `--out-net` |
| `+3V3` | power symbol | in | `--vcc-net`; not there if nothing needs it |
| `GND` | power symbol | | |
| `CLK_OUT_A_P`, `CLK_OUT_A_N` | local labels | inner | between two parts in series; a third gives `CLK_OUT_B` |

## Checks

- **Errors:** an unknown standard, LVPECL below 2.5 V, too little supply to bias LVDS, a missing resistor the circuit needs, one rail name with two voltages, input and output with the same name.
- **Warnings:** a termination more than 5 % off the line, a common mode more than 0.1 V off, a swing below what the receiving standard is sure to accept or far above what it usually gets.

## Good to know

- **Only for clocks that never stop.** Behind the capacitors a stopped clock drifts to the bias voltage and the receiver may toggle.
- **LVDS or HCSL into CML** arrives with about 350 mV; CML inputs are only sure to work from 400 mV. Many accept less: check the datasheet and tell the user.
- **The swings are typical values** of each standard, not of your chips.
- **DC coupled circuits are not covered.** They only work for certain pairs of supplies, and need the exact levels of both chips.

## Sources

| Circuit | From |
|---|---|
| LVDS to LVPECL, to HCSL, to LVDS inputs with bias or termination inside; HCSL to LVPECL and LVDS; 13k and 7.5k for LVDS; LP-HCSL without resistors to GND; Rs | TI SNAA377 (2025) |
| LVPECL to LVPECL and LVDS, CML sources and pull-ups, smallest input swings | TI SCAA059C (2007) |
| attenuator behind LVPECL, LVPECL to HCSL and CML, typical swings | Microchip, Differential Clock Translation |
| 100R before the capacitors for LVDS drivers | TI LMK00301 datasheet |

Vendors differ a little: Microchip and older TI notes use 10 nF, newer ones 100 nF; Microchip biases LVDS with 8.7k and 5k. This script uses 100 nF and TI's divider. Combinations that none of them draws, such as CML to HCSL, are put together from the same two halves.
