# TLV767

General-purpose LDO with the TI TLV767: 1 A, 2.5 to 16 V in, fixed or adjustable from 0.8 to 14.6 V. The default is +3V3 from +5V in WSON-6.

![Default schematic](tlv767_linear.png)

```sh
python3 tlv767_gen.py                          # the example in this folder
python3 tlv767_gen.py --vout 1.2 --vin 3.3 --iout 0.3 -o ldo_1v2.kicad_sch
python3 tlv767_gen.py --vout 9 --vin 12 --iout 0.2 --en-signal EN_9V -o ldo_9v.kicad_sch
```

```python
from tlv767_gen import Ldo
ldo = Ldo(vout=1.2, vin=3.3, iout=0.3, ref_u=7)
print(ldo.summary())
ldo.write("ldo.kicad_sch")
```

## Options

This is the complete list. In Python the same names are fields of `Ldo`, with underscores; `--cin` and `--cout` are the lists `input_caps` and `output_caps`. MPN means a gigalib part number. R means a part number or a value such as `10k`, `4k53` or `100R`.

| Option | Default | Notes |
|---|---|---|
| `--vout` | 3.3 | V. A fixed version if there is one, else the adjustable one with a divider, 0.8 to 14.6 V |
| `--iout` | none | A, up to 1, or 0.8 with VIN below 3 V. **Adds the thermal estimate to the drawing** and checks it; also used for the dropout |
| `--vin`, `--vin-tol` | 5, 0.05 | 2.5 to 16 V, over the whole tolerance |
| `--part` | picked | MPN of the IC, instead of picking one for `--vout` and `--package` |
| `--package` | DRV | TI's code or the package name, see below |
| `--cin` | GRM188R61E225KA12D (2.2 uF) | MPNs, `2xMPN` repeats one. At least 1 uF |
| `--cout` | GRM188R61E225KA12D (2.2 uF) | MPNs. 1 to 220 uF, at least 0.5 uF left under bias, ESR 2 to 500 mohm |
| `--rtop`, `--rbot` | picked, 47k | R. Output divider; setting one asks for an adjustable part. The divider must carry 5 uA or more; the feed-forward capacitor that less would need is not offered |
| `--vout-tol` | 0.01 | allowed nominal error of the divider |
| `--r-case` | 0402 | case size of resistors that are picked or given as values |
| `--en-signal` | none | net that drives EN. Without it EN is tied to VIN |
| `--en-signal-type` | local | label type: `local`, `hierarchical` or `global` |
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
| `DRV` | WSON-6 | 77.7 |
| `DGN` | HVSSOP-8 | 60.1 |
| `DBV` | SOT-23-5, 8 V only | 165.7 |

Files (command line only; in Python use `write()`, `clipboard()` and `summary()`):

| Option | Default | Notes |
|---|---|---|
| `-o`, `--output` | `tlv767_linear.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into an open schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Nets

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `+5V` | power symbol | in | `--vin-net` |
| `+3V3` | power symbol | out | `--vout-net` |
| `GND` | power symbol |  |  |
| name given with `--en-signal` | `--en-signal-type` label | in | on above 1.2 V, off below 0.4 V |
| `U1_FB_3V3` | local label | inner | divider tap, adjustable parts only |

## Checks

The [common checks](../README.md#what-is-checked) of all LDO templates, those of the divider. The thermal estimate counts 1.5 mA (typical at 1 A) for the IC itself.

## Good to know

- **Dropout is checked with the limit for 1 A** (1.4 V in DRV, 1.5 V in DGN), or for 800 mA with VIN below 3 V (1.3 V), also for smaller currents. The datasheet has no others. It gives none for DBV; the one of DGN is used.
- **TLV76780DBVR** is the only part in SOT-23-5. Its code means 8.0 V, but the datasheet's fixed voltages end at 6.6 V. The script warns.

## Sources

Limits come from TI SLVSE84D (July 2021), the revision in gigalib. The part data and the footprint come from gigalib. The pinouts were compared with KiCad's `Regulator_Linear` library where it has the package. The IC symbol is gigalib's own, `TI_LDO:<part number>`, embedded in the schematic.
