"""The Python examples in the READMEs and the documentation run as written."""

import re
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if not (ROOT / "scripts").is_dir():
    # the sdist ships the package and tests, not the documentation and its scripts
    pytest.skip("documentation tests need a repository checkout", allow_module_level=True)
BLOCK = re.compile(r"^```python\n(.*?)^```", re.DOTALL | re.MULTILINE)

# Blocks that need the network, an API key, a file the reader brings, or PySD.
NEEDS_OUTSIDE = ("mn.data.", "llm.generate", "LLMAgent(", ".widget(", ".to_pysd(")
READER_FILE = re.compile(r"load\(\"[^\"]+\.(md|mdl)\"\)")

# The API reference shows signatures, not runnable code; it is checked by gen_api_docs.py.
# Pages in the sections' folders of docs/en and docs/ko (howto/, explanation/ ...) run
# too, except the generated ones: guides/ (the notebooks, written by build_docs.py) and
# reference/ (the API entry pages).
GENERATED = {"guides", "reference"}
PAGES = [
    "README.md",
    "README.ko.md",
    *sorted(
        p.relative_to(ROOT).as_posix()
        for p in (ROOT / "docs").glob("*/*.md")
        if p.name != "reference.md"
    ),
    *sorted(
        p.relative_to(ROOT).as_posix()
        for lang in ("en", "ko")
        for p in (ROOT / "docs" / lang).glob("*/**/*.md")
        if p.relative_to(ROOT / "docs" / lang).parts[0] not in GENERATED
    ),
]


@pytest.mark.parametrize("name", PAGES)
def test_examples_run(name, tmp_path, monkeypatch):
    path = ROOT / name
    blocks = BLOCK.findall(path.read_text(encoding="utf-8"))
    # examples read the bundled data with paths relative to the repository root
    shutil.copytree(ROOT / "examples" / "data", tmp_path / "examples" / "data")
    monkeypatch.chdir(tmp_path)
    namespace: dict = {}
    for code in blocks:
        if any(marker in code for marker in NEEDS_OUTSIDE):
            continue
        if READER_FILE.search(code) and not any(
            (tmp_path / m.group(0)[6:-2]).exists() for m in READER_FILE.finditer(code)
        ):
            continue
        exec(compile(code, f"{name} example", "exec"), namespace)


def test_library_pages_are_up_to_date():
    import subprocess
    import sys

    script = ROOT / "scripts" / "gen_library_docs.py"
    result = subprocess.run(
        [sys.executable, str(script), "--check"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_api_reference_is_up_to_date():
    import subprocess
    import sys

    script = ROOT / "scripts" / "gen_api_docs.py"
    result = subprocess.run(
        [sys.executable, str(script), "--check"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_gallery_pages_are_up_to_date():
    import subprocess
    import sys

    script = ROOT / "scripts" / "make_gallery.py"
    result = subprocess.run(
        [sys.executable, str(script), "--check"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_structure_catalog_is_up_to_date():
    import subprocess
    import sys

    script = ROOT / "scripts" / "make_catalog.py"
    result = subprocess.run(
        [sys.executable, str(script), "--check"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_structure_catalog_check_fails_on_a_stale_page_and_a_stale_diagram(tmp_path):
    import shutil
    import subprocess
    import sys

    script = ROOT / "scripts" / "make_catalog.py"
    page = ROOT / "docs" / "ko" / "patterns" / "goal_seeking.md"
    diagram = ROOT / "docs" / "en" / "assets" / "patterns" / "goal_seeking_sfd.svg"
    for target in (page, diagram):
        kept = tmp_path / target.name
        shutil.copy(target, kept)
        try:
            target.write_text(target.read_text(encoding="utf-8") + "\n", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(script), "--check"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
        finally:
            shutil.copy(kept, target)
        assert result.returncode == 1
        assert target.relative_to(ROOT).as_posix() in result.stdout.replace("\\", "/")


def test_example_model_file():
    import moniac as mn

    m = mn.load(ROOT / "examples" / "household_debt.md")
    assert m.check() == []
    assert set(m.loops().index) == {"R1", "B1"}
    for lang in ("en", "ko"):
        assert all(m.label(name, lang) != name for name in m.elements)
    rates = m.experiment("rate_hike").table()["debt"]
    assert rates["rate_hike"] > rates["baseline"]
