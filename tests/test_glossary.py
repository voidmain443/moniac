"""The glossary (src/moniac/glossary.yaml), mn.glossary and the scan for synonyms to avoid."""

import json
import re
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

import moniac as mn
from moniac import terms as T

ROOT = Path(__file__).resolve().parents[1]
CHECKOUT = (ROOT / "scripts").is_dir()  # the sdist ships the package and tests only

# Korean text that a reader sees: messages, documents, notebooks and the library models
# (their labels end up in charts). The glossary pages list the synonyms on purpose.
SCANNED = [
    "src/moniac/i18n.py",
    "src/moniac/llm.py",
    "src/moniac/library/models/*.md",
    "src/moniac/patterns/*.py",
    "scripts/catalog_pages.py",
    "scripts/make_catalog.py",
    "docs/ko/**/*.md",
    "examples/ko/*.ipynb",
    "README.ko.md",
]
SKIPPED = {"docs/ko/glossary.md"}
# Generated from the notebooks by scripts/build_docs.py and not committed: the notebooks
# under examples/ko are scanned instead.
SKIPPED_FOLDERS = ("docs/ko/guides/",)

# Quotations and names that keep a synonym on purpose: (file, synonym, text on the line, why).
ALLOWED = [
    ("docs/ko/guides.md", "파동", "모델링 패턴: 지수, 천이, 점근, 제한, 파동", "textbook"),
    ("docs/ko/roadmap.md", "파동", "| 장기 파동 | 자본재 부문의 장기 파동 |", "the long wave"),
    (
        "src/moniac/library/models/solow_growth.md",
        "균제상태",
        "경제학에서는 이 정상 상태를 균제상태라고 부른다.",
        "the name economics gives the steady state, so readers of growth theory know it",
    ),
]


# --------------------------------------------------------------------------
# the glossary file
# --------------------------------------------------------------------------
def test_every_term_has_both_names_and_definitions():
    terms = T.terms()
    assert len(terms) >= 120
    for t in terms:
        assert re.fullmatch(r"[a-z][a-z0-9_]*", t.id), t.id
        assert t.en.strip() and t.ko.strip(), t.id
        assert re.search(r"[가-힣]", t.ko), f"{t.id}: the Korean term has no Hangul"
        for lang in ("en", "ko"):
            text = t.definition(lang)
            assert len(text) > 20 and text.endswith("."), f"{t.id}: {lang} definition"
        assert re.search(r"[가-힣]", t.definition("ko")), t.id
        assert not re.search(r"[가-힣]", t.definition("en")), t.id
        assert t.guide in (None, 1, 2, 3), t.id


def test_ids_names_and_synonyms_are_unique():
    owner: dict[str, str] = {}
    for t in T.terms():
        for name in {T._key(n) for n in (t.id, t.en, t.ko, *t.avoid["en"], *t.avoid["ko"])}:
            assert name not in owner, f"'{name}' belongs to {owner[name]} and {t.id}"
            owner[name] = t.id


def test_related_terms_exist():
    ids = {t.id for t in T.terms()}
    for t in T.terms():
        assert t.related, f"{t.id} has no related terms"
        for r in t.related:
            assert r in ids and r != t.id, f"{t.id}: related term {r!r}"


def test_sections_cover_the_textbook_chapters_1_to_14():
    covered = {c for s in T.sections() for c in s.chapters}
    assert covered == set(range(1, 15))
    listed = [i for s in T.sections() for i in s.terms]
    assert listed == [t.id for t in T.terms()]


def test_synonyms_are_not_standard_terms():
    standard = {t.ko for t in T.terms()}
    for t in T.terms():
        for word in t.avoid["ko"]:
            assert word not in standard, f"{t.id}: {word} is itself a standard term"


