"""Build the documentation: notebook pages, then the English and the Korean site.

    uv run --extra docs python scripts/build_docs.py              # everything, into site/
    uv run --extra docs python scripts/build_docs.py --notebooks  # only the notebook pages
    uv run --extra docs python scripts/build_docs.py --clean      # also drop Zensical's cache

The steps:

1. Every practice notebook in ``examples/<lang>/`` becomes ``docs/<lang>/guides/<name>.md``,
   with its figures in ``docs/<lang>/guides/<name>_files/`` (nbconvert, from the outputs
   saved in the notebook; nothing is run). Cells tagged ``widget`` get a note that they need
   a running Jupyter kernel. These files are generated, so git ignores them.
2. Checks that Zensical does not make: ``docs/en`` and ``docs/ko`` have the same pages (the
   language selector leads to the same file name), every page is in its site's ``nav`` and
   every ``nav`` entry exists.
3. ``zensical build --strict`` for ``mkdocs.yml`` (into ``site/``), then for
   ``mkdocs.ko.yml`` (into ``site/ko/``).
4. ``site/sitemap.xml`` gets the Korean pages too, so the sitemap at the root lists both
   languages; then every page's language links are checked against the built files.

``--notebooks`` stops after step 1, for ``zensical serve -f mkdocs.yml``.
"""

from __future__ import annotations

import argparse
import posixpath
import re
import shutil
import subprocess
import sys
import tomllib
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
LANGS = ("en", "ko")
CONFIGS = {"en": ROOT / "mkdocs.yml", "ko": ROOT / "mkdocs.ko.yml"}
SITE = ROOT / "site"
SITEMAP_NS = "http://www.sitemaps.org/schemas/sitemap/0.9"

# Written into every notebook page, in the page's language.
SOURCE_NOTE = {
    "en": "This page is the notebook [`examples/en/{name}`]({url}) with the outputs saved "
    "in it. To change the code and use the sliders, run the notebook in Jupyter; the "
    "[practice guides](../guides.md) page shows how.",
    "ko": "노트북 [`examples/ko/{name}`]({url})을 저장된 실행 결과와 함께 옮긴 페이지다. "
    "코드를 바꾸거나 슬라이더를 쓰려면 노트북을 주피터에서 실행한다. 실행 방법은 "
    "[실습 가이드](../guides.md)에 있다.",
}
WIDGET_NOTE = {
    "en": '!!! note "Runs in Jupyter"\n\n'
    "    This cell shows sliders or a game. They need a running Jupyter kernel, so the "
    "page has no output for it.",
    "ko": '!!! note "주피터에서 실행"\n\n'
    "    이 셀을 실행하면 슬라이더나 게임이 나타난다. 실행 중인 주피터 커널이 있어야 하므로 "
    "이 페이지에는 결과가 없다.",
}
FIGURE_ALT = {"en": "Output of the cell above", "ko": "위 셀의 실행 결과"}
IMAGE_TYPES = ("image/png", "image/svg+xml", "image/jpeg", "image/gif")


class BuildError(Exception):
    """A check failed; the message says what to fix."""


# 1. Notebook pages ---------------------------------------------------------------------


def repository_url() -> str:
    """Where the notebooks are shown on GitHub, from ``[project.urls]`` in pyproject.toml."""
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    return project["urls"]["Repository"].rstrip("/") + "/blob/main"


def _clean_html(html: str) -> str:
    """pandas tables as plain tables, so the theme styles them like the other tables."""
    html = re.sub(r"<style scoped>.*?</style>\s*", "", html, flags=re.DOTALL)
    return re.sub(r'<table border="1" class="dataframe">', "<table>", html)


def prepare(nb, lang: str, name: str, url: str):
    """The notebook with the source note, the widget notes and plain HTML tables."""
    import nbformat

    cells = []
    for i, cell in enumerate(nb.cells):
        if i == 0 and cell.cell_type == "markdown":
            lines = cell.source.split("\n")
            if lines[0].startswith("# "):  # the note goes right under the title
                note = SOURCE_NOTE[lang].format(name=name, url=url)
                cell.source = "\n".join([lines[0], "", note, *lines[1:]])
        cells.append(cell)
        for output in cell.get("outputs", []):
            data = output.get("data", {})
            if "text/html" in data:
                data["text/html"] = _clean_html(data["text/html"])
        if "widget" in cell.get("metadata", {}).get("tags", []):
            cells.append(nbformat.v4.new_markdown_cell(WIDGET_NOTE[lang]))
    nb.cells = cells
    return nb


