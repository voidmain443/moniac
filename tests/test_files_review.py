"""Files in and out: what the review of phase 2 found (area B), one test or more for each
finding. ``docs/blueprint/reviews/2026-12-23-phase-2-fixes-files.md`` names them.

The models here were written for these tests, and every number was computed by hand or
with PySD 3.15 from the same text.
"""

import itertools
import time

import pytest

import moniac as mn

END = "INITIAL TIME = 0 ~~|\nFINAL TIME = 4 ~~|\nTIME STEP = 1 ~~|\nSAVEPER = TIME STEP ~~|\n"


def vensim(text: str, **kwargs) -> mn.Model:
    return mn.read_vensim(text="{UTF-8}\n" + text + "\n" + END, **kwargs)


def found(model: mn.Model, action: str = "skipped") -> list[tuple[str, str, str | None]]:
    entries = model.meta["import"]["entries"]
    return [(e["what"], e["where"], e["name"]) for e in entries if e["action"] == action]


def last(model: mn.Model, name: str) -> dict[str, float]:
    """The last value of the variable ``name``, or of its elements by their labels."""
    row = model.run(include_constants=True).iloc[-1]
    if name in row:
        return {"": float(row[name])}
    return {c[len(name) + 1 : -1]: float(row[c]) for c in row.index if c.startswith(name + "[")}


# --- B01: a marked subscript is the dimension that its own function removes ---------------
SUBSCRIPTS = """r: r1, r2, r3 ~~|
c: c1, c2 ~~|
sub: r1, r2 ~~|
to: t1, t2, t3 ~~|
from: f1, f2, f3 -> to ~~|
v[r] = 3, 1, 2 ~~|
w[r] = 10, 20, 30 ~~|
m[r, c] = 1, 2; 3, 4; 5, 6; ~~|
fv[from] = 3, 1, 2 ~~|
fm[from, c] = 1, 2; 3, 4; 5, 6; ~~|
"""


@pytest.mark.parametrize(
    ("text", "numbers"),
    [
        ("x[r] :EXCEPT: [r2] = SUM(m[r!, c!]) ~~|\nx[r2] = 0 ~~|", {"r1": 21, "r2": 0, "r3": 21}),
        ("x[sub] = SUM(m[r!, c!]) ~~|\nx[r3] = 0 ~~|", {"r1": 21, "r2": 21, "r3": 0}),
        (
            "x[r] = IF THEN ELSE(r = r2, 0, SUM(m[r!, c!])) ~~|",
            {"r1": 21, "r2": 0, "r3": 21},
        ),
        ("x[r] = SUM(m[r!, c!]) * r ~~|", {"r1": 21, "r2": 42, "r3": 63}),
        ("x[to] = fv[from] + SUM(fm[from!, c!]) ~~|", {"t1": 24, "t2": 22, "t3": 23}),
        ("x[r] :EXCEPT: [r2] = VMAX(m[r!, c!]) ~~|\nx[r2] = 0 ~~|", {"r1": 6, "r2": 0, "r3": 6}),
        (
            "x[r] :EXCEPT: [r2] = PROD(m[r!, c!]) ~~|\nx[r2] = 0 ~~|",
            {"r1": 720, "r2": 0, "r3": 720},
        ),
        ("x[r] :EXCEPT: [r2] = VMIN(m[r!, c!]) ~~|\nx[r2] = 9 ~~|", {"r1": 1, "r2": 9, "r3": 1}),
        # one dimension: refused with an error of the engine before
        ("x[r] :EXCEPT: [r2] = SUM(v[r!]) ~~|\nx[r2] = 0 ~~|", {"r1": 6, "r2": 0, "r3": 6}),
        ("x[sub] = SUM(v[sub!]) ~~|\nx[r3] = 0 ~~|", {"r1": 4, "r2": 4, "r3": 0}),
        (
            "x[r] :EXCEPT: [r2] = VECTOR SELECT(v[r!], w[r!], 0, 0, 0) ~~|\nx[r2] = 0 ~~|",
            {"r1": 110, "r2": 0, "r3": 110},
        ),
        # a stock whose other element is a number
        (
            "x[r] :EXCEPT: [r2] = INTEG(SUM(m[r!, c!]), 0) ~~|\nx[r2] = 5 ~~|",
            {"r1": 84, "r2": 5, "r3": 84},
        ),
        (
            "x[r2] = 5 ~~|\nx[r] :EXCEPT: [r2] = INTEG(SUM(m[r!, c!]), 0) ~~|",
            {"r1": 84, "r2": 5, "r3": 84},
        ),
        # the range of the left side and the marked range in one function
        ("x[r] = SUM(v[r!] * w[r]) ~~|", {"r1": 60, "r2": 120, "r3": 180}),
        ("x[r] = VMAX(v[r] + v[r!]) ~~|", {"r1": 6, "r2": 4, "r3": 5}),
        ("x[r] = SUM(v[r!] * SUM(m[r, c!])) ~~|", {"r1": 18, "r2": 42, "r3": 66}),
        ("x[r] = SUM(v[r!] * SUM(m[r!, c!])) ~~|", {"r1": 126, "r2": 126, "r3": 126}),
        ("x[r] = SUM(v[sub!] * w[r]) ~~|", {"r1": 40, "r2": 80, "r3": 120}),
    ],
)
def test_a_marked_subscript_is_the_dimension_that_its_function_removes(text, numbers):
    m = vensim(SUBSCRIPTS + text, strict=True)
    assert last(m, "x") == numbers
    assert last(mn.read_xmile(text=m.to_xmile()), "x") == numbers