# --------------------------------------------------------------------------
# mn.glossary
# --------------------------------------------------------------------------
def test_lookup_by_id_name_or_synonym():
    stock = mn.glossary("stock")
    assert (stock.en, stock.ko) == ("stock", "저량")
    for name in ("Stock", "저량", "level", "레벨", " STOCK "):
        assert mn.glossary(name) is stock
    assert mn.glossary("causal-loop diagram").id == "causal_loop_diagram"
    assert mn.glossary("인과 지도").id == "causal_loop_diagram"
    assert mn.glossary("time_step").ko == "타임스텝"
    assert stock.definition("en").startswith("A quantity")
    assert "쌓이는 양" in stock.definition("ko")
    assert "flow" in stock.related


def test_unknown_term_suggests_close_names():
    with pytest.raises(KeyError, match="stock"):
        mn.glossary("stok")
    mn.set_lang("ko")
    try:
        with pytest.raises(KeyError, match="용어집"):
            mn.glossary("없는 용어")
    finally:
        mn.set_lang("en")


def test_glossary_table():
    table = mn.glossary()
    assert isinstance(table, pd.DataFrame)
    assert list(table.columns) == ["en", "ko", "definition", "related", "guide"]
    assert table.loc["flow", "ko"] == "유량"
    assert table.loc["flow", "definition"].startswith("A rate")
    assert mn.glossary(lang="ko").loc["flow", "definition"].startswith("저량을")


def test_term_display_shows_both_languages():
    term = mn.glossary("reinforcing loop")
    shown = term._repr_markdown_()
    assert "**reinforcing loop** · **강화 루프**" in shown
    assert term.definition("en") in shown and term.definition("ko") in shown
    assert "balancing loop" in shown
    assert str(term) == "reinforcing loop / 강화 루프"
    assert repr(term).startswith("reinforcing loop / 강화 루프\n")


def test_mn_glossary_stays_a_function_after_the_module_is_imported():
    import moniac.terms  # noqa: F401  (binds the submodule on the package)

    assert "glossary" in dir(mn)
    assert mn.glossary("flow").ko == "유량"


def test_the_glossary_ships_with_the_package():
    from importlib import resources

    assert resources.files("moniac").joinpath("glossary.yaml").is_file()


def test_llm_prompt_uses_the_glossary():
    from moniac import llm

    ko = llm.system_prompt("ko")
    assert "- 저량(stock): 레벨, 스톡" in ko
    assert "- 강화 루프(reinforcing loop): " in ko
    en = llm.system_prompt("en")
    assert "- stock: level, state variable" in en
    assert "(level)" not in en


# --------------------------------------------------------------------------
# the pages, the guides and the synonym scan
# --------------------------------------------------------------------------
def _guide_texts(lang: str) -> list[str]:
    texts = []
    for path in sorted((ROOT / "examples" / lang).glob("*.ipynb")):
        cells = json.loads(path.read_text(encoding="utf-8"))["cells"]
        texts.append("\n".join("".join(c["source"]) for c in cells))
    return texts


def _mentions_en(term: str, text: str) -> bool:
    return re.search(r"(?<![\w-])" + re.escape(term) + r"(s|es)?(?!\w)", text, re.I) is not None


