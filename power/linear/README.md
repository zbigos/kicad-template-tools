# power/linear

Linear regulator templates, one folder per part number.

| Folder | Regulator | Use it for | Enable | Extras |
|---|---|---|---|---|
| [`LM1117/`](LM1117/) | TI LM1117 | 800 mA, up to 15 V in |  | adjustable |
| [`LM3480/`](LM3480/) | TI LM3480 | 100 mA, up to 30 V in |  |  |
| [`TLV1117/`](TLV1117/) | TI TLV1117 | 800 mA, up to 15 V in |  | adjustable |
| [`TLV767/`](TLV767/) | TI TLV767 | 1 A, up to 16 V in | VIN, or a net | adjustable |
| [`TPS51200DRC/`](TPS51200DRC/) | TI TPS51200DRC | VTT and VREF of DDR2, DDR3, DDR3L and DDR4 | VIN, or a net | PGOOD |
| [`TPS7A20/`](TPS7A20/) | TI TPS7A20 | 300 mA, up to 6 V in, low noise | VIN, or a net |  |
| [`TPS7A3001DGN/`](TPS7A3001DGN/) | TI TPS7A3001 | negative rail, 200 mA, low noise | always on, or a net | NR/SS, CFF |
| [`TPS7A3301RGW/`](TPS7A3301RGW/) | TI TPS7A3301 | negative rail, 1 A, low noise | always on, or a net | NR/SS, CFF |
| [`TPS72301DBV/`](TPS72301DBV/) | TI TPS72301 | negative rail, 200 mA, up to -10 V in | always on, or a net | CFF |
| [`LM2991S/`](LM2991S/) | TI LM2991 | negative rail, 1 A | always on, or a net | polymer capacitors |

Options, dividers, part numbers, text sizes and net names work as in [`../switching/`](../switching/README.md#what-the-templates-have-in-common).

The negative regulators share [`kicad_negldo/`](kicad_negldo/): options and checks in `regulator.py`, the layout in `drawing.py`. Each folder holds only the datasheet limits and defaults.

## The LDOs

The LM1117, LM3480, TLV1117, TLV767 and TPS7A20 share [`kicad_ldo/`](kicad_ldo/). They take their part numbers, symbols and footprints from gigalib.

**The part number** follows from `--vout` and `--package`: the fixed version if there is one, else the adjustable one with a divider. Of several that fit, the script takes the one on a standard reel with the widest temperature range. `--part` overrides it.

**Thermal estimate.** With `--iout` the note below the IC, and the summary, say:

- the loss: the pass element at the highest VIN, plus the current the IC itself draws
- the RthJA the board has to reach to keep Tj at 125 C at the given ambient
- the RthJA of the package in the datasheet, and the Tj it gives

![TPS7A20 with its thermal estimate](ldo_thermal.png)

The datasheet's RthJA is for TI's test board. Yours can be better or worse: it depends on the copper around the IC. Pass your own with `--rth-ja`.

### What is checked

- **Errors:** VIN or current out of range, dropout at the lowest VIN, output capacitance or its ESR outside the datasheet's range, capacitor rated below its rail, Tj above 125 C, ambient below the part's range, one name for input and output.
- **Errors, with a divider:** output off target, too little current through it, a resistor above its power rating.
- **Warnings:** VIN below what the output tolerance is specified for, thin voltage margin, output capacitors with an unsuitable ESR next to good ones, Tj within 25 C of the limit.
- **Not checked:** loop stability beyond the capacitor limits; reverse current when the input falls faster than the output, for which some parts need a diode; inrush current; the level of `--en-signal`. Capacitance under bias is a rough formula, and the ESR of ceramics is assumed to be 5 mohm. An electrolytic's ESR is gigalib's value at 100 kHz; it rises in the cold and can be lower than stated.

## Adding a regulator

1. Create `<part number>/` with `<name>_gen.py` (options, limits, checks) and `<name>_drawing.py` (symbol, layout). Copy `TPS51200DRC/` and subclass `Regulator` from [`common/`](../../common/). For an LDO in gigalib, copy `TPS7A20/` instead: it only needs the script, a subclass of `LinearRegulator` from `kicad_ldo/`.
2. Put the datasheet limits at the top as constants, with the document and revision.
3. Add the folder to `mypy_path` in `pyproject.toml` and to `tests/helpers.py`, and tests to `tests/test_linear.py`, or `tests/test_ldo.py` for an LDO.
4. Generate the example into the folder, check its connections in KiCad, and add a picture.
5. Write the folder's README and add a row to the tables here and in the top-level README.