def test_a_marked_subscript_keeps_its_dimension_in_a_part_of_two_dimensions():
    m = vensim(SUBSCRIPTS + "y[r, c] :EXCEPT: [r1, c1] = SUM(m[r!, c]) ~~|\ny[r1, c1] = 0 ~~|")
    rows = {"r1": (0, 12), "r2": (9, 12), "r3": (9, 12)}
    want = {f"{r},{c}": n for r, row in rows.items() for c, n in zip(("c1", "c2"), row)}
    assert last(m, "y") == want


# --- B02: a comment that nothing closes ends where its field ends --------------------------
@pytest.mark.parametrize(
    ("first", "doc", "unit"),
    [
        ("a = 5 ~ Month ~ see {the note |", "see", "Month"),
        ("a = 5 ~ {Month ~ x |", "x", None),
        ("a = 5 ~ Month ~ see {the {inner} note |", "see", "Month"),
        ("a = 5 ~ {Mon{th} ~ x |", "x", None),
    ],
)
def test_a_brace_that_nothing_closes_drops_no_equation(first, doc, unit):
    m = vensim(first + "\nb = a * 2 ~~|", strict=True)
    assert m.run(include_constants=True).iloc[-1][["a", "b"]].tolist() == [5, 10]
    assert m.stop == 4  # the settings behind it are the file's
    assert (m["a"].doc, m["a"].unit) == (doc, unit)
    assert found(m, "ignored") == [("comment_open", "line 2", None)]
    message = m.meta["import"]["entries"][0]["message"]
    assert "never closes" in message["en"] and "닫히지 않습니다" in message["ko"]


@pytest.mark.parametrize(
    "first",
    ["a = 5 {note ~~|", "a = 5 {a {b} note ~~|", "a = 5 {note + 2 ~~|", "{note a = 5 ~~|"],
)
def test_a_brace_that_nothing_closes_in_an_equation_is_an_error_with_its_line(first):
    for lang, words in (("en", "line 3: .*never closes"), ("ko", "3번째 줄: .*닫히지 않습니다")):
        mn.set_lang(lang)
        with pytest.raises(mn.ParseError, match=words) as caught:
            vensim("z = 1 ~~|\n" + first + "\nb = 2 ~~|")
        assert caught.value.line == 3


