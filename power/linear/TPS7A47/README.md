# TPS7A47

Very low-noise LDO with the TI TPS7A47: 1 A, 4 uVrms, 3 to 35 V in, 1.4 to 34 V out. The default is +3V3 from +5V in VQFN-20, with the voltage set by the IC's pins.

![Default schematic](tps7a47_linear.png)

```sh
python3 tps7a47_gen.py                          # the example in this folder
python3 tps7a47_gen.py --vout 5 --vin 6.5 --iout 0.5 -o ldo_5v.kicad_sch
python3 tps7a47_gen.py --vout 24 --vin 28 --iout 0.1 --cin GRM21BR61H106KE43L --cout 3xGRM21BR61H106KE43L -o ldo_24v.kicad_sch
```

```python
from tps7a47_gen import Ldo
ldo = Ldo(vout=5, vin=6.5, iout=0.5, ref_u=7)
print(ldo.summary())
ldo.write("ldo.kicad_sch")
```

## Options

This is the complete list. In Python the same names are fields of `Ldo`, with underscores; `--cin` and `--cout` are the lists `input_caps` and `output_caps`. MPN means a gigalib part number. R means a part number or a value such as `10k`, `4k53` or `100R`.

| Option | Default | Notes |
|---|---|---|
| `--vout` | 3.3 | V. 1.4 to 20.5 V in 0.1 V steps by the pins, anything else up to 34 V with a divider |
| `--iout` | none | A, up to 1. **Adds the thermal estimate to the drawing** and checks it; also used for the dropout |
| `--vin`, `--vin-tol` | 5, 0.05 | 3 to 35 V, over the whole tolerance |
| `--part` | picked | MPN of the IC, instead of picking one for `--vout` and `--package` |
| `--package` | RGW | TI's code or the package name, see below |
| `--cin` | GRM21BR61E106KA73L (10 uF) | MPNs, `2xMPN` repeats one. At least 1 uF, 10 uF recommended |
| `--cout` | 2x GRM21BR61E226ME44L (22 uF) | MPNs. At least 10 uF; TI recommends about 50 uF for low noise |
| `--resistors` | off | use a divider even if the pins can set `--vout` |
| `--nr-cap` | GRM155R61E105KA12D (1 uF) | MPN, noise reduction. At least 10 nF; 1 uF gives the lowest noise |
| `--rtop`, `--rbot` | picked, 10k | R. Output divider; setting one asks for an adjustable part. Needs a TPS7A4701, which is then picked |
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
| `--ref-c` | 1 | first capacitor: inputs, then outputs, then NR |
| `--ref-pwr` | 1 | first `#PWR` symbol |

| `--package` | Name | RthJA in the datasheet, C/W |
|---|---|---|
| `RGW` | VQFN-20 | 32.5 |

Files (command line only; in Python use `write()`, `clipboard()` and `summary()`):

| Option | Default | Notes |
|---|---|---|
| `-o`, `--output` | `tps7a47_linear.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into an open schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Nets

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `+5V` | power symbol | in | `--vin-net` |
| `+3V3` | power symbol | out | `--vout-net` |
| `GND` | power symbol |  |  |
| name given with `--en-signal` | `--en-signal-type` label | in | on above 2 V, off below 0.4 V |
| `U1_FB_3V3` | local label | inner | divider tap, adjustable parts only |
| `U1_NR_3V3` | local label | inner | noise reduction capacitor |

## Checks

The [common checks](../README.md#what-is-checked) of all LDO templates, those of the divider. The thermal estimate counts 6.1 mA (typical at 1 A) for the IC itself.

## Good to know

- **The voltage pins:** each one tied to GND adds its voltage to 1.4 V; the others stay open. The summary and the note list them.
- **Dropout is checked with the limit for 1 A** (0.45 V), also for smaller currents, because the datasheet has no other maximum.
- A TPS7A4701 can be set by its pins too: give it with `--part`.

## Sources

Limits come from TI SBVS204G (May 2026), the revision in gigalib. The part data and the footprint come from gigalib. The pinouts were compared with KiCad's `Regulator_Linear` library. The IC symbol, `a7_board:<part number>`, is our own and embedded in the schematic.
