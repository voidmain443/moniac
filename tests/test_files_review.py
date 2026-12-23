"""Files in and out: what the review of phase 2 found (area B), one test or more for each
finding. ``docs/blueprint/reviews/2026-12-23-phase-2-fixes-files.md`` names them.

The models here were written for these tests, and every number was computed by hand or
with PySD 3.15 from the same text.
"""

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
    "a range as a number": ("x[a, b] = IF THEN ELSE(a = b, 1, v[a]) ~~|\n", 89, 95),
    "an exception": (f"x[a, b] {_REST} = w[a, b] * 2 + 1 ~~|\nx[a1, b1] = 0 ~~|\n", 109, 115),
    "a stock": (f"x[a, b] {_REST} = INTEG(w[a, b], v[a]) ~~|\nx[a1, b1] = 0 ~~|\n", 127, 134),
    "a delay": (f"x[a, b] {_REST} = DELAY3(w[a, b], 2) ~~|\nx[a1, b1] = 0 ~~|\n", 53, 65),
    "a macro": (_ACC + f"x[a, b] {_REST} = ACC(w[a, b], 0) ~~|\nx[a1, b1] = 0 ~~|\n", 65, 71),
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
    with pytest.raises(mn.ParseError, match="50000 names, numbers and calls|at most 20000"):
        mn.read_vensim(text=macro + _grid(more) + line + END)
    assert time.perf_counter() - began < 2 * _pace()


def test_a_file_with_more_hidden_elements_than_a_model_may_have_names_the_call():
    """The engine has a limit of its own on them (FN-STATE-2), which a file with delays
    reaches before the limit of the reader: the first run says so at once."""
    from test_hardening import _in_time

    m = vensim(_grid(60) + WRITTEN["a delay"][0])
    with pytest.raises(mn.ModelError, match="'x': this call of DELAY3 .* at most 20000"):
        _in_time(2, m.run)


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
    with pytest.raises(mn.ParseError, match="more than 50000"):
        mn.read_vensim(text=text(180))


def test_the_order_of_a_delay_counts_for_each_part():
    line = "x[r] :EXCEPT: [e1] = DELAY N(v[r], 5, 0, {}) ~~|\nx[e1] = 0 ~~|\n"
    head = "r: (e1-e200) ~~|\nv[r] = 1 ~~|\nmany = 100 ~~|\n"
    assert len(vensim(head + line.format(3)).elements) == 3
    for order in ("100", "many"):  # 199 parts of 100 stocks each
        with pytest.raises(mn.ParseError, match="more than 50000"):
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


# --- B04 and note 2: what to_xmile() writes, read_xmile() reads with the same numbers ------
SIM = "@sim start=2 stop=6 dt=0.5 saveper=1\n"


def there_and_back(m: mn.Model) -> mn.Model:
    """``m`` through XMILE, with the numbers of ``m`` and nothing left out."""
    back = mn.read_xmile(text=m.to_xmile(), strict=True)
    ours, theirs = m.run(method="euler"), back.run(method="euler")
    for name in ours.columns:
        same = zip(ours[name], theirs[name], strict=True)
        assert all(a == b or (a != a and b != b) for a, b in same), name
    return back


@pytest.mark.parametrize(
    ("name", "equation", "built_in"),
    [
        ("dt", "TIME_STEP * 3", "DT"),
        ("_dt", "TIME_STEP * 3", "DT"),
        ("dt_", "PULSE(2, 1)", "DT"),  # the writer writes DT for this function
        ("time_", "time + 1", "TIME"),
        ("starttime", "initial_time + 1", "STARTTIME"),
        ("Stop_Time", "final_time + 1", None),  # another name: STOP TIME
        ("stoptime", "final_time + 1", "STOPTIME"),
        ("pi", "PI * 2", "PI"),
        ("Pi", "PI * 2", "PI"),
        ("inf", "MIN(INF, 5)", "INF"),
        ("time__step", "1", "TIME STEP"),
        ("saveper_", "1", "SAVEPER"),
        ("final__time", "1", "FINAL TIME"),
        ("_initial_time", "1", "INITIAL TIME"),
    ],
)
def test_a_variable_named_like_a_built_in_of_xmile_is_never_taken_for_it(name, equation, built_in):
    if name == "dt":  # a name of moniac's language, and a variable in a Vensim file
        m = vensim("dt = 30 ~~|\nx = TIME STEP * 3 ~~|")
        name = next(n for n in m.elements if n != "x")
    else:
        m = mn.parse(f"{SIM}const {name} = 30\naux x = {equation}\n")
    if built_in is None:
        there_and_back(m)
        return
    with pytest.raises(mn.ModelError, match="rename") as caught:
        m.to_xmile()
    assert f"'{name}'" in str(caught.value) and f"({built_in})" in str(caught.value)