def test_a_comment_that_closes_is_read_as_before():
    m = vensim(
        "a = 5 {x | y ~ z} + 1 {{n} ested} ~ m {~ |} ~ doc {c} |\n{b = 2 ~~| c = 3 ~~|}\nd = a ~~|"
    )
    assert sorted(m.elements) == ["a", "d"]
    assert last(m, "d") == {"": 6} and (m["a"].unit, m["a"].doc) == ("m", "doc")
    assert found(m) == [] and found(m, "ignored") == []
    # it opens in a description and closes in another equation: what stood between is named
    m = vensim("a = 5 ~~ {note |\nb = 2 ~~ x} |\nc = 3 ~~|")
    assert found(m) == [("comment_long", "line 2", None)]


def test_braces_are_matched_in_time_that_grows_with_the_file():
    def seconds(n: int) -> float:
        text = "a = 1 " + "{" * n + "}" * n + " ~ ~ " + "{" * n + "|\n" + "b = 1 ~ ~ {x |\n"
        began = time.perf_counter()
        assert len(vensim(text).elements) == 2
        return time.perf_counter() - began

    seconds(100)
    small, large = (min(seconds(n) for _ in range(3)) for n in (5_000, 20_000))
    assert large < 9 * small + 0.05


# --- B03: what a file at a limit costs, the first run included -----------------------------
def _grid(k: int) -> str:
    return f"a: (a1-a{k}) ~~|\nb: (b1-b{k}) ~~|\nv[a] = 1 ~~|\nw[a, b] = 3 ~~|\n"


_ACC = ":MACRO: ACC(q, i)\nACC = INTEG(q, i) ~~|\n:END OF MACRO:\n"
_REST = ":EXCEPT: [a1, b1]"

#: A way in which the reader writes parts, with a size that it takes and one that it refuses.
WRITTEN = {
    "a range as a number": ("x[a, b] = IF THEN ELSE(a = b, 1, v[a]) ~~|\n", 110, 125),
    "an exception": (f"x[a, b] {_REST} = w[a, b] * 2 + 1 ~~|\nx[a1, b1] = 0 ~~|\n", 115, 130),
    "a stock": (f"x[a, b] {_REST} = INTEG(w[a, b], v[a]) ~~|\nx[a1, b1] = 0 ~~|\n", 130, 150),
    "a delay": (f"x[a, b] {_REST} = DELAY3(w[a, b], 2) ~~|\nx[a1, b1] = 0 ~~|\n", 65, 72),
    "a macro": (_ACC + f"x[a, b] {_REST} = ACC(w[a, b], 0) ~~|\nx[a1, b1] = 0 ~~|\n", 78, 90),
}


@pytest.mark.parametrize("shape", WRITTEN)
def test_parts_at_the_limit_are_read_and_run_in_time(shape):
    from test_hardening import _pace

    line, most, more = WRITTEN[shape]
    macro, line = (_ACC, line.removeprefix(_ACC)) if shape == "a macro" else ("", line)
    began = time.perf_counter()
    m = mn.read_vensim(text=macro + _grid(most) + line + END)
    m.run()
    assert time.perf_counter() - began < 8 * _pace()
    began = time.perf_counter()
    with pytest.raises(mn.ParseError, match="125000 names, numbers and operators|at most 25000"):
        mn.read_vensim(text=macro + _grid(more) + line + END)
    assert time.perf_counter() - began < 2 * _pace()


def test_the_terms_of_a_function_over_a_subrange_are_counted_for_the_first_run():
    from test_hardening import _pace

    def text(n: int) -> str:
        return (
            f"r: (e1-e{n + 1}) ~~|\npart: (e1-e{n}) ~~|\nv[r] = 1 ~~|\n"
            + "".join(f"y{i} = SUM(v[part!]) + {i} ~~|\n" for i in range(n))
            + END
        )

    began = time.perf_counter()
    assert last(mn.read_vensim(text=text(150)), "y3") == {"": 153}
    assert time.perf_counter() - began < 8 * _pace()
    with pytest.raises(mn.ParseError, match="more than 125000"):
        mn.read_vensim(text=text(180))


