"""Base class of the templates: turns a drawn sheet into files."""
import uuid
from abc import ABC, abstractmethod
from pathlib import Path

from .sexpr import Node, Q, dump
from .sheet import Sheet
from .values import DesignError


def smallest_paper(sheet: Sheet) -> str:
    """The first page size, landscape, that holds the drawing. Uses sheet.xs and sheet.ys."""
    for name, width, height in (("A4", 297, 210), ("A3", 420, 297), ("A2", 594, 420), ("A1", 841, 594),
                                ("A0", 1189, 841)):
        if max(sheet.xs) < width - 12 and max(sheet.ys) < height - 12:
            return name
    raise DesignError(["The drawing does not fit on A0."])


class Block(ABC):
    """Subclasses are dataclasses; their fields become the command line options."""

    PART: str               # display name
    KEY: str                # prefix of file names and UUIDs
    WHAT: str               # for the help text and the default file name, e.g. "buck converter"
    ref_pwr: int            # number of the first #PWR symbol

    @abstractmethod
    def library_symbol(self) -> Node | None:
        """The IC's symbol, or None for a block of R, L and C only."""

    @abstractmethod
    def draw(self, sheet: Sheet) -> None:
        """Place everything."""

    @abstractmethod
    def summary(self) -> str:
        """The result and the warnings, for people."""

    @abstractmethod
    def seed(self, project: str) -> str:
        """What the UUIDs are derived from. Two blocks of one project need different ones."""

    @abstractmethod
    def paper(self, sheet: Sheet) -> str:
        """The page size. Raises DesignError if the drawing doesn't fit any."""

    def _sheet(self, project: str, path: str) -> Sheet:
        sheet = Sheet(self.seed(project), project, path, self.ref_pwr)
        self.draw(sheet)
        self.paper(sheet)
        return sheet

    def schematic(self, project: str = "a7_board", inside: str = "") -> str:
        """Complete .kicad_sch text. For a sheet of a larger schematic, `inside` is the path that Sheet.subsheet() returns."""
        root = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{self.KEY}/{project}{inside}"))
        sheet = self._sheet(project, inside or "/" + root)
        return dump(["kicad_sch", ["version", "20251028"], ["generator", Q(self.KEY + "_gen")],
                     ["generator_version", Q("1.0")], ["uuid", Q(root)],
                     ["paper", Q(self.paper(sheet))],
                     *sheet.body(self.library_symbol()),
                     *(["bus_alias", Q(name), ["members", *map(Q, members)]]
                       for name, members in sheet.aliases.items()),
                     *([] if inside else [["sheet_instances", ["path", Q("/"), ["page", Q("1")]]]]),
                     ["embedded_fonts", "no"]]) + "\n"

    def clipboard(self, project: str = "a7_board") -> str:
        """Bare fragment: paste it straight into an open KiCad schematic. Bus aliases belong to
        the project in KiCad 10, so they are not in it."""
        body = self._sheet(project, "").body(self.library_symbol())
        return "\n".join(dump(n) for n in body) + "\n"

    def files(self, stem: str, project: str) -> dict[str, str]:
        """File name -> text. A template with sheets of its own has more than one file, the top one first."""
        return {f"{stem}.kicad_sch": self.schematic(project)}

    def write(self, path: str | Path, project: str | None = None) -> Path:
        path = Path(path)
        top, *others = self.files(path.stem, project or path.stem).items()
        path.write_text(top[1], encoding="utf-8")
        for name, text in others:
            (path.parent / name).write_text(text, encoding="utf-8")
        return path
