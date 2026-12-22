"""The published grammar of SD-Markdown (docs/en/spec/sd-markdown.lark) against the
examples of the documentation and against moniac's parser."""

from __future__ import annotations

import random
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
    ("aux y = DELAY CONVEYOR(x, 2, 0, 5) + QUEUE FIFO(x, 3) + ACTIVE INITIAL(x, 1)", True),
    (
        "aux y = LOOKUP AREA(effect, 0, x) + lookup  invert(effect, 1) + GET DATA AT TIME(d, 3)",
        True,
    ),
    ("aux y = LOOKUP FORWARD(effect, x) + LOOKUP BACKWARD(effect, x)", True),
    ("aux y = RANDOM POISSON(0, 9, 2, 0, 1) + Random Exponential(0, 9, 0, 1, 3)", True),
    ("aux y = RANDOM GAMMA(0, 9, 2, 0, 1) + RANDOM BETA(0, 1, 2, 2, 0, 1)", True),
    ("aux y = RANDOM BINOMIAL(0, 9, 0.5, 4, 0, 1) + RANDOM WEIBULL(0, 9, 2, 0, 1)", True),
    ("aux y = RANDOM TRIANGULAR(0, 9, 1, 2, 3)", True),
    ("aux y = VECTOR SELECT(a[r!], b[r!], 0, 0) + VECTOR SELECT(a[r!], b[r!], 0, 3, 1)", True),
    ("aux y[r] = VECTOR SORT ORDER(a, 1) + VECTOR RANK(a[r!], -1)", True),
    ("aux y[r] = ALLOCATE BY PRIORITY(a[r!], b[r!], ELMCOUNT(r), 2, x)", True),
    ("aux y = DELAY CONVEYOR", False),
    ("aux y = QUEUE FIFO + 1", False),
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
    ("aux y = a.b", True),
    ("aux y = plant.line1.buffer(x) + q . r[u]", True),
    ("flow f: a.s -> b . c.s = 1", True),
    ("f: -> a.s = 1", True),
    ("flow f: a.__s -> = 1", False),
    ("flow f: (a).s -> = 1", False),
    ("aux y = (a).b", False),
    ("aux y = a.__class__", False),
    ("aux y = f(x).real", False),
    ("aux y = a.5", False),
    ("aux y = {1: 2}", False),
    ("aux y = [1, 2]", False),
    ("aux y = x[0]", False),
    ("aux x = a[u]", True),
    ('aux x = a[u, "0-14", v!]', True),
    ("aux x = SUM(a[u!,]) + TIME STEP[u]", True),
    ("aux x = a [u]", True),
    ("aux x = a[u!v]", False),
    ("aux x = a[u][v]", False),
    ("aux x = a[]", False),
    ("aux x = a[u + v]", False),
    ("aux x = (a)[u]", False),
    ("aux x = a[*u]", False),
    ('aux x = a["a:b"]', False),
    ("aux x = SUM(a[u!]) !", False),
    ('dim d: a, "b c", c,', True),
    ("차원 지역: 서울, 부산", True),
    ("dim d: 1, 2", False),
    ("dim d:", False),
    ("dim time: a", False),
    ("dim d: if, else", False),
    ("dim = 5", True),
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