@pytest.mark.parametrize("name", ["pi", "inf", "starttime", "stoptime", "time_", "_dt"])
def test_the_same_variable_is_written_where_no_equation_uses_the_built_in(name):
    back = there_and_back(mn.parse(f"{SIM}const {name} = 30\naux x = {name} * 2\n"))
    assert last(back, "x") == {"": 60}


def test_names_that_xmile_does_not_tell_apart_are_refused():
    for one, other in (("a_b", "a__b"), ("ab", "ab_"), ("Rate", "rate")):
        with pytest.raises(mn.ModelError, match="rename one"):
            mn.parse(f"{SIM}const {one} = 1\nconst {other} = 2\n").to_xmile()


def test_a_deep_equation_is_written_so_that_it_reads_back_or_not_at_all():
    def nested(n: int) -> mn.Model:
        text = "time"
        for i in range(n):
            text = f"(1 if time > {i} else {text})"
        return mn.parse(f"{SIM}aux x = {text}\n")

    for n in (39, 40, 79):
        there_and_back(nested(n))
    with pytest.raises(mn.ModelError, match="more than 80 levels"):
        nested(80).to_xmile()
    # a function that XMILE lacks is written with functions inside functions
    m = mn.parse(f"{SIM}aux x = {'ABS(' * 40}time{')' * 40}\naux y = MAX({'time, ' * 99}3)\n")
    there_and_back(m)


@pytest.mark.parametrize(
    "name",
    "sum mean size prod vmin vmax lookup xidz zidz modulo mod smooth smth1 delay npv initial init"
    " int integer min max abs safediv step pulse exprnd poisson random forcst trend".split(),
)
def test_a_lookup_named_like_a_function_reads_back(name):
    m = mn.parse(f"{SIM}lookup {name} = (0, 0), (10, 20)\naux x = {name}(time) + 1\n")
    assert last(there_and_back(m), "x") == {"": 13}


def test_functions_over_a_dimension_keep_their_marks():
    dims = (
        f"{SIM}dim r: r1, r2, r3\ndim k: k1, k2\nconst v[r] = 1, 2, 4\nconst w[r] = 5, 7, 9\n"
        "const m[r, k] = 1, 2, 3, 4, 5, 6\n"
    )
    for equation, value in {
        "SUM(v[r!] * w)": 55,  # w has the marked r, and no other
        "SUM(v[r!] * SUM(w[r!]))": 147,
        "SUM(v[r!] * VMAX(m[r!, k!]))": 42,
    }.items():
        m = mn.parse(f"{dims}aux x = {equation}\naux y[r] = {equation} + v[r]\n")
        assert last(there_and_back(m), "x") == {"": value}
    m = mn.parse(f"{dims}aux x = SUM(v[r!] * SUM(m[r, k!]))\n")
    assert last(m, "x") == {"": 61}
    with pytest.raises(mn.ModelError, match="a variable of its own"):
        m.to_xmile()  # XMILE cannot say that the inner r is the outer function's


# --- B16 and B17: forms that every reader of XMILE groups alike --------------------------
@pytest.mark.parametrize(
    ("equation", "written"),
    [
        ("-(-a)", "-(-a)"),
        ("a - -b", "a - (-b)"),
        ("(not a > b) * c", "(NOT (a > b)) * c"),
        ("c * (not a > b)", "c * (NOT (a > b))"),
        ("(not a > b) == (b > a)", "(NOT (a > b)) = (b > a)"),
        ("not (not a > b)", "NOT (NOT (a > b))"),
        ("MIN(a, b, c)", "MIN(a, MIN(b, c))"),
        ("MAX(a, b, c, time)", "MAX(MAX(a, b), MAX(c, TIME))"),
    ],
)
def test_signs_nots_and_extremes_are_written_in_the_safe_form(equation, written):
    m = mn.parse(f"{SIM}const a = 1\nconst b = 2\nconst c = 5\naux x = {equation}\n")
    text = m.to_xmile().replace("&gt;", ">")
    found = text.split('<aux name="x">')[1].split("<eqn>")[1].split("</eqn>")[0]
    assert found == written
    there_and_back(m)


