# ABM

A crystal for a chip with XIN and XOUT pins: two load capacitors, a resistor that limits the drive, and 1M across the crystal. Works with all 258 Abracon ABM8, ABM81, ABM82 and ABM10 crystals in gigalib.

![Default schematic](abm_crystal.png)

```sh
python3 abm_gen.py                                              # the example: 12 MHz, 10 pF
python3 abm_gen.py --mpn ABM8-25.000MHZ-B2-T -o xtal_25m.kicad_sch
python3 abm_gen.py --mpn ABM8-25.000MHZ-B2-T --gm 25 --rf none -o xtal.kicad_sch    # chip has its own Rf
python3 abm_gen.py --c1 12pF --c2 18pF --rs 470R --ref-y 3 -o xtal.kicad_sch
```

```python
from abm_gen import Crystal
x = Crystal(mpn="ABM8-25.000MHZ-B2-T", gm=25, xin_net="PHY_XI", xout_net="PHY_XO")
print(x.summary())
x.write("xtal.kicad_sch")
```

## Which net goes where

**`XOUT` is the chip's output, `XIN` its input.** Rs sits on XOUT. Swapping them puts Rs on the wrong side.

Chips name these pins differently: XOUT is also called XO, X2, OSC_OUT, XTAL2 or OSC2; XIN is XI, X1, OSC_IN, XTAL1 or OSC1.

## How to choose the values

1. **Crystal:** the frequency and load capacitance the chip's datasheet asks for. Find one with gigalib: `db.search(category="crystal", filters={"Frequency": "25MHz"})`. Lower ESR and lower load capacitance start more easily.
2. **C1 and C2:** leave them out. They are picked so that the crystal sees its load capacitance: `CL = C1 x C2 / (C1 + C2) + c_stray`.
3. **`--c-stray`:** 3 pF suits a crystal close to the chip. Raise it if the chip's datasheet gives more for its pins.
4. **`--gm`:** pass it whenever the chip's datasheet has it. Without it the script can only print the gm that is needed; nobody has checked that the oscillator starts.
5. **`--rs`:** the default 0R is a place for the resistor, it does not limit anything. Raise it if the drive level is too high. `auto` takes the reactance of C2, the usual starting value. More Rs means less gain margin, so check `--gm` again.
6. **`--rf`:** `none` if the chip has the feedback resistor inside.

## Options

This is the complete list. In Python the same names are fields of `Crystal`, with underscores. R means a gigalib part number or a value such as `470R` or `1M`.

| Option | Default | Notes |
|---|---|---|
| `--mpn` | ABM8-272-T3 | crystal, a gigalib part number |
| `--c-stray` | 3 | pF, across the crystal: pins, pads and tracks of both sides together |
| `--c1`, `--c2` | picked, equal | part number, or a value such as `15pF`. C1 is at XIN, C2 at XOUT |
| `--cl-tol` | 0.10 | allowed error of the load capacitance |
| `--rs` | 0R | R in series with XOUT. `auto`: reactance of C2. `none`: left out |
| `--rf` | 1M | R across the crystal, 100k to 25M. `none`: left out |
| `--gm` | none | mA/V, transconductance of the chip's oscillator. Turns the gain margin check on |
| `--rc-case` | 0402 | case size of R and C that are picked or given as values |
| `--xin-net` | from the frequency (`XIN_12M`) | net to the chip's oscillator input |
| `--xout-net` | from the frequency (`XOUT_12M`) | net from the chip's oscillator output |
| `--net-type` | local | label type of both: `local`, `hierarchical` or `global` |
| `--strict` | off | warnings become errors |
| `--ref-y` | 1 | designator of the crystal. Also starts the name of the inner net |
| `--ref-r` | 1 | Rs, then Rf |
| `--ref-c` | 1 | C1, then C2 |
| `--ref-pwr` | 101 | first `#PWR` symbol |

Files (command line only; in Python use `write()`, `clipboard()` and `summary()`):

| Option | Default | Notes |
|---|---|---|
| `-o`, `--output` | `abm_crystal.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into an open schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Nets

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `XIN_12M` | `--net-type` label | out, to the chip | `--xin-net` |
| `XOUT_12M` | `--net-type` label | in, from the chip | `--xout-net` |
| `GND` | power symbol | | pins 2 and 4 of the crystal are its case |
| `Y1_DRIVE` | local label | inner | between Rs and the crystal; not there with `--rs none` |

## Reading the summary

```
Load: 15 pF and 15 pF with 3 pF stray make 10.5 pF, the crystal wants 10 pF
Rs: 820R is the usual start (reactance of C2) if the crystal is driven too hard
Start-up: the chip needs a gm of 0.96 mA/V or more for a gain margin of 5 (gmcrit 0.19 mA/V, ESR 50 ohm)
Drive: 200 uW is reached at 4.55 V peak to peak on XIN_12M. Measure it, and raise Rs if it is more
```

- **Start-up:** compare this with the chip's datasheet and tell the user the result. If the datasheet gives a "maximum critical gm" instead, compare it with gmcrit.
- **Drive:** a swing below this value is safe for the crystal. In the example it is above a 3.3 V supply, so Rs isn't needed.

## Checks

- **Errors:** load capacitance off by more than `--cl-tol`, stray capacitance not below the load capacitance, Rf out of range, gain margin below 1, XIN and XOUT with the same name.
- **Warnings:** gain margin below 5, a capacitor that is not C0G, a 3rd overtone crystal.

## Good to know

- **3rd overtone crystals** (`Mode` in gigalib, ABM8 from 64 MHz up) can start at a third of their frequency in this circuit. Use them only with a chip that has an overtone mode.
- **The drive level is not checked,** because it depends on the chip. Measure the swing on the first board.
- **Frequency accuracy is not worked out:** tolerance and stability of the crystal are in its gigalib fields.
- On the board: keep it next to the chip, with ground under it and no other signal through it.

## Sources

Load capacitance, gain margin, drive level and Rs: ST AN2867 Rev 25 (October 2026), sections 3.3 to 3.5. The crystal's own limits come from gigalib, which has them from Abracon's datasheets.

The crystal's symbol is gigalib's own.