# Text that the grammar refuses and moniac's parser read before the maintainer made the
# grammar the reference (17 December 2026). Each is refused with an error that names the
# line, in English and in Korean; the third item is a part of the English message.
REFUSED = [
    ("const c = 0x10", mn.EquationError, "not written in decimal: 0x10"),
    ("aux y = 0b11 + 1", mn.EquationError, "not written in decimal: 0b11"),
    ("aux y = 0o17", mn.EquationError, "not written in decimal: 0o17"),
    ("lookup g = (0x10, 1), (1, 2)", mn.ParseError, "points of this lookup"),
    ("const c = 1__0", mn.EquationError, "not written in decimal: 1__0"),
    ("aux y = 1if x else 2", mn.EquationError, "not written in decimal: 1if"),
    ("aux x [a] = 1 [b]", mn.ParseError, "one unit"),
    ("@sim stop=10 junk", mn.ParseError, "cannot read 'junk'"),
    ("@sim stop=3,dt=1", mn.ParseError, "'3,dt=1' is not a valid value of stop"),
    ("@sim method=fast", mn.ParseError, "'fast' is not an integration method"),
    ("@method fast", mn.ParseError, "'fast' is not an integration method"),
    ("@method", mn.ParseError, "'' is not an integration method"),
    ("@sim stop=inf", mn.ParseError, "'inf' is not a valid value of stop"),
    ("@sim stop=nan", mn.ParseError, "'nan' is not a valid value of stop"),
    ("data d = foo", mn.ParseError, "value of data 'd' must be a number, not 'foo'"),
    ("data d =", mn.ParseError, "value of data 'd' must be a number"),
    ("lookup g = [(a)-(b)],(0, 1), (1, 2)", mn.ParseError, "points of this lookup"),
    ("g = [(a)-(b)],(0, 1), (1, 2)", mn.EquationError, "(lookup points)"),
    ("aux y = x + [(a)-(b)] 1", mn.EquationError, "syntax error"),
    ("aux y = x + [(0, 0)-(1, 1)] 1", mn.EquationError, "syntax error"),
    ("aux y = ((0, 1), (1, 2))", mn.EquationError, "(lookup points)"),
    ("aux y = WITH_LOOKUP(x, (((0, 1), (1, 2))))", mn.EquationError, "(lookup points)"),
    ("aux y = WITH LOOKUP(x, x)", mn.EquationError, "(lookup points)"),
    ("aux y = IF THEN ELSE + 1", mn.EquationError, "(IF THEN ELSE)"),
    ("aux y = 2 ·× x", mn.EquationError, "syntax error"),
]


@pytest.mark.spec("LANG-GRAM-1", "LANG-LEX-4", "LANG-LEX-6", "LANG-DEF-10", "LANG-SET-1")
@pytest.mark.parametrize("line,error,words", REFUSED)
def test_text_the_grammar_refuses(line, error, words):
    assert not accepts(line)
    text = "const x = 1\n" + line
    with pytest.raises(error, match=re.escape(words)) as caught:
        mn.parse(text)
    assert caught.value.line == 2
    assert str(caught.value).startswith("line 2: ")
    mn.set_lang("ko")
    with pytest.raises(error) as caught:
        mn.parse(text)
    assert str(caught.value).startswith("2번째 줄: ")


@pytest.mark.spec("LANG-SET-1", "LANG-SET-2", "LANG-LEX-6")
def test_settings_as_the_grammar_writes_them():
    for line in ("@sim stop = 7 dt= 0.5", "@sim stop=+7 dt=.5", "@SIM Stop=7_0e-1 DT=5e-1"):
        assert accepts(line)
        m = mn.parse(line)
        assert (m.stop, m.dt) == (7, 0.5)
    assert mn.parse("@sim start=−5").start == -5
    assert mn.parse("INITIAL TIME = − 5").start == -5
    assert mn.parse('@sim unit="person year"').time_unit == "person year"
    assert mn.parse("@method RK4").method == "rk4"


@pytest.mark.spec("LANG-DEF-8", "LANG-DEF-9", "LANG-LEX-6")
def test_points_and_data_values_with_signs():
    line = "lookup g = (−1, 2), (+0, - 1), (1_0, 007)"
    assert accepts(line)
    assert mn.parse(line).to_ir().elements[0].points == ((-1, 2), (0, -1), (10, 7))
    for line, value in (("data d = − 5", -5), ("data d = 1_0", 10), ("data d [u] = 2.", 2)):
        assert accepts(line)
        assert mn.parse(line).to_ir().elements[0].data.value == value


