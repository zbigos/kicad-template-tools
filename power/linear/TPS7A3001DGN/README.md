# TPS7A3001

Negative adjustable linear regulator with the TI TPS7A3001 (HVSSOP-8 PowerPAD). Low noise, up to 200 mA. It has a noise reduction and soft-start pin (NR/SS). The default makes -3.3 V from -5 V.

![Default schematic](tps7a30_regulator.png)

```sh
python3 tps7a30_gen.py                                  # the example in this folder
python3 tps7a30_gen.py --vin -15 --vout -12 -o neg.kicad_sch
python3 tps7a30_gen.py --en-signal NEG_EN -o neg.kicad_sch
```

```python
from tps7a30_gen import Tps7a30
block = Tps7a30(en_signal="NEG_EN", ref_u=7)
print(block.summary())
block.write("neg.kicad_sch")
```

## Options

This is the complete list. Voltages are negative numbers. In Python the same names are fields of `Tps7a30`; `--cin` and `--cout` are the lists `input_caps` and `output_caps`. MPN means a gigalib part number. R means a part number or a value such as `10k`.

| Option | Default | Notes |
|---|---|---|
| `--vin`, `--vin-tol` | -5, 0.05 | input. The whole range must stay within -3 to -35 V |
| `--vout` | -3.3 | -1.18 to -33 V |
| `--iout` | 0.1 | A, up to 0.2. Used for the thermal estimate |
| `--cin` | GRM21BR61E106KA73L (10 uF) | MPNs on the input, `2xMPN` repeats one. At least 2.2 uF; up to 10 uF recommended |
| `--cout` | GRM21BR61E106KA73L (10 uF) | MPNs on the output. At least 2.2 uF; up to 10 uF recommended |
| `--nr-cap` | GRM155R71E103KA01D (10 nF) | MPN or `none`. At most 10 nF |
| `--ff-cap` | GRM155R71E103KA01D (10 nF) | MPN or `none`, across Rtop. At most 10 nF |
| `--rtop`, `--rbot` | picked, 10k | R. Output divider; Rbot at most 237k |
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
| `-o`, `--output` | `tps7a30_regulator.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into an open schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Nets

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `-5V` | power symbol | in | `--vin-net` |
| `-3V3` | power symbol | out | `--vout-net` |
| `GND` | power symbol | | |
| name given with `--en-signal` | `--en-signal-type` label | in | on above +2 V or below -2 V, off within +/-0.4 V |
| `U5_FB_N3V3` | local label | inner | divider tap |
| `U5_NR_N3V3` | local label | inner | noise reduction capacitor |

## Calculations

With magnitudes, and `VREF` = 1.179 V:

- **Output:** `VOUT = -VREF x (1 + Rtop/Rbot)`. Rbot defaults to 10k; Rtop is picked from E12, E24, then E96.
- **Tolerance:** VREF (2.5 %) + the two resistor tolerances x (1 - VREF/VOUT) + FB current (100 nA) x Rtop / VOUT, added as worst case.
- **Divider current:** `VOUT / (Rtop + Rbot)`, at least 5 uA.
- **Headroom:** lowest input minus output. Below 0.6 V (maximum dropout) is an error, below 1 V a warning.
- **Thermal:** `P = (highest VIN - VOUT) x IOUT`, `Tj = ambient + P x 63.4 C/W`. Ground current is left out.
- **Note on the drawing:** `P = (VIN - VOUT) x IOUT` and the rise above ambient, `dT = P x 63.4 C/W`. It uses the nominal VIN, so it is a little below the worst case in the summary.
- **DC bias:** the capacitance left on a ceramic is a rough assumption of the shared code, not vendor data.
- **Start-up:** about 0.9 ms per nF on NR/SS.

## Checks

- **Errors:** input, output or current out of range, too little headroom, divider off target or drawing too little, Rbot too large, too little capacitance, capacitor rated below its voltage, Tj above 125 C, rail names that clash, capacitor too large on NR or across Rtop.
- **Warnings:** headroom below 1 V, capacitor rating under 1.5 x its voltage, more capacitance than TI recommends, Tj within 25 C of the limit.

## Good to know

- **EN is tied to the input** when no net drives it, which the part allows.
- **Connect the thermal pad** to ground copper; theta JA assumes a JEDEC board.
- **The level of `--en-signal` is not checked.**
- Loop stability, noise and ripple rejection are not calculated.

## Sources

Limits come from TI SBVS125D (June 2015).

The footprint is gigalib's `HVSSOP-8-PowerPAD_TI_DGN0008D`. The IC symbol is gigalib's own, `TI_LDO:<part number>`, embedded in the schematic. It needs a gigalib with [kicad-gigalib#16](https://github.com/zbigos/kicad-gigalib/pull/16).
