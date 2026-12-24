# ClearClock

An LVPECL, LVDS or HCSL oscillator with its bypass capacitors, enable pin and the termination its output needs. Works with all 184 differential oscillators in gigalib: Abracon AK1B, AK2, AK2A, AK3A, AX3, AK5, AK7, AX5 and AX7.

**The part number decides the circuit.** The letter after the series is the output type: `P` LVPECL, `D` LVDS, `H` HCSL (AX3**P**AF1, AX3**D**AF1, AX3**H**AF1).

| Output | DC coupled, the default | `--coupling ac` |
|---|---|---|
| LVDS | 100R between the lines | capacitors behind the 100R, or `--bias-net` |
| LVPECL | four resistors: 50 ohm to VDD - 2 V | 150R to GND (84R5 at 2.5 V), capacitors, 100R |
| HCSL | 33R in series and 49R9 to GND | the same, then capacitors |

LVDS, the example:

![LVDS](clearclock_lvds.png)

LVPECL, `--mpn AX3PAF1-156.2500T`:

![LVPECL](clearclock_lvpecl.png)

HCSL, `--mpn AX3HAF1-100.0000T`:

![HCSL](clearclock_hcsl.png)

LVPECL into a transceiver reference clock input, `--mpn AX3PAF1-156.2500T --coupling ac --receiver complete`:

![LVPECL, AC coupled](clearclock_lvpecl_ac.png)

LVDS at 1.8 V with AX5, which has to be AC coupled, `--mpn AX5DCF1-156.2500 --bias-net +1V3 --bias-volts 1.3`:

![LVDS, AC coupled](clearclock_lvds_ac.png)

```sh
python3 clearclock_gen.py                                       # the example: LVDS, 156.25 MHz
python3 clearclock_gen.py --mpn AX3HAF1-100.0000T --out-net PCIE_REFCLK -o pcie.kicad_sch
python3 clearclock_gen.py --coupling ac --receiver complete --out-net MGTREFCLK0 -o mgt.kicad_sch
```

```python
from clearclock_gen import DiffClock
clk = DiffClock(mpn="AX3PAF1-156.2500T", coupling="ac", receiver="complete", ref_x=2)
print(clk.summary())
clk.write("clk.kicad_sch")
```

## How to choose the options

1. **Is the receiver of the same standard as the oscillator?** If not, use `--coupling open` and add [`../../conversion/Differential`](../../conversion/Differential/). Its `--in-net` is this block's `--out-net`.
2. **Same standard and same supply:** the default, DC coupled.
3. **The receiver's datasheet asks for AC coupling, or it runs from another supply:** `--coupling ac`. Behind the capacitors the receiver has to set its own common mode. If it can't, give it a rail with `--bias-net` and `--bias-volts`.
4. **The receiver has its 100 ohm inside:** `--receiver complete`. For DC coupled LVDS that leaves the resistor out; with `--coupling ac` only the capacitors remain. LVPECL and HCSL keep their resistors to GND, because the driver needs them.
5. **LVPECL with a VTT rail on the board:** `--bias-net VTT --bias-volts 1.3` uses two resistors to VTT instead of four.

## Options

This is the complete list. In Python the same names are fields of `DiffClock`, with underscores; `--cin` is the list `input_caps`. MPN means a gigalib part number. R means a part number or a value such as `100R`.

