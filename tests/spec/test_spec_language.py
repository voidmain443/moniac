"""Rules of docs/en/spec/language.md: documents, lines, definitions, expressions,
settings, front matter and causal loop diagrams."""

from __future__ import annotations

import dataclasses
import math
import re
from pathlib import Path

import pandas as pd
import pytest
import yaml

import moniac as mn
from moniac import ir


def elements(text: str) -> dict[str, ir.Element]:
    return {e.name: e for e in mn.parse(text).to_ir().elements}


def settings(text: str) -> ir.Settings:
    return mn.parse(text).to_ir().settings


def values(text: str, name: str = "y", **run) -> list[float]:
    run.setdefault("stop", 2)
    return mn.parse(text).run(**run)[name].tolist()


# --------------------------------------------------------------------------
# documents
# --------------------------------------------------------------------------


@pytest.mark.spec("LANG-DOC-1")
@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
def test_line_breaks(newline):
    text = newline.join(["const a = 1", "", "const b = 2", "const b = 3"])
    with pytest.raises(mn.ParseError, match=r"lines 3 and 4"):
        mn.parse(text)


@pytest.mark.spec("LANG-DOC-1")
def test_files_are_read_as_utf8(tmp_path):
    path = tmp_path / "부채.md"
    path.write_bytes("저량 부채 [원] = 100\n".encode())
    assert [e.name for e in mn.load(path).to_ir().elements] == ["부채"]


@pytest.mark.spec("LANG-DOC-2")
def test_front_matter():
    assert mn.parse("\n\n---\nid: debt\n---\nconst a = 1").name == "debt"
    assert mn.parse("---\nid: debt\n...\nconst a = 1").name == "debt"
    with pytest.raises(mn.ParseError, match="mapping"):
        mn.parse("---\n- 1\n- 2\n---\nconst a = 1")
    # without a closing line there is no front matter, and "---" is model code
    with pytest.raises(mn.ParseError, match="line 1"):
        mn.parse("---\nid: debt\nconst a = 1")


@pytest.mark.spec("LANG-DOC-3")
def test_fenced_blocks():
    text = "\n".join(
        [
            "Prose.",
            "~~~SD",
            "const a = 1",
            "~~~",
            "    ```sd",
            "    const ignored = 1",
            "    ```",
            "````sd extra words",
            "const b = 2",
            "```",
            "````",
            "```sd",
            "const c = 3",
        ]
    )
    with pytest.raises(mn.ParseError, match="line 10"):
        mn.parse(text)  # "```" is shorter than "````", so it is model code
    text = text.replace("\n```\n````", "\n````")
    assert list(elements(text)) == ["a", "b", "c"]


@pytest.mark.spec("LANG-DOC-3")
def test_a_closing_fence_has_nothing_after_it():
    with pytest.raises(mn.ParseError, match="line 3"):
        mn.parse("```sd\nconst a = 1\n```x\n```")


@pytest.mark.spec("LANG-DOC-4")
def test_model_blocks_and_prose():
    text = "\n".join(
        [
            "# Title, not a comment",
            "```python",
            "x = 1",
            "```",
            "```moniac",
            "const a = 1",
            "```",
            "```cld",
            "a -> b",
            "```",
            "```stockflow",
            "aux y = a",
            "```",
        ]
    )
    assert list(elements(text)) == ["a", "y"]
    assert mn.cld(text).links[0]["source"] == "a"


@pytest.mark.spec("LANG-DOC-5")
def test_documents_without_model_blocks():
    assert list(elements("---\nid: m\n---\nconst a = 1\naux y = a")) == ["a", "y"]
    with pytest.raises(mn.ParseError):
        mn.parse("Prose.\n```python\nx = 1\n```")


@pytest.mark.spec("LANG-DOC-6")
def test_model_names(tmp_path):
    assert mn.parse("const a = 1").name == "model"
    assert mn.parse("const a = 1", name="given").name == "given"
    assert mn.parse("---\nname: named\n---\nconst a = 1").name == "named"
    assert mn.parse("---\nid: first\nname: named\n---\nconst a = 1").name == "first"
    path = tmp_path / "my.model.md"
    path.write_text("const a = 1\n", encoding="utf-8")
    assert mn.load(path).name == "my"
    path.write_text("---\nid: inside\n---\nconst a = 1\n", encoding="utf-8")
    assert mn.load(path).name == "inside"


# --------------------------------------------------------------------------
# lines
# --------------------------------------------------------------------------


@pytest.mark.spec("LANG-LEX-1", "LANG-LEX-3")
def test_comments_and_documentation():
    e = elements("aux y = MAX(1, # the larger\n 2) # of two\n# alone\nconst z = 3 # z")
    assert e["y"].doc == "the larger"
    assert e["z"].doc == "z"
    assert str(e["y"].equation) == "MAX(1, 2)"


@pytest.mark.spec("LANG-LEX-2")
def test_continued_lines():
    e = elements("aux a = 1 + \\\n  2\naux b = MAX(1,\n\n 2)\nlookup c = (0, 1),\n (5, 6)")
    assert str(e["a"].equation) == "1 + 2"
    assert str(e["b"].equation) == "MAX(1, 2)"
    assert e["c"].points == ((0, 1), (5, 6))


@pytest.mark.spec("LANG-LEX-4")
def test_a_line_that_is_nothing_names_its_number():
    with pytest.raises(mn.ParseError, match="line 3") as info:
        mn.parse("const a = 1\n\nthis is not a definition")
    assert info.value.line == 3


@pytest.mark.spec("LANG-LEX-5")
def test_names():
    assert list(elements("const ｘ = 1\naux y = x")) == ["x", "y"]  # NFKC
    assert values("const Debt = 1\nconst debt = 2\naux y = Debt + debt") == [3, 3, 3]
    assert list(elements("const 부채 = 1\nconst pi = 3")) == ["부채", "pi"]
    for bad in ("Time", "DT", "time_step", "Initial_Time", "FINAL_TIME", "saveper", "PI"):
        with pytest.raises(mn.ParseError, match="reserved"):
            mn.parse(f"const {bad} = 1")
    for bad in ("__x", "lambda", "class"):
        with pytest.raises(mn.ParseError):
            mn.parse(f"const {bad} = 1")


