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
