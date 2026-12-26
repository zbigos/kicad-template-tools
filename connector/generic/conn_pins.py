"""What is on each pin: parses "PINS=NET[:PART[=VALUE],...]", picks the parts and checks them."""
import re
from collections.abc import Sequence
from dataclasses import dataclass, field

from conn_array import read_array
from kicad_blocks import Cap, Part, Resistor, any_part, cap, find_c0g, resistor
from kicad_blocks.parts import gigalib
from kicad_blocks.symbols import is_ground

ESD = "PESD5V0X1UB"             # 5.5 V, 0.95 pF
FB_POWER, FB_SIGNAL = "BLM18SP221SN1D", "BLM18SP601SN1D"
CAPS = ((10.0, "GRM155R71C104KA88D"), (60.0, "GRM188R72A104KA35D"))     # up to this rail voltage
SERIES, SHUNTS = ("fb", "r"), ("tvs", "esd", "pu", "pd", "c", "cap")
OPTIONS = ("tvs", "esd", "fb", "r", "pu", "pd", "c", "cap", "v", "i", "dir", "pwr")
SHAPES = {"in": "input", "out": "output", "bidir": "bidirectional"}
_NAME = r"[A-Za-z_+\-/~{}][\w+\-/~{}]*"


@dataclass
class Net:
    """One net of the connector with what hangs on it."""
    name: str                       # "" for nc
    kind: str                       # "gnd", "nc", "power", "signal" or "shell"
    bus: str = ""                   # name of the bus it leaves in
    member: str = ""                # its name in that bus
    options: tuple[str, ...] = ()   # as written, to tell equal pins from different ones
    parts: dict[str, Part] = field(default_factory=dict)
    volts: float | None = None
    shape: str = "bidirectional"

    @property
    def series(self) -> str:
        return next((k for k in SERIES if k in self.parts), "")


def volts_of(net: str) -> float | None:
    """+3V3 -> 3.3, -12V -> -12; None if the name doesn't say."""
    m = re.fullmatch(r"([+-])(\d+)V(\d*)(?:_.*)?", net)
    return float(f"{m[1]}{m[2]}.{m[3] or 0}") if m else None


def farads(text: str) -> float:
    m = re.fullmatch(r"([\d.]+)\s*([pnu])F?", text)
    if not m:
        raise ValueError(f"{text!r} is not a capacitance such as 100p or 4.7n.")
    return float(m[1]) * {"p": 1e-12, "n": 1e-9, "u": 1e-6}[m[2]]


def number(part: Part, key: str, unit: str) -> float:
    return gigalib().quantity(part.fields[key], unit)


def auto_tvs(volts: float) -> str:
    """The 600 W PTVS in SOD-128 with the lowest standoff 5 % or more above this voltage."""
    hits = gigalib().db.search(category="tvs", limit=5000)["results"]
    fit = sorted((gigalib().quantity(h["params"]["Vrwm"], "V"), h["mpn"]) for h in hits
                 if re.fullmatch(r"PTVS(\d+V\d?)P1UP", h["mpn"]))
    for standoff, mpn in fit:
        if standoff >= 1.05 * volts:
            return str(mpn)
    raise ValueError(f"no PTVS..P1UP stands {volts:g} V; name one with tvs=MPN.")


def net_of(text: str) -> Net:
    """The part before the colon."""
    if text.lower() == "nc":
        return Net("", "nc")
    bus = re.fullmatch(rf"({_NAME})\.(\w+)", text)
    if bus:
        return Net(text, "signal", bus[1], bus[2])
    vector = re.fullmatch(r"([A-Za-z_]\w*)\[(\d+)\]", text)
    if vector:
        return Net(vector[1] + vector[2], "signal", vector[1], vector[2])
    if not re.fullmatch(_NAME, text):
        raise ValueError(f"{text!r} is not a net name.")
    if is_ground(text):
        return Net(text, "gnd")
    power = text[0] in "+-" or re.match(r"V(CC|DD|BUS|IN|BAT|SYS|OUT)", text)
    return Net(text, "power" if power else "signal")


def pin_numbers(text: str) -> list[int]:
    m = re.fullmatch(r"(\d+)(?:-(\d+))?", text)
    if not m or int(m[2] or m[1]) < int(m[1]):
        raise ValueError(f"{text!r} is not a pin or a range of pins such as 3 or 3-6.")
    return list(range(int(m[1]), int(m[2] or m[1]) + 1))


def expand(spec: str) -> list[tuple[int, str, str]]:
    """"3-6=D[0..3]:esd" -> one (pin, net, options) each."""
    left, eq, right = spec.partition("=")
    if not eq or not right:
        raise ValueError(f"{spec!r}: write PINS=NET[:PART,...], such as 1=+5V:tvs,fb.")
    pins = pin_numbers(left)
    net, _, options = right.partition(":")
    vector = re.fullmatch(r"([A-Za-z_]\w*)\[(\d+)\.\.(\d+)\]", net)
    if vector:
        members = range(int(vector[2]), int(vector[3]) + 1)
        if len(members) != len(pins):
            raise ValueError(f"{spec!r}: {len(pins)} pins and {len(members)} members.")
        return [(p, f"{vector[1]}[{i}]", options) for p, i in zip(pins, members)]
    if len(pins) > 1 and net_of(net).kind == "signal":
        raise ValueError(f"{spec!r}: a signal is on one pin; a range needs GND, nc, a supply or NAME[a..b].")
    return [(p, net, options) for p in pins]