@pytest.mark.spec("LANG-LEX-6")
def test_numbers():
    e = elements("a = 3\nb = 0.25\nc = .5\nd = 2.\ne = 1e-3\nf = 6.02E23\ng = 1_000")
    assert [x.value for x in e.values()] == [3, 0.25, 0.5, 2.0, 1e-3, 6.02e23, 1000]
    assert all(x.kind == "const" for x in e.values())
    assert elements("a = 0.1")["a"].value == float.fromhex("0x1.999999999999ap-4")


@pytest.mark.spec("LANG-LEX-7", "LANG-DEF-3")
def test_infinity_and_nan():
    e = elements("const big = 1e309\nconst small = -1e309\ncap = INF\nfloor = −INF\nc = +INF")
    assert [x.value for x in e.values()] == [math.inf, -math.inf, math.inf, -math.inf, math.inf]
    assert all(x.kind == "const" for x in e.values())
    m = mn.Model("inf", stop=1)
    m.const("c", math.inf)
    m.const("d", -math.inf)
    m.aux("y", "-c")
    assert "const c = INF\nconst d = -INF\n" in m.to_text()
    with pytest.warns(mn.SimulationWarning, match="infinity"):
        assert mn.parse(m.to_text()).run()["y"].tolist() == [-math.inf, -math.inf]
    with pytest.raises(mn.ModelError, match="NaN"):
        mn.Model("nan").const("c", math.nan)


@pytest.mark.spec("LANG-LEX-7", "LANG-EXPR-6", "LANG-DEF-6")
def test_inf_in_equations():
    m = mn.parse(
        "const rate = 2\nconst twice = 2 * INF\naux top = MIN(INF, rate)\n"
        "aux bottom = MAX(-INF, rate)\naux far = rate - INF"
    )
    with pytest.warns(mn.SimulationWarning, match="infinity"):
        row = m.run(stop=1).iloc[0]
    assert (row["top"], row["bottom"], row["far"]) == (2, 2, -math.inf)
    assert m.params["twice"] == math.inf
    assert "_INF" in m.source() and "1e309" not in m.source()
    assert m.to_ir().elements[2].equation == ir.Call("MIN", (ir.Name("INF"), ir.Name("rate")))


@pytest.mark.spec("LANG-LEX-5", "LANG-LEX-7")
def test_inf_is_reserved_as_written():
    with pytest.raises(mn.ParseError, match="reserved"):
        mn.parse("aux INF = 1")
    with pytest.raises(mn.ModelError, match="reserved"):
        mn.Model("m").aux("INF", 1)
    # only INF: inf and Inf are names like any other
    assert mn.parse("aux inf = 3\naux Inf = inf").run(stop=1)["Inf"].tolist() == [3, 3]


@pytest.mark.spec("LANG-LEX-7")
def test_python_infinity_is_written_inf():
    m = mn.Model("m", stop=1)
    cap = m.const("cap", math.inf)
    assert str(mn.random_normal(0, 1, seed=3)) == "RANDOM_NORMAL(-INF, INF, 0, 1, 3)"
    assert str(cap * -math.inf) == "cap * -INF"
    m.set(cap="−INF")
    assert m.params == {"cap": -math.inf}


@pytest.mark.spec("LANG-LEX-7")
def test_infinity_where_only_a_number_may_stand():
    m = mn.parse("lookup g = (0, 1e309), (1, -1e309)\ndata d = 1e309")
    assert m.to_ir().elements[0].points == ((0, math.inf), (1, -math.inf))
    assert "(0, 1e309), (1, -1e309)" in m.to_text() and "data d = 1e309" in m.to_text()
    for line in ("lookup g = (0, INF), (1, 2)", "data d = INF", "@sim stop=INF"):
        with pytest.raises(mn.ParseError):
            mn.parse(line)


# --------------------------------------------------------------------------
# definitions
# --------------------------------------------------------------------------


@pytest.mark.spec("LANG-DEF-1")
def test_names_are_unique_and_keep_their_order():
    assert list(elements("aux z = a\nconst a = 1\nstock m = a")) == ["z", "a", "m"]
    with pytest.raises(mn.ParseError, match=r"'a' is defined twice \(lines 1 and 3\)"):
        mn.parse("const a = 1\n\naux a = 2")


@pytest.mark.spec("LANG-DEF-2")
@pytest.mark.parametrize(
    "words,kind,rhs",
    [
        (("stock", "저량"), "stock", "1"),
        (("flow", "유량"), "flow", "1"),
        (("aux", "보조", "보조변수"), "aux", "1"),
        (("const", "constant", "상수"), "const", "1"),
        (("lookup", "table", "표"), "lookup", "(0, 1), (1, 2)"),
        (("data", "자료"), "data", "1"),
    ],
)
def test_keywords(words, kind, rhs):
    for word in words:
        assert elements(f"{word} x = {rhs}")["x"].kind == kind
    with pytest.raises(mn.ParseError):
        mn.parse(f"{words[0].upper()} x = {rhs}")


@pytest.mark.spec("LANG-DEF-2")
def test_keywords_of_both_languages_in_one_model():
    e = elements("저량 부채 = 100\nflow 상환: 부채 -> = 부채 * rate\n상수 rate = 0.1")
    assert [x.kind for x in e.values()] == ["stock", "flow", "const"]


@pytest.mark.spec("LANG-DEF-3")
def test_kinds_without_a_keyword():
    e = elements(
        "s = INTEG(1, 0)\nf: s -> = 1\nc = 5\nn = -5\np = +5\nm = - 5\ng = (0, 1), (1, 2)\na = c * 2"
    )
    kinds = {name: x.kind for name, x in e.items()}
    assert kinds == {
        "s": "stock",
        "f": "flow",
        "c": "const",
        "n": "const",
        "p": "const",
        "m": "aux",
        "g": "lookup",
        "a": "aux",
    }
    assert e["n"].value == -5