def test_the_order_of_a_delay_counts_for_each_part():
    line = "x[r] :EXCEPT: [e1] = DELAY N(v[r], 5, 0, {}) ~~|\nx[e1] = 0 ~~|\n"
    head = "r: (e1-e200) ~~|\nv[r] = 1 ~~|\nmany = 100 ~~|\n"
    assert len(vensim(head + line.format(3)).elements) == 3
    for order in ("100", "many"):  # 199 parts of 100 stocks each
        with pytest.raises(mn.ParseError, match="more than 125000"):
            vensim(head + line.format(order))


def test_lists_of_numbers_have_a_limit_of_their_own():
    line = "a: (a1-a300) ~~|\nb: (b1-b300) ~~|\n"
    m = vensim(line + "x[a, b] = 1 ~~|\ny[a, b1] = 1 ~~|\nrest: (b2-b300) ~~|\ny[a, rest] = 2 ~~|")
    assert len(m.to_ir().elements[1].values) == 90_000 and found(m) == []
    names = "".join(f"z{i}[a, b1] = 1 ~~|\nz{i}[a, rest] = 2 ~~|\n" for i in range(23))
    with pytest.raises(mn.ParseError, match="more than 2000000 numbers"):
        vensim(line + "rest: (b2-b300) ~~|\n" + names)


# --- B06 and note 5: the time settings -----------------------------------------------------
@pytest.mark.parametrize("name", ['"FINAL TIME"', '"final_time"', '" Final  Time "', "FINAL_TIME"])
def test_a_time_setting_in_quotes_is_the_setting(name):
    rest = '"INITIAL TIME" = 1 ~~|\n"time step" = 0.5 ~~|\n"SAVEPER" = 1 ~~|\n'
    m = mn.read_vensim(text=f"x = Time ~~|\n{name} = 7 ~~|\n{rest}", strict=True)
    assert (m.start, m.stop, m.dt, m.saveper) == (1, 7, 0.5, 1)
    assert list(m.elements) == ["x"]


def test_a_time_setting_defined_twice_is_in_the_report():
    m = vensim("x = 1 ~~|\nFINAL TIME = 9 ~~|")
    assert m.stop == 4 and found(m) == [("control_twice", "line 5", "FINAL TIME")]
    with pytest.raises(mn.ParseError, match="defined twice"):
        vensim("x = 1 ~~|\nFINAL TIME = 9 ~~|", strict=True)
    assert found(vensim("x = 1 ~~|\nFINAL TIME = 4.0 ~~|")) == []  # the same value


# --- B10: ranges with the same elements are looked up in a table ---------------------------
def test_ranges_with_the_same_elements_are_found_in_time_that_grows_with_the_file():
    elements = ", ".join(f"e{i}" for i in range(10))

    def seconds(n: int) -> float:
        text = f"full: {elements} ~~|\nmost: {elements[:-4]} ~~|\n"
        text += "".join(f"q{i}: {elements} ~~|\n" for i in range(n))
        text += "".join(f"x{i}[most] = 1 ~~|\nx{i}[e9] = 2 ~~|\n" for i in range(n))
        began = time.perf_counter()
        m = vensim(text)
        assert m["x0"].dims == ("full",)  # the first range of the file, as before
        return time.perf_counter() - began

    seconds(50)
    small, large = (min(seconds(n) for _ in range(3)) for n in (400, 1600))
    assert large < 7 * small + 0.05  # four times the file; 13 times before


# --- B12 and note 4: functions of several words ---------------------------------------------
@pytest.mark.parametrize(
    "call",
    [
        *("VECTOR REORDER(q, q)", "ALLOCATE AVAILABLE(q, q, q)", "RANDOM PINK(q)"),
        *("GET TIME VALUE(0, 0, 0)", "RANDOM 0 1()", "INVERT MATRIX(q, 3)", "TIME BASE(0, 1)"),
        *("SHIFT IF TRUE(q, 1, 3, 0, 0)", "DELAY BATCH(q, 1, 1, 0, 0, 0)", "GAMMA LN(q)"),
        *("DELAY PROFILE(q, 1, 1, 0)", "SMOOTH FORECAST(q, 2, 1)", "VECTOR ELM MAP(q, q)"),
        *("VECTOR LOOKUP(q, q, 0, 1, 0)", "delay information(q, 1)", "my function(q)", "FOO(q)"),
    ],
)
def test_an_unknown_function_passes_the_import_and_the_first_run_names_it(call):
    m = vensim(f"q = 5 ~~|\ntab((0, 0), (9, 9)) ~~|\nx = 1 + {call} ~~|", strict=True)
    name = call.split("(")[0].replace(" ", "_")
    with pytest.raises(mn.UndefinedNameError, match=f"unknown function '{name}' in 'x'"):
        m.run()


