"""Build the documentation: notebook pages, then the English and the Korean site.

    uv run --extra docs python scripts/build_docs.py              # everything, into site/
    uv run --extra docs python scripts/build_docs.py --notebooks  # only the notebook pages
    uv run --extra docs python scripts/build_docs.py --clean      # also drop Zensical's cache
    uv run --extra docs python scripts/build_docs.py --no-lite    # without the JupyterLite site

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

5. The JupyterLite site in ``site/lite/``, where the notebooks run in the browser: a wheel
   of moniac built from this repository, with the Korean font of ``lite/fonts/`` put into
   it (a browser kernel has no fonts of its own), and the notebooks of both languages
   with ``examples/data/``. ``jupyter lite build`` writes the site; Pyodide and its
   packages (NumPy, pandas, SciPy, matplotlib) come from a CDN when a notebook starts.

``--notebooks`` stops after step 1, for ``zensical serve -f mkdocs.yml``. ``--no-lite``
leaves out step 5.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import urllib.parse
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
LANGS = ("en", "ko")
CONFIGS = {"en": ROOT / "mkdocs.yml", "ko": ROOT / "mkdocs.ko.yml"}
SITE = ROOT / "site"
SITEMAP_NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
# The JupyterLite site: its folder in site/, its sources, and the address of a notebook in
# it (the Notebook interface, one document to a page; lite/lab/ is JupyterLab).
LITE = "lite"
LITE_SOURCE = ROOT / "lite"
LITE_NOTEBOOK = LITE + "/notebooks/index.html?path={path}"
LITE_APPS = ("lab", "notebooks")
COLAB = "https://colab.research.google.com/github/{repository}/blob/main/examples/{path}"

# Written into every notebook page, in the page's language.
SOURCE_NOTE = {
    "en": "This page is the notebook [`examples/en/{name}`]({url}) with the outputs saved "
    "in it. To change the code and use the sliders, run the notebook; the "
    "[practice guides](../guides.md) page shows the three ways.",
    "ko": "노트북 [`examples/ko/{name}`]({url})을 저장된 실행 결과와 함께 옮긴 페이지다. "
    "코드를 바꾸거나 슬라이더를 쓰려면 노트북을 실행한다. 실행하는 세 가지 방법은 "
    "[실습 가이드](../guides.md)에 있다.",
}
# Under the source note: where the notebook runs with nothing installed. {lite} is its
# address in the JupyterLite site and {colab} the one in Colab.
RUN_NOTE = {
    "en": '<a class="md-button" href="{lite}">Run in the browser</a> '
    '<a class="md-button" href="{colab}">Open in Colab</a>\n\n'
    "Both run the notebook without installing anything. In the browser the first cell "
    "takes about a minute to load Python, and the studio, the data services and the LLM "
    "helpers are not available there.",
    "ko": '<a class="md-button" href="{lite}">브라우저에서 실행</a> '
    '<a class="md-button" href="{colab}">Colab에서 열기</a>\n\n'
    "두 방법 모두 아무것도 설치하지 않고 노트북을 실행한다. 브라우저에서는 첫 셀이 "
    "파이썬을 불러오는 데 1분쯤 걸리고, 스튜디오와 자료 서비스, LLM 기능은 쓸 수 없다.",
}
WIDGET_NOTE = {
    "en": '!!! note "Needs a running notebook"\n\n'
    "    This cell shows sliders or a game. They need a running kernel, so the page has "
    "no output for it; run the notebook in the browser, in Colab or in Jupyter.",
    "ko": '!!! note "노트북을 실행해야 보인다"\n\n'
    "    이 셀을 실행하면 슬라이더나 게임이 나타난다. 실행 중인 커널이 있어야 하므로 이 "
    "페이지에는 결과가 없다. 브라우저나 Colab, 주피터에서 노트북을 실행하면 나타난다.",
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


def repository_name() -> str:
    """``owner/name`` of the repository on GitHub, as Colab's addresses need it."""
    return urllib.parse.urlsplit(repository_url()).path.strip("/").split("/blob/")[0]


