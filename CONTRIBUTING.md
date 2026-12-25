# Contributing

How templates in this repository are designed, drawn and documented. For using a template, see [README.md](README.md) and [AGENTS.md](AGENTS.md).

## What a template does

- It generates one block from requirements, checks it, and explains in plain words what is wrong if the design is not valid. All problems are reported at once.
- Every choice a user could reasonably want to make is an option with a working default: voltages, capacitors, inductor, resistors, net names, designators.
- **Capacitor banks are lists of parts.** The drawing follows the length of the list.
- **Dividers complete themselves.** With no resistor given, the bottom one takes its default and the top one is picked. With one given, the other is picked. With both given, the result is checked.
- **Control pins can be wired more than one way.** Enable comes from a divider or rail, or from a net (local, hierarchical or global). Power-good can be brought out with a pull-up.
- Limits come from the vendor's datasheet, are constants at the top of the script, and name the document and revision. Mark typical values as such.
- Do what was asked. No extra tools, templates or refactors.

## Parts

- Resistors, capacitors, inductors, crystals, oscillators, flash and LDOs come from [gigalib](https://github.com/zbigos/kicad-gigalib). Find them with its lookup tool, and never make up a part number.
- Check ratings against the values gigalib gives, not against numbers typed into the script.
- **IC symbols:** if KiCad has a symbol for the part, compare every pin number and name with it and with the datasheet. A symbol of our own is fine when it gives a better drawing. Don't change a KiCad symbol and keep its name.
- **Big ICs:** give the supply pins a unit of their own, with equal names stacked into one pin, level with their capacitors. Make it from KiCad's symbol with a script, and test that no pin is lost or renamed.

## Drawing

Symbols:

- Inputs on the left, outputs on the right, grounds at the bottom. Put pins next to each other when their parts belong together, and leave room between them for those parts.
- No title inside the body. The part number above it is enough.

Layout:

- Keep it tight. Crossing wires are fine if that makes the block smaller, but a crossing must never look like a connection.
- **Power symbols never touch a part or a junction.** Each one, GND included, hangs on the end of its own piece of wire, 2.54 mm long, or 1.27 mm where that makes the block smaller. `tests/test_drawing.py` checks this; add new templates to it.
- **A wire leaves a pin straight.** On every pin of a part there is a bit of wire in the pin's own direction, 1.27 mm or longer, before a corner or a junction. The same goes for a global or hierarchical label. The same test checks this.
- Power symbols point up, GND symbols point down. Symbols next to each other share one line. **Parts next to each other that go to GND each get a GND symbol of their own. More than five share one**, on a common wire. Banks above each other get their own GND symbol instead of a long wire down to a common line, as in `connector/optical/sfp`. Only at a crystal do its load capacitors and their GND symbols lie on their side.
- Supplies and reference voltages are power symbols, not global labels.
- Signals that belong together leave the block as one bus label, such as `CH0{DDR3}`, a group bus with a bus alias. Whether it is local, hierarchical or global is an option. Every wire into the bus has its own net name, the names line up at the bus, and the bus turns at 45 degrees.
- Several equal chips stand side by side and share one bus above them. The decoupling capacitors go above their chip.
- Nets with length or impedance rules carry a net class directive on every wire, in a dashed box with the name of the class. Smaller groups inside, such as DQS, get a second box.
- Differential pairs run straight from the pins, close together: 5.08 mm where the pins say so or a resistor goes from P to N, otherwise 3.81 mm. That resistor lies flat between the lines and nothing else does. Other resistors stand above or below the pair, side by side at one height, and the wire to the far line crosses the near one. For the upper line a GND symbol may point up, level with the rails. `Pair` in `clock/kicad_clock/` does all this.
- Let one column do several jobs: a pull-up can share the rail of the capacitor next to it, and EN can be tied to VIN at the VIN capacitor.
- Large banks (an FPGA rail) are a ladder between a supply bus and a GND bus, with a title that says what is on it. The power symbol goes straight up from the last capacitor and GND straight down from the first, without a detour to the side.
- The capacitors of a microcontroller stand to the left of its supply pins, on the wire that joins the pins. One power symbol serves both.
- Put parts next to the pin they serve. Stagger the capacitors of a bank so they can sit closer together.
- No text on top of wires, parts or other text. Check this with `python tests/overlap.py`, which draws each template with random options: long net names, more capacitors, every optional part. Add the options of a new template to `CHOICES` in `tests/fuzz.py`.

Text:

| What | Size |
|---|---|
| IC designator and part number | 50 mil |
| rail names, and nets that connect to other blocks (`EN_3V3`, `PG_1V0`) | 50 mil |
| values and ratings of R, L and C, inductor and tantalum part number, notes | 25 mil |
| nets that stay inside the block (`U12_SW_3V3`) | 25 mil |

- Resistors show only their value (`10k`), capacitors their capacitance, voltage and dielectric.
- Only ICs, inductors and tantalums show their part number. For resistors and ceramics it is in the hidden `Value` and `MPN` fields.
- Every net has a name. Nets inside the block start with the IC's designator, which the caller gives with `--ref-u`.
- Notes are worked out from the design, so they stay right when an option changes.

`Sheet` in [`common/`](common/) already applies the sizes. KiCad 10 coordinates are in mm, with y pointing down, on a 1.27 mm grid. A junction only connects where wires end, so end a wire at every junction.

## Documentation

- Every level down to a template folder has a README.
- A template's README is complete enough for an agent to combine blocks without reading the script: every option with its default, every net with its kind and direction, the checks, what is not checked, and the sources.
- Each folder has the example that the script makes without options, and a picture of it.

## Code

CI enforces these:

- No Python file over 350 lines, tests included; aim for 250. When a file outgrows it, split it by subject rather than squeezing lines.
- Type hints everywhere: `mypy` runs in strict mode.
- The README, documentation and example rules above.

Code that a second template needs moves to a shared package: `common/` for all of them, or one in the type's folder such as `power/switching/kicad_buck/`.

```sh
pip install -r requirements-dev.txt
mypy && pytest          # needs GIGALIB_DIR, or gigalib cloned next to this repository
```

### Only the tests a change can reach

```sh
git fetch                            # it compares with origin/main
pytest --changed                     # while you work, committed or not
pytest --changed -k overlap          # with any other pytest option
pytest                               # everything, before a pull request
```

- **What runs:** the test files that import a changed file, directly or not. An example, README or symbol counts for the folder it is in. Of the tests over all templates, only the affected ones' cases run. `test_repo.py` always runs.
- **A change in `common/`** or to `tests/conftest.py`, `pyproject.toml` or `requirements-dev.txt` runs nearly everything.
- **It doesn't notice a changed gigalib.** Run everything after an update.
- **CI always runs everything**, so a green `--changed` is not the last word.

## Before you commit

1. Regenerate the example in every template folder the change can reach, by running its script there without options.
2. `git diff` on the examples should show only what you meant to change. Output is deterministic, so a pure refactor gives no diff.
3. If the drawing changed, run the overlap checker on the template, and fix what it finds:

   ```sh
   python tests/overlap.py --only DiffClock     # its class or script; -n 500 for more variants, --seed 2 for others
   python tests/overlap.py my.kicad_sch         # or any schematic
   ```

   Without arguments it goes through every template, which takes a few minutes. Some still have overlaps with some options, mostly long net names; `NOT_YET` in `tests/test_overlap.py` lists them. Don't add to that list. CI runs a few variants of all the others.
4. If the drawing changed, also open the example in KiCad 10, look at it, check its connections, and replace the `.png`.
5. If options, defaults or limits changed, update the README in that folder.
6. Run `mypy` and the whole `pytest`, without `--changed`.

gigalib is an input too: a newer version can change the examples without any change here. CI uses the commit named in `.github/workflows/tests.yml`; when you move it, regenerate the examples in the same commit.
