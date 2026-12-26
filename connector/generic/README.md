# Generic connector

A pin header or any other connector with KiCad's generic symbol, and what each pin needs: TVS or ESD diode,
ferrite, series resistor, pull-up or pull-down, capacitor. Signals can leave in buses.

![example](conn_header.png)

```sh
python3 conn_gen.py                                         # 2x5: supply, UART, SPI (conn_header.kicad_sch)
python3 conn_gen.py --size 1x06 --shell mp --shell-net CHASSIS \
    --pins "1-2=+12V:tvs,fb,cap" "3=CAN.H:esd,r=10R" "4=CAN.L:esd,r=10R" "5=FAULT_N:pu=10k" 6=GND
python3 conn_gen.py --size 2x04 --shell shield --shell-rc --pins "1-4=D[0..3]:esd" 5-8=GND
```

## Pins

`--pins` takes one entry per pin or range: `PINS=NET[:PART[=VALUE],...]`. Quote entries with brackets.
A pin that is not listed gets a no-connect flag, and a warning.

| NET | Meaning |
|---|---|
| `GND`, `GND_x` | ground. The GND pins of one side share one wire and symbol |
| `nc` | not connected |
| `+5V`, `-12V`, `VBUS`, `VCC...` | supply: a power symbol. `pwr` makes any other name one |
| `UART_TX` | signal, one pin |
| `SPI.SCK` | member `SCK` of the group bus `SPI{SCK ...}`; its net is `SPI.SCK` |
| `D[3]`, or `"1-4=D[0..3]"` | member of the vector bus `D[0..3]`; its net is `D3` |

There can be any number of buses. Pins with the same supply or `nc` share their parts, so give them the same ones.

| PART | Where | Default part |
|---|---|---|
| `tvs[=MPN]` | supply to GND, at the connector | the SOD-128 PTVS with the lowest standoff 5 % or more above the rail |
| `esd[=MPN]` | signal to GND, at the connector | PESD5V0X1UB (5.5 V, 0.95 pF) |
| `fb[=MPN]` | in line | BLM18SP221SN1D for supplies, BLM18SP601SN1D for signals |
| `r=33R` | in line, signals | 1 % in `--r-case` |
| `pu=10k`, `pd=100k` | to `--pull-rail` or GND, signals | 1 % in `--r-case` |
| `c=100p` | to GND, signals | 0402 C0G |
| `cap[=MPN]` | to GND, supplies | 100 nF: GRM155R71C104KA88D up to 10 V, GRM188R72A104KA35D up to 60 V |
| `v=5` | volts of this net | from the name (`+3V3`), else `--io-volts` for signals |
| `i=1.5` | amps on this pin: checks `fb` and `r` | not checked |
| `dir=in\|out\|bidir` | shape of the label | bidir |

One series part per pin: `fb` or `r`. From the connector outwards: diode, series part, then the rest.

## Layout

The connector is in the middle and every pin is wired straight to its parts; no label joins two halves of a
pin's circuit. Diodes come first from the pin, then the series part, then pull-ups and capacitors.

## ESD arrays

Name an array from gigalib with `esd=` on several pins and they share it: `"3=A:esd=PESD5V0L4UF"
"4=B:esd=PESD5V0L4UF"`. Its channels are filled from the upper pin down, with another package when they run
out; channels left over get no-connect flags and a warning. Each side of the connector has its own packages.

| Array | Example | Notes |
|---|---|---|
| common GND, 2 to 6 channels | PESD12VL2BT, PESD5V0L4UF | |
| four channels in DFN2510 | PUSB3AB4 | its NC pads get no net, so routing straight through them needs the nets assigned in the layout |
| rail-to-rail | PRTR5V0U4D, PRTR5V0U2F, NUP1301 | VCC goes to `--pull-rail`, which must not be below the pin's voltage; no capacitor is added there |

Refused: arrays with a common cathode, filters, and TVS arrays.

## Options

| Option | Default | |
|---|---|---|
| `--size` | `2x05` | 1 or 2 rows of 1 to 40 pins |
| `--numbering` | `odd_even` | two rows: `odd_even`, `counter_clockwise`, `top_bottom` |
| `--shell` | `none` | `shield` (pin `SH`) or `mp` (mounting pin `MP`). KiCad has no symbol with both |
| `--shell-net` | `GND` | net of that pin, or `nc` |
| `--shell-rc` | off | that pin goes to `--shell-net` through 1 MOhm and 4.7 nF / 1 kV in parallel |
| `--pins` | 2x5 example | see above |
| `--label` | `global` | signals and buses: `local`, `hierarchical`, `global` |
| `--value` | symbol name | text above the symbol |
| `--footprint` | empty | footprint field of the connector |
| `--io-volts` | 3.3 | volts on signals |
| `--pull-rail` | `+3V3` | |
| `--r-case` | `0402` | |
| `--ref-j`, `--ref-d`, `--ref-fb`, `--ref-r`, `--ref-c`, `--ref-pwr` | 1 | first designators |
| `--strict` | off | warnings are errors |

## Nets

| Net | Kind | Direction |
|---|---|---|
| signals | `--label` | `dir=`, default bidirectional |
| buses `NAME{...}`, `NAME[a..b]` | `--label` | bidirectional |
| supplies, GND | power symbols | |
| `J1_Pn` | local, between pin `n` and its series part | |
| `J1_SHELL` | local, with `--shell-rc` | |

## Checks

Refused: pins outside the connector or listed twice; unequal parts on one net; a bus member on two pins;
gaps in a vector bus; parts that don't fit the kind of net; a diode or capacitor rated below the net's voltage;
`i=` above the ferrite's rating or half the resistor's power rating.

Warned: unlisted pins, no GND pin, signals without ESD diode, supplies without TVS.

**Not checked:** the connector's own current and voltage ratings; signal speed against the diode's capacitance
and the series parts; leakage and clamping voltage of the diodes against what they protect; differential pairs
(no pair routing, net classes or common-mode chokes).

## Files and sources

`conn_symbols.py` writes out KiCad's `Connector_Generic`, `_Shielded` and `_MountingPin` symbols, so no KiCad
installation is needed. `tests/test_conn_symbols.py` compares all of them with KiCad 10.0.5's libraries when
they are there. Part ratings come from gigalib.
