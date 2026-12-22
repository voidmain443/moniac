"""The package boundaries of CONTRIBUTING.md, checked on the source tree.

* the import-linter layers contract in ``pyproject.toml`` holds, and breaks when
  ``core`` imports an outer package;
* no module imports a ``_``-prefixed name from another module;
* the methods in the ``_facade`` modules do one lazy import and one call;
* text files are read and written with a named encoding;
* the diagram package ``viz/sketch`` keeps its functions and modules short.
"""

from __future__ import annotations

import ast
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "src" / "moniac"
MODULES = sorted(PACKAGE.rglob("*.py"))

# Private modules that any module of the package may import.
SHARED_PRIVATE = {"_facade", "_version"}


def _module_name(path: Path, package: Path = PACKAGE) -> str:
    parts = list(path.relative_to(package.parent).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def _private(name: str) -> bool:
    return name.startswith("_") and not (name.startswith("__") and name.endswith("__"))


def _absolute(importer: str, is_package: bool, node: ast.ImportFrom) -> str:
    if not node.level:
        return node.module or ""
    base = importer.split(".")
    if not is_package:
        base = base[:-1]
    base = base[: len(base) - (node.level - 1)]
    return ".".join([*base, *([node.module] if node.module else [])])


def _private_imports(path: Path, package: Path = PACKAGE) -> list[str]:
    importer = _module_name(path, package)
    is_package = path.name == "__init__.py"
    found = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            targets = [(alias.name, None) for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            module = _absolute(importer, is_package, node)
            targets = [(module, alias.name) for alias in node.names]
        else:
            continue
        for module, name in targets:
            if not module.startswith("moniac"):
                continue
            if name is not None and _private(name) and name not in SHARED_PRIVATE:
                found.append(f"{importer}:{node.lineno} imports {name} from {module}")
            parts = module.split(".")
            for i, part in enumerate(parts):
                owner = ".".join(parts[:i])
                inside = importer == owner or importer.startswith(owner + ".")
                if _private(part) and part not in SHARED_PRIVATE and not inside:
                    found.append(f"{importer}:{node.lineno} imports private module {module}")
    return found


def test_no_private_names_cross_modules():
    found = [hit for path in MODULES for hit in _private_imports(path)]
    assert found == []


def test_private_name_check_finds_violations(tmp_path):
    package = tmp_path / "moniac"
    probe = package / "viz" / "explore.py"
    probe.parent.mkdir(parents=True)
    probe.write_text(
        "from .plot import _display\nfrom ..core._facade import ModelFacade\n", encoding="utf-8"
    )
    assert _private_imports(probe, package) == [
        "moniac.viz.explore:1 imports _display from moniac.viz.plot"
    ]
    probe.write_text("from ..analysis._internal import thing\n", encoding="utf-8")
    assert _private_imports(probe, package) == [
        "moniac.viz.explore:1 imports private module moniac.analysis._internal"
    ]


def _facade_functions():
    for path in sorted(PACKAGE.rglob("_facade.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                yield f"{_module_name(path)}.{node.name}", node


def test_facade_methods_do_one_import_and_one_call():
    functions = dict(_facade_functions())
    assert len(functions) > 20
    for name, fn in functions.items():
        body = list(fn.body)
        if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
            body = body[1:]  # the docstring
        assert len(body) == 2, name
        imp, ret = body
        assert isinstance(imp, ast.ImportFrom) and imp.level == 2, name
        assert isinstance(ret, ast.Return) and isinstance(ret.value, ast.Call), name


def _lint_imports():
    exe = shutil.which("lint-imports", path=str(Path(sys.executable).parent))
    if exe is None:
        pytest.skip("import-linter is not installed (pip install 'moniac[dev]')")
    return exe


def _run(exe: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [exe, "--no-cache"],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def test_layers_contract_holds_and_catches_an_outward_import(tmp_path):
    exe = _lint_imports()
    shutil.copytree(
        PACKAGE, tmp_path / "moniac", ignore=shutil.ignore_patterns("__pycache__", "*.md")
    )
    shutil.copy(ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
    kept = _run(exe, tmp_path)
    assert kept.returncode == 0, kept.stdout + kept.stderr

    model = tmp_path / "moniac" / "core" / "model.py"
    model.write_text(
        model.read_text(encoding="utf-8")
        + "\n\ndef _probe():\n    from ..viz import plot\n\n    return plot\n",
        encoding="utf-8",
    )
    broken = _run(exe, tmp_path)
    assert broken.returncode != 0
    assert "moniac.core.model -> moniac.viz" in broken.stdout


# --------------------------------------------------------------------------
# encodings
# --------------------------------------------------------------------------
def _unnamed_encodings(source: str) -> list[str]:
    """Calls in ``source`` that read or write text without naming an encoding, as
    ``line: name``.

    Windows takes the locale's encoding then, not UTF-8. Ruff's PLW1514 finds ``open()``
    but not ``read_text()`` on a path it cannot infer, such as ``ROOT / "x"``.
    """
    found = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        named = any(kw.arg in ("encoding", None) for kw in node.keywords)
        attr, args = node.func.attr, len(node.args)
        text = any(
            kw.arg in ("text", "universal_newlines")
            and not (isinstance(kw.value, ast.Constant) and not kw.value.value)
            for kw in node.keywords
        )
        if (
            (attr == "read_text" and args == 0)
            or (attr == "write_text" and args < 2)
            or (attr in ("run", "check_output", "Popen") and text)
        ) and not named:
            found.append(f"{node.lineno}: {attr}")
    return found


def test_text_files_name_their_encoding():
    files = [p for folder in ("src", "scripts", "tests") for p in (ROOT / folder).rglob("*.py")]
    found = [
        f"{path.relative_to(ROOT).as_posix()}:{hit}"
        for path in sorted(files)
        for hit in _unnamed_encodings(path.read_text(encoding="utf-8"))
    ]
    assert found == []


def test_the_encoding_check_finds_calls():
    source = (
        "p.read_text()\np.write_text(s)\nsubprocess.run(a, text=True)\n"
        "p.read_text('utf-8')\np.write_text(s, encoding='utf-8')\nsubprocess.run(a)\n"
        "subprocess.run(a, text=True, encoding='utf-8')\n"
    )
    assert _unnamed_encodings(source) == ["1: read_text", "2: write_text", "3: run"]


def test_diagram_package_stays_in_small_units():
    """No function of ``viz/sketch`` is longer than 80 lines and no module longer than 600."""
    modules = sorted((PACKAGE / "viz" / "sketch").glob("*.py"))
    assert len(modules) > 8
    long = []
    for path in modules:
        text = path.read_text(encoding="utf-8")
        lines = len(text.splitlines())
        if lines > 600:
            long.append(f"{path.name}: {lines} lines")
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                length = (node.end_lineno or node.lineno) - node.lineno + 1
                if length > 80:
                    long.append(f"{path.name}:{node.lineno} {node.name}: {length} lines")
    assert long == []
