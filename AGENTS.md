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

To add a block to an existing schematic, use `--paste <file>` and have the user paste the file's text into KiCad. Give each block its own reference designators (`--ref-*`): the script does not know what the board already uses. Always ask for or pass the IC's (`--ref-u`; `--ref-x` for oscillators, `--ref-y` for crystals), because the block's inner nets are named after it. Blocks without an IC, such as the clock converters and the supply filters, name them after `--out-net` or `--vout-net` instead.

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

Categories used here: `capacitor`, `polarized_capacitor` (tantalum, polymer, aluminium), `resistor`, `inductor`, `ferrite_bead`, `common_mode_choke`, `crystal`, `oscillator`, `ic` (flash, USB), `eeprom`, `mosfet`, `tvs`, `esd`, `usb_connector`, `sfp_connector`, `sfp_cage`, `ldo`.

## Running KiCad 10 in a container

Ubuntu 24.04 only has KiCad 7, which can't open the files made here. If the KiCad PPA is blocked but the Ubuntu archive works, take KiCad 10 from a newer Ubuntu release in a chroot. It needs root, 1.7 GB and a few minutes.

```sh
apt-get update && apt-get install -y debootstrap poppler-utils
ln -sf gutsy /usr/share/debootstrap/scripts/stonking      # the script is the same for all Ubuntu releases
debootstrap --variant=minbase --components=main,universe stonking /tmp/k10 http://archive.ubuntu.com/ubuntu
cp /etc/resolv.conf /tmp/k10/etc/
chroot /tmp/k10 apt-get update
chroot /tmp/k10 env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends kicad
```

`kicad-cli` needs no display. It only sees files inside the chroot, and wants a project file next to the schematic:

```sh
mkdir -p /tmp/k10/w && cp my.kicad_sch /tmp/k10/w/ && echo '{}' > /tmp/k10/w/my.kicad_pro
k() { chroot /tmp/k10 env HOME=/root LC_ALL=C.UTF-8 kicad-cli "$@"; }
k sch export netlist /w/my.kicad_sch -o /w/my.net
k sch erc --severity-all --format json /w/my.kicad_sch -o /w/erc.json
k sch export pdf -e -n /w/my.kicad_sch -o /w/my.pdf
pdftoppm -r 150 -png -singlefile /tmp/k10/w/my.pdf my
```

A block on its own always gives these ERC messages, which are harmless: `undefined_netclass`, `power_pin_not_driven`, `pin_not_driven`, `isolated_pin_label`, `lib_symbol_issues`, `footprint_link_issues`.

## Changing this repository

Follow [CONTRIBUTING.md](CONTRIBUTING.md): how templates are designed, drawn and documented, the code rules, and what to do before a commit.

While you work, test with `pytest --changed`: it runs only the tests that your changes since `origin/main` can reach. Run `git fetch` first. Run the whole `pytest` once before the pull request, and after an update of gigalib, which `--changed` doesn't notice.
