"""scripts/check_links.py: relative links and images resolve, code is not a link."""

import importlib.util
import sys
import urllib.error
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if not (ROOT / "scripts").is_dir():
    # the sdist ships the package and tests, not the documentation and its scripts
    pytest.skip("documentation tests need a repository checkout", allow_module_level=True)

_spec = importlib.util.spec_from_file_location("check_links", ROOT / "scripts" / "check_links.py")
check_links = sys.modules["check_links"] = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check_links)

PAGE = """# Guide

See [the other page](other.md), [its section](other.md#second-part) and
![a picture](img/chart.png "Chart"). Back to [the top](#guide).

<img src="img/chart.png" alt=""> and <a href='other.md'>a tag</a>.

[ref]: other.md

Write links as `[text](missing.md)`, or with two backticks: ``a `](nowhere.md)` b``.

```markdown
[not a link](missing-in-fence.md)
```

~~~~
```
[still in the fence](missing-in-tilde-fence.md)
~~~~

<!-- [commented out](missing-in-comment.md) -->

External: [PyPI](https://pypi.org/project/moniac/), [mail](mailto:someone@example.org),
<https://example.net/page>.
"""

OTHER = """# Other

## Second part

## 저량과 유량

## Errors { #errors }

## The `run()` method

## Notes

## Notes

## `mn.time` { #moniac.time }

## Tight {#a.b}

<a name="n.1" id="i.2"></a>

```markdown
## Not a heading
```
"""


@pytest.fixture
def site(tmp_path):
    (tmp_path / "img").mkdir()
    (tmp_path / "img" / "chart.png").write_bytes(b"")
    (tmp_path / "other.md").write_text(OTHER, encoding="utf-8")
    page = tmp_path / "page.md"
    page.write_text(PAGE, encoding="utf-8")
    return tmp_path, page


def broken(root, path):
    return check_links.check_relative([path], root)[1]


def test_links_images_tags_and_references_are_found(site):
    root, page = site
    targets = [link.target for link in check_links.links(page)]
    assert targets == [
        "other.md",
        "other.md#second-part",
        "img/chart.png",
        "#guide",
        "img/chart.png",
        "other.md",
        "other.md",
        "https://pypi.org/project/moniac/",
        "mailto:someone@example.org",
        "https://example.net/page",
    ]
    assert [link.line for link in check_links.links(page)][:4] == [3, 3, 4, 4]
    assert broken(root, page) == []


def test_code_spans_fences_and_comments_are_not_links(site):
    root, page = site
    found = " ".join(link.target for link in check_links.links(page))
    assert "missing" not in found and "nowhere" not in found


def test_a_broken_link_or_image_is_reported_with_its_line(site):
    root, page = site
    page.write_text(PAGE + "\n[gone](gone.md) and ![gone](img/gone.svg)\n", encoding="utf-8")
    errors = broken(root, page)
    assert len(errors) == 2
    line = PAGE.count("\n") + 2
    assert errors[0] == f"page.md:{line}: gone.md (no such file)"
    assert errors[1].startswith(f"page.md:{line}: img/gone.svg")


@pytest.mark.parametrize(
    ("anchor", "ok"),
    [
        ("second-part", True),
        ("저량과-유량", True),  # GitHub keeps Korean letters in the anchor
        ("errors", True),  # an explicit { #errors }
        ("the-run-method", True),  # code in a heading keeps its text
        ("notes-1", True),  # the second "Notes" on GitHub
        ("notes_1", True),  # ... and on the documentation site
        ("_1", True),  # the site's anchor for the Korean heading, which has no ASCII
        ("moniac.time", True),  # attr_list ids may hold dots, as in the API reference
        ("a.b", True),  # ... and end at "}" without a space
        ("moniac", False),  # not only the part before the dot
        ("n.1", True),  # an HTML name ...
        ("i.2", True),  # ... and an id in the same tag
        ("not-a-heading", False),  # inside a code block
        ("third-part", False),
    ],
)
def test_anchors_must_name_a_heading(site, anchor, ok):
    root, page = site
    page.write_text(f"[x](other.md#{anchor})\n", encoding="utf-8")
    assert (broken(root, page) == []) is ok


def test_an_api_entry_is_an_anchor_with_the_name_it_documents(site):
    root, page = site
    api = "# API\n\n::: pkg.mod.func\n    options:\n      heading: f\n"
    (root / "api.md").write_text(api, encoding="utf-8")
    page.write_text("[a](api.md#pkg.mod.func) [b](api.md#pkg.mod.other)\n", encoding="utf-8")
    errors = broken(root, page)
    assert len(errors) == 1 and "#pkg.mod.other" in errors[0]


