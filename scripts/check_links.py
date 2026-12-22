"""Check that every relative link and image in the documentation resolves.

    python scripts/check_links.py               # relative links and images (offline)
    python scripts/check_links.py --external    # also fetch every http(s) address
    python scripts/check_links.py FILE ...      # only these Markdown files

The default files are everything under docs/ (the blueprint and docs/LICENSE.md
included), README*.md, CONTRIBUTING.md and CHANGELOG.md. A link is a Markdown link or
image, a reference definition, an autolink (``<https://...>``) or an ``href``/``src`` in
an HTML tag. Text inside inline code and fenced code blocks is not a link and is
skipped. A relative target must exist in the repository; when it names a heading of a
Markdown file (``page.md#heading``), the heading must exist too, under GitHub's anchor or
the documentation site's (an explicit ``{ #id }`` counts). Absolute paths
(``/docs/x.md``) fail, because GitHub and the site read them differently.

An address on the project's own documentation site (under the ``site_url`` of
mkdocs.yml or mkdocs.ko.yml) is checked like a relative link, against the page of the
docs source that the site builds it from: ``spec/language/#LANG-LEX-7`` must name
``docs/en/spec/language.md`` (or ``spec/language/index.md``) and a heading in it, and a
practice guide (``guides/<name>/``) the notebook ``examples/<lang>/<name>.ipynb``.
An address in the JupyterLite part of the site (``lite/``) must name one of its
applications (``lite/lab/``, ``lite/notebooks/``), and its ``?path=<lang>/<name>.ipynb``
a notebook in ``examples/``. A Google Colab address that opens a file of this repository
(``colab.research.google.com/github/<owner>/<name>/blob/main/<path>``) must name a file
that exists.

``--external`` runs weekly in CI: addresses that answer 404 or 410, or whose host cannot
be reached, fail; 401, 403 and 429 (sites that turn away scripts) only warn, and so does a
host that is there but does not answer in time, asked twice.
Exit status 1 means at least one link is broken.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_GLOBS = ("docs/**/*.md", "README*.md", "CONTRIBUTING.md", "CHANGELOG.md")
# The documentation sites: each gives its address (site_url) and its source (docs_dir)
SITE_CONFIGS = ("mkdocs.yml", "mkdocs.ko.yml")
# The JupyterLite site, built into site/lite/ by scripts/build_docs.py from lite/ and
# examples/: its folder below the English site and the applications it has
LITE = "lite"
LITE_APPS = ("lab", "notebooks")
COLAB = re.compile(r"https://colab\.research\.google\.com/github/([^/]+/[^/]+)/blob/[^/]+/(.+)")

FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
# a code span: a run of backticks, its text (no blank line inside) and the same run again
CODE_SPAN = re.compile(r"(?<!`)(`+)(?!`)((?:(?!\n[ \t]*\n).)+?)(?<!`)\1(?!`)", re.DOTALL)
COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
# ](target) or ](target "title"); a target may hold balanced parentheses
INLINE = re.compile(
    r"\]\(\s*(<[^>\n]*>|[^()\s]*(?:\([^()\s]*\)[^()\s]*)*)(?:\s+(?:\"[^\"]*\"|'[^']*'))?\s*\)"
)
REFERENCE = re.compile(r"^[ \t]{0,3}\[[^\]\n]+\]:[ \t]*(<[^>\n]*>|\S+)", re.MULTILINE)
AUTOLINK = re.compile(r"<(https?://[^<>\s]+)>")
TAG = re.compile(r"<[a-zA-Z][^<>]*>")
ATTRIBUTE = re.compile(r"\s(?:href|src)\s*=\s*(?:\"([^\"]*)\"|'([^']*)')")
HEADING = re.compile(r"^[ \t]{0,3}(#{1,6})[ \t]+(.*?)[ \t]*#*[ \t]*$", re.MULTILINE)
# { #id } as attr_list reads it: the id runs to a space, "=" or "}" (dots included)
ATTR_LIST_ID = re.compile(r"\{[^{}\n]*?(?<=[{\s:])#([^\s=}]+)[^{}\n]*\}")
HTML_ID = re.compile(r"\s(?:id|name)\s*=\s*(?:\"([^\"]*)\"|'([^']*)')")
SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
LOCAL_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0", "example.com", "example.org"}

# a plain client name: no repository, person or address is sent with the requests
USER_AGENT = "Mozilla/5.0 (compatible; check-links/1.0)"
WARN_CODES = {401, 403, 429}
SLOW = "no answer in time"  # the host took the request and kept silent: some do so to scripts


@dataclass(frozen=True)
class Link:
    path: Path
    line: int
    target: str


def default_files(root: Path = ROOT) -> list[Path]:
    files = {p for pattern in DEFAULT_GLOBS for p in root.glob(pattern) if p.is_file()}
    return sorted(files)


def _blank(match: re.Match) -> str:
    """The matched text as spaces, keeping its line breaks so line numbers stay right."""
    return re.sub(r"[^\n]", " ", match.group(0))


def prose(text: str, code_spans: bool = True) -> str:
    """The text with fenced code blocks and HTML comments blanked out, and code spans too
    unless ``code_spans`` is false."""
    lines = text.split("\n")
    fence: str | None = None
    for i, line in enumerate(lines):
        opener = FENCE.match(line)
        run = opener.group(1) if opener else ""
        rest = line.strip()[len(run) :]
        if fence is None:
            # ```x``` on one line is a code span: a backtick fence has no backtick after it
            if opener and not (run[0] == "`" and "`" in rest):
                fence = run
                lines[i] = ""
        else:
            # a closing fence uses the same character, at least as many times, and nothing else
            if opener and run[0] == fence[0] and len(run) >= len(fence) and not rest.strip():
                fence = None
            lines[i] = ""
    text = COMMENT.sub(_blank, "\n".join(lines))
    return CODE_SPAN.sub(_blank, text) if code_spans else text


def links(path: Path, text: str | None = None) -> Iterator[Link]:
    """Every link and image target in a Markdown file, with its line number."""
    if text is None:
        text = path.read_text(encoding="utf-8")
    body = prose(text)
    found: list[tuple[int, str]] = []
    for match in INLINE.finditer(body):
        found.append((match.start(1), match.group(1)))
    for pattern in (REFERENCE, AUTOLINK):
        found += [(match.start(1), match.group(1)) for match in pattern.finditer(body)]
    for tag in TAG.finditer(body):
        for attr in ATTRIBUTE.finditer(tag.group(0)):
            value = attr.group(1) if attr.group(1) is not None else attr.group(2)
            found.append((tag.start() + attr.start(), value))
    for offset, target in sorted(found):
        target = target.strip()
        if target.startswith("<") and target.endswith(">"):
            target = target[1:-1].strip()
        yield Link(path, body.count("\n", 0, offset) + 1, target)


def _plain_heading(text: str) -> str:
    """Heading text as a renderer shows it: links become their text, markup goes."""
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"<[^>]+>", "", text)
    return text.replace("`", "")


def _github_slug(text: str) -> str:
    text = _plain_heading(text).strip().lower()
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


def _site_slug(text: str) -> str:
    """Python-Markdown's default ``toc`` slug, which the documentation site uses."""
    text = unicodedata.normalize("NFKD", _plain_heading(text))
    text = text.encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^\w\s-]", "", text).strip().lower()
    return re.sub(r"[-\s]+", "-", text)


