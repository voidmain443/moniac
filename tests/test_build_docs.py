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
    assert '!!! note "노트북을 실행해야 보인다"' in text
    assert text.index("m.explore()") < text.index("!!! note")
    # the links that run this notebook, under the title and before the text
    lite = f"{build_docs.site_url()}lite/notebooks/index.html?path=ko/09_test.ipynb"
    colab = f"https://colab.research.google.com/github/{build_docs.repository_name()}"
    assert f'href="{lite}">브라우저에서 실행</a>' in text
    assert f'href="{colab}/blob/main/examples/ko/09_test.ipynb">Colab에서 열기</a>' in text
    assert text.index("Colab에서 열기") < text.index("Intro.")


def test_every_notebook_page_links_to_its_own_notebook():
    # "Every Colab link opens the right notebook": the address names the file of the same
    # language and name, on the main branch of the project's repository.
    repository = build_docs.repository_name()
    assert repository.count("/") == 1
    for lang in build_docs.LANGS:
        for notebook in sorted((ROOT / "examples" / lang).glob("*.ipynb")):
            colab = build_docs.colab_url(lang, notebook.name)
            assert colab == (
                f"https://colab.research.google.com/github/{repository}/blob/main/"
                f"examples/{lang}/{notebook.name}"
            )
            lite = build_docs.lite_url(lang, notebook.name)
            assert lite.endswith(f"/lite/notebooks/index.html?path={lang}/{notebook.name}")
            assert lite.startswith(build_docs.site_url())


def test_the_overview_pages_and_readmes_link_every_notebook():
    for lang, files in (
        ("en", ("docs/en/guides.md", "README.md")),
        ("ko", ("docs/ko/guides.md", "README.ko.md")),
    ):
        for name in files:
            text = (ROOT / name).read_text(encoding="utf-8")
            for notebook in sorted((ROOT / "examples" / lang).glob("*.ipynb")):
                assert build_docs.colab_url(lang, notebook.name) in text, (name, notebook.name)
                assert build_docs.lite_url(lang, notebook.name) in text, (name, notebook.name)


def _wheel(path: Path) -> Path:
    """A wheel with one module and a RECORD, as a build backend writes it."""
    import zipfile

    module = b"x = 1\n"
    record = (
        build_docs._record_line("moniac/__init__.py", module) + "\nmoniac-9.dist-info/RECORD,,\n"
    )
    with zipfile.ZipFile(path, "w") as wheel:
        wheel.writestr("moniac/__init__.py", module)
        wheel.writestr("moniac-9.dist-info/RECORD", record)
    return path


def test_fonts_go_into_the_wheel_with_their_record(tmp_path):
    import base64
    import hashlib
    import zipfile

    fonts = tmp_path / "fonts"
    fonts.mkdir()
    (fonts / "Some-Regular.ttf").write_bytes(b"\x00\x01font")
    (fonts / "OFL.txt").write_text("the licence\n", encoding="utf-8")
    wheel = _wheel(tmp_path / "moniac-9-py3-none-any.whl")
    added = build_docs.add_fonts(wheel, fonts)
    assert added == ["moniac/viz/fonts/OFL.txt", "moniac/viz/fonts/Some-Regular.ttf"]
    with zipfile.ZipFile(wheel) as archive:
        assert archive.testzip() is None
        names = archive.namelist()
        assert names[-1] == "moniac-9.dist-info/RECORD" and len(names) == len(set(names)) == 4
        assert archive.read("moniac/viz/fonts/Some-Regular.ttf") == b"\x00\x01font"
        record = archive.read(names[-1]).decode("utf-8").splitlines()
        assert record[-1] == "moniac-9.dist-info/RECORD,,"
        for line in record[:-1]:  # every other file with its hash and size, as pip checks it
            name, digest, size = line.rsplit(",", 2)
            data = archive.read(name)
            expected = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=")
            assert digest == "sha256=" + expected.decode() and int(size) == len(data)
        assert {line.split(",")[0] for line in record} == set(names)


def test_a_font_folder_without_a_font_is_refused(tmp_path):
    (tmp_path / "fonts").mkdir()
    (tmp_path / "fonts" / "OFL.txt").write_text("the licence\n", encoding="utf-8")
    with pytest.raises(build_docs.BuildError, match="no font file"):
        build_docs.add_fonts(_wheel(tmp_path / "moniac-9-py3-none-any.whl"), tmp_path / "fonts")


def test_the_font_of_the_lite_site_comes_with_its_licence():
    from matplotlib.ft2font import FT2Font

    fonts = sorted((build_docs.LITE_SOURCE / "fonts").glob("*.ttf"))
    assert len(fonts) == 1
    assert 0xAC00 in FT2Font(str(fonts[0])).get_charmap()  # it has Hangul
    licence = (build_docs.LITE_SOURCE / "fonts" / "OFL.txt").read_text(encoding="utf-8")
    assert "SIL OPEN FONT LICENSE Version 1.1" in licence
    # the pages that send people to the Lite site name the font and its licence
    assert "SIL Open Font License" in (ROOT / "docs/en/guides.md").read_text(encoding="utf-8")
    assert "SIL\n오픈 폰트 라이선스" in (ROOT / "docs/ko/guides.md").read_text(encoding="utf-8")
    notice = (build_docs.LITE_SOURCE / "README.md").read_text(encoding="utf-8")
    assert "Nanum Gothic" in notice and "나눔고딕" in notice and "NHN Corporation" in notice


def test_lite_contents_keep_the_layout_of_examples(tmp_path):
    import json

    notebooks = build_docs.lite_contents(tmp_path / "contents")
    expected = sorted(
        p.relative_to(ROOT / "examples").as_posix() for p in (ROOT / "examples").glob("*/*.ipynb")
    )
    assert notebooks == expected and len(notebooks) >= 6
    # ../data/ in a notebook leads to the same file as in the repository
    assert (tmp_path / "contents" / "data" / "korea_population.csv").is_file()
    assert (tmp_path / "contents" / "README.md").is_file()
    for name in notebooks:
        notebook = json.loads((tmp_path / "contents" / name).read_text(encoding="utf-8"))
        original = json.loads((ROOT / "examples" / name).read_text(encoding="utf-8"))
        assert len(notebook["cells"]) == len(original["cells"])
        for cell, source in zip(notebook["cells"], original["cells"]):
            assert cell["source"] == "".join(source["source"])


def test_joined_lines_leaves_json_outputs_alone():
    notebook = {
        "cells": [
            {"cell_type": "markdown", "source": ["# Title\n", "text"]},
            {
                "cell_type": "code",
                "source": "1",
                "outputs": [
                    {"output_type": "stream", "name": "stdout", "text": ["a\n", "b\n"]},
                    {
                        "output_type": "display_data",
                        "data": {
                            "text/html": ["<p>\n", "x</p>"],
                            "image/png": "AAAA",
                            "application/json": {"rows": [1, 2]},
                        },
                    },
                ],
            },
        ]
    }
    cells = build_docs.joined_lines(notebook)["cells"]
    assert cells[0]["source"] == "# Title\ntext" and cells[1]["source"] == "1"
    assert cells[1]["outputs"][0]["text"] == "a\nb\n"
    data = cells[1]["outputs"][1]["data"]
    assert data == {
        "text/html": "<p>\nx</p>",
        "image/png": "AAAA",
        "application/json": {"rows": [1, 2]},
    }


def test_repository_url_comes_from_pyproject():
    assert build_docs.repository_url().startswith("https://github.com/")
    assert build_docs.repository_url().endswith("/blob/main")