def test_absolute_empty_and_outside_targets_fail(site):
    root, page = site
    page.write_text("[a](/other.md) [b]() [c](../../outside.md)\n", encoding="utf-8")
    reasons = [error.split("(", 1)[1] for error in broken(root, page)]
    assert [r.split(":")[0].split(" ")[0] for r in reasons] == ["absolute", "empty", "points"]


def test_one_line_triple_backticks_are_code_not_a_fence(site):
    root, page = site
    page.write_text("Use ```[x](a.md)``` here.\n\n[gone](gone.md)\n", encoding="utf-8")
    assert [link.target for link in check_links.links(page)] == ["gone.md"]


def test_the_spelling_of_a_file_name_must_match_exactly(site):
    root, page = site
    page.write_text("[x](Other.md) ![y](IMG/chart.png)\n", encoding="utf-8")
    assert len(broken(root, page)) == 2  # also on macOS and Windows, which ignore case


def test_the_spelling_is_checked_as_written_not_as_resolved(site, monkeypatch):
    # On Windows Path.resolve() gives the spelling on disk: Other.md becomes other.md
    resolve = Path.resolve

    def as_on_disk(self, strict=False):
        out = Path(resolve(self, strict).anchor)
        for name in resolve(self, strict).parts[1:]:
            names = {p.name.lower(): p.name for p in out.iterdir()} if out.is_dir() else {}
            out = out / names.get(name.lower(), name)
        return out

    monkeypatch.setattr(Path, "resolve", as_on_disk)
    root, page = site
    page.write_text("[x](Other.md) ![y](IMG/chart.png) [z](other.md)\n", encoding="utf-8")
    assert len(broken(root, page)) == 2


def test_targets_with_spaces_parentheses_and_encoding(site):
    root, page = site
    (root / "a file (1).md").write_text("# A\n", encoding="utf-8")
    page.write_text("[x](<a file (1).md>) [y](a%20file%20(1).md#a)\n", encoding="utf-8")
    assert broken(root, page) == []


def test_the_projects_own_site_is_checked_against_the_docs_source(tmp_path, monkeypatch):
    for name, lang, url in [
        ("mkdocs.yml", "en", "https://example.net/proj/"),
        ("mkdocs.ko.yml", "ko", "https://example.net/proj/ko/"),
    ]:
        (tmp_path / name).write_text(f"docs_dir: docs/{lang}\nsite_url: {url}\n", encoding="utf-8")
        (tmp_path / "docs" / lang / "spec").mkdir(parents=True)
        (tmp_path / "docs" / lang / "index.md").write_text("# Home\n", encoding="utf-8")
    en = tmp_path / "docs" / "en"
    (en / "spec" / "index.md").write_text("# Spec\n", encoding="utf-8")
    (en / "spec" / "language.md").write_text(
        "# Language\n\n## Numbers { #nums }\n", encoding="utf-8"
    )
    (en / "chart.png").write_bytes(b"")
    (tmp_path / "examples" / "en").mkdir(parents=True)
    (tmp_path / "examples" / "en" / "01_intro.ipynb").write_text("{}", encoding="utf-8")
    site = "https://example.net/proj/"
    good = ["", "spec/", "spec/language/#nums", "spec/language", "ko/", "guides/01_intro/"]
    good += ["chart.png", "ko"]
    bad = ["spec/missing/", "spec/language/#nowhere", "ko/spec/", "Spec/language/"]
    bad += ["guides/02_more/", "chart.svg"]
    page = tmp_path / "README.md"
    page.write_text("".join(f"[x]({site}{rest})\n" for rest in good + bad), encoding="utf-8")
    errors = broken(tmp_path, page)
    assert [e.split(": ", 1)[1].split(" (")[0] for e in errors] == [site + r for r in bad]
    assert "no such page in the docs source (docs/en/spec/missing.md)" in errors[0]
    assert "no heading #nowhere in docs/en/spec/language.md" in errors[1]
    # nothing on the site is fetched
    monkeypatch.setattr(check_links, "_fetch", lambda url, timeout: pytest.fail(url))
    assert check_links.check_external([page], tmp_path)[0] == 0