@pytest.mark.spec("LANG-DEF-4")
def test_stocks():
    text = (
        "stock s = 10\nflow i: -> s = 3\nflow o: s -> = 1\nstock t = INTEG(2, 1)\nu = INTEG(0.5, 0)"
    )
    df = mn.parse(text).run(stop=2)
    assert df["s"].tolist() == [10, 12, 14]
    assert df["t"].tolist() == [1, 3, 5]
    assert df["u"].tolist() == [0, 0.5, 1]
    with pytest.raises(mn.ModelError, match="both INTEG"):
        mn.parse("stock s = INTEG(1, 0)\nflow f: -> s = 1").run(stop=1)


@pytest.mark.spec("LANG-DEF-5")
def test_flows():
    e = elements("stock a = 1\nstock b = 0\nflow f: a → b = 1\nflow g: -> = 2\nflow h = 3")
    assert (e["f"].source, e["f"].target) == ("a", "b")
    assert (e["g"].source, e["g"].target) == (None, None)
    assert e["h"].kind == "flow"
    for bad in ("aux a = 1\nflow f: a -> = 1", "flow f: -> nowhere = 1"):
        with pytest.raises(mn.ModelError, match="not a stock"):
            mn.parse(bad).run(stop=1)


@pytest.mark.spec("LANG-DEF-6")
def test_constants():
    e = elements("const a = 2\nconst b = a * 3 + dt + PI * 0")
    assert e["a"].value == 2 and e["b"].equation is not None
    assert values("const a = 2\nconst b = a * INITIAL_TIME + FINAL_TIME + SAVEPER\naux y = b") == [
        3,
        3,
        3,
    ]
    assert values("const b = MAX(EXP(0), 2)\naux y = b") == [2, 2, 2]
    for bad in ("const b = time", "aux x = 1\nconst b = x", "stock s = 1\nconst b = s"):
        with pytest.raises(mn.ModelError):
            mn.parse(bad + "\naux y = b").run(stop=1)


@pytest.mark.spec("LANG-DEF-6", "FN-CALL-3")
def test_a_constant_computed_with_a_lookup():
    text = "lookup g = (0, 1), (5, 6)\nconst c = g(2)\nconst d = c * g(10)\naux y = c + d"
    assert values(text) == [21, 21, 21]
    assert mn.parse(text).params == {"c": 3, "d": 18}
    changed = mn.parse(text).run(stop=1, params={"g": [(0, 10), (5, 60)]})
    assert changed["y"].tolist() == [1830, 1830]


@pytest.mark.spec("LANG-DEF-7")
def test_auxiliaries():
    assert values("stock s = 1\nflow f: -> s = 1\naux y = s * 2") == [2, 4, 6]


@pytest.mark.spec("LANG-DEF-8")
def test_lookups():
    e = elements("lookup g = [(0,0)-(10,10)] (0, 1), (5, 6)\nlookup one = (3, 7),")
    assert e["g"].points == ((0, 1), (5, 6))
    assert e["one"].points == ((3, 7),)
    assert values("lookup g = (0, 1), (5, 6)\naux y = g(time)") == [1, 2, 3]
    with pytest.raises(mn.ModelError, match="must be called"):
        mn.parse("lookup g = (0, 1), (5, 6)\naux y = g").run(stop=1)


@pytest.mark.spec("LANG-DEF-9")
def test_data_variables():
    assert values("data d = 3\naux y = d * 2") == [6, 6, 6]
    assert values("data d\naux y = d", data={"d": pd.Series([1.0, 5.0], index=[0, 2])}) == [1, 3, 5]
    with pytest.raises(mn.SimulationError, match="no series"):
        mn.parse("data d\naux y = d").run(stop=1)


@pytest.mark.spec("LANG-DEF-10")
def test_units_of_definitions():
    e = elements(
        "stock s [people] = 1\nflow f: -> s [people/year] = 1\naux a = 1 [USD]\n"
        "const c [1/year] = 0.1\ndata d [widgets]\nlookup g [dmnl] = (0, 1), (1, 2)"
    )
    units = {name: x.unit for name, x in e.items()}
    assert units == {
        "s": "people",
        "f": "people/year",
        "a": "USD",
        "c": "1/year",
        "d": "widgets",
        "g": "dmnl",
    }


# --------------------------------------------------------------------------
# expressions
# --------------------------------------------------------------------------


@pytest.mark.spec("LANG-EXPR-1")
@pytest.mark.parametrize(
    "expr,value",
    [
        ("-2**2", -4),
        ("2**-1", 0.5),
        ("2**3**2", 512),
        ("10 - 4 - 3", 3),
        ("2 * 3 + 4", 10),
        ("1 + 2 * 3", 7),
        ("7 // 2 * 2", 6),
        ("(1 + 2) * 3", 9),
        ("not 1 == 2", 1),
        ("1 or 0 and 0", 1),
        ("5 if 0 else 6 if 1 else 7", 6),
        ("1 + 2 if 0 else 3 + 4", 7),
        ("2 < 3 == 1", 0),
    ],
)
def test_operators(expr, value):
    assert values(f"aux y = {expr}", stop=1)[0] == value


@pytest.mark.spec("LANG-EXPR-2")
@pytest.mark.parametrize(
    "written,plain",
    [
        ("a ^ 2", "a ** 2"),
        ("a × 2", "a * 2"),
        ("a · 2", "a * 2"),
        ("a ÷ 2", "a / 2"),
        ("a − 2", "a - 2"),
        ("a = 2", "a == 2"),
        ("a <> 2", "a != 2"),
        ("a ≠ 2", "a != 2"),
        ("a ≤ 2", "a <= 2"),
        ("a ≥ 2", "a >= 2"),
        ("a :AND: 1", "a and 1"),
        ("a :or: 0", "a or 0"),
        ("1 and :NOT: a", "1 and not a"),
    ],
)
def test_other_spellings(written, plain):
    assert (
        elements(f"aux y = {written}")["y"].equation == elements(f"aux y = {plain}")["y"].equation
    )


@pytest.mark.spec("LANG-EXPR-2")
@pytest.mark.parametrize("equation,value", [(":NOT: a", 1), (":not: a :OR: a", 1), (":NOT: 1", 0)])
def test_an_equation_that_starts_with_not(equation, value):
    assert values(f"const a = 0\naux y = {equation}")[0] == value