def figures_in(nb) -> int:
    """How many figures the outputs of a notebook hold (one per output with an image)."""
    return sum(
        any(kind in output.get("data", {}) for kind in IMAGE_TYPES)
        for cell in nb.cells
        for output in cell.get("outputs", [])
    )


def convert(notebook: Path, target_dir: Path, lang: str, url: str) -> Path:
    """Write one notebook as a Markdown page and its figures; return the page."""
    import nbformat
    from nbconvert import MarkdownExporter

    stem = notebook.stem
    nb = nbformat.read(notebook, as_version=4)
    expected = figures_in(nb)
    nb = prepare(nb, lang, notebook.name, f"{url}/examples/{lang}/{notebook.name}")
    resources = {"output_files_dir": f"{stem}_files", "unique_key": stem}
    body, resources = MarkdownExporter().from_notebook_node(nb, resources=resources)
    images = 0
    for name, data in resources.get("outputs", {}).items():
        path = target_dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        images += 1
    if images != expected:
        raise BuildError(f"{notebook}: {expected} figures in the outputs, {images} written")
    body = re.sub(r"!\[(?:png|svg|jpeg|gif)\]\(", f"![{FIGURE_ALT[lang]}](", body)
    page = target_dir / f"{stem}.md"
    page.write_text(body.rstrip() + "\n", encoding="utf-8")
    return page


def notebook_pages() -> list[Path]:
    """Convert every notebook of both languages; the old generated pages go first."""
    url = repository_url()
    pages = []
    for lang in LANGS:
        target = ROOT / "docs" / lang / "guides"
        shutil.rmtree(target, ignore_errors=True)
        target.mkdir(parents=True)
        for notebook in sorted((ROOT / "examples" / lang).glob("*.ipynb")):
            pages.append(convert(notebook, target, lang, url))
    return pages


# 2. Checks ------------------------------------------------------------------------------


class _ConfigLoader(yaml.SafeLoader):
    """Reads mkdocs.yml without running its Python tags."""


_ConfigLoader.add_multi_constructor("tag:yaml.org,2002:python/", lambda *args: None)
_ConfigLoader.add_constructor("!ENV", lambda loader, node: None)


def load_config(path: Path) -> dict:
    return yaml.load(path.read_text(encoding="utf-8"), Loader=_ConfigLoader)  # noqa: S506


def nav_pages(nav) -> list[str]:
    """The Markdown files a ``nav`` lists, in order (links to other sites are left out)."""
    out: list[str] = []
    for item in nav or []:
        value = next(iter(item.values())) if isinstance(item, dict) else item
        if isinstance(value, list):
            out += nav_pages(value)
        elif isinstance(value, str) and not re.match(r"[a-z]+://", value):
            out.append(value)
    return out


def pages_in(docs_dir: Path) -> set[str]:
    return {p.relative_to(docs_dir).as_posix() for p in docs_dir.rglob("*.md")}


def notebook_page_names(lang: str) -> set[str]:
    """The pages ``notebook_pages`` writes for one language, relative to its docs folder."""
    return {f"guides/{nb.stem}.md" for nb in (ROOT / "examples" / lang).glob("*.ipynb")}


def check_pages(planned: bool = False) -> None:
    """Same pages in both languages, every page in the nav, every nav entry a page.

    With ``planned``, the notebook pages count as written (the tests check the
    configuration this way without converting the notebooks).
    """
    problems = []
    trees = {lang: pages_in(ROOT / "docs" / lang) for lang in LANGS}
    if planned:
        trees = {lang: pages | notebook_page_names(lang) for lang, pages in trees.items()}
    for lang, other in (("en", "ko"), ("ko", "en")):
        for page in sorted(trees[lang] - trees[other]):
            problems.append(f"docs/{lang}/{page} has no docs/{other}/{page}")
    for lang, config_path in CONFIGS.items():
        config = load_config(config_path)
        listed = nav_pages(config.get("nav"))
        for page in listed:
            if page not in trees[lang]:
                problems.append(f"{config_path.name}: nav lists {page}, which does not exist")
        for page in sorted(trees[lang] - set(listed)):
            problems.append(f"{config_path.name}: docs/{lang}/{page} is not in nav")
    if problems:
        raise BuildError("\n".join(problems))