def test_lite_and_colab_addresses_must_name_a_notebook(tmp_path):
    (tmp_path / "mkdocs.yml").write_text(
        "docs_dir: docs/en\nsite_url: https://example.net/proj/\n", encoding="utf-8"
    )
    (tmp_path / "pyproject.toml").write_text(
        '[project.urls]\nRepository = "https://github.com/someone/proj"\n', encoding="utf-8"
    )
    for folder in ("docs/en", "examples/ko", "lite"):
        (tmp_path / folder).mkdir(parents=True)
    (tmp_path / "lite" / "jupyter-lite.json").write_text("{}", encoding="utf-8")
    (tmp_path / "examples" / "ko" / "01_intro.ipynb").write_text("{}", encoding="utf-8")
    lite = "https://example.net/proj/lite/"
    colab = "https://colab.research.google.com/github/"
    good = [lite, lite + "lab/index.html", lite + "notebooks/index.html?path=ko/01_intro.ipynb"]
    good += [
        lite + "lab/?path=ko/01_intro.ipynb",
        colab + "someone/proj/blob/main/examples/ko/01_intro.ipynb",
    ]
    good += [colab + "another/project/blob/main/x.ipynb"]  # not this repository: not checked here
    bad = [lite + "notebooks/index.html?path=en/01_intro.ipynb", lite + "retro/index.html"]
    bad += [colab + "someone/proj/blob/main/examples/en/01_intro.ipynb"]
    page = tmp_path / "README.md"
    page.write_text("".join(f"[x]({url})\n" for url in good + bad), encoding="utf-8")
    check_links.sites.cache_clear()
    check_links.repository.cache_clear()
    errors = broken(tmp_path, page)
    assert [e.split(": ", 1)[1].split(" (")[0] for e in errors] == bad
    assert "no such page in the docs source (examples/en/01_intro.ipynb)" in errors[0]
    assert "no such file in the repository (examples/en/01_intro.ipynb)" in errors[2]


def test_external_check_sorts_failures_from_refusals(site, monkeypatch):
    root, page = site
    statuses = {
        "https://ok.example.net/": 200,
        "https://gone.example.net/": 404,
        "https://bots.example.net/": 403,
        "https://down.example.net/": "Name or service not known",
        "https://slow.example.net/": check_links.SLOW,
    }
    page.write_text(
        "".join(f"[x]({url}#part)\n" for url in statuses)
        + "[local](http://localhost:8000/) [y](https://ok.example.net/)\n",
        encoding="utf-8",
    )
    asked = []

    def fetch(url, timeout):
        asked.append(url)
        return statuses[url]

    monkeypatch.setattr(check_links, "_fetch", fetch)
    count, errors, warnings = check_links.check_external([page], root)
    assert count == 5 and sorted(asked) == sorted(statuses)
    assert [e.split(": ", 1)[1] for e in errors] == [
        "https://down.example.net/ (Name or service not known)",
        "https://gone.example.net/ (404)",
    ]
    assert warnings == [
        "page.md:3: https://bots.example.net/ (403)",
        "page.md:5: https://slow.example.net/ (no answer in time)",
    ]


@pytest.mark.parametrize(
    ("failure", "status"),
    [
        (TimeoutError("The read operation timed out"), "no answer in time"),
        (urllib.error.URLError(TimeoutError("timed out")), "no answer in time"),
        (urllib.error.URLError("Name or service not known"), "Name or service not known"),
        (ConnectionResetError("Connection reset by peer"), "Connection reset by peer"),
    ],
)
def test_a_host_that_keeps_silent_is_told_from_one_that_is_not_there(monkeypatch, failure, status):
    methods = []

    def urlopen(request, timeout):
        methods.append(request.get_method())
        raise failure

    monkeypatch.setattr(check_links.urllib.request, "urlopen", urlopen)
    assert check_links._fetch("https://slow.example.net/", 20.0) == status
    assert methods == ["HEAD", "GET"]  # asked twice before giving up


def test_the_repository_has_no_broken_links():
    files = check_links.default_files()
    assert ROOT / "docs" / "LICENSE.md" in files
    assert ROOT / "docs" / "blueprint" / "tasks" / "README.md" in files
    count, errors = check_links.check_relative(files)
    assert count > 100
    assert errors == []


def test_main_exits_1_on_a_broken_link(site, capsys):
    root, page = site
    assert check_links.main([str(page)]) == 1  # page.md lives outside the repository
    assert "points outside the repository" in capsys.readouterr().err