def colab_url(lang: str, name: str) -> str:
    """Where Google Colab opens the notebook ``examples/<lang>/<name>`` of the main branch."""
    return COLAB.format(repository=repository_name(), path=f"{lang}/{name}")


def site_url() -> str:
    """The address of the documentation site, from ``site_url`` in mkdocs.yml."""
    return load_config(CONFIGS["en"])["site_url"].rstrip("/") + "/"


def lite_url(lang: str, name: str) -> str:
    """The notebook in the JupyterLite site, which is part of the documentation site."""
    return site_url() + LITE_NOTEBOOK.format(path=f"{lang}/{name}")


def _clean_html(html: str) -> str:
    """pandas tables as plain tables, so the theme styles them like the other tables."""
    html = re.sub(r"<style scoped>.*?</style>\s*", "", html, flags=re.DOTALL)
    return re.sub(r'<table border="1" class="dataframe">', "<table>", html)


def prepare(nb, lang: str, name: str, url: str):
    """The notebook with the source note, the links that run it, the widget notes and
    plain HTML tables."""
    import nbformat

    cells = []
    for i, cell in enumerate(nb.cells):
        if i == 0 and cell.cell_type == "markdown":
            lines = cell.source.split("\n")
            if lines[0].startswith("# "):  # the note goes right under the title
                note = SOURCE_NOTE[lang].format(name=name, url=url)
                run = RUN_NOTE[lang].format(lite=lite_url(lang, name), colab=colab_url(lang, name))
                cell.source = "\n".join([lines[0], "", note, "", run, *lines[1:]])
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


# 5. The JupyterLite site ---------------------------------------------------------------


def build_wheel(out: Path) -> Path:
    """Build the wheel of moniac from this repository into ``out``."""
    print("$ python -m build --wheel", flush=True)
    command = [sys.executable, "-m", "build", "--wheel", "--outdir", str(out), str(ROOT)]
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    wheels = sorted(out.glob("moniac-*.whl"))
    if result.returncode or len(wheels) != 1:
        raise BuildError(f"the wheel was not built:\n{result.stdout}\n{result.stderr}")
    return wheels[0]


def _record_line(name: str, data: bytes) -> str:
    """One line of a wheel's RECORD: the path, its SHA-256 and its size."""
    digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
    return f"{name},sha256={digest},{len(data)}"


def add_fonts(wheel: Path, fonts: Path) -> list[str]:
    """Put the files of ``fonts`` into the wheel as ``moniac/viz/fonts/``; return their names.

    ``moniac.viz.style`` registers the fonts it finds there. The wheel on PyPI stays
    without them: only a browser kernel has no font with Hangul to fall back on. The
    licence file travels with the font.
    """
    added = {
        f"moniac/viz/fonts/{path.name}": path.read_bytes()
        for path in sorted(fonts.iterdir())
        if path.is_file()
    }
    if not any(name.endswith((".ttf", ".otf")) for name in added):
        raise BuildError(f"{fonts} has no font file")
    with zipfile.ZipFile(wheel) as source:
        files = {info.filename: source.read(info) for info in source.infolist()}
    record = next(name for name in files if name.endswith(".dist-info/RECORD"))
    lines = files[record].decode("utf-8").splitlines()
    lines[-1:-1] = [_record_line(name, data) for name, data in added.items()]
    files = {**files, **added, record: ("\n".join(lines) + "\n").encode("utf-8")}
    files[record] = files.pop(record)  # RECORD stays the last entry
    with zipfile.ZipFile(wheel, "w", zipfile.ZIP_DEFLATED) as target:
        for name, data in files.items():
            target.writestr(name, data)
    return sorted(added)


