# Notes for AI agents

## Using a template

1. Pick one from the table in [README.md](README.md) and read the README in its folder. It lists every option, and the nets that connect the block to others.
2. Run the script with `-o <file>.kicad_sch`, or import its class.
3. Read the printed summary and pass every `WARNING:` line on to the user.

| Outcome | Exit code | Output |
|---|---|---|
| Schematic written | 0 | summary on stdout, last line `wrote <file>` |
| Design or part rejected | 1 | `error: ...` on stderr, nothing written |
| Wrong command line | 2 | usage on stderr |

From Python, a rejected design raises `DesignError`; `.problems` lists all reasons. Unknown part numbers raise `ValueError` and a missing gigalib raises `FileNotFoundError`.

To add a block to an existing schematic, use `--paste <file>` and have the user paste the file's text into KiCad. Give each block its own reference designators (`--ref-*`): the script does not know what the board already uses. Always ask for or pass the IC's (`--ref-u`), because the block's inner nets are named after it.

## Rules

- **Do not hand-edit generated `.kicad_sch` files.** Change the options or the script and regenerate.
- **Do not work around a `DesignError`** by loosening a limit or tolerance. Change the design, or ask the user.
- **Never invent a part number or a datasheet limit.** Find parts with gigalib's search. Every limit in a script comes from the converter's datasheet; if you can't read the datasheet, say so.
- **Do what was asked.** No extra tools, templates or refactors.

## Finding parts

```python
import os, sys
sys.path.insert(0, os.path.join(os.environ["GIGALIB_DIR"], "tools", "parts_mcp"))
from partsdb import PartsDB
db = PartsDB()
db.search(category="capacitor", filters={"Capacitance": "22uF", "Voltage": ">=10V", "package": "0805"})
```

Categories used here: `capacitor`, `resistor`, `inductor`.

## Code rules (enforced by CI)

- No Python file over 350 lines, tests included; aim for 250. When a file outgrows it, split it by subject rather than squeezing lines.
- Type hints everywhere: `mypy` runs in strict mode.
- Every level down to a template folder has a README, and every option is documented in one.
- The committed examples match what the scripts generate.

```sh
pip install -r requirements-dev.txt
mypy && pytest          # needs GIGALIB_DIR, or gigalib cloned next to this repository
```

## Before you commit a change

1. Regenerate the example in every template folder the change can reach, by running its script there without options.
2. `git diff` on the examples should show only what you meant to change. Output is deterministic, so a pure refactor gives no diff.
3. If the drawing changed, open the example in KiCad 10, look at it, and replace the `.png`.
4. If options, defaults or limits changed, update the README in that folder.
5. Run `mypy` and `pytest`.

gigalib is an input too: a newer version can change the examples without any change here. CI uses the commit named in `.github/workflows/tests.yml`; when you move it, regenerate the examples in the same commit.