def _github_numbered(slugs: Iterable[str]) -> set[str]:
    """GitHub's anchors: a repeated heading gets ``-1``, ``-2``, ..."""
    seen: dict[str, int] = {}
    result = set()
    for slug in slugs:
        n = seen.get(slug, 0)
        result.add(slug if n == 0 else f"{slug}-{n}")
        seen[slug] = n + 1
    return result


def _site_numbered(slugs: Iterable[str]) -> set[str]:
    """Python-Markdown's anchors: a repeated or empty one gets ``_1``, ``_2``, ..."""
    ids: set[str] = set()
    for slug in slugs:
        base, n = slug, 0
        while slug in ids or not slug:
            n += 1
            slug = f"{base}_{n}"
        ids.add(slug)
    return ids


API_ENTRY = re.compile(r"^::: ([A-Za-z_][\w.]*)[ \t]*$", re.MULTILINE)


@cache
def anchors(path: Path) -> frozenset[str]:
    """Every anchor a link may name in a Markdown file."""
    text = path.read_text(encoding="utf-8")
    body = prose(text)
    explicit = set(ATTR_LIST_ID.findall(body))
    # an API entry (``::: moniac.name``) is rendered as a heading with that name as its id
    explicit.update(API_ENTRY.findall(body))
    for tag in TAG.finditer(body):
        explicit.update(a or b for a, b in HTML_ID.findall(tag.group(0)))
    headings = []
    for match in HEADING.finditer(prose(text, code_spans=False)):
        heading = match.group(2)
        ids = ATTR_LIST_ID.findall(heading)
        explicit.update(ids)
        headings.append(ATTR_LIST_ID.sub("", heading) if ids else heading)
    github = _github_numbered(_github_slug(h) for h in headings)
    site = _site_numbered(_site_slug(h) for h in headings)
    return frozenset(a for a in explicit | github | site if a)