def joined_lines(notebook: dict) -> dict:
    """The notebook with every text as one string.

    A notebook file may keep a text as a list of lines. A Jupyter server joins them when
    it opens the file; JupyterLite 0.9 reads the file as it is and then shows saved HTML
    outputs with commas between the lines and cannot list the headings.
    """

    def joined(value):
        return "".join(value) if isinstance(value, list) else value

    for cell in notebook["cells"]:
        cell["source"] = joined(cell["source"])
        for output in cell.get("outputs", []):
            if "text" in output:
                output["text"] = joined(output["text"])
            data = output.get("data", {})
            for kind, value in data.items():
                if not kind.endswith("json"):
                    data[kind] = joined(value)
    return notebook


def lite_contents(target: Path) -> list[str]:
    """Copy what the Lite site offers as files into ``target``; return the notebooks.

    The layout is the one of ``examples/``: ``en/`` and ``ko/`` with the notebooks and
    ``data/`` beside them, so ``../data/...`` in a notebook leads to the same file.
    """
    notebooks = []
    for lang in LANGS:
        (target / lang).mkdir(parents=True)
        for notebook in sorted((ROOT / "examples" / lang).glob("*.ipynb")):
            text = json.dumps(joined_lines(json.loads(notebook.read_text(encoding="utf-8"))))
            (target / lang / notebook.name).write_text(text, encoding="utf-8")
            notebooks.append(f"{lang}/{notebook.name}")
    shutil.copytree(ROOT / "examples" / "data", target / "data")
    shutil.copy2(LITE_SOURCE / "README.md", target / "README.md")
    return notebooks


def build_lite(output: Path | None = None) -> None:
    """Write the JupyterLite site into ``output`` (``site/lite/``)."""
    output = output or SITE / LITE
    with tempfile.TemporaryDirectory(prefix="moniac-lite-") as temporary:
        work = Path(temporary)
        wheel = build_wheel(work / "wheel")
        fonts = add_fonts(wheel, LITE_SOURCE / "fonts")
        notebooks = lite_contents(work / "contents")
        command = [sys.executable, "-m", "jupyterlite_core", "build"]
        command += ["--lite-dir", str(work / "lite"), "--output-dir", str(output)]
        command += ["--contents", str(work / "contents"), "--piplite-wheels", str(wheel)]
        for app in LITE_APPS:
            command += ["--apps", app]
        command += ["--no-sourcemaps", "--no-unused-shared-packages"]
        print(
            "$ jupyter lite build --output-dir " + output.relative_to(ROOT).as_posix(), flush=True
        )
        (work / "lite").mkdir()
        # Settings of the site; exposeAppInBrowser lets tests/test_lite.py run the cells.
        shutil.copy2(LITE_SOURCE / "jupyter-lite.json", work / "lite" / "jupyter-lite.json")
        result = subprocess.run(
            command, cwd=work / "lite", capture_output=True, text=True, encoding="utf-8"
        )
        if result.returncode:
            raise BuildError(f"jupyter lite build failed:\n{result.stdout}\n{result.stderr}")
    missing = [n for n in notebooks if not (output / "files" / n).is_file()]
    missing += [f"pypi/{wheel.name}"] if not (output / "pypi" / wheel.name).is_file() else []
    missing += [f"{app}/index.html" for app in LITE_APPS if not (output / app).is_dir()]
    if missing:
        raise BuildError("the Lite site lacks " + ", ".join(missing))
    print(
        f"{output.relative_to(ROOT).as_posix()}: {len(notebooks)} notebooks, {wheel.name} "
        f"with {', '.join(Path(name).name for name in fonts)}"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--notebooks", action="store_true", help="only write notebook pages")
    parser.add_argument("--clean", action="store_true", help="drop Zensical's build cache")
    parser.add_argument("--no-lite", action="store_true", help="leave out the JupyterLite site")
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
        if not args.no_lite:
            build_lite()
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