@pytest.mark.parametrize("text", ["q SUM(q)", "big q (q)", "2 q(q)", "not q(q)"])
def test_an_operator_that_is_missing_is_an_error_of_the_import(text):
    with pytest.raises(mn.ParseError, match="line 4"):
        vensim(f"q = 5 ~~|\nbig = 1 ~~|\nx = {text} ~~|")


def test_a_function_that_takes_a_text_is_named():
    with pytest.raises(mn.ParseError, match="line 2: .*'x' calls GET DIRECT CONSTANTS with a text"):
        vensim("x = 2 * GET DIRECT CONSTANTS('a.xlsx', 'tab', 'B2') ~~|")
    mn.set_lang("ko")
    with pytest.raises(mn.ParseError, match="2번째 줄: .*MESSAGE"):
        vensim("x = MESSAGE('done', 1) ~~|")


def test_an_error_shows_a_marked_subscript_as_the_file_has_it():
    with pytest.raises(mn.ParseError) as caught:
        vensim(SUBSCRIPTS + "x = SUM(v[r!] w[r!]) ~~|")
    assert "SUM(v[r!] w[r!])" in str(caught.value)


def test_a_function_name_with_underscores_is_the_function():
    text = "a = STEP(3, 1) ~~|\nx = {}(a, 2, 0, 2) ~~|"
    for words, joined in (("DELAY N", "DELAY_N"), ("SMOOTH N", "smooth_n")):
        spaced, under = (vensim(text.format(f), strict=True).run() for f in (words, joined))
        assert spaced["x"].tolist() == under["x"].tolist() and spaced["x"].iloc[-1] > 0


def test_an_order_from_a_constant_of_a_macro_is_in_the_report():
    macro = ":MACRO: LAG(a, b)\nLAG = {}(a, b, 0, k) ~~|\nk = 3 ~~|\n:END OF MACRO:\n"
    for func in ("DELAY N", "SMOOTH N"):
        m = vensim(macro.format(func) + "x = LAG(STEP(1, 1), 2) ~~|\ny = 2 ~~|")
        assert [e[0] for e in found(m)] == ["macro_order", "macro_left_out", "macro_call"]
        assert f"calls {func} in the macro 'LAG'" in m.meta["import"]["entries"][0]["message"]["en"]
        assert list(m.elements) == ["y"]
    # a number and an input of the macro are read
    for body in ("DELAY N(a, 2, 0, 3)", "DELAY N(a, 2, 0, b)"):
        text = f":MACRO: LAG(a, b)\nLAG = {body} ~~|\n:END OF MACRO:\nx = LAG(STEP(1, 1), 3) ~~|"
        assert vensim(text, strict=True).run()["x"].iloc[-1] > 0


# --- note 5: a text without a model ----------------------------------------------------------
def test_a_vensim_text_without_an_equation_is_an_empty_model(tmp_path):
    path = tmp_path / "empty.mdl"
    path.write_bytes(b"\xef\xbb\xbf")  # only the mark of the encoding
    read = [mn.read_vensim(text=t, strict=True) for t in ("", "\n")]
    for m in (*read, mn.read_vensim(path, strict=True)):  # as 0.2.0
        assert len(m.elements) == 0 and (m.start, m.stop, m.dt) == (0, 100, 1)


# --- the macros: the guide's table of names that mean two things ----------------------------
def _macro(header: str, *lines: str) -> str:
    return f":MACRO: {header}\n" + "".join(f"{x} ~~|\n" for x in lines) + ":END OF MACRO:\n"


