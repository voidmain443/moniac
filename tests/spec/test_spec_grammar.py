"""The published grammar of SD-Markdown (docs/en/spec/sd-markdown.lark) against the
examples of the documentation and against moniac's parser."""

from __future__ import annotations

import re

import pytest
from spec_docs import (
    GRAMMAR,
    SPEC_EN,
    SPEC_KO,
    Example,
    cld_lines,
    diagram_lines,
    examples,
    grammar,
    logical_lines,
    split_document,
)

import moniac as mn
from moniac.dsl import parser as moniac_parser

EXAMPLES = examples()


def _id(example: Example) -> str:
    return example.where


def accepts(line: str, start: str = "line") -> bool:
    from lark.exceptions import LarkError

    try:
        grammar().parse(line, start=start)
    except LarkError:
        return False
    return True


def moniac_reads(text: str) -> bool:
    try:
        mn.parse(text).to_ir()
    except mn.MoniacError:
        return False
    return True


def test_the_examples_are_found():
    kinds = {e.kind for e in EXAMPLES}
    assert kinds == {"document", "cld"}
    assert len(EXAMPLES) > 30
    assert any(e.where.startswith("README.md") for e in EXAMPLES)
    assert any(e.where.startswith("docs/ko/") for e in EXAMPLES)
    assert any(e.where.startswith("src/moniac/library/") for e in EXAMPLES)


@pytest.mark.spec("LANG-GRAM-1", "LANG-LEX-4", "LANG-CLD-1")
@pytest.mark.parametrize("example", EXAMPLES, ids=_id)
def test_every_example_conforms_to_the_grammar(example):
    failed = []
    if example.kind == "document":
        doc = split_document(example.text)
        for number, line, _ in logical_lines(doc.model):
            if not accepts(line):
                failed.append((number, line))
        for block in doc.cld:
            failed += [(n, line) for n, line in cld_lines(block) if not accepts(line, "cld_line")]
    else:
        failed += [
            (n, line) for n, line in diagram_lines(example.text) if not accepts(line, "cld_line")
        ]
    assert not failed


@pytest.mark.spec("LANG-GRAM-2")
@pytest.mark.parametrize("example", EXAMPLES, ids=_id)
def test_moniac_reads_every_example(example):
    doc = split_document(example.text)
    if example.kind == "cld" or doc.cld:
        assert mn.cld(example.text).links
    if example.kind == "document" and doc.model:
        mn.parse(example.text)


@pytest.mark.spec("LANG-DOC-1", "LANG-DOC-2", "LANG-DOC-3", "LANG-DOC-4", "LANG-DOC-5")
@pytest.mark.parametrize("example", [e for e in EXAMPLES if e.kind == "document"], ids=_id)
def test_documents_split_as_moniac_splits_them(example):
    ours = split_document(example.text)
    front, numbered, cld_blocks, fenced = moniac_parser.split_document(example.text)
    assert ours.front == front
    assert ours.model == numbered
    assert ours.cld == cld_blocks
    assert ours.fenced == fenced


@pytest.mark.spec("LANG-LEX-1", "LANG-LEX-2", "LANG-LEX-3")
@pytest.mark.parametrize("example", [e for e in EXAMPLES if e.kind == "document"], ids=_id)
def test_logical_lines_as_moniac_reads_them(example):
    numbered = split_document(example.text).model
    assert list(logical_lines(numbered)) == list(moniac_parser.logical_lines(numbered))


@pytest.mark.spec("LANG-LEX-2", "LANG-LEX-3")
def test_logical_lines_of_a_sample():
    text = "aux y = MAX(1,  # the first\n  2)\n\nlookup g = (0, 1),\n  (5, 6)\naux z = 1 + \\\n 2"
    numbered = list(enumerate(text.splitlines(), start=1))
    expected = [
        (1, "aux y = MAX(1, 2)", "the first"),
        (4, "lookup g = (0, 1), (5, 6)", None),
        (6, "aux z = 1 + 2", None),
    ]
    assert list(logical_lines(numbered)) == expected
    assert list(moniac_parser.logical_lines(numbered)) == expected


@pytest.mark.spec("LANG-GRAM-1")
def test_the_grammar_is_published_on_both_pages():
    text = GRAMMAR.read_text(encoding="utf-8")
    assert (SPEC_KO / "sd-markdown.lark").read_text(encoding="utf-8") == text
    for page in (SPEC_EN / "language.md", SPEC_KO / "language.md"):
        shown = re.search(r"^````text\n(.*?)^````$", page.read_text("utf-8"), re.M | re.S)
        assert shown and shown.group(1) == text, page