# Pieces of lines, put together at random by generated_lines(): valid and invalid
# numbers, expressions, tables of points, units and settings.
NUMBERS = [
    "1",
    "0.5",
    ".5",
    "2.",
    "1e-3",
    "6.02E23",
    "1_000",
    "007",
    "0_7",
    "1__0",
    "0x10",
    "0b11",
    "1e309",
    "1j",
    "1.e5",
    "1e",
    "1.5.2",
    "inf",
    "-1",
    "−1",
    "- 1",
]
PIECES = [
    "x",
    "y",
    "1",
    "007",
    "1_0",
    "1e3",
    ".5",
    "(",
    ")",
    "[",
    "]",
    ",",
    "+",
    "-",
    "−",
    "*",
    "/",
    "//",
    "%",
    "**",
    "^",
    "×",
    "÷",
    "·",
    "<",
    "<=",
    "=",
    "<>",
    "≤",
    " and ",
    " :AND: ",
    ":NOT: ",
    " if ",
    " else ",
    "MAX",
    "IF THEN ELSE",
    "WITH LOOKUP",
    "TIME STEP",
    "time",
    "PI",
    " ",
    "(0, 1)",
    "[0, 1]",
    "[(0,0)-(1,1)]",
    "0x1",
    "1j",
    "a.b",
    "'s'",
    "True",
    "lambda",
    ":",
    ";",
    "&",
    "~",
    "{",
    "}",
]
POINTS = [
    "(0, 1)",
    "(−1, 2)",
    "[0, 1]",
    "( - 1 , + 2 )",
    "(0, x)",
    "(0x1, 1)",
    "(1, 2, 3)",
    "(1e309, 0)",
    "((0, 1))",
]
RANGES = ["", "[(0,0)-(1,1)]", "[(0,0)-(1,1)],", "[(0, 0) - (1, 1)] ,", "[(a)-(b)],"]
SETTINGS = [
    "stop=1",
    "stop = 2",
    "dt=- 1",
    "dt=−1",
    "unit='a b'",
    'unit="x"y',
    "method=RK4",
    "method=rk4,",
    "junk",
    "saveper=.5",
    "x=1",
    "stop=1x",
    "units=",
    "stop==1",
]


def generated_lines(seed: int, n: int) -> list[str]:
    rng = random.Random(seed)

    def table() -> str:
        points = ", ".join(rng.choice(POINTS) for _ in range(rng.randint(0, 3)))
        body = rng.choice(RANGES) + points + rng.choice(["", ",", " ,"])
        left, right = rng.choice([("(", ")"), ("[", "]"), ("", ""), ("((", "))")])
        return left + body + right

    lines = []
    for _ in range(n):
        r = rng.random()
        if r < 0.4:
            body = "".join(rng.choice(PIECES) for _ in range(rng.randint(1, 6)))
            unit = rng.choice(["", " [a]", "[a]", " [a] [b]"])
            line = (
                f"{rng.choice(['aux y', 'const c', 'stock s', 'c', 'flow f: s ->'])} = {body}{unit}"
            )
        elif r < 0.55:
            line = f"aux y = {rng.choice(NUMBERS)} * x"
        elif r < 0.7:
            line = f"aux y = {rng.choice(['WITH_LOOKUP', 'WITH LOOKUP'])}(x, {table()})"
        elif r < 0.85:
            line = f"{rng.choice(['lookup g', 'g', 'data d'])} = {table().strip('()[]')}"
        else:
            settings = (rng.choice(SETTINGS) for _ in range(rng.randint(0, 3)))
            line = f"{rng.choice(['@sim', '@method'])} {' '.join(settings)}"
        lines.append(line)
    return lines


@pytest.mark.spec("LANG-GRAM-1", "LANG-GRAM-2", "LANG-LEX-4")
def test_moniac_accepts_the_lines_the_grammar_accepts():
    lines = generated_lines(17, 1500)
    assert 0.1 < sum(map(accepts, lines)) / len(lines) < 0.9  # both kinds of line
    assert [line for line in lines if accepts(line) != moniac_reads(line)] == []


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


@pytest.mark.spec("LANG-GRAM-1", "LANG-GRAM-2", "LANG-LEX-6")
def test_leading_zeros():
    assert accepts("const c = 007")
    assert accepts("aux y = 007 + 0_7 * 1_0")
    assert mn.parse("const c = 007").to_ir().elements[0].value == 7
    assert mn.parse("aux y = 007 + 0_7 * 1_0").run(stop=1)["y"].tolist() == [77, 77]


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
