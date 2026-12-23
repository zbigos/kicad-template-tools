# TPS51200DRC

DDR termination regulator with the TI TPS51200DRC (VSON-10). It makes VTT, which sources and sinks up to 3 A, and the buffered reference VREF. Both follow a divider from the memory supply. The default is DDR3L: +0V675_VTT and VREF_0V675 from +1V35, with +3V3 for the control circuit.

![Default schematic](tps51200_termination.png)

```sh
python3 tps51200_gen.py                                        # the example in this folder
python3 tps51200_gen.py --vddq 1.2 -o vtt_ddr4.kicad_sch
python3 tps51200_gen.py --en-signal VTT_EN --pg --refout-net CH0_VREF -o vtt.kicad_sch
```

```python
from tps51200_gen import Ldo
vtt = Ldo(vddq=1.5, en_signal="VTT_EN", ref_u=7)
print(vtt.summary())
vtt.write("vtt_ddr3.kicad_sch")
```

## Options

This is the complete list. In Python the same names are fields of `Ldo`, with underscores; `--cin` and `--cout` are the lists `input_caps` and `output_caps`. MPN means a gigalib part number. R means a part number or a value such as `10k`, `4k53` or `100R`.

| Option | Default | Notes |
|---|---|---|
| `--vddq` | 1.35 | V, memory supply. The reference is divided from it. DDR2 1.8, DDR3 1.5, DDR3L 1.35, DDR4 1.2 |
| `--vout` | half of `--vddq` | V, 0.5 to 1.8. Sets VTT and VREF |
| `--iout` | 1 | A, steady current, source or sink. Up to 3; used for the thermal estimate |
| `--vin`, `--vin-tol` | 3.3, 0.05 | control supply. The whole range must stay within 2.375 to 3.5 V |
| `--vldoin`, `--vldoin-tol` | `--vddq`, 0.05 | supply of the output stage. The whole range must stay within 1.1 to 3.5 V |
| `--vin-cap` | GRM155R61C105KA12D (1 uF) | MPN. At least 1 uF |
| `--cin` | 2x GRM155R61A106ME11D (10 uF) | MPNs on VLDOIN, `2xMPN` repeats one. At least 10 uF; half of `--cout` recommended |
| `--cout` | 3x GRM155R61A106ME11D (10 uF) | MPNs on VTT. At least 20 uF |
| `--refin-cap` | GRM155R71C104KA88D (100 nF) | MPN, filter on the divider |
| `--refout-cap` | GRM155R71C104KA88D (100 nF) | MPN. At least 100 nF, below 470 nF together with the capacitors at the memory |
| `--rtop`, `--rbot` | picked, 10k | R. Reference divider |
| `--vout-tol` | 0.01 | allowed nominal error of the divider |
| `--r-case` | 0402 | case size of resistors that are picked or given as values: `0402`, `0603`, `0805`, ... |
| `--en-signal` | none | net that drives EN. Without it EN is tied to VIN |
| `--en-signal-type` | local | label type: `local`, `hierarchical` or `global` |
| `--pg` | off | bring PGOOD out with a pull-up. Without it the pin is left open |
| `--pg-name` | VTT_PGOOD | net name of PGOOD. Give each copy of the block on a sheet its own |
| `--pg-r` | ERJ2RKF1002X (10k) | R. Pull-up, 1k to 100k |
| `--pg-net`, `--pg-rail` | VIN | pull-up rail: name and voltage. Set both. Up to 3.5 V |
| `--ambient` | 25 | C, for the thermal estimate |
| `--vddq-net` | from `--vddq` (`+1V35`) | rail names |
| `--vin-net` | from `--vin` (`+3V3`) | |
| `--vldoin-net` | same rail as VDDQ if the voltage is the same, else from `--vldoin` | |
| `--vout-net` | from `--vout` (`+0V675_VTT`) | also the ending of the block's net names |
| `--refout-net` | from `--vout` (`VREF_0V675`) | reference output |
| `--refout-type` | power | `power` for a power symbol, or a label: `local`, `hierarchical`, `global` |
| `--strict` | off | warnings become errors |
| `--ref-u` | 5 | designator of the IC. Also starts the names of the inner nets |
| `--ref-r` | 17 | Rtop, then Rbot, PGOOD pull-up |
| `--ref-c` | 125 | first capacitor: REFIN, VIN, VLDOIN, outputs, REFOUT |
| `--ref-pwr` | 92 | first `#PWR` symbol |

Files (command line only; in Python use `write()`, `clipboard()` and `summary()`):

| Option | Default | Notes |
|---|---|---|
| `-o`, `--output` | `tps51200_termination.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into an open schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Nets

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `+1V35` | power symbol | in | `--vddq-net`, `--vldoin-net` |
| `+3V3` | power symbol | in | `--vin-net` |
| `+0V675_VTT` | power symbol | out | `--vout-net` |
| `GND` | power symbol | | |
| `VREF_0V675` | power symbol, or the label of `--refout-type` | out | `--refout-net`. Reference for the memory and the controller |
| name given with `--en-signal` | `--en-signal-type` label | in | low turns VTT off; VREF stays on |
| `VTT_PGOOD` | local label | out | `--pg-name`, only with `--pg` |
| `U5_REFIN_0V675_VTT` | local label | inner | divider tap |

## Checks

- **Errors:** VIN, VLDOIN, output voltage or current out of range, output not below VLDOIN and VDDQ, divider off target, too little capacitance, too much on REFOUT, capacitor rated below its rail, PGOOD pull-up out of range, Tj above 125 C, one rail name with two voltages.
- **Warnings:** current above 2 A (the output tolerance is specified up to there), VLDOIN less than 0.6 V above the output, VLDOIN capacitance below half of the output's, output capacitance below 20 uF under bias, divider error above 25 mV, Tj within 25 C of the limit.

## Good to know

- **Count the VREF capacitors at the memory.** Everything on REFOUT must add up to less than 470 nF. The summary prints how much is left.
- **Dropout is not checked.** The datasheet only has a curve for it. The warning at 0.6 V is the smallest headroom among its typical applications.
- **The level of `--en-signal` is not checked.** It must rise above 1.7 V, fall below 0.3 V and never exceed VIN.
- **`--iout` is a steady current.** Termination current changes sign with the data, so its average is usually far below its peak.
- **VOSNS is drawn at the VO pin.** On the board, run it as its own trace to the output capacitors.
- Loop stability is not checked.

## Sources

Limits come from TI SLUS812E (September 2025). The pinout was compared with KiCad's `Regulator_Linear:TPS51200DRC`.

The IC symbol is `a7_board:TPS51200DRC`, embedded in the schematic, with KiCad's stock DRC0010J footprint. It has the same pins as KiCad's symbol, arranged with inputs on the left and outputs on the right. A `TPS51200DRC` already in your `a7_board` library looks different: replace it with this one, or KiCad's ERC will report a mismatch.