@pytest.mark.skipif(not CHECKOUT, reason="needs a repository checkout")
def test_pages_are_up_to_date():
    script = ROOT / "scripts" / "gen_glossary_docs.py"
    result = subprocess.run(
        [sys.executable, str(script), "--check"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.skipif(not CHECKOUT, reason="needs a repository checkout")
def test_guide_numbers_match_the_notebooks():
    """A term's guide uses the term, and no earlier Korean guide does."""
    en, ko = _guide_texts("en"), _guide_texts("ko")
    problems = []
    for t in T.terms():
        used = [i for i in range(len(ko)) if t.ko in ko[i] or _mentions_en(t.en, en[i])]
        in_ko = [i + 1 for i in range(len(ko)) if t.ko in ko[i]]
        if t.guide is None:
            if in_ko:
                problems.append(f"{t.id}: guide is empty, but guide {in_ko[0]} uses '{t.ko}'")
            continue
        if t.guide - 1 not in used:
            problems.append(f"{t.id}: guide {t.guide} uses neither '{t.en}' nor '{t.ko}'")
        if in_ko and in_ko[0] < t.guide:
            problems.append(f"{t.id}: '{t.ko}' appears first in guide {in_ko[0]}")
    assert not problems, "\n".join(problems)


def _scanned_files() -> list[Path]:
    files = []
    for pattern in SCANNED:
        files += sorted(ROOT.glob(pattern))
    return [
        f
        for f in files
        if (rel := f.relative_to(ROOT).as_posix()) not in SKIPPED
        and not rel.startswith(SKIPPED_FOLDERS)
    ]


def find_synonyms(path: Path) -> list[str]:
    """Lines of ``path`` that use a synonym to avoid, with the standard term to use.

    A synonym inside a standard term (모델 in 모델링) is not reported, and of two
    overlapping synonyms only the longer one is (언어 모델, not also 모델).
    """
    standard = sorted({t.ko for t in T.terms()}, key=len, reverse=True)
    avoid = sorted(((w, t) for t in T.terms() for w in t.avoid["ko"]), key=lambda wt: -len(wt[0]))
    rel = path.relative_to(ROOT).as_posix()  # ALLOWED writes / on every platform
    allowed = [(word, text) for file, word, text, _ in ALLOWED if file == rel]
    found = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not re.search(r"[가-힣]", line):
            continue
        taken = [m.span() for s in standard for m in re.finditer(re.escape(s), line)]
        for word, term in avoid:
            for m in re.finditer(re.escape(word), line):
                a, b = m.span()
                if any(x <= a and b <= y for x, y in taken):
                    continue
                if any(word == w and text in line for w, text in allowed):
                    continue
                taken.append((a, b))
                found.append(f"{rel}:{number}: '{word}' -> '{term.ko}' ({term.en})")
    return found


def test_no_synonyms_to_avoid():
    files = _scanned_files()
    assert any(f.name == "i18n.py" for f in files)
    found = [line for f in files for line in find_synonyms(f)]
    assert not found, "synonyms to avoid (see src/moniac/glossary.yaml):\n" + "\n".join(found)


@pytest.mark.skipif(not CHECKOUT, reason="the documentation is not in the sdist")
def test_the_scan_covers_every_korean_page_but_the_generated_guides():
    scanned = {f.relative_to(ROOT).as_posix() for f in _scanned_files()}
    pages = {f.relative_to(ROOT).as_posix() for f in (ROOT / "docs" / "ko").rglob("*.md")}
    expected = {p for p in pages if not p.startswith("docs/ko/guides/")} - SKIPPED
    assert expected <= scanned
    assert {"docs/ko/howto/errors.md", "docs/ko/reference/model.md"} <= scanned
    assert not any(p.startswith("docs/ko/guides/") for p in scanned)


@pytest.mark.skipif(not CHECKOUT, reason="the templates are not in the sdist")
def test_the_pull_request_template_points_to_the_glossary():
    text = (ROOT / ".github" / "pull_request_template.md").read_text(encoding="utf-8")
    assert "src/moniac/glossary.yaml" in text and "docs/ko/glossary.md" in text
    assert "저량, 유량" not in text  # no list of terms kept by hand


def test_the_scan_reports_file_line_and_standard_term(tmp_path, monkeypatch):
    monkeypatch.setattr(sys.modules[__name__], "ROOT", tmp_path)
    page = tmp_path / "page.md"
    page.write_text("모델링 실습\n\n이 모델의 레벨은 바뀌지 않는다.\n", encoding="utf-8")
    assert find_synonyms(page) == [
        "page.md:3: '모델' -> '모형' (model)",
        "page.md:3: '레벨' -> '저량' (stock)",
    ]
