# TPS7A3301

Negative adjustable linear regulator with the TI TPS7A3301 (VQFN-20). Low noise, up to 1 A. It has a noise reduction and soft-start pin (NR/SS). The default makes -12 V from -15 V.

![Default schematic](tps7a33_regulator.png)

```sh
python3 tps7a33_gen.py                                  # the example in this folder
python3 tps7a33_gen.py --vin -5 --vout -3.3 --iout 1 -o neg.kicad_sch
python3 tps7a33_gen.py --en-signal NEG_EN -o neg.kicad_sch
```

```python
from tps7a33_gen import Tps7a33
block = Tps7a33(en_signal="NEG_EN", ref_u=7)
print(block.summary())
block.write("neg.kicad_sch")
```

## Options

This is the complete list. Voltages are negative numbers. In Python the same names are fields of `Tps7a33`; `--cin` and `--cout` are the lists `input_caps` and `output_caps`. MPN means a gigalib part number. R means a part number or a value such as `10k`.

| Option | Default | Notes |
|---|---|---|
| `--vin`, `--vin-tol` | -15, 0.05 | input. The whole range must stay within -3 to -35 V |
| `--vout` | -12 | -1.18 to -33.2 V |
| `--iout` | 0.5 | A, up to 1. Used for the thermal estimate |
| `--cin` | 2x GRM31CD71H106KE11L (10 uF, 50 V) | MPNs on the input, `2xMPN` repeats one. At least 10 uF; up to 47 uF recommended |
| `--cout` | 2x GRM31CD71H106KE11L (10 uF, 50 V) | MPNs on the output. At least 10 uF; up to 47 uF recommended |
| `--nr-cap` | GRM155R71C104KA88D (100 nF) | MPN or `none`. At most 1 uF |
| `--ff-cap` | GRM155R71E103KA01D (10 nF) | MPN or `none`, across Rtop. At most 10 nF |
| `--rtop`, `--rbot` | picked, 10k | R. Output divider; Rbot at most 240k |
| `--vout-tol` | 0.01 | allowed nominal error of the divider |
| `--r-case` | 0402 | case size of resistors that are picked or given as values |
| `--en-signal` | none | net that drives EN. Without it the regulator is always on |
| `--en-signal-type` | local | label type: `local`, `hierarchical` or `global` |
| `--ambient` | 25 | C, for the thermal estimate |
| `--vin-net`, `--vout-net` | from the voltages (`-15V`, `-12V`) | rail names |
| `--ref-u` | 5 | designator of the IC. Also starts the names of the inner nets |
| `--ref-r` | 17 | Rtop, then Rbot |
| `--ref-c` | 125 | first capacitor: inputs, NR, CFF, outputs |
| `--ref-pwr` | 92 | first `#PWR` symbol |
| `--strict` | off | warnings become errors |

Files (command line only; in Python use `write()`, `clipboard()` and `summary()`):

| Option | Default | Notes |
|---|---|---|
| `-o`, `--output` | `tps7a33_regulator.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into an open schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Nets

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `-15V` | power symbol | in | `--vin-net` |
| `-12V` | power symbol | out | `--vout-net` |
| `GND` | power symbol | | |
| name given with `--en-signal` | `--en-signal-type` label | in | on above +2 V or below -2 V, off within +/-0.4 V; at most +10 V |
| `U5_FB_N12V` | local label | inner | divider tap |
| `U5_NR_N12V` | local label | inner | noise reduction capacitor |

## Calculations

With magnitudes, and `VREF` = 1.175 V:

- **Output:** `VOUT = -VREF x (1 + Rtop/Rbot)`. Rbot defaults to 10k; Rtop is picked from E12, E24, then E96.
- **Tolerance:** VREF (2.5 %) + the two resistor tolerances x (1 - VREF/VOUT) + FB current (100 nA) x Rtop / VOUT, added as worst case.
- **Divider current:** `VOUT / (Rtop + Rbot)`, at least 5 uA.
- **Headroom:** lowest input minus output. Below 0.8 V (maximum dropout) is an error, below 1 V a warning.
- **Thermal:** `P = (highest VIN - VOUT) x IOUT`, `Tj = ambient + P x 33.7 C/W`. Ground current is left out.
- **Note on the drawing:** `P = (VIN - VOUT) x IOUT` and the rise above ambient, `dT = P x 33.7 C/W`. It uses the nominal VIN, so it is a little below the worst case in the summary.
- **DC bias:** the capacitance left on a ceramic is a rough assumption of the shared code, not vendor data.
- **Start-up:** about 1.2 ms per nF on NR/SS.

## Checks

- **Errors:** input, output or current out of range, too little headroom, divider off target or drawing too little, Rbot too large, too little capacitance, capacitor rated below its voltage, Tj above 125 C, rail names that clash, capacitor too large on NR or across Rtop.
- **Warnings:** headroom below 1 V, capacitor rating under 1.5 x its voltage, more capacitance than TI recommends, Tj within 25 C of the limit.

## Good to know

- **NR/SS capacitor:** the pin description recommends 1 uF for the lowest noise, which makes start-up about 1.2 s. The default is the 100 nF of TI's design example, about 120 ms.
- **EN is tied to the input** when no net drives it. A signal on EN must not exceed +10 V.
- **The level of `--en-signal` is not checked.**
- Loop stability, noise and ripple rejection are not calculated.

## Sources

Limits come from TI SBVS169D (April 2015).

The footprint is gigalib's `VQFN-20-5x5_TI_RGW0020A`. The IC symbol is gigalib's own, `TI_LDO:<part number>`, embedded in the schematic. It needs a gigalib with [kicad-gigalib#16](https://github.com/zbigos/kicad-gigalib/pull/16).