def _exists(path: Path, root: Path) -> bool:
    """Whether the path exists with exactly this spelling below ``root``, also on file
    systems that ignore case (macOS, Windows), as on the Linux machines that run CI."""
    if not path.exists():
        return False
    folder = root
    for name in path.relative_to(root).parts:
        if name not in {p.name for p in folder.iterdir()}:
            return False
        folder = folder / name
    return True


def is_external(target: str) -> bool:
    return bool(SCHEME.match(target)) or target.startswith("//")


@cache
def sites(root: Path = ROOT) -> tuple[tuple[str, Path], ...]:
    """The project's documentation sites as (address, source folder), the longest address
    first, so that a page of .../ko/ is not taken for one of the English site."""
    found = []
    for name in SITE_CONFIGS:
        config = root / name
        if not config.is_file():
            continue
        text = config.read_text(encoding="utf-8")
        url = re.search(r"^site_url:\s*(\S+)", text, re.MULTILINE)
        docs = re.search(r"^docs_dir:\s*(\S+)", text, re.MULTILINE)
        if url and docs:
            found.append((url.group(1).rstrip("/") + "/", root / docs.group(1)))
    return tuple(sorted(found, key=lambda site: -len(site[0])))


def site_source(url: str, root: Path = ROOT) -> Path | None:
    """The file of the docs source that the site builds the page at ``url`` from, or None
    when ``url`` is not on the project's site. A page the source lacks gives a path that
    does not exist."""
    address = url.split("#", 1)[0].split("?", 1)[0]
    for site, docs in sites(root):
        if not (address + "/").startswith(site):
            continue
        rest = urllib.parse.unquote(address[len(site) :]).strip("/")
        if not rest:
            return docs / "index.md"
        if (rest + "/").startswith(LITE + "/") and (root / LITE).is_dir():
            return lite_source(rest, urllib.parse.urlsplit(url).query, root)
        if Path(rest).suffix:  # a file served as it is: a picture, the grammar
            return docs / rest
        for page in (docs / f"{rest}.md", docs / rest / "index.md"):
            if page.exists():
                return page
        guide = re.fullmatch(r"guides/([^/]+)", rest)
        if guide:  # written from the notebook by scripts/build_docs.py, not committed
            notebook = root / "examples" / docs.name / f"{guide.group(1)}.ipynb"
            if notebook.exists():
                return notebook
        return docs / f"{rest}.md"
    return None


def lite_source(rest: str, query: str, root: Path = ROOT) -> Path:
    """What an address in the JupyterLite site stands for: the notebook of ``examples/``
    that ``?path=`` opens, or the site's settings when it opens none. An application the
    site does not have gives a path that does not exist."""
    parts = rest.split("/")[1:]
    if parts and parts[-1] == "index.html":
        parts.pop()
    if len(parts) > 1 or (parts and parts[0] not in LITE_APPS):
        return root / LITE / "/".join(parts)
    opened = urllib.parse.parse_qs(query).get("path")
    if opened:
        return root / "examples" / opened[0]
    return root / LITE / "jupyter-lite.json"


@cache
def repository(root: Path = ROOT) -> str:
    """``owner/name`` of the project on GitHub, from ``[project.urls]`` in pyproject.toml
    ("" when there is none)."""
    config = root / "pyproject.toml"
    if not config.is_file():
        return ""
    found = re.search(
        r'^Repository\s*=\s*"https://github\.com/([^/"]+/[^/"]+?)/?"',
        config.read_text(encoding="utf-8"),
        re.MULTILINE,
    )
    return found.group(1) if found else ""


def colab_source(url: str, root: Path = ROOT) -> Path | None:
    """The file of this repository that a Google Colab address opens, or None when the
    address is not one of Colab for this repository."""
    found = COLAB.match(url.split("#", 1)[0].split("?", 1)[0])
    if not found or found.group(1) != repository(root):
        return None
    return root / urllib.parse.unquote(found.group(2))