@pytest.mark.spec("LANG-EXPR-3")
def test_chained_comparisons():
    assert values("aux y = 1 < 2 <= 2")[0] == 1
    assert values("aux y = 1 < 3 < 2")[0] == 0
    eq = elements("aux y = a < b <= c")["y"].equation
    assert isinstance(eq, ir.Compare) and eq.ops == ("<", "<=")


@pytest.mark.spec("LANG-EXPR-4")
def test_calls():
    assert values("aux y = MAX(1, 2, 3)")[0] == 3
    # "=" inside an expression compares, so an argument cannot have a name
    assert values("const x = 1\naux y = MAX(x = 1, 0.5)")[0] == 1


@pytest.mark.spec("LANG-EXPR-5")
def test_tables_of_points():
    assert values("aux y = WITH_LOOKUP(time, ((0, 0), (2, 4)))") == [0, 2, 4]
    assert values("aux y = WITH_LOOKUP(time, [(0, 0), (2, 4)])") == [0, 2, 4]
    assert values("aux y = WITH_LOOKUP(time, [[0, 0], [2, 4]])") == [0, 2, 4]
    assert values("aux y = WITH LOOKUP(time, ([(0,0)-(2,4)], (0, 0), (2, 4)))") == [0, 2, 4]
    assert values("aux y = WITH_LOOKUP(time, ((3, 7),))") == [7, 7, 7]
    with pytest.raises(mn.EquationError):
        mn.parse("aux y = WITH_LOOKUP(time, ((3, 7)))").run(stop=1)
    with pytest.raises(mn.EquationError):
        mn.parse("aux y = ((0, 0), (2, 4))").run(stop=1)


@pytest.mark.spec("LANG-EXPR-6")
def test_reserved_names():
    df = mn.parse(
        "aux a = time\naux b = dt + Time_Step + TIME STEP\naux c = initial_time + INITIAL TIME\n"
        "aux d = final_time + FINAL TIME + SAVEPER\naux e = PI"
    ).run(start=1, stop=2, dt=0.5, saveper=0.5)
    assert df["a"].tolist() == [1, 1.5, 2]
    assert df["b"].tolist() == [1.5] * 3
    assert df["c"].tolist() == [2] * 3
    assert df["d"].tolist() == [4.5] * 3
    assert df["e"].iloc[0] == pytest.approx(3.141592653589793, rel=0, abs=0)


@pytest.mark.spec("LANG-EXPR-7")
def test_function_names():
    names = [
        ("IF THEN ELSE(1, 2, 3)", "IF_THEN_ELSE(1, 2, 3)"),
        ("if then else(1, 2, 3)", "IF_THEN_ELSE(1, 2, 3)"),
        ("Max(1, 2)", "MAX(1, 2)"),
        ("random uniform(0, 1)", "RANDOM_UNIFORM(0, 1)"),
        ("Pulse Train(1, 1, 2, 9)", "PULSE_TRAIN(1, 1, 2, 9)"),
        ("SAMPLE IF TRUE(time > 1, time, 0)", "SAMPLE_IF_TRUE(time > 1, time, 0)"),
        ("DELAY FIXED(time, 1, 0)", "DELAY_FIXED(time, 1, 0)"),
        ("RANDOM NORMAL(0, 1, 0, 1)", "RANDOM_NORMAL(0, 1, 0, 1)"),
        ("PINK NOISE(0, 1, 1)", "PINK_NOISE(0, 1, 1)"),
        ("WITH LOOKUP(time, ((0, 0), (2, 4)))", "WITH_LOOKUP(time, ((0, 0), (2, 4)))"),
    ]
    for written, plain in names:
        assert values(f"aux y = {written}", rng=1) == values(f"aux y = {plain}", rng=1), written


NAMES_WITH_BLANKS = [
    "DELAY CONVEYOR(x, 2, 1, 5)",
    "QUEUE FIFO(x, 0.5, 2)",
    "ACTIVE INITIAL(x, 7)",
    "LOOKUP FORWARD(tab, x / 2)",
    "LOOKUP BACKWARD(tab, x / 2)",
    "LOOKUP INVERT(tab, x)",
    "LOOKUP AREA(tab, 0, x)",
    "GET DATA AT TIME(series, 2 - x)",
    "RANDOM EXPONENTIAL(0, 9, 0, 1)",
    "RANDOM POISSON(0, 9, 2, 0, 1)",
    "RANDOM GAMMA(0, 9, 2, 0, 1)",
    "RANDOM BETA(0, 1, 2, 2, 0, 1)",
    "RANDOM BINOMIAL(0, 9, 0.5, 4, 0, 1)",
    "RANDOM WEIBULL(0, 9, 2, 0, 1)",
    "RANDOM TRIANGULAR(0, 9, 1, 2, 3)",
    "VECTOR SELECT(v[r!] > 1, v[r!], 0, 0)",
    "VECTOR SORT ORDER(v, 1)",
    "VECTOR RANK(v[r!], x - 1)",
    "ALLOCATE BY PRIORITY(v, v, 1, x)",
]


@pytest.mark.spec("LANG-EXPR-7")
@pytest.mark.parametrize("written", NAMES_WITH_BLANKS)
def test_function_names_with_blanks(written):
    name = written.split("(")[0]
    context = (
        "dim r: a, b, c\nconst v[r] = 3, 1, 2\nlookup tab = (0, 0), (1, 2), (3, 3)\n"
        "data series = 4\naux x = time + 1\n"
    )
    along = name.startswith(("VECTOR SORT", "VECTOR RANK", "ALLOCATE"))  # they keep a dimension
    line = "aux k[r] = {}\naux y = SUM(k[r!] * v[r!])" if along else "aux y = {}"
    forms = (
        written,
        written.replace(name, name.replace(" ", "_")),
        written.replace(name, name.lower()),
    )
    got = [values(context + line.format(form), rng=1) for form in forms]
    assert got[0] == got[1] == got[2], written
    model = mn.parse(context + line.format(written))
    assert str(model.to_ir()["k" if along else "y"].equation).startswith(name.replace(" ", "_"))


@pytest.mark.spec("LANG-EXPR-8")
@pytest.mark.parametrize(
    "expr",
    [
        "'text'",
        "(x).real",
        "x.__class__",
        "ABS(x).real",
        "x[0]",
        "(lambda: 1)()",
        "[i for i in (1, 2)]",
        "{1: 2}",
        "x := 1",
    ],
)
def test_nothing_else_is_an_expression(expr):
    with pytest.raises(mn.MoniacError):
        mn.parse(f"const x = 1\naux y = {expr}").to_ir()


