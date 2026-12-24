# LMK1C110x

TI LMK1C1106 (1:6) and LMK1C1108 (1:8) LVCMOS fan-out buffers with their capacitors and enable.

![Default schematic](lmk1c_clock.png)

```sh
python3 lmk1c_gen.py                                   # the example: four ADS1299 and an FPGA
python3 lmk1c_gen.py --mpn LMK1C1108PWR --rs 22R --en-signal CLK_EN --out A B - C D -o clk.kicad_sch
```

```python
from lmk1c_gen import Buffer
Buffer(out=["ADS_CLK1", "FPGA_CLK"]).write("buffer.kicad_sch")
```

## One clock for four ADS1299

```sh
python3 ../../oscillator/CMOS/cmos_gen.py --mpn ASE-2.048MHZ-L-C-T -o osc.kicad_sch    # makes CLK_2M048
python3 lmk1c_gen.py --ref-r 10 --ref-c 40 --ref-pwr 200 -o buf.kicad_sch              # ADS_CLK1 to 4, FPGA_CLK
python3 ../../../analog/adc/ADS1299/ads1299_gen.py --clock external --clk-net ADS_CLK1 --bus ADS1 -o adc1.kicad_sch
```

Repeat the last line with `ADS_CLK2` to `ADS_CLK4`, each with its own `--bus` and designators. The chips keep the same `ADS_CTL` bus, so START reaches all of them. `CLK_2M048` is a local label: put the oscillator and the buffer on one sheet, or pass `--out-type` and `--in-type`.

The buffer's supply is the swing of its outputs. It has to match the DVDD of the ADS1299 and the VCCO of the FPGA bank.

## Options

This is the complete list. In Python the same names are fields of `Buffer`, with underscores. MPN means a gigalib part number.

| Option | Default | Notes |
|---|---|---|
| `--mpn` | LMK1C1106PWR | or LMK1C1108PWR |
| `--vdd`, `--vdd-tol` | 3.3, 0.03 | 1.8, 2.5 or 3.3 V; the whole tolerance range within 5 % of it |
| `--vdd-net` | from `--vdd` (`+3V3`) | rail name |
| `--in-net`, `--in-type` | CLK_2M048, local | the clock to copy and its label type |
| `--vin` | VDD | swing of the clock source, V |
| `--out` | ADS_CLK1 to 4, FPGA_CLK | one name for each output from Y0 up. `-` or left out: not connected |
| `--out-type` | global | `local`, `hierarchical` or `global` |
| `--rs` | none | series resistor at every output in use, a part number or a value |
| `--en-signal`, `--en-signal-type` | none, local | net that drives 1G. Without it 1G has 10k to VDD |
| `--caps` | 1 uF, 3x 100 nF | MPNs |
| `--r-case` | 0402 | case size of resistors given as values |
| `--ref-u`, `--ref-r`, `--ref-c`, `--ref-pwr` | 1 | first designators and `#PWR` symbol |
| `--strict` | off | warnings become errors |

Files (command line only): `-o` (`lmk1c_clock.kicad_sch`), `--paste`, `--gigalib` (`$GIGALIB_DIR`).

## Nets

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `+3V3`, `GND` | power symbols | in | `--vdd-net` |
| `CLK_2M048` | `--in-type` label | in | |
| `ADS_CLK1` to `ADS_CLK4`, `FPGA_CLK` | `--out-type` labels | out | `--out` |
| name given with `--en-signal` | label | in | high: running; low or open: outputs low |
| `U1_1G`, `U1_Y0` and so on | local labels | inner | the latter only with `--rs` |

## Checks

- **Errors:** supply outside 1.8, 2.5 or 3.3 V +/-5 %, source swing under 0.7 x VDD or over 3.6 V, more names than outputs or none, two nets with one name, capacitors under 300 nF in total or rated below the supply.
- **Not checked:** the clock frequency, the capacitive load of the outputs, the levels of the receivers.

## Good to know

- **Output impedance is 50 ohm typical at 3.3 V** (55 at 2.5 V, 64 at 1.8 V), so a 50 ohm line needs no series resistor.
- **No ferrite bead.** TI suggests one on the supply where jitter matters. Make the rail with [`power/filter/passive`](../../../power/filter/passive/).

## Sources

TI LMK1C1106, LMK1C1108 datasheet SNAS814A (January 2022): sections 5 (pins), 6.3, 6.5, 8.3 and 10.