| Option | Default | Notes |
|---|---|---|
| `--mpn` | AX3DAF1-156.2500T | oscillator, a gigalib part number |
| `--vdd` | the part's nominal voltage | V. Pass it for parts with a range (AK2A and AK3A with code D: 2.5 to 3.3 V); the default is the highest |
| `--vdd-tol` | 0.03 | supply tolerance. The whole range must stay within the part's limits |
| `--vdd-net` | from `--vdd` (`+3V3`) | rail name |
| `--cin` | GRM155R71C104KA88D (100 nF) | MPNs, `2xMPN` repeats one. Abracon adds 10 uF for AX5 and AX7: GRM155R61A106ME11D |
| `--coupling` | `dc`; `ac` for AX5 and AX7 LVDS at 1.8 V | `dc`, `ac`, or `open`: nothing at the outputs, for a converter |
| `--receiver` | bare | `bare` or `complete` (terminates and biases itself). See above |
| `--r-top` | 127R, or 249R at 2.5 V | R, LVPECL, from each line to VDD |
| `--r-bot` | 82R5, or 61R9 at 2.5 V | R, LVPECL, from each line to GND |
| `--r-emitter` | 150R, or 84R5 at 2.5 V | R, LVPECL with `ac`, from each line to GND |
| `--r-series` | 33R; none for AX5 and AX7 | R, HCSL, in each line. `none`: left out |
| `--r-shunt` | 49R9 | R, HCSL, from each line to GND |
| `--r-diff` | 100R | R, between the lines |
| `--r-bias` | 49R9 | R, from each line to `--bias-net` |
| `--coupling-cap` | GRM155R71C104KA88D (100 nF) | MPN, in each line with `ac` |
| `--bias-net`, `--bias-volts` | none | rail behind the capacitors: name and voltage. Set both. For DC coupled LVPECL it is VTT, VDD - 2 V |
| `--net-class` | DIFF_100R | net class of the lines. `none`: no directives and no box |
| `--en-signal` | none | net that drives OE. Without it OE is tied to its active level |
| `--en-signal-type` | local | label type: `local`, `hierarchical` or `global` |
| `--out-net` | from the frequency (`CLK_156M25`) | name of the clock, without `_P` and `_N` |
| `--out-type` | local | its label type |
| `--r-case` | 0402 | case size of resistors that are picked or given as values |
| `--strict` | off | warnings become errors |
| `--ref-x` | 1 | designator of the oscillator. Also starts the names of the inner nets |
| `--ref-r` | 1 | first resistor, from left to right, P before N |
| `--ref-c` | 1 | bypass capacitors, then the coupling capacitors |
| `--ref-pwr` | 101 | first `#PWR` symbol |

Files (command line only; in Python use `write()`, `clipboard()` and `summary()`):

| Option | Default | Notes |
|---|---|---|
| `-o`, `--output` | `clearclock_lvds.kicad_sch` | schematic to write, whatever the output type is |
| `--paste` | none | also write a fragment to paste into an open schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Nets

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `+3V3` | power symbol | in | `--vdd-net` |
| `GND` | power symbol | | |
| `CLK_156M25_P`, `CLK_156M25_N` | `--out-type` labels | out | `--out-net` |
| name given with `--en-signal` | `--en-signal-type` label | in | the summary says which level runs |
| name given with `--bias-net` | power symbol | in | has to source and sink current |
| `X1_OUT_P`, `X1_OUT_N` | local labels | inner | at the oscillator, if something is in series |
| `X1_LINE_P`, `X1_LINE_N` | local labels | inner | HCSL with `ac`: between Rs and the capacitors |

## Checks

- **Errors:** supply range outside the part's limits, bypass capacitor below the supply or under 10 nF, AX5 or AX7 LVDS at 1.8 V without AC coupling, a VTT that is not VDD - 2 V, options that contradict each other, two nets with one name, a CMOS part.
- **Warnings:** a termination more than 5 % off the line, LVPECL resistors that give another voltage than VDD - 2 V, AX5 or AX7 LVDS at 1.8 V without a bias rail.

## Good to know

- **The termination belongs at the receiver,** Rs and the LVPECL resistors to GND of an AC coupled circuit at the oscillator. The notes on the sheet name the parts.
- **1.8 V LVDS of AX5 and AX7:** Abracon asks for 1.3 V on the receiver side, from a rail of its own.
- **AC coupled HCSL** ends in its 49R9 already. A receiver with 100 ohm inside loads it a second time and gets half the swing.
- **Not checked:** the receiver's limits, resistor power, jitter, OE thresholds. OE of AK2 is on pin 2 with code 2, but code 3 on the other series; the symbol has it right.
- **AK3A's datasheet** puts its bypass capacitor "between pin 2 and pin 4". Supply and ground are pins 6 and 3, as drawn here.

## Sources

- **Terminations:** Abracon's test circuits in AK1B p. 9, AK2 p. 9, AK2A p. 8 and 9, AK3A p. 8, AK5 p. 6, AK7 p. 10, AX3 p. 12, AX5 p. 11 and AX7 p. 10. Theirs are 250, 62.5 and 50 ohm where this uses 249, 61.9 and 49.9.
- **150R to GND for AC coupled LVPECL:** TI SCAA059C (2007) and SNAA377 (2025), which allows 140 to 220 ohm. 84 ohm at 2.5 V: Microchip, LVPECL application.
- **Ratings** come from gigalib, which has them from Abracon's datasheets. The oscillator's symbol is gigalib's own.