# --------------------------------------------------------------------------
# settings
# --------------------------------------------------------------------------


@pytest.mark.spec("LANG-SET-1")
def test_directives():
    s = settings('@sim start=1 STOP=9 dt=0.5 saveper=2 integration=RK4 units="person year"')
    assert (s.start, s.stop, s.dt, s.saveper, s.method, s.time_unit) == (
        1,
        9,
        0.5,
        2,
        "rk4",
        "person year",
    )
    assert settings("@time method=rk2 unit=day").method == "rk2"
    assert settings("@settings time_unit=week").time_unit == "week"
    assert settings("@METHOD lsoda").method == "lsoda"
    assert mn.parse("@title Debt dynamics\nconst a = 1").title == "Debt dynamics"
    for bad in ("@weather sunny", "@sim end=5"):
        with pytest.raises(mn.ParseError):
            mn.parse(bad)


@pytest.mark.spec("LANG-SET-2")
def test_control_lines():
    s = settings("INITIAL TIME = 2\nfinal_time = 9 [Month]\nTIME STEP = 0.5\nSAVEPER = TIME STEP")
    assert (s.start, s.stop, s.dt, s.saveper, s.time_unit) == (2, 9, 0.5, 0.5, "Month")
    assert settings("SAVEPER = DT").saveper == 1
    assert settings("@sim unit=year\nFINAL TIME = 10 [Month]").time_unit == "year"


@pytest.mark.spec("LANG-SET-3")
def test_settings_in_order():
    s = settings("const a = 1")
    assert (s.start, s.stop, s.dt, s.saveper, s.method, s.time_unit) == (
        0,
        100,
        1,
        None,
        "euler",
        None,
    )
    doc = "---\ntime: {stop: 5, dt: 0.5}\n---\n```sd\n@sim stop=7\nFINAL TIME = 9\n```"
    assert (settings(doc).stop, settings(doc).dt) == (9, 0.5)
    assert settings("FINAL TIME = 9\n@sim stop=7").stop == 7
    df = mn.parse("@sim stop=7\nstock s = 0\nflow f: -> s = 1").run(stop=3)
    assert df.index[-1] == 3


@pytest.mark.spec("LANG-SET-4")
@pytest.mark.parametrize(
    "method", ["euler", "rk2", "rk4", "rk45", "rk23", "dop853", "radau", "bdf", "lsoda", "RK4"]
)
def test_integration_methods(method):
    df = mn.parse(f"@sim method={method} stop=1\nstock s = 1\nflow f: -> s = 1").run()
    assert df["s"].iloc[-1] == pytest.approx(2)


@pytest.mark.spec("LANG-SET-4")
def test_an_unknown_method():
    with pytest.raises(mn.SimulationError, match="unknown method"):
        mn.parse("stock s = 1").run(method="fast", stop=1)


# --------------------------------------------------------------------------
# front matter
# --------------------------------------------------------------------------


FRONT = """---
id: debt
title: {en: Debt, ko: 부채}
description: A loan paid back over time.
time: {start: 1, stop: 9, dt: 0.5, saveper: 1, unit: year, method: rk4}
labels: {en: {debt: Debt owed}, ko: {debt: 갚을 빚}}
references: ["Sterman (2000)"]
domain: finance
pattern: [decay]
owner: someone
---
```sd
stock debt = 100
flow repay: debt -> = debt * share
const share = 0.1
```
"""


@pytest.mark.spec("LANG-FM-1")
def test_front_matter_keys():
    m = mn.parse(FRONT)
    s = m.to_ir().settings
    assert (s.start, s.stop, s.dt, s.saveper, s.time_unit, s.method) == (
        1,
        9,
        0.5,
        1,
        "year",
        "rk4",
    )
    assert m.name == "debt" and m.title == "Debt"
    assert m.meta["references"] == ["Sterman (2000)"]
    assert m.meta["owner"] == "someone"  # kept, without a meaning
    assert m.label("debt") == "Debt owed"
    mn.set_lang("ko")
    assert m.title == "부채" and m.label("debt") == "갚을 빚"
    top = "---\nstop: 5\nmethod: rk2\ntime_unit: day\nsaveper: 2\n---\n```sd\nconst a = 1\n```"
    s = settings(top)
    assert (s.stop, s.method, s.time_unit, s.saveper) == (5, "rk2", "day", 2)
    assert settings("---\nstop: 5\ntime: {stop: 8}\n---\n```sd\nconst a = 1\n```").stop == 8


@pytest.mark.spec("LANG-FM-2")
def test_time_must_be_a_mapping():
    with pytest.raises(mn.ParseError, match="mapping"):
        mn.parse("---\ntime: 5\n---\n```sd\nconst a = 1\n```")


@pytest.mark.spec("LANG-FM-3")
def test_thought_experiments():
    doc = FRONT.replace(
        "owner: someone\n",
        'experiments:\n  - id: faster\n    question: {en: "Faster?", ko: "더 빨리?"}\n'
        "    params: {share: 0.2}\n    baseline: {share: 0.05}\n    run: {stop: 3}\n"
        "    watch: [debt]\n",
    )
    res = mn.parse(doc).experiment()
    assert res.question == "Faster?"
    assert res.watch == ["debt"]
    assert list(res) == ["baseline", "faster"]
    assert res["baseline"].index[-1] == res["faster"].index[-1] == 3
    assert res["faster"]["debt"].iloc[-1] < res["baseline"]["debt"].iloc[-1]


@pytest.mark.spec("LANG-FM-4")
def test_decision_games():
    doc = FRONT.replace(
        "owner: someone\n",
        "game: {decision: share, observe: [debt], period: 1, horizon: 3, score: debt}\n",
    )
    game = mn.DecisionGame.from_model(mn.parse(doc))
    assert game.decision == "share" and game.observe == ["debt"] and game.minimize is True
    while not game.done:
        game.decide(0.5)
    # from time 1 to the horizon 3 the debt decays at 0.5 per year (rk4, dt 0.5)
    assert game.time == 3
    assert game.score == pytest.approx(100 * math.exp(-1), rel=1e-3)


