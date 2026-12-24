"""Reads what the GPIOs are used for: single nets, or ranges that become a bus."""
import re
from dataclasses import dataclass

from kicad_blocks import PORTS
from kicad_blocks.signals import group

WORD = r"[A-Za-z_]\w*"


@dataclass(frozen=True)
class Use:
    first: int                  # GPIO number
    nets: list[str]             # one per GPIO, as KiCad names them
    bus: str = ""               # label of the bus; without one, the net has a label of its own
    name: str = ""              # what `labels` calls it
    label: str = "global"

    @property
    def last(self) -> int:
        return self.first + len(self.nets) - 1


def read_use(text: str, pins: int) -> Use | str:
    """"20=CFG", "8-15=DATA" (DATA0 to DATA7) or "16-19=JTAG:TDI,TDO,TCK,TMS" (JTAG.TDI ...).
    Returns what is wrong if it can't be read."""
    m = re.fullmatch(rf"(\d+)(?:-(\d+))?=({WORD})(?::({WORD}(?:,{WORD})*))?", text)
    if not m:
        return f"gpio {text!r}: write 20=NET, 8-15=BUS or 16-19=BUS:A,B,C,D."
    first, last, name = int(m[1]), int(m[2] or m[1]), m[3]
    if not first <= last < pins:
        return f"gpio {text!r}: there are GPIO0 to GPIO{pins - 1}."
    count = last - first + 1
    if m[4]:
        members = m[4].split(",")
        if len(members) != count:
            return f"gpio {text!r}: {count} pins but {len(members)} names."
        if len(set(members)) < count:
            return f"gpio {text!r}: a name is given twice."
        return Use(first, [f"{name}.{n}" for n in members], group(name, "", members), name)
    if m[2]:
        return Use(first, [f"{name}{i}" for i in range(count)], f"{name}[0..{count - 1}]", name)
    return Use(first, [name], name=name)


def read_uses(texts: list[str], pins: int, label: str, labels: list[str], errors: list[str]) -> list[Use]:
    """All of them in the order of the pins. `labels` has the ones with another type: JTAG=local."""
    kinds = dict(t.split("=", 1) for t in labels if "=" in t)
    errors += [f"labels: cannot read {t!r}; use NAME=type." for t in labels if "=" not in t]
    uses: list[Use] = []
    for found in (read_use(text, pins) for text in texts):
        if isinstance(found, str):
            errors.append(found)
        else:
            uses.append(Use(found.first, found.nets, found.bus, found.name, kinds.get(found.name, label)))
    uses.sort(key=lambda u: u.first)
    for a, b in zip(uses, uses[1:]):
        if b.first <= a.last:
            errors.append(f"gpio: GPIO{b.first} is used by {a.name} and {b.name}.")
    if unknown := sorted(set(kinds) - {u.name for u in uses}):
        errors.append(f"labels: no GPIO is used for {', '.join(unknown)}.")
    if bad := sorted({label, *kinds.values()} - set(PORTS)):
        errors.append(f"label type {', '.join(bad)}: use {', '.join(PORTS)}.")
    return uses