# A line of each kind, and lines the grammar must refuse. moniac agrees with every verdict.
AGREE = [
    ("stock debt [USD] = 100", True),
    ("저량 부채 [원] = 100", True),
    ("debt = INTEG(borrowing - repayment, 100)", True),
    ("stock s = integ(1, 0)", True),
    ("flow borrowing: -> debt [USD/year] = 10", True),
    ("flow repayment: debt -> = debt / 5", True),
    ("유량 상환: 부채 → = 부채 / 5", True),
    ("leak = 1", True),
    ("leak: s -> = s * 0.1", True),
    ("const rate = -0.05", True),
    ("const total = rate * 2 [1/year]", True),
    ("aux y = IF THEN ELSE(time > 5, 1, 0)", True),
    ("aux y = 1 if time > 5 else 0", True),
    ("aux y = a :AND: not b", True),
    ("aux y = DELAY FIXED(x, TIME STEP * 2, 0)", True),
    ("aux y = WITH LOOKUP(time, ([(0, 0) - (10, 10)], (0, 0), (10, 10)))", True),
    ("aux y = WITH_LOOKUP(time, ((3, 7),))", True),
    ("aux y = 2 ^ -x * 3 ÷ 4 − 1", True),
    ("aux y = a <> b", True),
    ("aux y = a ≤ b ≥ c", True),
    ("lookup effect = [(0,0)-(2,2)] (0, 1), (1, 0.5), (2, 0)", True),
    ("lookup effect = [(0,0)-(2,2)],(0, 1), (1, 0.5), (2, 0)", True),
    ("table effect = (0, 1), (1, 0.5),", True),
    ("data price", True),
    ("data price = 3", True),
    ("@sim start=0 stop=10 dt=0.25 method=RK4 saveper=1 time_unit=year", True),
    ('@sim unit="person year"', True),
    ("@method lsoda", True),
    ("@title Debt dynamics", True),
    ("INITIAL TIME = 0", True),
    ("FINAL_TIME = 100 [Month]", True),
    ("SAVEPER = TIME STEP", True),
    ("Stock s = 1", False),
    ("stock time = 1", False),
    ("const PI = 3", False),
    ("const __x = 1", False),
    ("const lambda = 1", False),
    ("aux y = 'a'", False),
    ("aux y = a.b", False),
    ("aux y = {1: 2}", False),
    ("aux y = [1, 2]", False),
    ("aux y = x[0]", False),
    ("aux x = a[u]", False),
    ("aux y = WITH_LOOKUP(time, ((3, 7)))", False),
    ("@sim end=5", False),
    ("@weather sunny", False),
    ("const c [a] [b] = 1", False),
    ("x =", False),
]


@pytest.mark.spec("LANG-GRAM-1", "LANG-GRAM-2", "LANG-DEF-2", "LANG-LEX-5", "LANG-EXPR-8")
@pytest.mark.parametrize("line,valid", AGREE)
def test_grammar_and_moniac_agree(line, valid):
    assert accepts(line) is valid
    assert moniac_reads(line) is valid


# Lines where moniac's parser accepts what the grammar refuses (the table "Where the
# grammar and moniac's parser differ" of docs/en/spec/language.md).
DIFFER = [
    "const c = 0x10",
    "aux y = 0b11 + 1",
    "const c = 1__0",
    "aux x [a] = 1 [b]",
    "@sim stop=10 junk",
    "@sim method=fast",
    "@sim stop=inf",
    "data d = foo",
    "lookup g = [(a)-(b)],(0, 1), (1, 2)",
    "aux y = x + [(a)-(b)] 1",
]


@pytest.mark.spec("LANG-GRAM-1")
@pytest.mark.parametrize("line", DIFFER)
def test_where_moniac_accepts_more_than_the_grammar(line):
    assert not accepts(line)
    assert moniac_reads(line + "\nconst x = 1" if "x" in line.split("=", 1)[-1] else line)


@pytest.mark.spec("LANG-DEF-8", "LANG-GRAM-2")
@pytest.mark.parametrize(
    "line",
    [
        "lookup effect = [(0,0)-(2,2)], (0, 1), (1, 0.5), (2, 0)",
        "lookup effect = [(0,0)-(2,2)] , (0, 1), (1, 0.5), (2, 0)",
        "effect = [(0, 0) - (2, 2)],  (0, 1), (1, 0.5), (2, 0)",
    ],
)
def test_a_range_then_a_comma_and_a_blank(line):
    assert accepts(line)
    assert mn.parse(line).to_ir().elements[0].points == ((0, 1), (1, 0.5), (2, 0))


@pytest.mark.spec("LANG-GRAM-1")
def test_leading_zeros():
    assert accepts("const c = 007")
    assert accepts("aux y = 007 + 1")
    assert moniac_reads("const c = 007")
    assert not moniac_reads("aux y = 007 + 1")


@pytest.mark.spec("LANG-CLD-1", "LANG-CLD-2", "LANG-CLD-3")
@pytest.mark.parametrize(
    "line,valid",
    [
        ("interest rate -> investment (-)", True),
        ("소득 → 소비 (+)", True),
        ("a ---> b : -", True),
        ("a ⟶ b -", True),
        ("a -> b (+/-) delay", True),
        ("a -> b ||", True),
        ("a -> b 지연", True),
        ("a -> b ?", True),
        ("a ->", False),
        ("-> b", False),
        ("a b", False),
    ],
)
def test_diagram_lines(line, valid):
    assert accepts(line, "cld_line") is valid
    if valid:
        assert len(mn.cld(line).links) == 1
    else:
        with pytest.raises(mn.ParseError):
            mn.cld(line)
