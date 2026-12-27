# LED matrix, low-side switched

`rail -> resistor -> LED -> half of a dual N-MOSFET -> GND`, gates on a bus, with pull-downs.

```sh
python3 led_gen.py                                                  # the example
python3 led_gen.py --leds 8 --grid 2x2 --colours red green blue amber
```

![example](led_matrix.png)

| Option | Default | Meaning |
|---|---|---|
| `--leds` | 4 | number of LEDs |
| `--grid` | about square | `COLUMNSxROWS` of dual blocks (2 LEDs each); columns limited by the name length |
| `--colours` | green | list, cycled over the positions: red, superred, amber, yellow, yellowgreen, green, blue |
| `--size` | 0603 | 0402, 0603, 0805, 1206 (Würth) |
| `--rail` | +5V | power net |
| `--vin` | from the rail name | volts |
| `--current` | 2 | mA per LED |
| `--mosfet` | PMGD175XNE | any Nexperia dual N-channel in gigalib |
| `--vgate` | 3.3 | gate drive, volts (checked only) |
| `--bus` | LED | bus and net name |
| `--bus-kind` | hierarchical | local, hierarchical, global |
| `--first` | `--ref-d` | number of the first signal |
| `--order` | 1 2 3 ... | signal of each position, row by row |
| `--pulldown` | 100k | gate pull-down, or `none` |
| `--gate-resistor` | 100R | series gate resistor |
| `--r-case` | 0402 | resistor size |
| `--ref-d`, `--ref-r`, `--ref-q` | 1 | first designators |

Nets: `<bus>[first..last]` (input), `D1_A`, `D1_K`, `Q1A_G`, the rail, GND.
By default the signal numbers follow the LED designators: `LED1` drives D1, and with `--ref-d 9`, `LED9` drives D9.

**Order on the PCB:** with the MOSFETs in a row, the two gates of a dual come out on opposite sides,
so the gate resistors can end up in the order 2, 1, 4, 3, ... while the LEDs run 1, 2, 3, 4, ...
A bus in plain order then crosses inside every pair. It depends on the placement. Prefer swapping the
two signals of each pair at the source (free on an FPGA). `--order 2 1 4 3` also works, but it changes
which signal drives which LED, so the numbers stop matching.

More rows than fit on one sheet (3, or 2 if wide) give several A4 files (`name_1`, `name_2`, ...). `--paste` gives one fragment with all rows.
With an odd number of LEDs the spare transistor has gate and source on GND.

Checks: at least 0.5 V across each resistor, LED current limit, resistor at most half its rating,
gate drive at least Vgs(th) max + 0.5 V and within Vgs max, rail within Vds.
Not checked: current at minimum Vf, temperature.
Sources: the datasheet values stored in gigalib.
