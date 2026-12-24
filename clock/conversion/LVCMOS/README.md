# LVCMOS

Connects an LVCMOS clock, one wire that swings from GND to the supply, to an input it doesn't fit directly. `--sink` decides the circuit.

`--sink differential`, the example. P gets half the swing, N sits in its middle:

![To a differential input](lvcmos_differential.png)

`--sink crystal`, for the XIN pin of a chip in place of a crystal:

![To a crystal input](lvcmos_crystal.png)

`--sink lvcmos --vcc 1.8`, down to a lower voltage:

![To a lower voltage](lvcmos_lvcmos.png)

```sh
python3 lvcmos_gen.py                                           # the example
python3 lvcmos_gen.py --sink crystal --in-net CLK_25M --out-net PHY_XI -o xin.kicad_sch
python3 lvcmos_gen.py --sink lvcmos --vcc 1.8 --in-net MCO --out-net MCO_1V8 -o mco.kicad_sch
```

```python
from lvcmos_gen import FromLvcmos
c = FromLvcmos(sink="differential", vcc_source=2.5, vcc=3.3, r_out=17, in_net="CK", out_net="PLL_REF")
print(c.summary())
c.write("conv.kicad_sch")
```

## How to choose the options

1. **`--sink`:** what the receiving pin is. For a clock buffer input that takes "any differential signal", use `differential`.
2. **`--vcc-source` and `--vcc`:** supply of the driver, and of the receiver. Don't swap them.
3. **`--r-out`:** output resistance of the driver, if its datasheet has it. 7 ohm is typical for a clock driver; microcontroller and FPGA pins have more, often 20 to 50 ohm. Rs is worked out from it.
4. **`--sink lvcmos` with a short track:** a larger `--r-bot`, such as `1k`, saves most of the current. The default ends a 50 ohm line and takes 36 mA from 3.3 to 1.8 V, more than most logic pins may supply.

With a CMOS oscillator from [`../../oscillator/CMOS`](../../oscillator/CMOS/), give that one `--rs none`: Rs is in this block.

## Options

This is the complete list. In Python the same names are fields of `FromLvcmos`, with underscores. MPN means a gigalib part number. R means a part number or a value such as `100R`.

| Option | Default | Notes |
|---|---|---|
| `--sink` | differential | `differential`, `crystal` or `lvcmos` |
| `--vcc-source` | 3.3 | V, supply of the driver |
| `--vcc` | 3.3 | V, supply of the receiver. For `lvcmos` it must be below `--vcc-source` |
| `--vcc-net` | from `--vcc` (`+3V3`) | its rail name |
| `--r-out` | 7 | ohm, output resistance of the driver |
| `--r-series` | worked out | R, at the driver. 50 ohm less `--r-out`, or what the divider needs for `lvcmos` |
| `--r-top` | 100R | R, `differential` and `crystal`, to the receiver's supply |
| `--r-bot` | 100R; 49R9 for `lvcmos` | R, to GND |
| `--r-ref-top` | 1k | R, `differential`, from N to the supply |
| `--r-ref-bot` | worked out | R, `differential`, from N to GND |
| `--cap` | GRM155R71C104KA88D (100 nF) | MPN. `differential`: from N to GND. `crystal`: in series |
| `--vout-tol` | 0.05 | `lvcmos`: allowed error of the high level |
| `--rc-case` | 0402 | case size of resistors that are picked or given as values |
| `--in-net` | CLK_IN | name of the clock from the driver |
| `--in-type` | local | label type: `local`, `hierarchical` or `global` |
| `--out-net` | CLK_OUT | name of the clock to the receiver. `differential`: becomes `CLK_OUT_P` and `CLK_OUT_N` |
| `--out-type` | local | its label type |
| `--strict` | off | warnings become errors |
| `--ref-r` | 1 | Rs, top and bottom of the termination, top and bottom of the reference |
| `--ref-c` | 1 | the capacitor |
| `--ref-pwr` | 101 | first `#PWR` symbol |

Files (command line only; in Python use `write()`, `clipboard()` and `summary()`):

| Option | Default | Notes |
|---|---|---|
| `-o`, `--output` | `lvcmos_differential.kicad_sch` | schematic to write, whatever the sink is |
| `--paste` | none | also write a fragment to paste into an open schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Nets

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `CLK_IN` | `--in-type` label | in, from the driver | `--in-net` |
| `CLK_OUT_P`, `CLK_OUT_N` | `--out-type` labels | out, to the receiver | `differential`. N is a DC voltage, not a clock |
| `CLK_OUT` | `--out-type` label | out, to the receiver | `crystal` and `lvcmos` |
| `+3V3` | power symbol | in | `--vcc-net`; not there for `lvcmos` |
| `GND` | power symbol | | |
| `CLK_OUT_A` | local label | inner | `crystal`: before the capacitor |

## Checks

- **Errors:** an unknown sink, `lvcmos` to an equal or higher voltage, a high level off by more than `--vout-tol`, two nets with one name.
- **Warnings:** a source or termination more than 10 % off 50 ohm, a P line that rises above the receiver's supply, a reference that is not in the middle of the clock.

## Good to know

- **`differential` does not fit every differential input.** P and N sit around half the supply with 1.65 V of swing at 3.3 V. An input with a narrow common mode range, such as a pure LVDS or HCSL one, may not take that: check its limits. A larger `--r-series` lowers the swing.
- **`crystal`: leave the chip's XOUT pin open,** and check that its datasheet allows an external clock on XIN. Some chips need a register or strap for it.
- **Current and power are not checked.** The summary prints the current of the `lvcmos` circuit. The 100R termination takes about 17 mA from 3.3 V.

## Sources

Renesas (IDT): AN-836 rev. A for `differential`, AN-837 rev. A figure 1 for `crystal`, Quick Guide - Output Terminations (2017) figure 3 for `lvcmos` and the 7 ohm of a typical driver.
