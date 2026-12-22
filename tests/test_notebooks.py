"""The practice notebooks run from top to bottom (set MONIAC_NOTEBOOK_TESTS=1)."""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if not (ROOT / "examples" / "en").is_dir():
    # the sdist ships the package and tests, not the practice notebooks
    pytest.skip("notebook tests need a repository checkout", allow_module_level=True)
NOTEBOOKS = sorted((ROOT / "examples").glob("*/*.ipynb"))


def test_both_languages_have_the_same_guides():
    en = {p.name for p in (ROOT / "examples" / "en").glob("*.ipynb")}
    ko = {p.name for p in (ROOT / "examples" / "ko").glob("*.ipynb")}
    assert en == ko and len(en) >= 3


@pytest.mark.parametrize("path", NOTEBOOKS, ids=lambda p: f"{p.parent.name}/{p.stem}")
def test_first_code_cell_installs_moniac_only_where_it_is_missing(path):
    import json
    import re

    import moniac as mn

    cells = json.loads(path.read_text(encoding="utf-8"))["cells"]
    assert cells[0]["cell_type"] == "markdown"  # the title stays first
    first = next(cell for cell in cells if cell["cell_type"] == "code")
    source = "".join(first["source"])
    assert first["metadata"]["tags"] == ["install"] and first["outputs"] == []
    # every statement after the import sits behind a check for Colab or a browser kernel
    for line in source.splitlines():
        assert line.startswith(("import sys", "#", "if ", "    ")) or not line, line
    for check in re.findall(r"^if (.*):", source, re.MULTILINE):
        assert check in (
            '"google.colab" in sys.modules or sys.platform == "emscripten"',
            '"google.colab" in sys.modules',
        )
    major, minor = mn.__version__.split(".")[:2]
    assert f'    %pip install -q "moniac[jupyter]>={major}.{minor}"' in source.splitlines()
    # Colab opens the notebook alone: what the guide reads from examples/ is downloaded
    reads = set(re.findall(r'read_csv\("\.\./([^"]+)"', json.dumps(cells).replace('\\"', '"')))
    fetched = set(re.findall(r'main/examples/([^"]+)",', source))
    assert reads == fetched
    for name in fetched:
        assert (ROOT / "examples" / name).is_file() and f'"../{name}"' in source
    assert ("fonts-nanum" in source) == (path.parent.name == "ko")


@pytest.mark.notebook
@pytest.mark.parametrize("path", NOTEBOOKS, ids=lambda p: f"{p.parent.name}/{p.stem}")
def test_notebook_runs(path):
    nbformat = pytest.importorskip("nbformat")
    nbclient = pytest.importorskip("nbclient")
    nb = nbformat.read(str(path), as_version=4)
    client = nbclient.NotebookClient(
        nb, timeout=600, kernel_name="python3", resources={"metadata": {"path": str(path.parent)}}
    )
    client.execute()
    for cell in nb.cells:
        for out in cell.get("outputs", []):
            assert out.get("output_type") != "error", out.get("evalue")
            if out.get("output_type") == "stream" and out.get("name") == "stderr":
                assert "Warning" not in out.get("text", ""), out["text"][:300]
