# power/switching

Buck converter templates, one folder per regulator part number.

| Folder | Regulator | Use it for | Enable | Extras |
|---|---|---|---|---|
| [`AP61300Z6-7/`](AP61300Z6-7/) | Diodes AP61300Z6-7 | up to 3 A from 5 V or 3.3 V | divider from another rail, or a net | |
| [`AP63356DV-7/`](AP63356DV-7/) | Diodes AP63356DV-7, AP63357DV-7 | up to 3.5 A from 3.8 to 32 V | tied to VIN, UVLO divider, or a net | PG, external compensation |
| [`AP63356DV-7_inverting/`](AP63356DV-7_inverting/) | Diodes AP63356DV-7, AP63357DV-7 | negative rail, inverting buck-boost | tied to VIN, or UVLO divider | Schottky clamp |
| [`MAX20408AFOE/`](MAX20408AFOE/) | Analog Devices MAX20408AFOE/VY+ | up to 8 A | RC delay from the input | PGOOD, forced PWM or skip mode |
| [`SiC43x/`](SiC43x/) | Vishay SiC431, SiC437, SiC438 | 8, 12 or 24 A from 3 to 24/28 V | tied to VIN, or a net | PG, four switching frequencies |
| [`SiC46x/`](SiC46x/) | Vishay SiC448, SiC461-464, SiC471-474 | 2 to 12 A from 5 to 45/55/60 V | tied to VIN, or a net | PG, external ripple and compensation |
| [`SiC466/`](SiC466/) | Vishay SiC466-469, SiC476-479 | 2 to 12 A from 5 to 55/60 V | tied to VIN, or a net | PG, up to 15 V out |
| [`SiC45x/`](SiC45x/) | Vishay SiC450, SiC451, SiC453, SiC454 (PMBus) | 12 to 40 A from 4.5 to 20 V | divider from VIN, or a net | PG, PMBus bus |

`kicad_buck/` is shared by all of them: the options and checks that every buck has. It builds on [`common/`](../../common/), which has the gigalib access, resistor picking, drawing helpers, KiCad output and command line. The scripts find both by their relative position, so keep the layout.

## What the templates have in common

**Options.** Each folder's README lists every option with its default, and the nets the block takes and offers. `--help` prints the options too.

**Python.** Each script has a `Buck` dataclass whose fields are the options. This makes a 1.0 V core supply and a 3.3 V supply that starts once the core is good:

```python
import sys
sys.path[:0] = ["power/switching/AP61300Z6-7", "power/switching/MAX20408AFOE"]
from ap61300_gen import Buck as AP61300
from max20408_gen import Buck as MAX20408

core = MAX20408(vout=1.0, iout=8, output_caps=["GRM32ER70J476KE20L"] * 6, ref_u=1)
io = AP61300(vout=3.3, iout=2, en_signal=core.net("PG"), ref_u=2, ref_l=2)      # PG_1V0
for name, block in (("core", core), ("io", io)):
    print(block.summary())                  # the checks ran above; this shows results and warnings
    block.write(f"{name}.kicad_sch")        # or block.clipboard(), to paste into a schematic
```

Local labels only connect on the same sheet, so paste both blocks into one, or use `en_signal_type="hierarchical"` or `"global"` and give `PG_1V0` a matching label.

**Parts.** Capacitors and inductors are gigalib part numbers; `3xGRM...` repeats one. Resistors are part numbers or values: `453k` becomes the 1 % part of that value in `--r-case` (default 0402).

**Dividers.** With neither resistor given, Rbot takes its default and Rtop is picked. With one given, the other is picked. With both given, the result is checked. The picker prefers E12, then E24, then E96.

**Drawing.** The IC and the inductor show their part numbers. Resistors and capacitors show ratings only; their part numbers are in the hidden `Value` and `MPN` fields. Component text is 25 mil and all GNDs sit on one line. Nets that stay inside the block carry the IC's designator, such as `U12_SW_3V3` and `U12_FB_3V3`, also at 25 mil. Pass the designator the board will use as `--ref-u`: re-annotating in KiCad does not rename them. The note below the IC is worked out from the design.

**Common checks.** Errors: VIN, VOUT and IOUT range; minimum on-time; dropout; divider accuracy; inductor saturation and DC rating; peak current against the guaranteed limit; capacitor voltage rating and minimum capacitance; output ripple above 1 %; junction temperature; input and output rails with the same name. Warnings: thin voltage or saturation margin, soft-start current, Tj within 25 C of the limit.

**Not checked.** Loop stability. Capacitance under DC bias is a rough formula (`biased()`), not vendor curves, and ripple and droop depend on it. Thermal estimates leave out switching loss.

## Adding a regulator

1. Create `<part number>/` with `<name>_gen.py` (options, limits, checks) and `<name>_drawing.py` (symbol, layout). Copy the closest existing pair. Leave out characters that folder names can't hold, such as `/`. Add the folder to `mypy_path` in `pyproject.toml` and to `tests/helpers.py`, and the converter to `tests/test_designs.py`.
2. Put the datasheet limits at the top as constants. Name the document and revision, and mark typical values as such.
3. Subclass `Converter` and fill in:

| Member | Purpose |
|---|---|
| `PART`, `KEY`, `WHAT` | display name; prefix for file names and UUIDs; `"buck converter"` |
| dataclass fields | the options. The base classes need `vout iout vin vin_tol input_caps output_caps inductor r_case ambient vin_net vout_net ref_u ref_pwr strict` |
| `check()` | set `self.fb`; append to `self.errors`, `self.warnings` and `self.report`. Check ranges first and call `self.stop_on_errors()` before any maths. The resolved parts are in `self.cin`, `cout` and `coil`, the rail names in `in_rail` and `out_rail` |
| `library_symbol()` | the IC symbol |
| `draw(sheet)` | place everything. Set `sheet.bus` and `sheet.gnd` first |

4. Generate the example into the folder, check its connections in KiCad, and add a picture.
5. Write the folder's README and add a row to the tables here and in the top-level README.

Drawing traps:

- Coordinates are mm with y pointing down, on a 1.27 mm grid.
- gigalib symbols lie flat with pins at x = -2.54 and +2.54. `cap()` and `resistor()` turn them so that pin 1 is on top; `resistor_flat()` puts pin 1 on the right, `coil()` on the left.
- A crossing without `junction()` is not a connection. Three or more wire ends at one point need one.
- Name labels with `self.net("EN")` (`EN_1V0`), or `self.inner_net("SW")` (`U9_SW_1V0`) for nets that never leave the block. A fixed label shorts two copies of the block together.
