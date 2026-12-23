# TPS72301

Negative adjustable linear regulator with the TI TPS72301 (SOT-23-5). Up to 200 mA, from a low input voltage. The default makes -3.3 V from -5 V.

![Default schematic](tps723_regulator.png)

```sh
python3 tps723_gen.py                                  # the example in this folder
python3 tps723_gen.py --vin -3.3 --vout -2.5 -o neg.kicad_sch
python3 tps723_gen.py --en-signal NEG_EN -o neg.kicad_sch
```

```python
from tps723_gen import Tps723
block = Tps723(en_signal="NEG_EN", ref_u=7)
print(block.summary())
block.write("neg.kicad_sch")
```

## Options

This is the complete list. Voltages are negative numbers. In Python the same names are fields of `Tps723`; `--cin` and `--cout` are the lists `input_caps` and `output_caps`. MPN means a gigalib part number. R means a part number or a value such as `10k`.

| Option | Default | Notes |
|---|---|---|
| `--vin`, `--vin-tol` | -5, 0.05 | input. The whole range must stay within -2.7 to -10 V |
| `--vout` | -3.3 | -1.186 to -10 V |
| `--iout` | 0.1 | A, up to 0.2. Used for the thermal estimate |
| `--cin` | GRM188R61C105KA12D (1 uF) | MPNs on the input, `2xMPN` repeats one. At least 0.47 uF; up to 2.2 uF recommended |
| `--cout` | GRM21BR61E106KA73L (10 uF) | MPNs on the output. At least 2.2 uF; up to 100 uF |
| `--nr-cap` | none | only `none`: the adjustable version has no NR pin |
| `--ff-cap` | none | MPN or `none`, across Rtop. At most 10 nF |
| `--rtop`, `--rbot` | picked, 36k | R. Output divider; Rbot at most 118.6k |
| `--vout-tol` | 0.01 | allowed nominal error of the divider |
| `--r-case` | 0402 | case size of resistors that are picked or given as values |
| `--en-signal` | none | net that drives EN. Without it the regulator is always on |
| `--en-signal-type` | local | label type: `local`, `hierarchical` or `global` |
| `--ambient` | 25 | C, for the thermal estimate |
| `--vin-net`, `--vout-net` | from the voltages (`-5V`, `-3V3`) | rail names |
| `--ref-u` | 5 | designator of the IC. Also starts the names of the inner nets |
| `--ref-r` | 17 | Rtop, then Rbot |
| `--ref-c` | 125 | first capacitor: inputs, NR, CFF, outputs |
| `--ref-pwr` | 92 | first `#PWR` symbol |
| `--strict` | off | warnings become errors |

Files (command line only; in Python use `write()`, `clipboard()` and `summary()`):

| Option | Default | Notes |
|---|---|---|
| `-o`, `--output` | `tps723_regulator.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into an open schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Nets

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `-5V` | power symbol | in | `--vin-net` |
| `-3V3` | power symbol | out | `--vout-net` |
| `GND` | power symbol | | |
| name given with `--en-signal` | `--en-signal-type` label | in | on above +1.5 V or below -1.5 V, off within +/-0.4 V |
| `U5_FB_N3V3` | local label | inner | divider tap |

## Calculations

With magnitudes, and `VREF` = 1.186 V:

- **Output:** `VOUT = -VREF x (1 + Rtop/Rbot)`. Rbot defaults to 36k; Rtop is picked from E12, E24, then E96.
- **Tolerance:** VREF (3 %) + the two resistor tolerances x (1 - VREF/VOUT) + FB current (1 uA) x Rtop / VOUT, added as worst case.
- **Divider current:** `VOUT / (Rtop + Rbot)`, at least 10 uA.
- **Headroom:** lowest input minus output. Below 0.5 V (maximum dropout) is an error, below 1 V a warning.
- **Thermal:** `P = (highest VIN - VOUT) x IOUT`, `Tj = ambient + P x 206.9 C/W`. Ground current is left out.
- **Note on the drawing:** `P = (VIN - VOUT) x IOUT` and the rise above ambient, `dT = P x 206.9 C/W`. It uses the nominal VIN, so it is a little below the worst case in the summary.
- **DC bias:** the capacitance left on a ceramic is a rough assumption of the shared code, not vendor data.

## Checks

- **Errors:** input, output or current out of range, too little headroom, divider off target or drawing too little, Rbot too large, too little capacitance, capacitor rated below its voltage, Tj above 125 C, rail names that clash, capacitor too large across Rtop.
- **Warnings:** headroom below 1 V, capacitor rating under 1.5 x its voltage, more capacitance than TI recommends, Tj within 25 C of the limit, CFF x Rtop above 50 us.

## Good to know

- **TPS72301DBVR ships as a "legacy" or a "new" chip.** Every limit used is the worse of the two.
- **EN is tied to the input** when no net drives it. A signal on EN must not exceed +5 V.
- **The level of `--en-signal` is not checked.**
- Loop stability, noise and ripple rejection are not calculated.

## Sources

Limits come from TI SLVS346E (March 2026).

The footprint is gigalib's `SOT-23-5_TI_DBV0005A`. The IC symbol is gigalib's own, `TI_LDO:<part number>`, embedded in the schematic. It needs a gigalib with [kicad-gigalib#16](https://github.com/zbigos/kicad-gigalib/pull/16).
