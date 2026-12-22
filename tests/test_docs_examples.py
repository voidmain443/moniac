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
    # a copy is checked: the pages of the repository stay as they are, so that a second
    # run of the tests in this folder reads them whole
    docs = tmp_path / "docs"
    for lang in ("en", "ko"):
        for part in ("patterns", "assets/patterns"):
            shutil.copytree(ROOT / "docs" / lang / part, docs / lang / part)
    for name in ("ko/patterns/goal_seeking.md", "en/assets/patterns/goal_seeking_sfd.svg"):
        target = docs / name
        kept = target.read_bytes()
        target.write_bytes(kept + b"\n")
        result = subprocess.run(
            [sys.executable, str(script), "--check", "--docs", str(docs)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        target.write_bytes(kept)
        assert result.returncode == 1
        stale = result.stdout.replace("\\", "/")
        assert f"docs/{name}" in stale and stale.count("docs/") == 1, stale


CATALOG_TEXT = re.compile(r"<text[^>]*>([^<]+)<")
CATALOG_MARK = re.compile(r"[+−±?‖]|[RB]\d+|= .*")


def _catalog_diagrams(lang: str, kind: str) -> list[Path]:
    found = sorted((ROOT / "docs" / lang / "assets" / "patterns").glob(f"*_{kind}.svg"))
    assert len(found) == 19
    return found


def test_a_catalog_cld_shows_the_module_of_its_page_and_fits_the_page():
    for lang in ("en", "ko"):
        for path in _catalog_diagrams(lang, "cld"):
            svg = path.read_text(encoding="utf-8")
            box = re.search(r'viewBox="([^"]+)"', svg)
            assert box is not None, path.name
            width = float(box.group(1).split()[2])
            assert width <= 950, (lang, path.name, width)
    # the beer game has four stages; the page of the structure shows one of them, with
    # what feeds it and what it feeds as single variables
    svg = (ROOT / "docs/en/assets/patterns/stock_management_cld.svg").read_text(encoding="utf-8")
    texts = CATALOG_TEXT.findall(svg)
    assert "retailer.inventory" in texts and "customer demand" in texts
    assert "wholesaler.demand" in texts
    others = [t for t in texts if t.startswith(("wholesaler.", "distributor.", "factory."))]
    assert others == ["wholesaler.demand"]


def test_the_korean_diagrams_of_the_catalog_have_korean_labels():
    # a module drawn as a box keeps its name and the names of its ports
    boxes = {
        "debt_dynamics_sfd.svg": {"gdp", "quantity", "growth"},
        "trend_extrapolation_sfd.svg": {"sales", "quantity", "growth"},
        "stock_management_sfd.svg": {
            "wholesaler", "distributor", "factory", "demand", "orders", "inventory",
        },
    }  # fmt: skip
    for kind in ("cld", "sfd"):
        for path in _catalog_diagrams("ko", kind):
            texts = CATALOG_TEXT.findall(path.read_text(encoding="utf-8"))
            english = {
                t for t in texts if not re.search("[가-힣]", t) and not CATALOG_MARK.fullmatch(t)
            }
            assert english == boxes.get(path.name, set()), path.name
    # the two diagrams of a page use the same words
    cld = (ROOT / "docs/ko/assets/patterns/stock_management_cld.svg").read_text(encoding="utf-8")
    sfd = (ROOT / "docs/ko/assets/patterns/stock_management_sfd.svg").read_text(encoding="utf-8")
    for label in ("retailer.재고", "retailer.공급선", "고객 수요"):
        assert label in CATALOG_TEXT.findall(cld) and label in CATALOG_TEXT.findall(sfd)


def test_the_comments_in_the_code_of_a_korean_catalog_page_are_korean():
    for path in sorted((ROOT / "docs" / "ko" / "patterns").glob("*.md")):
        for code in BLOCK.findall(path.read_text(encoding="utf-8")):
            assert not re.search(r"#\s*[A-Za-z]", code), (path.name, code)
    english = (ROOT / "docs/en/patterns/stock_management.md").read_text(encoding="utf-8")
    korean = (ROOT / "docs/ko/patterns/stock_management.md").read_text(encoding="utf-8")
    strip = re.compile(r"\s*#.*")
    assert [strip.sub("", c) for c in BLOCK.findall(english)] == [
        strip.sub("", c) for c in BLOCK.findall(korean)
    ]


def test_example_model_file():
    import moniac as mn

    m = mn.load(ROOT / "examples" / "household_debt.md")
    assert m.check() == []
    assert set(m.loops().index) == {"R1", "B1"}
    for lang in ("en", "ko"):
        assert all(m.label(name, lang) != name for name in m.elements)
    rates = m.experiment("rate_hike").table()["debt"]
    assert rates["rate_hike"] > rates["baseline"]
