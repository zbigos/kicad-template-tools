"""Base class of the converters: resolves the parts, runs the checks, writes the schematic."""
import uuid
from abc import ABC, abstractmethod
from pathlib import Path

from .checks import Checks
from .parts import cap, inductor
from .sexpr import Node, Q, dump
from .sheet import Sheet
from .values import DesignError, rail_name


class Converter(Checks, ABC):
    """Subclasses are dataclasses. Their fields are the options and stay as given; what they
    resolve to is in cin, cout, coil, fb, in_rail and out_rail."""

    KEY: str                # prefix of file names and UUIDs
    vin_tol: float
    input_caps: list[str]
    output_caps: list[str]
    inductor: str
    vin_net: str | None
    vout_net: str | None
    ref_u: int
    ref_pwr: int
    strict: bool

    def __post_init__(self) -> None:
        self.cin = [cap(c) for c in self.input_caps]
        self.cout = [cap(c) for c in self.output_caps]
        self.coil = inductor(self.inductor)
        self.in_rail = self.vin_net or rail_name(self.vin)
        self.out_rail = self.vout_net or rail_name(self.vout)
        self.vlo = self.vin * (1 - self.vin_tol)
        self.vhi = self.vin * (1 + self.vin_tol)
        self.errors, self.warnings, self.report = [], [], []
        self.check()
        if self.strict:
            self.errors += self.warnings
        self.stop_on_errors()

    def stop_on_errors(self) -> None:
        if self.errors:
            raise DesignError(self.errors)

    @abstractmethod
    def check(self) -> None:
        """Set self.fb and fill errors, warnings and report. Check ranges first and call
        stop_on_errors() before any maths."""

    @abstractmethod
    def library_symbol(self) -> Node:
        """The IC's symbol."""

    @abstractmethod
    def draw(self, sheet: Sheet) -> None:
        """Place everything."""

    def net(self, name: str) -> str:
        """A signal of this block for use elsewhere, e.g. EN_3V3. Unique per output, so that two
        blocks on one sheet are not connected by their labels."""
        return f"{name}_{self.out_rail.lstrip('+')}"

    def inner_net(self, name: str) -> str:
        """A net that never leaves the block, e.g. U12_SW_3V3."""
        return f"U{self.ref_u}_{self.net(name)}"

    def summary(self) -> str:
        return "\n".join(
            [f"{self.PART}: {self.in_rail} -> {self.out_rail} @ {self.iout:g} A",
             f"  FB  Rtop={self.fb.top}  Rbot={self.fb.bottom}",
             f"  L   {self.coil}",
             *(f"  {r}" for r in self.report),
             *(f"  WARNING: {w}" for w in self.warnings)])

    def _sheet(self, project: str, path: str) -> Sheet:
        sheet = Sheet(f"{self.KEY}/{project}/{self.out_rail}/U{self.ref_u}", project, path, self.ref_pwr)
        self.draw(sheet)
        if min(sheet.xs) < 15 or max(sheet.xs) > 400:
            raise DesignError(["Too many capacitors to fit on the sheet."])
        return sheet

    def schematic(self, project: str = "a7_board") -> str:
        """Complete .kicad_sch text."""
        root = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{self.KEY}/{project}"))
        sheet = self._sheet(project, "/" + root)
        return dump(["kicad_sch", ["version", "20251028"], ["generator", Q(self.KEY + "_gen")],
                     ["generator_version", Q("1.0")], ["uuid", Q(root)],
                     ["paper", Q("A4" if max(sheet.xs) < 285 else "A3")],
                     *sheet.body(self.library_symbol()),
                     ["sheet_instances", ["path", Q("/"), ["page", Q("1")]]],
                     ["embedded_fonts", "no"]]) + "\n"

    def clipboard(self, project: str = "a7_board") -> str:
        """Bare fragment: paste it straight into an open KiCad schematic."""
        body = self._sheet(project, "").body(self.library_symbol())
        return "\n".join(dump(n) for n in body) + "\n"

    def write(self, path: str | Path, project: str | None = None) -> Path:
        path = Path(path)
        path.write_text(self.schematic(project or path.stem), encoding="utf-8")
        return path
