# CMOS

A CMOS clock oscillator with its bypass capacitor, enable pin and series resistor. Works with all 478 CMOS oscillators in gigalib: Abracon ASE, ASD, ASDMB, ASEMB and ASFLMB.

![Default schematic](cmos_oscillator.png)

```sh
python3 cmos_gen.py                                             # the example: ASE, 25 MHz, 3.3 V
python3 cmos_gen.py --mpn ASEMB-12.000MHZ-LC-T --vdd 1.8 -o clk_12m.kicad_sch
python3 cmos_gen.py --en-signal CLK_EN --out-net PHY_REFCLK --out-type global -o clk.kicad_sch
```

```python
from cmos_gen import Clock
clk = Clock(mpn="ASDMB-25.000MHZ-LC-T", vdd=1.8, ref_x=2)
print(clk.summary())
clk.write("clk.kicad_sch")
```

## Options

This is the complete list. In Python the same names are fields of `Clock`, with underscores; `--cin` is the list `input_caps`. MPN means a gigalib part number. R means a part number or a value such as `33R`.

| Option | Default | Notes |
|---|---|---|
| `--mpn` | ASE-25.000MHZ-L-C-T | oscillator, a gigalib part number |
| `--vdd` | the part's nominal voltage | V. Pass it for parts with a range (ASDMB, ASEMB, ASFLMB: 1.8 to 3.3 V); the default is the highest |
| `--vdd-tol` | 0.03 | supply tolerance. The whole range must stay within the part's limits |
| `--vdd-net` | from `--vdd` (`+3V3`) | rail name |
| `--cin` | GRM155R71C104KA88D (100 nF) | MPNs, `2xMPN` repeats one. At least 10 nF in total |
| `--rs` | 33R | R in series with the output. `none`: left out |
| `--en-signal` | none | net that drives EN. Without it EN is tied to VDD |
| `--en-signal-type` | local | label type: `local`, `hierarchical` or `global` |
| `--out-net` | from the frequency (`CLK_25M`) | name of the clock |
| `--out-type` | local | its label type |
| `--r-case` | 0402 | case size of resistors given as values |
| `--strict` | off | warnings become errors |
| `--ref-x` | 1 | designator of the oscillator. Also starts the name of the inner net |
| `--ref-r` | 1 | Rs |
| `--ref-c` | 1 | first bypass capacitor |
| `--ref-pwr` | 101 | first `#PWR` symbol |

Files (command line only; in Python use `write()`, `clipboard()` and `summary()`):

| Option | Default | Notes |
|---|---|---|
| `-o`, `--output` | `cmos_oscillator.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into an open schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Nets

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `+3V3` | power symbol | in | `--vdd-net` |
| `GND` | power symbol | | |
| `CLK_25M` | `--out-type` label | out | `--out-net` |
| name given with `--en-signal` | `--en-signal-type` label | in | high: running; low: off, output high-Z |
| `X1_OUT` | local label | inner | between the oscillator and Rs; not there with `--rs none` |

## Checks

- **Errors:** supply range outside the part's limits, bypass capacitor rated below the supply or less than 10 nF in total, two nets with one name, a part with another output type.
- **Warnings:** Rs above 100R.

## Good to know

- **33R is the usual starting value,** not one from Abracon: the datasheets don't give the output resistance. Together with it, Rs should make about 50 ohm.
- **The output load is not checked.** The summary prints the limit, 15 pF for most parts. It includes the track and every input.
- **EN is called Tri-State or Standby in Abracon's datasheets.** Its thresholds are not checked: drive it from logic on the same supply.

## Sources

Ratings come from gigalib, which has them from Abracon's datasheets. Bypass capacitor of 0.01 uF or more: ASDMB, ASEMB and ASFLMB rev. I, page 7. The oscillator's symbol is gigalib's own.