# --- B05, B07, B13, note 5: the reader of XMILE ------------------------------------------
DIMS = (
    '<dimensions><dim name="A"><elem name="a1"/><elem name="a2"/></dim>'
    '<dim name="B"><elem name="b1"/><elem name="b2"/><elem name="b3"/></dim></dimensions>'
)
X = (
    '<aux name="x"><dimensions><dim name="A"/></dimensions><element subscript="a1"><eqn>1</eqn>'
    '</element><element subscript="a2"><eqn>2</eqn></element></aux>'
    '<aux name="y"><dimensions><dim name="B"/></dimensions><element subscript="b1"><eqn>10</eqn>'
    '</element><element subscript="b2"><eqn>20</eqn></element><element subscript="b3">'
    "<eqn>30</eqn></element></aux>"
)


def xmile(variables: str, specs: str = "", inner: str = "", dims: str = DIMS, **kwargs) -> mn.Model:
    specs = specs or "<start>0</start><stop>4</stop><dt>1</dt>"
    return mn.read_xmile(
        text='<xmile version="1.0" xmlns="http://docs.oasis-open.org/xmile/ns/XMILE/v1.0">'
        f"<sim_specs>{specs}</sim_specs>{dims}<model>{inner}<variables>{variables}</variables>"
        "</model></xmile>",
        **kwargs,
    )


@pytest.mark.parametrize(
    ("equation", "value"),
    [
        ("MEAN(x[*] * SUM(y[*]))", 90),
        ("SIZE(x[*] * SUM(y[*]))", 2),
        ("MEAN(SUM(y[*]) * x[*])", 90),
        ("MEAN(y[*] * SUM(x[*]))", 60),
        ("SIZE(y[*] * MEAN(x[*]))", 3),
        ("MEAN(x[*] * MEAN(y[*]))", 30),
        ("MEAN(x[*] * SUM(y[*] * MEAN(x[*])))", 135),
        ("MEAN(x[*] * MAX(y[*]))", 45),
        ("MEAN(x[*])", 1.5),
    ],
)
def test_a_mean_divides_by_the_elements_that_it_takes_itself(equation, value):
    m = xmile(f'{X}<aux name="m"><eqn>{equation}</eqn></aux>', strict=True)
    assert last(m, "m") == {"": value}


@pytest.mark.parametrize("tag", ["aux", "stock", "flow"])
@pytest.mark.parametrize(
    ("dims", "subscript"),
    [
        ("A", "A"),
        ("A", "1"),
        ("A", "a9"),
        ("A", ""),
        ("A", "a1, b1"),
        ("AB", "a1, 2"),
        ("AB", "A, 1"),
    ],
)
def test_an_element_with_a_subscript_that_fits_nowhere_is_named(tag, dims, subscript):
    own = "".join(f'<dim name="{d}"/>' for d in dims)
    text = (
        f'<{tag} name="q"><dimensions>{own}</dimensions><element subscript="{subscript}">'
        f'<eqn>1</eqn></element></{tag}><aux name="z"><eqn>1</eqn></aux>'
    )
    try:
        m = xmile(text)
    except mn.ParseError:
        return
    assert "z" in m.elements and ("q" in m.elements or found(m))


@pytest.mark.parametrize("tag", ["aux", "stock", "flow"])
@pytest.mark.parametrize("subscripts", [("A", "a1"), ("a1", "A"), ("A", "A"), ("a1", "a1", "a2")])
def test_an_element_for_a_whole_dimension_beside_its_elements_is_left_out(tag, subscripts):
    """The first two ended in a KeyError; nothing says which equation an element has."""
    parts = "".join(
        f'<element subscript="{s}"><eqn>{i}</eqn></element>' for i, s in enumerate(subscripts)
    )
    text = f'<{tag} name="q"><dimensions><dim name="A"/></dimensions>{parts}</{tag}>'
    m = xmile(text + '<aux name="z"><eqn>1</eqn></aux>')
    assert [e[0] for e in found(m)] == ["array"] and list(m.elements) == ["z"]
    # alone it is the equation of every element
    one = f'<{tag} name="q"><dimensions><dim name="A"/></dimensions><element subscript="A">'
    m = xmile(f"{one}<eqn>5</eqn></element></{tag}>", strict=True)
    assert last(m, "q") == {"a1": 5, "a2": 5}