def problem(link: Link, root: Path = ROOT) -> str | None:
    """Why a relative link does not resolve, or None when it does (or is not relative)."""
    target = link.target
    if not target:
        return "empty target"
    if is_external(target):
        page, kind = site_source(target, root), "page in the docs source"
        if page is None:
            page, kind = colab_source(target, root), "file in the repository"
        if page is None:
            return None
        root, page = (Path(os.path.normpath(p.absolute())) for p in (root, page))
        if not page.is_relative_to(root):
            return "points outside the repository"
        if not _exists(page, root):
            return f"no such {kind} ({_shown(page, root)})"
        fragment = urllib.parse.unquote(target.partition("#")[2])
        if fragment and page.suffix == ".md" and fragment not in anchors(page):
            return f"no heading #{fragment} in {_shown(page, root)}"
        return None
    if target.startswith("/"):
        return "absolute path: GitHub and the documentation site read it differently"
    address, _, fragment = target.partition("#")
    address = urllib.parse.unquote(address.split("?", 1)[0])
    fragment = urllib.parse.unquote(fragment)
    # Normalised as written: on Windows resolve() would give the spelling on disk, and
    # _exists could not see a name whose case is wrong
    root = Path(os.path.normpath(root.absolute()))
    file = Path(
        os.path.normpath(link.path.absolute().parent / address if address else link.path.absolute())
    )
    if not file.is_relative_to(root):
        return "points outside the repository"
    if not _exists(file, root):
        return "no such file"
    if fragment and file.suffix.lower() == ".md" and file.is_file():
        if fragment not in anchors(file):
            return f"no heading #{fragment} in {_shown(file, root)}"
    return None


def _shown(path: Path, root: Path) -> str:
    path, root = path.resolve(), root.resolve()
    return path.relative_to(root).as_posix() if path.is_relative_to(root) else str(path)


def check_relative(files: Iterable[Path], root: Path = ROOT) -> tuple[int, list[str]]:
    count, errors = 0, []
    for path in files:
        for link in links(path):
            count += 1
            reason = problem(link, root)
            if reason:
                errors.append(f"{_shown(path, root)}:{link.line}: {link.target} ({reason})")
    return count, errors


def _fetch(url: str, timeout: float) -> int | str:
    """The HTTP status of ``url``, or the reason it could not be reached; ``SLOW`` when
    neither of the two requests was answered within ``timeout`` seconds."""
    last: int | str = "not tried"
    for method in ("HEAD", "GET"):
        req = urllib.request.Request(url, method=method, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
                return resp.status
        except urllib.error.HTTPError as exc:
            last = exc.code
            if exc.code in (404, 410):
                return exc.code
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as exc:
            reason = getattr(exc, "reason", exc)
            last = SLOW if isinstance(reason, TimeoutError) else str(reason)
    return last


def check_external(
    files: Iterable[Path], root: Path = ROOT, timeout: float = 20.0
) -> tuple[int, list[str], list[str]]:
    where: dict[str, str] = {}
    for path in files:
        for link in links(path):
            url = link.target.split("#", 1)[0]
            host = urllib.parse.urlsplit(url).hostname or ""
            if site_source(url, root) is not None:
                continue  # the project's own site: checked against the docs source
            if url.startswith(("http://", "https://")) and host not in LOCAL_HOSTS:
                where.setdefault(url, f"{_shown(path, root)}:{link.line}")
    urls = sorted(where)
    with ThreadPoolExecutor(max_workers=8) as pool:
        statuses = list(pool.map(lambda u: _fetch(u, timeout), urls))
    errors, warnings = [], []
    for url, status in zip(urls, statuses, strict=True):
        line = f"{where[url]}: {url} ({status})"
        if isinstance(status, int) and status < 400:
            continue
        (warnings if status in WARN_CODES or status == SLOW else errors).append(line)
    return len(urls), errors, warnings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("files", nargs="*", type=Path, help="Markdown files (default: the docs)")
    parser.add_argument("--external", action="store_true", help="also fetch http(s) addresses")
    args = parser.parse_args(argv)
    files = [p.resolve() for p in args.files] or default_files()

    count, errors = check_relative(files)
    print(f"{count} links in {len(files)} files: {len(errors)} broken")
    if args.external:
        n, broken, warned = check_external(files)
        print(f"{n} external addresses: {len(broken)} broken, {len(warned)} refused the check")
        errors += broken
        for line in warned:
            print(f"warning: {line}")
    for line in errors:
        print(line, file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