def test_names_that_mean_two_things_in_a_macro_mean_what_the_guide_says():
    double = _macro("ABS(a)", "ABS = a * 2")
    cases = {
        "a macro and a function": (double + _macro("M(a)", "M = ABS(a)"), 6),
        "a macro and a variable of the macro": (
            _macro("two(a)", "two = a * 2") + _macro("M(a)", "M = two(a) + two", "two = 100"),
            106,
        ),
        "a function and a table function of the macro": (
            _macro("M(a)", "M = MAX(a)", "MAX((0, 0), (10, 100))"),
            30,
        ),
        "a function and a variable of the macro": (
            _macro("M(a)", "M = MAX(a, 1) + MAX", "MAX = 100"),
            103,
        ),
        "a name of the macro and one of the model": (
            "k = 7 ~~|\n" + _macro("M(a)", "M = a + k + k$", "k = 100"),
            110,
        ),
        "an input with the name of a macro that is not called": (
            _macro("two(a)", "two = a * 2") + _macro("M(two)", "M = two + 1"),
            4,
        ),
    }
    for label, (text, value) in cases.items():
        assert last(vensim(text + "x = M(3) ~~|", strict=True), "x") == {"": value}, label
    # an output of the macro in the place of the variable
    text = _macro("two(a)", "two = a * 2") + _macro("M(a : two)", "M = two(a) + two", "two = 100")
    assert last(vensim(text + "x = M(3 : y) ~~|", strict=True), "x") == {"": 106}


@pytest.mark.parametrize(
    ("text", "line"),
    [
        (_macro("two(a)", "two = a") + _macro("M(two)", "M = two(two)"), 5),
        (_macro("tab(a)", "tab = a") + _macro("M(a)", "M = a", "tab((0, 0), (1, 1))"), None),
        (_macro("tab(a)", "tab = a") + "tab((0, 0), (1, 1)) ~~|\n" + _macro("M(a)", "M = a"), None),
        (_macro("M(a, a)", "M = a"), None),
        (_macro("M(a)", "M = a", "a = 1"), None),
        (_macro("M(a : a)", "M = a"), None),
        (_macro("M(a)", "M = a", "k = 1", "k((0, 0), (1, 1))"), None),
    ],
)
def test_names_that_a_macro_cannot_tell_apart_are_an_error(text, line):
    with pytest.raises(mn.ParseError) as caught:
        vensim(text + "x = M(3) ~~|")
    assert "line" in str(caught.value) and (line is None or caught.value.line == line)


@pytest.mark.parametrize(
    ("text", "entry"),
    [
        (_macro("M(a : o)", "M = a + RANDOM UNIFORM(0, 1, 0)", "o = a"), "macro_random"),
        (_macro("M(a : o)", "M = a", "o = a"), "macro_random_argument"),
        (_macro("M(max)", "M = MAX(max, 1)"), "macro_parameter_function"),
        ("v[r] = 1 ~~|\nr: p, q ~~|\n" + _macro("M(a)", "M = a + v$"), "macro_outside"),
        ("v[r] = 1 ~~|\nr: p, q ~~|\n" + _macro("M(a)", "M = a + r$"), "macro_outside"),
        ("v[r] = 1 ~~|\nr: p, q ~~|\n" + _macro("M(a)", "M = a + p$"), "macro_outside"),
        (_macro("M(a)", "M = SUM(a)"), "macro_subscript"),
        ("v[r] = 1 ~~|\nr: p, q ~~|\n" + _macro("M(a)", "M = a + r"), "macro_subscript"),
    ],
)
def test_what_a_macro_cannot_hold_is_an_entry_and_nothing_is_computed(text, entry):
    arg = "RANDOM UNIFORM(0, 1, 0)" if entry == "macro_random_argument" else "3"
    call = f"M({arg} : y)" if " : o)" in text else f"M({arg})"
    m = vensim(text + f"x = {call} ~~|\nz = 1 ~~|")
    assert entry in [e[0] for e in found(m)]
    names = set(m.elements)
    assert "z" in names and "x" not in names
    with pytest.raises(mn.ParseError):
        vensim(text + f"x = {call} ~~|\nz = 1 ~~|", strict=True)


assert itertools  # used by the tests of the bridge
