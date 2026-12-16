"""scripts/build_docs.py: notebook pages, page checks, the sitemap and the language links."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if not (ROOT / "scripts").is_dir():
    # the sdist ships the package and tests, not the documentation and its scripts
    pytest.skip("documentation tests need a repository checkout", allow_module_level=True)

_spec = importlib.util.spec_from_file_location("build_docs", ROOT / "scripts" / "build_docs.py")
build_docs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build_docs)

# A 1×1 PNG, enough for nbconvert to extract a figure.
PIXEL = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJ"
    "RU5ErkJggg=="
)


def test_docs_trees_and_navs_agree():
    # Same pages in docs/en and docs/ko, every page in its nav, every nav entry a page
    # (counting the notebook pages that build_docs.py writes).
    build_docs.check_pages(planned=True)


def test_every_notebook_has_a_page_in_both_navs():
    english = build_docs.notebook_page_names("en")
    assert english and english == build_docs.notebook_page_names("ko")
    for config in build_docs.CONFIGS.values():
        listed = build_docs.nav_pages(build_docs.load_config(config)["nav"])
        assert english <= set(listed), f"{config.name} misses a notebook page"


def test_check_pages_names_what_is_missing(tmp_path, monkeypatch):
    for lang in ("en", "ko"):
        (tmp_path / "docs" / lang).mkdir(parents=True)
        (tmp_path / "docs" / lang / "index.md").write_text("# Home\n", encoding="utf-8")
        (tmp_path / "examples" / lang).mkdir(parents=True)
    (tmp_path / "docs" / "en" / "only.md").write_text("# Only English\n", encoding="utf-8")
    (tmp_path / "mkdocs.yml").write_text("nav:\n  - index.md\n  - gone.md\n", encoding="utf-8")
    (tmp_path / "mkdocs.ko.yml").write_text("nav:\n  - index.md\n", encoding="utf-8")
    monkeypatch.setattr(build_docs, "ROOT", tmp_path)
    monkeypatch.setattr(
        build_docs, "CONFIGS", {"en": tmp_path / "mkdocs.yml", "ko": tmp_path / "mkdocs.ko.yml"}
    )
    with pytest.raises(build_docs.BuildError) as info:
        build_docs.check_pages()
    message = str(info.value)
    assert "docs/en/only.md has no docs/ko/only.md" in message
    assert "nav lists gone.md, which does not exist" in message
    assert "docs/en/only.md is not in nav" in message


def test_nav_pages_reads_nested_sections_and_skips_links():
    nav = [
        {"Home": "index.md"},
        {"Learn": ["intro.md", {"Guides": [{"Overview": "guides.md"}, "guides/01.md"]}]},
        {"Elsewhere": "https://example.org/"},
    ]
    assert build_docs.nav_pages(nav) == ["index.md", "intro.md", "guides.md", "guides/01.md"]


def test_config_loader_ignores_python_tags(tmp_path):
    path = tmp_path / "mkdocs.yml"
    path.write_text(
        "a: !!python/name:pymdownx.superfences.fence_code_format\nb: !ENV [X, 1]\nc: 2\n",
        encoding="utf-8",
    )
    assert build_docs.load_config(path) == {"a": None, "b": None, "c": 2}


def _sitemap(path: Path, *urls: str) -> None:
    body = "".join(f"<url><loc>{u}</loc></url>" for u in urls)
    path.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>',
        encoding="utf-8",
    )


def test_one_sitemap_lists_both_languages(tmp_path):
    root, korean = tmp_path / "sitemap.xml", tmp_path / "ko.xml"
    _sitemap(root, "https://x.org/m/", "https://x.org/m/python/")
    _sitemap(korean, "https://x.org/m/ko/", "https://x.org/m/ko/python/", "https://x.org/m/")
    assert build_docs.merge_sitemaps(root, korean) == 4
    text = root.read_text(encoding="utf-8")
    assert text.count("<loc>") == 4 and "https://x.org/m/ko/python/" in text
    assert "ns0:" not in text and text.startswith("<?xml")


def _page(site: Path, rel: str, en: str, ko: str) -> None:
    folder = site / rel
    folder.mkdir(parents=True, exist_ok=True)
    links = "".join(
        f'<a href="{href}" hreflang="{lang}" class="md-select__link">x</a>'
        for href, lang in ((en, "en"), (ko, "ko"))
    )
    (folder / "index.html").write_text(f"<html>{links}</html>", encoding="utf-8")


def test_language_links_lead_to_the_same_page(tmp_path):
    _page(tmp_path, "", "./", "./ko/")
    _page(tmp_path, "python", "././", "../ko/python/")
    _page(tmp_path, "ko", "../", "./")
    _page(tmp_path, "ko/python", "../../python/", "././")
    roots = {"en": "", "ko": "ko"}
    assert build_docs.language_link_problems(tmp_path, roots) == []
    _page(tmp_path, "python", "././", "../ko/")  # the theme's default: the other home page
    assert build_docs.language_link_problems(tmp_path, roots) == [
        "python: the ko link leads to ko/"
    ]


def test_a_site_without_language_links_is_reported(tmp_path):
    (tmp_path / "index.html").write_text("<html></html>", encoding="utf-8")
    assert build_docs.language_link_problems(tmp_path, {"en": "", "ko": "ko"})


def test_notebook_page_has_figures_tables_and_widget_notes(tmp_path):
    pytest.importorskip("nbconvert")
    nbformat = pytest.importorskip("nbformat")
    nb = nbformat.v4.new_notebook()
    figure = nbformat.v4.new_output("display_data", data={"image/png": PIXEL, "text/plain": "x"})
    table = nbformat.v4.new_output(
        "execute_result",
        data={
            "text/html": "<div>\n<style scoped>\n.dataframe {}\n</style>\n"
            '<table border="1" class="dataframe"><tr><td>1</td></tr></table>\n</div>',
            "text/plain": "1",
        },
        execution_count=2,
    )
    widget = nbformat.v4.new_code_cell("m.explore()")
    widget.metadata["tags"] = ["widget"]
    nb.cells = [
        nbformat.v4.new_markdown_cell("# Guide 9 · Test\n\nIntro."),
        nbformat.v4.new_code_cell("m.run().sd.plot()", outputs=[figure]),
        nbformat.v4.new_code_cell("m.variables()", outputs=[table]),
        widget,
    ]
    notebook = tmp_path / "09_test.ipynb"
    nbformat.write(nb, notebook)
    out = tmp_path / "guides"
    out.mkdir()
    page = build_docs.convert(notebook, out, "ko", "https://github.com/o/r/blob/main")
    text = page.read_text(encoding="utf-8")
    assert text.startswith("# Guide 9 · Test\n\n노트북 [`examples/ko/09_test.ipynb`]")
    assert "https://github.com/o/r/blob/main/examples/ko/09_test.ipynb" in text
    figures = list((out / "09_test_files").iterdir())
    assert len(figures) == 1 and figures[0].suffix == ".png"
    assert f"![위 셀의 실행 결과](09_test_files/{figures[0].name})" in text
    assert "<table>" in text and "dataframe" not in text
    assert '!!! note "주피터에서 실행"' in text
    assert text.index("m.explore()") < text.index("!!! note")


def test_repository_url_comes_from_pyproject():
    assert build_docs.repository_url().startswith("https://github.com/")
    assert build_docs.repository_url().endswith("/blob/main")
