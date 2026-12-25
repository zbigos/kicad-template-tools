"""`pytest --changed` runs only the tests that the changes since origin/main can reach, committed or not.

A test file is reached through its imports, in its functions too. Of a test over all templates, only the cases of the
reached ones run. A file that isn't Python, such as an example or a
README, belongs to the nearest folder above it with Python files: whoever imports from there is reached. gigalib is
not looked at: after an update of it, run them all."""
import ast
import functools
import importlib.util
import subprocess
from importlib.machinery import PathFinder
from pathlib import Path

import helpers  # noqa: F401  (sets the import paths)
import pytest

ROOT = Path(__file__).resolve().parents[1]
EVERYTHING = {ROOT / name for name in ("tests/conftest.py", "pyproject.toml", "requirements-dev.txt")}
ALWAYS = ROOT / "tests" / "test_repo.py"        # its rules are about every file
CHANGED = pytest.StashKey[set[Path] | None]()


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption("--changed", action="store_true", help="only the tests that the changes since origin/main can reach")


def git(*args: str) -> list[str]:
    run = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    if run.returncode:
        raise pytest.UsageError(f"--changed: git {args[0]}: {run.stderr.strip()}")
    return [line for line in run.stdout.split("\0") if line]


def changed_files() -> set[Path]:
    base = git("merge-base", "origin/main", "HEAD")[0].strip()
    names = git("diff", "--name-only", "--no-renames", "-z", base) + git("ls-files", "--others", "--exclude-standard", "-z")
    return {ROOT / name for name in names}


@functools.lru_cache(None)
def source(module: str) -> Path | None:
    """The file of a module of this repository. Nothing is imported: some test files build designs when they are."""
    where, spec = None, None
    for end in range(1, module.count(".") + 2):
        spec = PathFinder.find_spec(".".join(module.split(".")[:end]), where)
        where = spec.submodule_search_locations if spec else None
        if not where:                           # not a package, so this must be the end of the name
            spec = spec if end == module.count(".") + 1 else None
            break
    path = Path(spec.origin).resolve() if spec and spec.origin else None
    return path if path and path.suffix == ".py" and path.is_relative_to(ROOT) else None


@functools.lru_cache(None)
def imports(path: Path, package: str) -> frozenset[tuple[Path, str]]:
    """The files that one file imports, each with the package it is in."""
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            base = importlib.util.resolve_name("." * node.level + (node.module or ""), package or None)
            names |= {base} | {f"{base}.{alias.name}" for alias in node.names}
    names |= {name.rsplit(".", n)[0] for name in names for n in range(1, name.count(".") + 1)}
    return frozenset((file, name if file.name == "__init__.py" else name.rpartition(".")[0])
                     for name in names if (file := source(name)))


@functools.lru_cache(None)
def reach(start: Path) -> frozenset[Path]:
    """The file and everything it imports, directly or not."""
    todo, done = {(start, "")}, set()
    while todo:
        done.add(item := todo.pop())
        todo |= imports(*item) - done
    return frozenset(path for path, _ in done)


def reached(files: frozenset[Path], changed: set[Path]) -> bool:
    folders = {f.parent for f in files if f.parent != ROOT / "tests"}
    for path in changed:
        if path in EVERYTHING or path in files:
            return True
        if path.suffix != ".py" or not path.exists():
            home = next(p for p in path.parents if p == ROOT or any(p.glob("*.py")))
            if home in folders:
                return True
    return False


def template(item: pytest.Item) -> Path | None:
    """The script of the template that one case of a test over all templates is about."""
    for value in getattr(item, "callspec").params.values() if hasattr(item, "callspec") else ():
        design = getattr(getattr(item, "module"), "DESIGNS", {}).get(value) if isinstance(value, str) else None
        cls = value if isinstance(value, type) else type(design)
        if cls.__module__.endswith("_gen"):
            return source(cls.__module__)
    return None


def pytest_configure(config: pytest.Config) -> None:
    config.stash[CHANGED] = changed_files() if config.getoption("--changed") else None


def pytest_ignore_collect(collection_path: Path, config: pytest.Config) -> bool | None:
    changed = config.stash[CHANGED]
    if changed is None or not collection_path.match("test_*.py") or collection_path == ALWAYS:
        return None
    return True if not reached(reach(collection_path), changed) else None


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    changed = config.stash[CHANGED]
    if changed is None:
        return
    keep: list[pytest.Item] = []
    drop: list[pytest.Item] = []
    for item in items:
        script, files = template(item), reach(item.path)
        if script:                              # what all cases share, and this template
            files = frozenset(f for f in files if not any(f.parent.glob("*_gen.py"))) | reach(script)
        (keep if item.path == ALWAYS or reached(files, changed) else drop).append(item)
    config.hook.pytest_deselected(items=drop)
    items[:] = keep