# --------------------------------------------------------------------------
# causal loop diagrams
# --------------------------------------------------------------------------


@pytest.mark.spec("LANG-CLD-1")
def test_diagram_lines():
    d = mn.cld("# a comment\ninterest rate -> investment (-)\n\n소득 → 소비\nA ---> B\nC ⟶ D")
    assert [(x["source"], x["target"]) for x in d.links] == [
        ("interest rate", "investment"),
        ("소득", "소비"),
        ("A", "B"),
        ("C", "D"),
    ]
    with pytest.raises(mn.ParseError, match="line 2"):
        mn.cld("a -> b\nno arrow here")
    with pytest.raises(mn.ParseError):
        mn.cld("```sd\nconst a = 1\n```")


@pytest.mark.spec("LANG-CLD-2", "LANG-CLD-3")
@pytest.mark.parametrize(
    "line,polarity,delayed",
    [
        ("a -> b", "+", False),
        ("a -> b (-)", "-", False),
        ("a -> b (−)", "-", False),
        ("a -> b : -", "-", False),
        ("a -> b -", "-", False),
        ("a -> b ?", "?", False),
        ("a -> b (+/-)", "±", False),
        ("a -> b ±", "±", False),
        ("a -> b (pushes up +)", "+", False),
        ("a -> b (-, delay)", "-", True),
        ("a -> b (+) ||", "+", True),
        ("a -> b - 지연", "-", True),
        ("a -> b (Delay)", "+", True),
    ],
)
def test_polarity_and_delay(line, polarity, delayed):
    link = mn.cld(line).links[0]
    assert (link["source"], link["target"]) == ("a", "b")
    assert (link["polarity"], link["delayed"]) == (polarity, delayed)


# --------------------------------------------------------------------------
# limits
# --------------------------------------------------------------------------


@pytest.mark.spec("LANG-LIMIT-1")
def test_what_sd_markdown_cannot_write():
    from moniac.core.passes import wiring

    # a link that the stock named is written as an end of the flow: the same wiring
    # and the same results, whichever side named it
    m = mn.Model("limits", stop=2)
    m.stock("s", 1, inflows=["f"], outflows=["out"])
    m.stock("r", 5, inflows=["out"])
    m.flow("f", 1, label="inflow")
    m.flow("out", "s / 4")
    m.aux("y", "s + r")
    text = m.to_markdown()
    assert "flow f: -> s = 1" in text and "flow out: s -> r = s / 4" in text
    again = mn.parse(text)
    assert wiring(again.to_ir()) == wiring(m.to_ir())
    assert again.run().equals(m.run())
    assert mn.parse(m.to_text()).run().equals(m.run())
    back = {e.name: e for e in again.to_ir().elements}
    assert back["s"].inflows == () and back["f"].target == "s"

    # what is only shown is left out, and so are the values of a data variable
    m.data("d", pd.Series([1.0, 2.0], index=[0, 2]))
    m.aux("z", "s + d")
    full = m.to_ir()
    both = {"en": "sum", "ko": "합"}
    full = dataclasses.replace(
        full,
        elements=tuple(
            dataclasses.replace(e, doc=both) if e.name == "y" else e for e in full.elements
        ),
    )
    assert ir.Model.from_json(full.to_json()) == full  # the IR keeps everything
    shown = mn.parse(mn.from_ir(full).to_text())
    back = {e.name: e for e in shown.to_ir().elements}
    assert back["f"].label is None
    assert back["y"].doc == "sum"
    assert back["d"].data is None
    with pytest.raises(mn.MoniacError, match="'d'"):  # no values: an error at the run
        shown.run()


@pytest.mark.spec("LANG-LIMIT-1")
def test_what_changes_the_numbers_is_never_left_out(tmp_path):
    def two_stocks():
        m = mn.Model("two", stop=2)
        m.flow("out", 1)
        m.stock("a", 25, outflows=["out"])
        m.stock("b", 10, outflows=["out"])
        return m

    def extended():
        m = mn.Model("extended", stop=2)
        m.lookup("g", [(0, 0), (1, 1)], extrapolate=True)
        m.aux("y", "g(time)")
        return m

    def shared():
        m = mn.Model("shared", stop=2)
        m.dim("all", ["a", "b", "c"])
        m.dim("part", ["a", "b"])
        m.aux("z", {"a": "1", "b": "2"}, dims="part")
        return m

    for build, named in ((two_stocks, "'out'"), (extended, "'g'"), (shared, "'z'")):
        m = build()
        for write in (m.to_markdown, m.to_text, lambda m=m: m.save(tmp_path / "model.md")):
            with pytest.raises(mn.ModelError, match=named) as caught:
                write()
            assert ".json" in str(caught.value)  # how to save the model
        assert not (tmp_path / "model.md").exists()
        m.save(tmp_path / "model.json")  # the IR's JSON keeps everything
        assert mn.load(tmp_path / "model.json").run().equals(m.run())


# --------------------------------------------------------------------------
# front matter: experiments, the game and positions
# --------------------------------------------------------------------------

_WORLD = """dim r: north, south
stock people[r] = 100
flow births[r]: -> people = people * rate * MAX(0, limit) / limit
const rate = 0.02
const limit[r] = 10, 20
aux total = SUM(people[r!])
@sim stop=5
"""


def _with(front: str) -> str:
    return f"---\n{front}\n---\n```sd\n{_WORLD}```\n"


@pytest.mark.spec("LANG-FM-3")
def test_what_a_thought_experiment_may_hold():
    m = mn.parse(
        _with(
            "experiments:\n"
            "  - id: 2030\n    params: {'limit[south]': 40, rate: 1e-1}\n"
            "    run: {stop: 3, method: RK4, seed: 7}\n    watch: [people, 'births[north]', total]\n"
            "    owner: someone\n"
            '  - id: 2030-01-01\n    question: {en: "Why?", ko: "왜?"}\n'
        )
    )
    first, second = m.experiments
    assert (first["id"], second["id"]) == ("2030", "2030-01-01")
    assert first["params"] == {"limit[south]": 40, "rate": 0.1}  # YAML reads 1e-1 as text
    assert first["run"] == {"stop": 3, "method": "rk4", "seed": 7} and first["owner"] == "someone"
    res = m.experiment("2030")
    assert res["2030"].index[-1] == 3 and res["2030"].attrs["rng"] == 7
    assert list(res.table().columns) == [
        "people[north]",
        "people[south]",
        "births[north]",
        "total",
    ]
    assert mn.parse(m.to_markdown()).experiments == m.experiments
    assert mn.parse(_with("experiments: []")).experiments == []


