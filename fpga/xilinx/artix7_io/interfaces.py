"""Turns the ports of a pinout into groups of nets, one function per kind of interface.

A group is what is drawn together: the wires in order, their net classes, the bus they go into, and
boxes inside the group's box. The drawing knows nothing about the interfaces. To support another
one, write a function that returns its groups and add it to `groups()`.
"""
import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace

from kicad_blocks import DesignError
from kicad_blocks.signals import CONTROL_NETS, address_members, byte_members, byte_signals, group
from pinout import Port, pairs


@dataclass(frozen=True)
class Wire:
    net: str                    # without the name of the bus
    ball: str
    netclass: str = ""          # none if empty
    shape: str = "bidirectional"    # of its label, if it has one of its own


@dataclass(frozen=True)
class Group:
    title: str                  # on the box
    wires: list[Wire]
    prefix: str = ""            # name of the bus; without one, every wire has a label of its own
    alias: str = ""             # short name for the bus's members
    members: list[str] = field(default_factory=list)        # all of them, also the ones in other banks
    marks: dict[str, str] = field(default_factory=dict)     # net class -> text of its inner box
    shape: str = "bidirectional"
    label: str = "global"       # local, hierarchical or global

    def net(self, wire: Wire) -> str:
        """As KiCad names it."""
        return f"{self.prefix}.{wire.net}" if self.prefix else wire.net

    def bus(self, aliases: bool = True) -> str:
        return group(self.prefix, self.alias if aliases else "", self.members)

    def part(self, balls: set[str]) -> "Group":
        """The wires on these balls."""
        return replace(self, wires=[w for w in self.wires if w.ball in balls])


SHAPE = {"in": "input", "out": "output", "inout": "bidirectional"}


def groups(ports: list[Port], names: dict[str, str], clock_bus: str) -> list[Group]:
    """In the order of the pinout; the clock inputs of all blocks last, on one bus."""
    blocks: dict[str, list[Port]] = {}
    clocks = []
    for p in ports:
        if is_clock_input(p, ports):
            clocks.append(p)
        else:
            blocks.setdefault(p.block, []).append(p)
    out: list[Group] = []
    for block, own in blocks.items():
        roles = {p.role for p in own}
        kind = next((make for role, make in KINDS.items() if role in roles), io)
        out += kind(names.get(block, block.upper()), own)
    return out + (clock_inputs(clock_bus, clocks) if clocks else [])


def is_clock_input(p: Port, ports: list[Port]) -> bool:
    """A clock of its own, not one that is sent along with data."""
    along = any(q.block == p.block and q.role == "data" for q in ports)
    return p.dir == "in" and (p.role in ("sysclk", "refclk") or p.role == "clock" and not along)


def net_names(ports: list[Port], name: Callable[[Port], str]) -> dict[str, str]:
    """Port -> net: name, index, and _P or _N at the end."""
    pair = pairs(ports)
    out = {}
    for p in ports:
        plain, sign = pair.get(p.name, (p.name, ""))
        stem = name(replace(p, name=plain))
        out[p.name] = f"{stem}{'' if p.index is None else p.index}{'_' + sign if sign else ''}"
    return out