# 3. Builds ------------------------------------------------------------------------------


def build_site(config: Path, clean: bool) -> None:
    command = [sys.executable, "-m", "zensical", "build", "--strict", "-f", str(config)]
    if clean:
        command.append("--clean")
    print("$ zensical build --strict -f " + config.name, flush=True)
    result = subprocess.run(command, cwd=ROOT)
    if result.returncode:
        raise BuildError(f"zensical build failed for {config.name}")


# 4. Sitemap and language links --------------------------------------------------------


def merge_sitemaps(root: Path, *others: Path) -> int:
    """Add the URLs of other sitemaps to the one at ``root``; return how many it lists."""
    ET.register_namespace("", SITEMAP_NS)
    tree = ET.parse(root)
    urlset = tree.getroot()
    seen = {loc.text for loc in urlset.iter(f"{{{SITEMAP_NS}}}loc")}
    for other in others:
        for url in ET.parse(other).getroot().findall(f"{{{SITEMAP_NS}}}url"):
            loc = url.find(f"{{{SITEMAP_NS}}}loc")
            if loc is not None and loc.text not in seen:
                urlset.append(url)
                seen.add(loc.text)
    ET.indent(tree)
    tree.write(root, encoding="UTF-8", xml_declaration=True)
    return len(seen)


LANGUAGE_LINK = re.compile(r'<a href="([^"]*)" hreflang="([\w-]+)" class="md-select__link"')


def language_link_problems(site: Path, roots: dict[str, str]) -> list[str]:
    """Pages whose language links do not lead to the same page in the other language.

    ``roots`` maps a language to its site's folder inside ``site`` ("" for the root).
    """
    problems = []
    checked = 0
    nested = sorted((r for r in roots.values() if r), key=len, reverse=True)
    for page in sorted(site.rglob("index.html")):
        rel = page.relative_to(site).parent.as_posix()
        rel = "" if rel == "." else rel
        own = next((r for r in nested if rel == r or rel.startswith(r + "/")), "")
        path = rel[len(own) :].strip("/")  # the page within its own site
        links = LANGUAGE_LINK.findall(page.read_text(encoding="utf-8"))
        if not links:
            continue
        checked += 1
        for href, lang in links:
            if lang not in roots:
                continue
            target = posixpath.normpath(posixpath.join(rel or ".", href))
            expected = posixpath.normpath(posixpath.join(roots[lang] or ".", path or "."))
            if target != expected or not (site / target / "index.html").exists():
                problems.append(f"{rel or '/'}: the {lang} link leads to {target}/")
    if not checked:
        problems.append("no page has language links (has the theme's selector changed?)")
    return problems


def finish_site() -> None:
    sitemap, korean = SITE / "sitemap.xml", SITE / "ko" / "sitemap.xml"
    if sitemap.exists() and korean.exists():
        count = merge_sitemaps(sitemap, korean)
        print(f"site/sitemap.xml lists {count} pages in both languages")
    else:
        print("no sitemap to merge (site_url is not set)")
    problems = language_link_problems(SITE, {"en": "", "ko": "ko"})
    if problems:
        raise BuildError("language links that miss the page:\n" + "\n".join(problems))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--notebooks", action="store_true", help="only write notebook pages")
    parser.add_argument("--clean", action="store_true", help="drop Zensical's build cache")
    args = parser.parse_args()
    try:
        for page in notebook_pages():
            print(f"wrote {page.relative_to(ROOT)}")
        check_pages()
        if args.notebooks:
            return 0
        shutil.rmtree(SITE, ignore_errors=True)
        build_site(CONFIGS["en"], args.clean)
        build_site(CONFIGS["ko"], args.clean)
        finish_site()
    except BuildError as error:
        print(f"build_docs: {error}", file=sys.stderr)
        return 1
    except ModuleNotFoundError as error:
        print(
            f"build_docs: {error.name} is missing; run "
            "`uv run --extra docs python scripts/build_docs.py`",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
