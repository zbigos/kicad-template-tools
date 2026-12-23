"""Part numbers and KiCad's symbols of the Artix-7 family."""
import re
from pathlib import Path

from kicad_blocks import DesignError, Node, library_symbol

LIBRARY = "FPGA_Xilinx_Artix7"
SYMBOLS = Path(__file__).resolve().parent / "symbols"       # a copy of KiCad's library


def read_part(part: str) -> tuple[str, str, bool]:
    """XC7A100T-2FGG484I -> device XC7A100T, package FGG484, and whether it is a low-voltage grade."""
    m = re.fullmatch(r"X[CA](7A\d+T)-?(L?\d)?([A-Z]{3})(\d{3,4})([A-Z]?)", part.strip().upper())
    if not m:
        raise DesignError([f"{part!r} is not an Artix-7 part number such as "
                           f"XC7A100T-2FGG484I. Other families are not supported."])
    # V is the fully lead-free version of a G package, with the same balls
    return "XC" + m[1], m[3].replace("V", "G") + m[4], (m[2] or "").startswith("L")


def stock_symbol(device: str, package: str, symbol_lib: str | None) -> list[Node]:
    """KiCad's symbol, from its library or from the copy here."""
    text = library_text(Path(symbol_lib) if symbol_lib else SYMBOLS)
    try:
        return library_symbol(text, f"{LIBRARY}:{device}-{package}")
    except KeyError:
        names = sorted(set(re.findall(r'\(symbol "(XC7A\d+T-[A-Z]+\d+)"', text)))
        raise DesignError([f"KiCad has no symbol {device}-{package}. It has: {', '.join(names)}."]) from None


def library_text(path: Path) -> str:
    """A .kicad_sym file, or a folder with the library as one file or one file per symbol."""
    if path.is_dir():
        inside = [path / f"{LIBRARY}.kicad_sym", path / f"{LIBRARY}.kicad_symdir"]
        path = next((p for p in inside if p.exists()), path)
    files = sorted(path.glob("*.kicad_sym")) if path.is_dir() else [path]
    if not files or not files[0].exists():
        raise FileNotFoundError(f"no {LIBRARY} symbol library at {path}")
    return "\n".join(f.read_text(encoding="utf-8") for f in files)


def fields(stock: list[Node], part: str, footprint: str | None) -> dict[str, str]:
    """The fields of a placed unit. All units of one FPGA need the same ones."""
    package = read_part(part)[1]
    out = {str(c[1]): str(c[2]) for c in stock
           if isinstance(c, list) and c[0] == "property" and not str(c[1]).startswith("ki_")}
    del out["Reference"]
    return out | {"Value": part, "Footprint": footprint or f"Package_BGA:Xilinx_{package}"}
