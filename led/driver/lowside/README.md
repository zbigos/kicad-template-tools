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
| `--first` | 0 | number of the first signal |
| `--order` | 0 1 2 ... | signal of each position, row by row |
| `--pulldown` | 100k | gate pull-down, or `none` |
| `--gate-resistor` | 100R | series gate resistor |
| `--r-case` | 0402 | resistor size |
| `--ref-d`, `--ref-r`, `--ref-q` | 1 | first designators |

Nets: `<bus>[first..last]` (input), `D1_A`, `D1_K`, `Q1A_G`, the rail, GND.

More rows than fit on one sheet (3, or 2 if wide) give several A4 files (`name_1`, `name_2`, ...). `--paste` gives one fragment with all rows.
With an odd number of LEDs the spare transistor has gate and source on GND.

Checks: at least 0.5 V across each resistor, LED current limit, resistor at most half its rating,
gate drive at least Vgs(th) max + 0.5 V and within Vgs max, rail within Vds.
Not checked: current at minimum Vf, temperature.
Sources: the datasheet values stored in gigalib.
