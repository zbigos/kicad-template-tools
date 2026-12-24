# TLV1117

The TI TLV1117: 800 mA, up to 15 V in, fixed or adjustable from 1.25 to 13.8 V. The default is +3V3 from +5V in SOT-223.

![Default schematic](tlv1117_linear.png)

```sh
python3 tlv1117_gen.py                          # the example in this folder
python3 tlv1117_gen.py --vout 1.8 --iout 0.2 -o ldo_1v8.kicad_sch
python3 tlv1117_gen.py --vout 9 --vin 12 --iout 0.2 --package KVU -o ldo_9v.kicad_sch
```

```python
from tlv1117_gen import Ldo
ldo = Ldo(vout=1.8, iout=0.2, ref_u=7)
print(ldo.summary())
ldo.write("ldo.kicad_sch")
```

## Options

This is the complete list. In Python the same names are fields of `Ldo`, with underscores; `--cin` and `--cout` are the lists `input_caps` and `output_caps`. MPN means a gigalib part number. R means a part number or a value such as `10k`, `4k53` or `100R`.

| Option | Default | Notes |
|---|---|---|
| `--vout` | 3.3 | V. A fixed version if there is one, else the adjustable one with a divider, up to 13.8 V |
| `--iout` | none | A, up to 0.8. **Adds the thermal estimate to the drawing** and checks it; also used for the dropout |
| `--vin`, `--vin-tol` | 5, 0.05 | Up to 15 V. The minimum depends on the version: 2.7 V adjustable, 4.7 V for 3.3 V, over the whole tolerance |
| `--part` | picked | MPN of the IC, instead of picking one for `--vout` and `--package` |
| `--package` | DCY | TI's code or the package name, see below |
| `--cin` | GRM21BR61E106KA73L (10 uF) | MPNs, `2xMPN` repeats one. No minimum in the datasheet |
| `--cout` | EEEFN1V470P (47 uF, 0.36 ohm) | MPNs. At least 10 uF with an ESR of 0.2 to 0.5 ohm (fixed) or 0.2 to 10 ohm (adjustable) |
| `--rtop`, `--rbot` | 120R, picked | R. Output divider; setting one asks for an adjustable part. 5 mA or more must flow, the minimum load, so Rtop is 250 ohm at most |
| `--vout-tol` | 0.01 | allowed nominal error of the divider |
| `--r-case` | 0402 | case size of resistors that are picked or given as values |
| `--ambient` | 25 | C, for the thermal estimate |
| `--rth-ja` | datasheet | C/W, junction to ambient on your board, if you know it |
| `--vin-net`, `--vout-net` | from the voltages (`+3V3`) | rail names. `--vout-net` is also the ending of the block's net names |
| `--strict` | off | warnings become errors |
| `--ref-u` | 1 | designator of the IC. Also starts the names of the inner nets |
| `--ref-r` | 1 | Rtop, then Rbot |
| `--ref-c` | 1 | first capacitor: inputs, then outputs |
| `--ref-pwr` | 1 | first `#PWR` symbol |

| `--package` | Name | RthJA in the datasheet, C/W |
|---|---|---|
| `DCY` | SOT-223-4 | 104.3 |
| `KVU` | TO-252-3 | 67.2 fixed, 50.9 adjustable |
| `KTT` | TO-263-3, adjustable only | 27.5 |

Files (command line only; in Python use `write()`, `clipboard()` and `summary()`):

| Option | Default | Notes |
|---|---|---|
| `-o`, `--output` | `tlv1117_linear.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into an open schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Nets

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `+5V` | power symbol | in | `--vin-net` |
| `+3V3` | power symbol | out | `--vout-net` |
| `GND` | power symbol |  |  |
| `U1_ADJ_3V3` | local label | inner | divider tap, adjustable parts only |

## Checks

The [common checks](../README.md#what-is-checked) of all LDO templates, those of the divider. The thermal estimate counts 10 mA (C grade) or 15 mA (I grade), maximum for the IC itself.

## Good to know

- **Two chips, one part number.** TI ships an older and a newer chip; only the label tells them apart. Every limit here is the worse of the two. That is why a fixed version wants an output ESR between 0.2 ohm (older) and 0.5 ohm (newer).
- **A ceramic output capacitor is refused.** The older chip needs the ESR.

## Sources

Limits come from TI SLVS561O (June 2025), the revision in gigalib. The part data and the footprint come from gigalib. The pinouts were compared with KiCad's `Regulator_Linear` library. The IC symbol is gigalib's own, `TI_LDO:<part number>`, embedded in the schematic.
