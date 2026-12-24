# LM3480

Small regulator for high input voltages with the TI LM3480: 100 mA, up to 30 V in, fixed 3.3, 5, 12 or 15 V, SOT-23-3. The default is +5V from +12V.

![Default schematic](lm3480_linear.png)

```sh
python3 lm3480_gen.py                          # the example in this folder
python3 lm3480_gen.py --vin 24 --iout 0.01 -o ldo_5v.kicad_sch
python3 lm3480_gen.py --vout 12 --vin 15 --iout 0.05 --ref-u 7 -o ldo_12v.kicad_sch
```

```python
from lm3480_gen import Ldo
ldo = Ldo(vin=24, iout=0.01, ref_u=7)
print(ldo.summary())
ldo.write("ldo.kicad_sch")
```

## Options

This is the complete list. In Python the same names are fields of `Ldo`, with underscores; `--cin` and `--cout` are the lists `input_caps` and `output_caps`. MPN means a gigalib part number.

| Option | Default | Notes |
|---|---|---|
| `--vout` | 5 | V. 3.3, 5, 12 or 15 |
| `--iout` | none | A, up to 0.1. **Adds the thermal estimate to the drawing** and checks it; also used for the dropout |
| `--vin`, `--vin-tol` | 12, 0.05 | Up to 30 V, over the whole tolerance |
| `--part` | picked | MPN of the IC, instead of picking one for `--vout` and `--package` |
| `--package` | DBZ | TI's code or the package name, see below |
| `--cin` | GRM155R61H105KE05D (1 uF) | MPNs, `2xMPN` repeats one. At least 0.1 uF |
| `--cout` | GRM155R61H105KE05D (1 uF) | MPNs. At least 0.1 uF |
| `--r-case` | 0402 | not used, there are no resistors |
| `--ambient` | 25 | C, for the thermal estimate |
| `--rth-ja` | datasheet | C/W, junction to ambient on your board, if you know it |
| `--vin-net`, `--vout-net` | from the voltages (`+3V3`) | rail names. `--vout-net` is also the ending of the block's net names |
| `--strict` | off | warnings become errors |
| `--ref-u` | 1 | designator of the IC. Also starts the names of the inner nets |
| `--ref-c` | 1 | first capacitor: inputs, then outputs |
| `--ref-pwr` | 1 | first `#PWR` symbol |

| `--package` | Name | RthJA in the datasheet, C/W |
|---|---|---|
| `DBZ` | SOT-23-3 | 269.6 |

Files (command line only; in Python use `write()`, `clipboard()` and `summary()`):

| Option | Default | Notes |
|---|---|---|
| `-o`, `--output` | `lm3480_linear.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into an open schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Nets

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `+12V` | power symbol | in | `--vin-net` |
| `+5V` | power symbol | out | `--vout-net` |
| `GND` | power symbol |  |  |

## Checks

The [common checks](../README.md#what-is-checked) of all LDO templates. The thermal estimate counts 4 mA (maximum) for the IC itself.

## Good to know

- **Heat is the limit, not the current.** From 12 V to 5 V it can only carry about 40 mA at 25 C ambient. Give `--iout` so that this is checked.

## Sources

Limits come from TI SNVS011H (September 2015), the revision in gigalib. The part data and the footprint come from gigalib. The pinouts were compared with KiCad's `Regulator_Linear` library. The IC symbol is gigalib's own, `TI_LDO:<part number>`, embedded in the schematic.
