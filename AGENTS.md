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
- **Never invent a part number or a datasheet limit.** Find parts with gigalib's search. Every limit in a script comes from the vendor's datasheet or design guide; if you can't read it, say so.
- **Do what was asked.** No extra tools, templates or refactors.

## Finding parts

```python
import os, sys
sys.path.insert(0, os.path.join(os.environ["GIGALIB_DIR"], "tools", "parts_mcp"))
from partsdb import PartsDB
db = PartsDB()
db.search(category="capacitor", filters={"Capacitance": "22uF", "Voltage": ">=10V", "package": "0805"})
```

Categories used here: `capacitor`, `polarized_capacitor` (tantalum), `resistor`, `inductor`, `crystal`, `oscillator`, `ic` (flash).

## Changing this repository

Follow [CONTRIBUTING.md](CONTRIBUTING.md): how templates are designed, drawn and documented, the code rules, and what to do before a commit.