def test_a_flow_with_a_multiplier_is_named_and_the_settings_of_the_model_win():
    flow = (
        '<stock name="s"><eqn>0</eqn><inflow>f</inflow></stock>'
        '<flow name="f"><eqn>1</eqn><multiplier>3</multiplier></flow>'
    )
    assert [e[0] for e in found(xmile(flow))] == ["multiplier"]
    with pytest.raises(mn.ParseError, match="multiplier"):
        xmile(flow, strict=True)
    z = '<aux name="z"><eqn>TIME</eqn></aux>'
    m = xmile(z, inner="<sim_specs><start>10</start><stop>12</stop><dt>0.5</dt></sim_specs>")
    assert (m.start, m.stop, m.dt) == (10, 12, 0.5)
    m = xmile(z, inner="<sim_specs><stop>9</stop></sim_specs>")  # setting by setting
    assert (m.start, m.stop, m.dt) == (0, 9, 1) and found(m) == []


def test_a_second_equation_of_a_variable_is_never_lost_in_silence():
    m = xmile('<aux name="z"><eqn>1</eqn><eqn>2</eqn></aux><aux name="k"><eqn>1</eqn></aux>')
    assert [e[0] for e in found(m)] == ["twice"]


def test_both_readers_take_eighty_levels():
    for n, taken in ((80, True), (81, False)):
        call = "ABS(" * n + "1" + ")" * n
        for read in (
            lambda call=call: vensim(f"x = {call} ~~|"),
            lambda call=call: xmile(f'<aux name="x"><eqn>{call}</eqn></aux>'),
        ):
            if taken:
                assert last(read(), "x") == {"": 1}
            else:
                with pytest.raises(mn.ParseError, match="80 levels"):
                    read()


# --- B09: a variable named like a setting ------------------------------------------------
def test_a_variable_named_like_a_setting_repeats_it_only_with_its_value():
    u = '<aux name="u"><eqn>SAVEPER * 10</eqn></aux>'
    for equation, same in {
        "1": True,
        "TIME_STEP": True,
        "DT": True,
        "FINAL_TIME": False,
        "7": False,
    }.items():
        m = xmile(f'<aux name="SAVEPER"><eqn>{equation}</eqn></aux>{u}')
        assert ("control_value" in [e[0] for e in found(m)]) is not same, equation
        if not same:
            with pytest.raises(mn.ParseError):
                xmile(f'<aux name="SAVEPER"><eqn>{equation}</eqn></aux>{u}', strict=True)


# --- B08: the length of a message --------------------------------------------------------
@pytest.mark.parametrize("lang", ["en", "ko"])
def test_no_message_repeats_a_file(lang):
    long = "n" * 20_000
    names = "".join(f'<aux name="{long}{i}"><gf><ypts>1</ypts></gf></aux>' for i in range(3))
    many = "".join(
        f'<flow name="f{i}"><eqn>1</eqn><multiplier>2</multiplier></flow>' for i in range(500)
    )
    mn.set_lang(lang)
    try:
        for read in (
            lambda: xmile(many, strict=True),
            lambda: xmile(names, strict=True),
            lambda: xmile(f'<aux name="a"><eqn>1 {long}</eqn></aux>'),
            lambda: xmile(f'<aux name="a"><eqn>{long}(1)</eqn></aux>'),
            lambda: xmile(
                '<flow name="' + long + '"><eqn>1</eqn><multiplier>2</multiplier></flow>',
                strict=True,
            ),
        ):
            with pytest.raises(mn.ParseError) as caught:
                read()
            assert len(str(caught.value)) < 1200
        with pytest.raises(mn.ParseError, match="497") as caught:
            xmile(many, strict=True)
        assert "'f0'" in str(caught.value) and "'f400'" not in str(caught.value)
        assert len(found(xmile(many))) == 500  # the report itself is whole
    finally:
        mn.set_lang("en")