@pytest.mark.spec("LANG-FM-3")
@pytest.mark.parametrize(
    ("value", "message"),
    [
        ("5", "line 2: front matter: 'experiments' must be a list, not '5'"),
        ("abc", "line 2: front matter: 'experiments' must be a list, not 'abc'"),
        ("[5]", "line 2: thought experiment 1: a thought experiment is a mapping"),
        ("[{params: {rate: 1}}]", "thought experiment 1: 'id' must be text"),
        ("[{id: true}]", "'id' must be text, not 'True'"),
        ("[{id: a, question: 5}]", "'a': 'question' must be text, not '5'"),
        ("[{id: a, params: {rate: abc}}]", "'a': 'rate' must be a finite number, not 'abc'"),
        ("[{id: a, params: {rate: .inf}}]", "'rate' must be a finite number"),
        ("[{id: a, params: {rate: true}}]", "'rate' must be a finite number"),
        ("[{id: a, params: {rate: 1" + "0" * 400 + "}}]", "'rate' must be a finite number"),
        ("[{id: a, params: [rate]}]", "'params' must be a mapping"),
        ("[{id: a, params: {rat: 1}}]", "'rat' is not a constant, a lookup or a data variable"),
        ("[{id: a, baseline: {people: 1}}]", "'people' is not a constant, a lookup or"),
        ("[{id: a, params: {'limit[east]': 1}}]", "east"),
        ("[{id: a, params: {'rate[north]': 1}}]", "is not a constant, a lookup or"),
        ("[{id: a, params: {rate: [1, 2]}}]", "'rate' must be a finite number, not '[1, 2]'"),
        ("[{id: a, watch: [nope]}]", "'nope' is not a variable that a run records"),
        ("[{id: a, watch: [rate]}]", "'rate' is not a variable that a run records"),
        ("[{id: a, watch: people}]", "'watch' must be a list"),
        ("[{id: a, watch: ['people[east]']}]", "write it as people[north]"),
        ("[{id: a, run: {replicates: 3}}]", "'replicates' is not one of its settings: start"),
        ("[{id: a, run: {method: guess}}]", "there is no integration method 'guess'"),
        ("[{id: a, run: {seed: 1.5}}]", "'seed' must be a whole number"),
        ("[{id: a, run: {rng: 1.5}}]", "'rng' must be a whole number"),
        ("[{id: a, run: {seed: 1, rng: 2}}]", "'seed' and 'rng' mean the same and differ: 1 and 2"),
        ("[{id: a, run: {rate: 1}}]", "write it under 'baseline' and under 'params'"),
        ("[{id: a, run: {'limit[south]': 1}}]", "write it under 'baseline' and under 'params'"),
        ("[{id: a, run: {data: {rate: 1}}}]", "'rate' is not a data variable of the model"),
        ("[{id: a, run: {data: 5}}]", "'data' must be a mapping"),
        ("[{id: baseline, params: {rate: 2}}]", "the id 'baseline' is the name of the baseline"),
        ("[{id: 1}, {id: b}, {id: '1'}]", "two thought experiments have the id '1'"),
    ],
)
def test_another_thought_experiment_is_an_error_that_names_it(value, message):
    with pytest.raises(mn.ParseError) as caught:
        mn.parse(_with(f"experiments: {value}"))
    assert message in str(caught.value) and len(str(caught.value)) < 400
    assert caught.value.line == 2
    # a model that a program builds is checked when its experiments are asked for
    m = mn.parse(_with("owner: someone"))
    m.meta["experiments"] = {"rate": 1}
    for use in (lambda: m.experiments, m.explore, m.experiment, lambda: m.studio(port=0)):
        with pytest.raises(mn.ParseError, match="must be a list"):
            use()


_TABLE = """```sd
stock water = 10
const rate = 5
lookup effect = (0, 0), (1, 1)
data inflow_data
flow fill: -> water = inflow_data
flow drain: water -> = water / rate * effect(water / 10)
@sim stop=4 dt=1
```
"""


def _table(experiment: str) -> str:
    return f"---\nexperiments:\n  - {{id: e, {experiment}}}\n---\n{_TABLE}"


@pytest.mark.spec("LANG-FM-3")
@pytest.mark.parametrize(
    ("experiment", "changes"),
    [
        ("params: {effect: [[0, 0], [1, 3]]}", {"effect": [(0, 0), (1, 3)]}),
        ("params: {effect: [[1, '3e0'], [0, 0]]}", {"effect": [(0, 0), (1, 3)]}),
        ("params: {effect: [[0, 2]]}", {"effect": [(0, 2)]}),
        ("params: {inflow_data: 1}", {"inflow_data": 1}),
        ("params: {rate: 2}, run: {rng: 3}", {"rate": 2}),
        ("params: {rate: 2}, run: {seed: 3, rng: 3}", {"rate": 2}),
    ],
)
def test_an_experiment_changes_what_a_run_takes(experiment, changes):
    """Version 0.2.0 ran these: a lookup, a data variable and ``rng``."""
    for m in (mn.parse(_table(experiment)), mn.parse(mn.parse(_table(experiment)).to_markdown())):
        got = m.experiment("e", data={"inflow_data": 0.5})
        rng = 3 if "rng" in experiment else 0
        assert got["e"].equals(m.run(changes, data={"inflow_data": 0.5}, rng=rng))
        assert got["e"].attrs["rng"] == rng
        assert not got["e"].equals(got["baseline"])


