# TPS7A20

Low-noise LDO with the TI TPS7A20: 300 mA, 7 uVrms, 1.6 to 6 V in, fixed outputs from 0.8 to 5.5 V. The default is +3V3 from +5V in SOT-23-5.

![Default schematic](tps7a20_linear.png)

```sh
python3 tps7a20_gen.py                          # the example in this folder
python3 tps7a20_gen.py --vout 1.8 --vin 3.3 --iout 0.2 -o ldo_1v8.kicad_sch
python3 tps7a20_gen.py --package DQN --en-signal PG_1V0 --ref-u 7 -o ldo_3v3.kicad_sch
```

```python
from tps7a20_gen import Ldo
ldo = Ldo(vout=1.8, vin=3.3, iout=0.2, en_signal="PG_1V0", ref_u=7)
print(ldo.summary())
ldo.write("ldo.kicad_sch")
```

## Options

This is the complete list. In Python the same names are fields of `Ldo`, with underscores; `--cin` and `--cout` are the lists `input_caps` and `output_caps`. MPN means a gigalib part number.

| Option | Default | Notes |
|---|---|---|
| `--vout` | 3.3 | V. Only voltages that gigalib has in the chosen package |
| `--iout` | none | A, up to 0.3. **Adds the thermal estimate to the drawing** and checks it; also used for the dropout |
| `--vin`, `--vin-tol` | 5, 0.05 | 1.6 to 6 V, over the whole tolerance |
| `--part` | picked | MPN of the IC, instead of picking one for `--vout` and `--package` |
| `--package` | DBV | TI's code or the package name, see below. DSBGA-4 comes in two versions, so give the code |
| `--cin` | GRM155R61C105KA12D (1 uF) | MPNs, `2xMPN` repeats one. At least 1 uF |
| `--cout` | GRM155R61C105KA12D (1 uF) | MPNs. 1 to 200 uF, at least 0.47 uF left under bias, ESR up to 0.1 ohm |
| `--r-case` | 0402 | not used, there are no resistors |
| `--en-signal` | none | net that drives EN. Without it EN is tied to VIN |
| `--en-signal-type` | local | label type: `local`, `hierarchical` or `global` |
| `--ambient` | 25 | C, for the thermal estimate |
| `--rth-ja` | datasheet | C/W, junction to ambient on your board, if you know it |
| `--vin-net`, `--vout-net` | from the voltages (`+3V3`) | rail names. `--vout-net` is also the ending of the block's net names |
| `--strict` | off | warnings become errors |
| `--ref-u` | 1 | designator of the IC. Also starts the names of the inner nets |
| `--ref-c` | 1 | first capacitor: inputs, then outputs |
| `--ref-pwr` | 1 | first `#PWR` symbol |

| `--package` | Name | RthJA in the datasheet, C/W |
|---|---|---|
| `DBV` | SOT-23-5 | 187.1 |
| `DQN` | X2SON-4 | 166.1 |
| `YCJ` | DSBGA-4 | 199.6 |
| `YCK` | DSBGA-4 | 201.4 |

Files (command line only; in Python use `write()`, `clipboard()` and `summary()`):

| Option | Default | Notes |
|---|---|---|
| `-o`, `--output` | `tps7a20_linear.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into an open schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Nets

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `+5V` | power symbol | in | `--vin-net` |
| `+3V3` | power symbol | out | `--vout-net` |
| `GND` | power symbol |  |  |
| name given with `--en-signal` | `--en-signal-type` label | in | on above 0.9 V, off below 0.3 V |

## Checks

The [common checks](../README.md#what-is-checked) of all LDO templates. The thermal estimate counts 2 mA (typical at 300 mA) for the IC itself.

## Good to know

- **Dropout is checked with the limit for 300 mA**, also for smaller currents, because the datasheet has no others.
- The parts picked have active output discharge (`P` in the part number) if there is one.

## Sources

Limits come from TI SBVS338H (July 2024), the revision in gigalib. The part data and the footprint come from gigalib. The pinouts were compared with KiCad's `Regulator_Linear` library where it has the package. The IC symbol is gigalib's own, `TI_LDO:<part number>`, embedded in the schematic.