# --- B14: a model file in another encoding -----------------------------------------------
@pytest.mark.parametrize("suffix", [".md", ".markdown", ".sd", ".json"])
def test_a_file_that_is_not_utf_8_is_an_error_with_its_name(tmp_path, suffix):
    m = mn.parse(f"{SIM}const prix = 3\naux x = prix * 2 # café\n")
    path = tmp_path / f"model{suffix}"
    if suffix == ".json":
        m.save(path)
        text = path.read_text(encoding="utf-8").replace("prix", "prié")
    else:
        text = f"{SIM}const prié = 3\naux x = prié * 2\n"
        text = text if suffix == ".sd" else f"```sd\n{text}```\n"
    for encoding in ("cp1252", "utf-16", "euc-kr"):
        path.write_bytes(text.replace("é", "é" if encoding != "euc-kr" else "가").encode(encoding))
        for lang, word in (("en", "UTF-8"), ("ko", "UTF-8로 저장")):
            mn.set_lang(lang)
            try:
                with pytest.raises(mn.ParseError, match=word) as caught:
                    mn.load(path)
            finally:
                mn.set_lang("en")
            assert path.name in str(caught.value)
    for encoding in ("utf-8", "utf-8-sig"):
        path.write_bytes(text.encode(encoding))
        assert last(mn.load(path), "x") == {"": 6}


# --- long lines: time in proportion to the length ----------------------------------------
#: A line with a run of n names or letters, and a size at which the readers took from 0.15 s
#: to 1 s before they were given a bound.
LONG_LINES = {
    "a long name before a text": (lambda n: f"x = {'a' * n} 'q' ~~|", 16_000),
    "a long name before a function with a text": (
        lambda n: f"x = {'a' * n} + MESSAGE('q', 1) ~~|",
        16_000,
    ),
    "digits and letters before a text": (lambda n: f"x = {'1a' * n} + MESSAGE('q', 1) ~~|", 12_000),
    "words before a parenthesis": (lambda n: f"x = {'a ' * n}(1) ~~|", 3_000),
    "words and underscores before a parenthesis": (lambda n: f"x = {'a _' * n}(1) ~~|", 3_000),
    "words before a function": (lambda n: f"x = {'a ' * n}IF THEN ELSE(1, 2, 3) ~~|", 3_000),
    "words before a parenthesis in a macro": (
        lambda n: _macro("M(a)", f"M = {'a ' * n}(1)") + "x = M(1) ~~|",
        3_000,
    ),
}


@pytest.mark.parametrize("shape", LONG_LINES)
def test_a_line_is_read_in_time_in_proportion_to_its_length(shape):
    """The size that the code before met is tried first, then eight times that size."""
    from test_hardening import _in_time

    line, size = LONG_LINES[shape]

    def refused(n: int):
        with pytest.raises(mn.ParseError, match="line"):
            vensim(line(n))

    _in_time(0.1, lambda: refused(size))
    _in_time(0.4, lambda: refused(8 * size))


def test_the_name_of_a_function_has_at_most_six_words():
    m = vensim("x = ONE TWO THREE FOUR FIVE SIX(1) ~~|")
    with pytest.raises(mn.MoniacError, match="ONE_TWO_THREE_FOUR_FIVE_SIX"):
        m.run()
    with pytest.raises(mn.ParseError, match="line 2"):
        vensim("x = ONE TWO THREE FOUR FIVE SIX SEVEN(1) ~~|")


@pytest.mark.parametrize("what", ["a table for XMILE", "an extreme for PySD"])
def test_names_that_a_writer_makes_for_the_parts_of_a_variable_take_time_with_them(what):
    from test_hardening import _in_time

    from moniac.io.pysd import xmile_for_pysd

    table = what == "a table for XMILE"
    part = "1 + WITH_LOOKUP(time, ((0, 0), (1, 1)))" if table else "VMAX(v[r!]) + 1"

    def model(n: int) -> mn.Model:
        elements = [f"e{i}" for i in range(n)]
        m = mn.parse(
            f"{SIM}dim r: r1, r2\ndim q: {', '.join(elements)}\nconst v[r] = 1, 2\n"
            + "".join(f"aux x[{e}] = {part}\n" for e in elements)
        )
        m.compiled  # noqa: B018 - the time of the writer alone
        return m

    # at 5,000 parts the code before the fix took 8 s, 1.7 times the bound; at 3,000 it
    # was within a tenth of it
    for n in (1_000, 5_000):
        m = model(n)
        write = m.to_xmile if table else (lambda m=m: xmile_for_pysd(m))
        text = _in_time(0.45 * n / 1_000, write)
        name = "x_table" if table else "x_vmax"
        assert f'name="{name}"' in text and f'name="{name}_{n}"' in text