@pytest.mark.spec("LANG-FM-3")
def test_an_experiment_changes_the_baseline_and_gives_data():
    m = mn.parse(
        _table(
            "params: {inflow_data: 2}, baseline: {effect: [[0, 0], [1, 3]]}, run: {data: {inflow_data: 1}}"
        )
    )
    got = m.experiment("e")
    data = {"inflow_data": 1}
    assert got["baseline"].equals(m.run({"effect": [(0, 0), (1, 3)]}, data=data))
    assert got["e"].equals(m.run({"inflow_data": 2}))  # params win over the data of the run


@pytest.mark.spec("LANG-FM-3")
@pytest.mark.parametrize(
    "points",
    ["[]", "5", "abc", "{0: 1}", "[1, 2]", "[[0, 1, 2]]", "[[0]]", "[[0, abc]]", "[[0, .inf]]",
     "[[.nan, 0]]", "[[0, true]]", "[[0, [1]]]", "[[0, 0], null]", "null", "'(0, 0), (1, 3)'"],
)  # fmt: skip
def test_what_is_no_list_of_points_is_an_error(points):
    for key in ("params", "baseline"):
        with pytest.raises(mn.ParseError, match="line 3: thought experiment 'e': 'effect'"):
            mn.parse(_table(f"{key}: {{effect: {points}}}"))


@pytest.mark.spec("LANG-FM-3")
def test_the_error_of_an_experiment_has_the_line_of_its_key():
    front = (
        "title: x\nexperiments:\n  - id: a\n  - id: b\n    params:\n      limit: 1\n      rat: 2"
    )
    with pytest.raises(mn.ParseError, match="line 8: thought experiment 'b': 'rat'") as caught:
        mn.parse(_with(front))
    assert caught.value.line == 8


@pytest.mark.spec("LANG-FM-4")
@pytest.mark.parametrize(
    ("value", "message"),
    [
        ("5", "'game' must be a mapping"),
        ("{period: 1}", "game: 'decision' is missing"),
        ("{decision: people}", "'people' is not a constant of the model"),
        ("{decision: rate, switch: nope}", "'nope' is not a constant of the model"),
        ("{decision: rate, observe: total}", "'observe' must be a list"),
        ("{decision: rate, observe: [people]}", "write it as people[north]"),
        ("{decision: rate, score: rate}", "'rate' is not a variable that a run records"),
        ("{decision: rate, period: 0}", "'period' must be larger than 0"),
        ("{decision: rate, horizon: .nan}", "'horizon' must be a finite number"),
        ("{decision: rate, minimize: 3}", "'minimize' must be true or false"),
        ("{decision: rate, cheat: 1}", "'cheat' is not one of its settings: decision"),
    ],
)
def test_another_decision_game_is_an_error_that_names_its_key(value, message):
    with pytest.raises(mn.ParseError) as caught:
        mn.parse(_with(f"game: {value}"))
    assert message in str(caught.value) and caught.value.line == 2
    m = mn.parse(_with("game: {decision: rate, observe: ['people[north]'], score: total}"))
    game = mn.DecisionGame.from_model(m, horizon=2)
    game.play(lambda seen, t: 0.0)
    assert game.score == 200 and list(game.log["people[north]"]) == [100, 100]
    m.meta["game"] = 5
    with pytest.raises(mn.ParseError, match="must be a mapping"):
        mn.DecisionGame.from_model(m)


@pytest.mark.spec("LANG-FM-5")
def test_what_a_position_is():
    from moniac.viz.sketch import MAX_POSITION, Layout, saved_positions

    assert MAX_POSITION == 500_000
    text = "---\nlayout: {{a: {}, b: [10, 20]}}\n---\n```sd\nstock a = 1\nconst b = 2\n```\n"
    for good in ("[500000, -500000]", "[1.5, 2]"):
        m = mn.parse(text.format(good))
        assert set(saved_positions(m)) == {"a", "b"}
    for bad in ("{x: 1}", "[1]", "[1, 2, 3]", "'12'", "[a, b]", "[500001, 0]", "[.inf, 0]",
                "[0, .nan]", "[true, 1]", "[1" + "0" * 400 + ", 0]", "5", "null"):  # fmt: skip
        m = mn.parse(text.format(bad))
        assert saved_positions(m) == {"b": (10.0, 20.0)}, bad
        assert Layout(m, positions=saved_positions(m)).positions()["b"] == pytest.approx([10, 20])
        assert "<svg" in m.diagram().svg
        for kind in ("sfd", "cld"):  # a program is told
            with pytest.raises(ValueError, match="'a'"):
                m.diagram(kind, positions={"a": yaml.safe_load(bad)})
    with pytest.raises(ValueError):
        m.diagram(positions=[1, 2])


@pytest.mark.spec("LANG-FM-1", "LANG-FM-5")
def test_a_layout_moves_the_diagram_and_no_number():
    plain = mn.parse(FRONT)
    moved = mn.parse(FRONT.replace("owner: someone", "layout: {debt: [300, 200]}"))
    assert moved.diagram().svg != plain.diagram().svg
    assert moved.run().equals(plain.run())


@pytest.mark.spec("LANG-FM-1")
def test_the_table_of_front_matter_keys_has_every_key_that_the_code_reads():
    """The keys that reading, running, drawing and listing a model ask its front matter
    for stand in the table of LANG-FM-1, in both languages."""
    from moniac.dsl import parser
    from moniac.viz.studio import Studio

    asked = set()

    class Asked(dict):
        def get(self, key, default=None):
            asked.add(key)
            return super().get(key, default)

    front = parser.split_document(FRONT)[0]
    parser._front_settings(Asked(front))
    m = mn.parse(FRONT)
    m.meta = Asked()
    m.diagram()
    m.diagram("cld")
    m.diagram(style="mermaid")
    Studio(m).state()
    assert m.title and m.description is None and m.label("debt") == "debt"
    assert {"title", "summary", "layout", "experiments", "stop", "labels"} <= asked
    root = Path(__file__).resolve().parents[2]
    for lang in ("en", "ko"):
        page = (root / "docs" / lang / "spec" / "language.md").read_text(encoding="utf-8")
        rule = page[page.index("**LANG-FM-1**") : page.index("**LANG-FM-2**")]
        rows = [ln.split("|")[1] for ln in rule.splitlines() if ln.startswith("| `")]
        listed = set(re.findall(r"`(\w+)`", " ".join(rows)))
        assert asked <= listed, (lang, asked - listed)
