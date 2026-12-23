"""Rules for the repository itself, as AGENTS.md states them. Type hints are checked by mypy."""
import re
import subprocess
from pathlib import Path

from helpers import ROOT

MAX_LINES = 350


def files(pattern: str) -> list[Path]:
    """Files git tracks or would add, so that virtual environments and clones don't count."""
    out = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", pattern],
                         cwd=ROOT, check=True, capture_output=True, text=True).stdout
    return [ROOT / name for name in out.split("\0") if name and (ROOT / name).exists()]


def test_no_python_file_is_too_long() -> None:
    lengths = {str(p.relative_to(ROOT)): len(p.read_text(encoding="utf-8").splitlines())
               for p in files("*.py")}
    assert "tests/test_repo.py" in lengths
    assert {name: n for name, n in lengths.items() if n > MAX_LINES} == {}


def test_every_level_has_a_readme() -> None:
    levels = {ROOT}
    for script in files("*_gen.py"):
        levels |= {d for d in script.parents if d.is_relative_to(ROOT)}
    assert [str(d) for d in levels if not (d / "README.md").exists()] == []


def test_links_in_the_docs_lead_somewhere() -> None:
    broken = [(str(doc.relative_to(ROOT)), link) for doc in files("*.md")
              for link in re.findall(r"\]\((?!https?:)([^)#]+)", doc.read_text(encoding="utf-8"))
              if not (doc.parent / link).exists()]
    assert broken == []


def test_mypy_knows_every_template_folder() -> None:
    config = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    folders = {str(p.parent.relative_to(ROOT)) for p in files("*_gen.py")}
    assert {f for f in folders if f'"{f}"' not in config} == set()
