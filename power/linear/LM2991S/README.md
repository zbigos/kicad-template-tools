# LM2991

Negative adjustable linear regulator with the TI LM2991 (TO-263-5). Up to 1 A, with a logic ON/OFF input. FB is the pin the datasheet calls ADJ. The default makes -12 V from -15 V.

![Default schematic](lm2991_regulator.png)

```sh
python3 lm2991_gen.py                                  # the example in this folder
python3 lm2991_gen.py --vin -9 --vout -5 -o neg.kicad_sch
python3 lm2991_gen.py --en-signal NEG_EN -o neg.kicad_sch
```

```python
from lm2991_gen import Lm2991
block = Lm2991(en_signal="NEG_EN", ref_u=7)
print(block.summary())
block.write("neg.kicad_sch")
```

## Options

This is the complete list. Voltages are negative numbers. In Python the same names are fields of `Lm2991`; `--cin` and `--cout` are the lists `input_caps` and `output_caps`. MPN means a gigalib part number. R means a part number or a value such as `10k`.

| Option | Default | Notes |
|---|---|---|
| `--vin`, `--vin-tol` | -15, 0.05 | input. The whole range must stay within -4 to -26 V |
| `--vout` | -12 | -3 to -24 V |
| `--iout` | 0.5 | A, up to 1. Used for the thermal estimate |
| `--cin` | EEHZA1V470P (47 uF, 35 V) | MPNs on the input, `2xMPN` repeats one. At least 10 uF (polymer hybrid) |
| `--cout` | EEHZA1V470P (47 uF, 35 V) | MPNs on the output. At least 10 uF with ESR of 25 mOhm to 10 Ohm: no ceramics |
| `--nr-cap` | none | only `none`: no such pin |
| `--ff-cap` | none | only `none`: not used |
| `--rtop`, `--rbot` | picked, 10k | R. Output divider; Rbot at most 100k |
| `--vout-tol` | 0.01 | allowed nominal error of the divider |
| `--r-case` | 0402 | case size of resistors that are picked or given as values |
| `--en-signal` | none | net that drives ON/OFF. Without it the regulator is always on |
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
| `-o`, `--output` | `lm2991_regulator.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into an open schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Nets

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `-15V` | power symbol | in | `--vin-net` |
| `-12V` | power symbol | out | `--vout-net` |
| `GND` | power symbol | | |
| name given with `--en-signal` | `--en-signal-type` label | in | high (2.4 to 5 V) turns it off |
| `U5_FB_N12V` | local label | inner | divider tap |

## Calculations

With magnitudes, and `VREF` = 1.21 V:

- **Output:** `VOUT = -VREF x (1 + Rtop/Rbot)`. Rbot defaults to 10k; Rtop is picked from E12, E24, then E96.
- **Tolerance:** VREF (5 %) + the two resistor tolerances x (1 - VREF/VOUT) + FB current (100 nA) x Rtop / VOUT, added as worst case.
- **Divider current:** `VOUT / (Rtop + Rbot)`, at least 10 uA.
- **Headroom:** lowest input minus output. Below 1.0 V (maximum dropout) is an error, below 1 V a warning.
- **Thermal:** `P = (highest VIN - VOUT) x IOUT`, `Tj = ambient + P x 27.8 C/W`. Ground current is left out.
- **Note on the drawing:** `P = (VIN - VOUT) x IOUT` and the rise above ambient, `dT = P x 27.8 C/W`. It uses the nominal VIN, so it is a little below the worst case in the summary.
- **DC bias:** the capacitance left on a ceramic is a rough assumption of the shared code, not vendor data.
- **ESR:** the output capacitors in parallel, from their gigalib values.

## Checks

- **Errors:** input, output or current out of range, too little headroom, divider off target or drawing too little, Rbot too large, too little capacitance, capacitor rated below its voltage, Tj above 125 C, rail names that clash, output capacitor without ESR or with ESR out of range.
- **Warnings:** headroom below 1 V, capacitor rating under 1.5 x its voltage, more capacitance than TI recommends, Tj within 25 C of the limit.

## Good to know

- **ON/OFF high turns it off.** Without a signal it is tied to GND. It takes 0 to 5 V only.
- **The tab is at the input voltage,** not ground. Do not connect its copper to GND.
- **Polymer capacitors are polarized:** on a negative rail the plus goes to GND, as drawn.
- The limits assume at least 10 uF on either side; the datasheet also allows 1 uF solid tantalum.
- **The level of `--en-signal` is not checked.**
- Loop stability, noise and ripple rejection are not calculated.

## Sources

Limits come from TI SNVS099I (October 2016). The smallest input of 4 V is the smallest output plus the dropout. The FB current, Rbot and divider current limits are choices of this template, not datasheet limits.

The footprint is gigalib's `TO-263-5_TI_KTT0005B`. The IC symbol is gigalib's own, `TI_LDO:<part number>`, embedded in the schematic. It needs a gigalib with [kicad-gigalib#16](https://github.com/zbigos/kicad-gigalib/pull/16).