# ---------------------------------------------------------------- memory
def dram(name: str, ports: list[Port]) -> list[Group]:
    """One group per byte, and one for address, clock and control. Nets and buses are named as in the
    ddr3_x8 template."""
    ball: dict[str, str] = {}
    for p in ports:
        m = re.search(r"(dqs|dq|dm|ck|addr|ba|ras|cas|we|cs|odt|cke|reset)(_[pn])?(?:\[\d+\])?$", p.name)
        if not m:
            raise DesignError([f"{p.name}: not a DDR3 signal. Only DDR3 and DDR3L are supported."])
        stem, sign, i = {"addr": "A"}.get(m[1], m[1].upper()), (m[2] or "").upper(), p.index
        if stem in CONTROL_STEMS:
            if i:
                raise DesignError([f"{p.name}: only one rank is supported."])
            i = None
        ball[f"{stem}{'' if i is None else i}{sign}"] = p.ball
    out = []
    for lane in sorted({p.index // 8 for p in ports if p.role == "dq" and p.index is not None}):
        cls = f"DDR3_{name}_B{lane}"
        wires = [Wire(n, ball[n], cls + ("_DQS" if "DQS" in n else "")) for n in byte_signals(lane) if n in ball]
        out.append(Group(cls, wires, name, f"DDR3_B{lane}", byte_members(lane), {cls + "_DQS": "DQS"}))
    order = [*CONTROL_NETS, *(f"A{i}" for i in range(16)), *(f"BA{i}" for i in range(3))]
    cls = f"DDR3_{name}_ADDR"
    wires = [Wire(n, ball[n], f"DDR3_{name}_CK" if n[:3] == "CK_" else cls) for n in order if n in ball]
    if wires:
        out.append(Group(cls, wires, name, "DDR3", address_members(), {f"DDR3_{name}_CK": "CK"}, "output"))
    return out


CONTROL_STEMS = {n.split("_")[0] for n in CONTROL_NETS}


# ---------------------------------------------------------------- serial links
def link(name: str, ports: list[Port]) -> list[Group]:
    """An ISERDES or OSERDES link: lanes D0, D1, ... and the clock that goes with them."""
    nets = net_names(ports, lambda p: "CLK" if p.role == "clock" else "D")
    clock = [p for p in ports if p.role == "clock"]
    lanes = [p for p in ports if p.role == "data"]
    paired = bool(pairs(lanes))
    alias = f"LINK{len(lanes) // (2 if paired else 1)}{'' if paired else '_SE'}{'' if clock else '_NOCLK'}"
    wires = [Wire(nets[p.name], p.ball, name + ("_CLK" if p in clock else "")) for p in [*clock, *lanes]]
    return [Group(name, wires, name, alias, [w.net for w in wires], {f"{name}_CLK": "CLK"}, SHAPE[ports[0].dir])]


def transceivers(name: str, ports: list[Port]) -> list[Group]:
    """Transmitters and receivers on separate buses."""
    out = []
    nets = net_names(ports, lambda p: "TX" if p.dir == "out" else "RX")
    for way, text in (("out", "TX"), ("in", "RX")):
        own = [p for p in ports if p.dir == way]
        wires = [Wire(nets[p.name], p.ball, f"{name}_{text}") for p in own]
        out.append(Group(f"{name}_{text}", wires, name, f"GT{len(own) // 2}_{text}", [w.net for w in wires],
                         shape=SHAPE[way]))
    return out


# ---------------------------------------------------------------- the rest
def flash(name: str, ports: list[Port]) -> list[Group]:
    """The configuration flash. CCLK is on the configuration unit; other straps get a label each."""
    nets = net_names(ports, lambda p: p.base.upper())
    bus = [p for p in ports if p.role == "config" or nets[p.name] == "CCLK"]
    out = [Group(name, [Wire(nets[p.name], p.ball, name) for p in bus], name, "FLASH", [nets[p.name] for p in bus])]
    straps = [Wire(nets[p.name], p.ball) for p in ports if p not in bus]
    return out + ([Group(f"{name}_STRAPS", straps)] if straps else [])


def io(name: str, ports: list[Port]) -> list[Group]:
    """Plain I/O: a label per net. Only differential pairs need a net class."""
    pair = pairs(ports)
    nets = net_names(ports, lambda p: re.sub(r"\[\d+\]$", "", p.name).upper())

    def wire(p: Port) -> Wire:
        return Wire(nets[p.name], p.ball, f"{name}_DIFF" if p.name in pair else "", SHAPE[p.dir])
    return [Group(name, [wire(p) for p in ports])]


def clock_inputs(name: str, ports: list[Port]) -> list[Group]:
    """All clock inputs on one bus, wherever they are: it goes to the clock generator."""
    pair = pairs(ports)
    nets = net_names(ports, lambda p: re.sub(r"\[\d+\]$", "", p.name).upper())
    wires = [Wire(nets[p.name], p.ball, f"{name}_DIFF" if p.name in pair else name) for p in ports]
    return [Group(name, wires, name, "CLOCKS", [w.net for w in wires], shape="input")]


KINDS: dict[str, Callable[[str, list[Port]], list[Group]]] = {
    "dq": dram, "addr": dram, "gt": transceivers, "data": link, "config": flash}
