# SN74LVC244A octal buffer

Up to eight signals through a buffer. Its inputs take up to 5.5 V at any supply and its outputs swing to the supply, so it also shifts levels down, by default from 3.3 to 2.5 V. Every signal has one direction, there is nothing to detect or to configure.

![Default schematic](lvc244_buffer.png)

```sh
python3 lvc244_gen.py                                                   # the example: eight signals, 3.3 to 2.5 V
python3 lvc244_gen.py --signals A0 A1 EN --vcc 1.8 --out-bus CTRL_1V8
```

```python
from lvc244_gen import OctalBuffer
buffer = OctalBuffer(signals=["SCLK", "MOSI", "-", "CS_N"], ref_u=5)
print(buffer.summary())
buffer.write("buffer.kicad_sch")
```

## Options

This is the complete list. In Python the same names are fields of `OctalBuffer`, with underscores. MPN means a gigalib part number.

| Option | Default | Notes |
|---|---|---|
| `--part` | SN74LVC244ARKSR | VQFN 2.5x4.5 mm. Also RWPR (X1QFN 2.5x3.3 mm), DGSR (VSSOP), PW, PWR, PWT (TSSOP), DBR (SSOP), DW, DWR (SOIC) |
| `--signals` | D0 to D7 | up to eight names, for 1A1 to 1A4, then 2A1 to 2A4. `-` is a spare one: its input goes to GND, its output is open |
| `--in-bus`, `--in-type` | IO_3V3, global | name and label of the input bus: `local`, `hierarchical` or `global` |
| `--vin` | 3.3 | V, high level of the source |
| `--out-bus`, `--out-type` | IO_2V5, global | the same for the outputs |
| `--vcc`, `--vcc-net` | 2.5, `+2V5` | supply, and the high level of the outputs. The net follows the voltage |
| `--oe-signal`, `--oe-signal-type` | none, local | net that drives both enables, low is on. Without it they are on GND |
| `--pull` | 10k | from every input to GND: value, MPN or `none` |
| `--r-case` | 0402 | |
| `--caps` | 100 nF | MPNs at VCC |
| `--ref-u`, `--ref-r`, `--ref-c` | 1 | first designators |
| `--ref-pwr` | 1 | first `#PWR` symbol |
| `--strict` | off | warnings become errors |

Files (command line only):

| Option | Default | Notes |
|---|---|---|
| `-o`, `--output` | `lvc244_buffer.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into an open schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Nets

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `IO_3V3{D0 D1 ...}` | bus label, `--in-type` | in | nets `IO_3V3.D0` and so on |
| `IO_2V5{D0 D1 ...}` | bus label, `--out-type` | out | nets `IO_2V5.D0` and so on |
| `--oe-signal` | `--oe-signal-type` | in | low: on, high: outputs open |
| `+2V5`, `GND` | power symbols | in | |

## Checks

- **Errors:** VCC outside of 1.65 to 3.6 V, a high level below VIH (0.65 VCC up to 1.95 V, 1.7 V up to 2.7 V, 2 V above) or above 5.5 V, a name used twice, the same name for both buses, a capacitor rated below 1.1 times its voltage, less than 100 nF.
- **Warnings:** no pull-down resistors.

## Not checked

- **The load.** The outputs give 8 mA at 2.3 V. There are no series resistors against ringing on long traces.
- **What reads the outputs while OE is high.** They are open then.

## Good to know

- The input may have a voltage while VCC is off (Ioff), so the order of the supplies does not matter to this chip.
- It does not shift up: from 1.8 V to 3.3 V it needs 2 V at the input.
- The datasheet doesn't say which net the thermal pad belongs to. It is on GND here.

## Sources

TI SN74LVC244A datasheet SCAS414AG, June 2026: table 4-1 (pins), sections 5.3 (supply, levels), 7.3.2 (Ioff). Symbol and footprints are gigalib's.