class Parts:
    """Turns the options of a pin into parts."""

    def __init__(self, io_volts: float, pull_rail: str, r_case: str) -> None:
        self.io_volts, self.pull_rail, self.r_case = io_volts, pull_rail, r_case

    def fill(self, net: Net, options: Sequence[str]) -> None:
        """Raises ValueError on the first option that can't be met."""
        given = dict((o.partition("=")[0], o.partition("=")[2]) for o in options)
        unknown = [k for k in given if k not in OPTIONS]
        if unknown:
            raise ValueError(f"unknown {', '.join(unknown)}; use {', '.join(OPTIONS)}.")
        if "pwr" in given:
            net.kind = "power"
        if net.kind in ("gnd", "nc") and given:
            raise ValueError("GND and nc pins take no parts.")
        power = net.kind == "power"
        net.options = tuple(options)
        net.volts = float(given["v"]) if "v" in given else volts_of(net.name) if power else self.io_volts
        if "dir" in given:
            if given["dir"] not in SHAPES:
                raise ValueError("dir is in, out or bidir.")
            net.shape = SHAPES[given["dir"]]
        wrong = [k for k in (("esd", "r", "pu", "pd", "c") if power else ("tvs", "cap")) if k in given]
        if wrong:
            raise ValueError(f"{', '.join(wrong)} is not for a {net.kind} pin.")
        if all(k in given for k in SERIES):
            raise ValueError("one series part: fb or r.")
        if power and net.volts is None and ({"tvs", "cap"} & given.keys()):
            raise ValueError("say the voltage with v=, the name doesn't.")
        for key, value in given.items():
            if key in SERIES + SHUNTS:
                net.parts[key] = self.part(key, value, net)
        if "i" in given:
            self.check_current(net, float(given["i"]))

    def part(self, key: str, value: str, net: Net) -> Part:
        volts = net.volts or 0.0
        if key == "fb":
            return any_part(value or (FB_POWER if net.kind == "power" else FB_SIGNAL), "ferrite_bead")
        if key in ("r", "pu", "pd"):
            if not value:
                raise ValueError(f"{key} needs a value, such as {key}=10k.")
            return resistor(value, self.r_case)
        if key == "c":
            found = find_c0g(farads(value), "0402")
            if not found:
                raise ValueError(f"gigalib has no 0402 C0G of {value}.")
            return self.rated(found, volts)
        if key == "cap":
            mpn = value or next((m for limit, m in CAPS if abs(volts) <= limit), "")
            if not mpn:
                raise ValueError(f"name a capacitor for {volts:g} V with cap=MPN.")
            return self.rated(cap(mpn), volts)
        if volts < 0:
            raise ValueError(f"{key}: the diodes here are for positive voltages.")
        diode = any_part(value or (ESD if key == "esd" else auto_tvs(volts)), key)
        pinout = diode.fields["Pinout"]
        if pinout not in (("1:K 2:A", "1:A1 2:A2") if key == "esd" else ("1:K 2:A",)):
            array = read_array(diode) if key == "esd" else None
            if not array:
                what = "a two-pin diode or an array with a common GND" if key == "esd" else "a two-pin diode"
                raise ValueError(f"{key}={diode.mpn}: {what} is needed, not {pinout}.")
            if array.supply is not None and (volts_of(self.pull_rail) or 0.0) < volts:
                raise ValueError(f"{key}={diode.mpn} clamps to --pull-rail {self.pull_rail}, under the pin's {volts:g} V.")
        if number(diode, "Vrwm", "V") < volts:
            raise ValueError(f"{key}={diode.mpn} stands {diode.fields['Vrwm']}, the pin has {volts:g} V.")
        return diode

    @staticmethod
    def rated(c: Cap, volts: float) -> Cap:
        if c.volts < abs(volts):
            raise ValueError(f"capacitor {c.mpn} is rated {c.volts:g} V, the pin has {volts:g} V.")
        return c

    @staticmethod
    def check_current(net: Net, amps: float) -> None:
        bead, r = net.parts.get("fb"), net.parts.get("r")
        if bead and number(bead, "Rated current", "A") < amps:
            raise ValueError(f"ferrite {bead.mpn} is rated {bead.fields['Rated current']}, i={amps:g} A.")
        if isinstance(r, Resistor) and amps ** 2 * r.ohms > number(r, "Power", "W") / 2:
            raise ValueError(f"{r.mpn}: i={amps:g} A is over half its power rating.")
