"""The Vensim reader: ``:MACRO:`` blocks and the calls of them.

The models here were written for these tests. A model with macros is compared with the
same model written out by hand, number for number (SEM-MACRO-1).
"""

import numpy as np
import pytest

import moniac as mn

END = """
INITIAL TIME = 0 ~~|
FINAL TIME = 6 ~~|
TIME STEP = 0.5 ~~|
SAVEPER = TIME STEP ~~|
"""

SMOOTHED = """:MACRO: MY SMOOTH(input, delay time)
MY SMOOTH = INTEG((input - MY SMOOTH) / delay time, input) ~ widgets ~ a smooth |
:END OF MACRO:
"""
STATS = """:MACRO: STATS(a, b : high, "low (b)")
STATS = INTEG(a - b, b) ~~|
high = MAX(STATS, a) ~~|
"low (b)" = MIN(STATS, b) + high ~~|
:END OF MACRO:
"""


def read(text: str, **kwargs) -> mn.Model:
    """The model of ``text``, after checking that both of its written forms run the same."""
    m = mn.read_vensim(text=text + END, **kwargs)
    if len(m.elements):
        numbers = m.run()
        for again in (mn.parse(m.to_markdown()), mn.from_ir(m.to_ir())):
            assert np.array_equal(again.run().to_numpy(), numbers.to_numpy())
    return m


def entries(model: mn.Model, action: str) -> list[tuple[str, str, str]]:
    found = model.meta["import"]["entries"]
    return [(e["what"], e["where"], e["name"]) for e in found if e["action"] == action]


def same(model: mn.Model, by_hand: str, *names: str) -> None:
    """The variables ``names`` of ``model`` have the numbers of the model ``by_hand``."""
    expected = mn.read_vensim(text=by_hand + END).run()
    got = model.run()
    for name in names:
        assert np.array_equal(got[name].to_numpy(), expected[name].to_numpy()), name


def test_a_macro_with_a_stock_keeps_a_copy_for_every_call():
    m = read(
        SMOOTHED + "x = STEP(10, 1) ~~|\nfast = MY SMOOTH(x, 2) ~~|\nslow=my_smooth(x+1, 4) ~~|"
    )
    assert list(m.macros) == ["MY_SMOOTH"]
    assert [e.name for e in m.macro_records["MY_SMOOTH"].elements] == ["result"]
    assert m.macro_records["MY_SMOOTH"].params == ("input", "delay_time")
    assert m.macro_records["MY_SMOOTH"].doc == "a smooth"
    same(
        m,
        "x = STEP(10, 1) ~~|\nfast = INTEG((x - fast) / 2, x) ~~|\n"
        "slow = INTEG((x + 1 - slow) / 4, x + 1) ~~|",
        "fast",
        "slow",
    )


def test_a_macro_may_stand_after_its_calls_and_call_a_later_macro():
    m = read(
        "y = OUTER(3) ~~|\n"
        ":MACRO: OUTER(x)\nOUTER = INNER(x) + INNER(2 * x) ~~|\n:END OF MACRO:\n"
        ":macro: INNER(x)\nINNER = x + part ~~|\npart = 10 ~~|\n:end of macro:\n"
    )
    assert m.run()["y"].iloc[0] == 29


def test_every_output_after_the_colon_is_a_macro_of_its_own():
    """moniac's macro returns one value: ``y = STATS(a, b : p, q)`` becomes three calls."""
    m = read(STATS + "y = 1 + STATS(3, 1 : top, bottom) ~~|\nz = top + bottom ~~|")
    assert list(m.macros) == ["STATS", "STATS_high", "STATS_low_b"]
    assert list(m.elements) == ["y", "top", "bottom", "z"]
    assert str(m["top"].equation) == "STATS_high(3, 1)"
    same(
        m,
        "s = INTEG(3 - 1, 1) ~~|\ny = 1 + s ~~|\ntop = MAX(s, 3) ~~|\n"
        "bottom = MIN(s, 1) + top ~~|\nz = top + bottom ~~|",
        *("y", "top", "bottom", "z"),
    )
    assert ("macro_outputs", "line 1", "STATS") in entries(m, "changed")
    assert not entries(m, "skipped")


def test_calls_with_outputs_inside_calls_and_inside_macros():
    m = read(STATS + "y = STATS(STATS(3, 1 : p, q), q * 2 : top, bottom) ~~|")
    same(
        m,
        "s = INTEG(3 - 1, 1) ~~|\np = MAX(s, 3) ~~|\nq = MIN(s, 1) + p ~~|\n"
        "y = INTEG(s - q * 2, q * 2) ~~|\ntop = MAX(y, s) ~~|\nbottom = MIN(y, q * 2) + top ~~|",
        *("y", "top", "bottom", "p", "q"),
    )
    inside = ":MACRO: USE(v)\nUSE = STATS(v, 1 : h, l) + 100 * h + l ~~|\n:END OF MACRO:\n"
    m = read(inside + STATS + "y = USE(3) ~~|")
    same(
        m,
        "s = INTEG(3 - 1, 1) ~~|\nh = MAX(s, 3) ~~|\ny = s + 100 * h + MIN(s, 1) + h ~~|",
        "y",
    )


def test_an_output_may_be_a_stock_rate_and_have_subscripts():
    m = read(
        "r: north, south ~~|\nx[r] = 3, 5 ~~|\n"
        + STATS
        + "y[r] = STATS(x[r], 1 : top[r], bottom[r]) ~~|\n"
        "s[r] = INTEG(top[r], 0) ~~|\n"
        "part[north] = STATS(x[north], 2 : p[north], q[north]) ~~|\n"
        "part[south] = 7 ~~|\np[south] = 8 ~~|\nq[south] = 9 ~~|"
    )
    assert m["top"].dims == ("r",)
    one = mn.read_vensim(text=STATS + "y = STATS(5, 1 : top, bottom) ~~|" + END).run()
    run = m.run()
    assert np.array_equal(run["y[south]"], one["y"])
    assert np.array_equal(run["top[south]"], one["top"])
    assert run["p[south]"].iloc[-1] == 8 and run["p[north]"].iloc[-1] == 8  # max(2 + 6, 3)


def test_what_draws_random_numbers_has_no_outputs():
    """Every output is computed in a copy, and a copy would draw other numbers."""
    noisy = ":MACRO: N(a : b)\nN = RANDOM UNIFORM(0, 1, a) ~~|\nb = N * 2 ~~|\n:END OF MACRO:\n"
    m = read(noisy + "y = N(1 : q) ~~|\nk = 1 ~~|")
    assert entries(m, "skipped") == [
        ("macro_random", "line 1", "N"),
        ("macro_call", "line 5", "y"),
        ("macro_call", "line 5", "q"),
    ]
    assert list(m.elements) == ["k"] and not m.macros
    m = read(STATS + "y = STATS(RANDOM UNIFORM(0, 1, 2), 1 : p, q) ~~|\nk = 1 ~~|")
    assert {e[0] for e in entries(m, "skipped")} == {"macro_random_argument"}
    drawn = ":MACRO: D(a)\nD = PINK NOISE(0, a, 3, 1) ~~|\n:END OF MACRO:\n"
    m = read(STATS + drawn + "y = STATS(D(1), 1 : p, q) ~~|\nz = D(1) ~~|")
    assert {e[0] for e in entries(m, "skipped")} == {"macro_random_argument"}
    assert list(m.elements) == ["z"]  # without outputs a macro may draw


def test_names_with_a_dollar_are_those_of_the_model():
    m = read(
        ":MACRO: T(a)\nT = a * Time$ + TIME STEP$ + INITIAL TIME$ + FINAL TIME$ + rate k$ ~~|\n"
        ":END OF MACRO:\n"
        ":MACRO: U(rate_k)\nU = T(rate k) * 2 ~~|\n:END OF MACRO:\n"
        "y = T(1) ~~|\nz = U(3) ~~|\nrate k = 5 + 1 ~~|"
    )
    assert m.macro_records["T"].params == ("a", "rate_k")
    # U hands on what T reads, and its own input of that name stays its own
    assert m.macro_records["U"].params == ("rate_k", "rate_k_2")
    same(
        m,
        "y = Time + 0.5 + 0 + 6 + 6 ~~|\nz = (3 * Time + 0.5 + 6 + 6) * 2 ~~|",
        *("y", "z"),
    )
    assert ("macro_parameter", "line 1", "T") in entries(m, "changed")
    assert not entries(m, "skipped")


def test_a_lookup_in_a_macro_from_the_model_or_as_an_argument():
    m = read(
        ":MACRO: L(a, curve)\nL = own(a) + tab$(a) * 10 + curve(a) * 100 ~~|\n"
        "own([(0,0)-(1,9)],(0,0),(1,1)) ~~|\n:END OF MACRO:\n"
        "tab((0,0),(1,2)) ~~|\nother((0,0),(1,3)) ~~|\ny = L(0.5, other) ~~|"
    )
    assert m.run()["y"].iloc[0] == 0.5 + 10 + 150
    assert m.elements["L_own"].kind == "lookup"
    assert ("macro_table", "line 3", "own") in entries(m, "changed")


@pytest.mark.parametrize(
    "name, call, function",
    [
        ("SMOOTH", "Smooth(1)", "SMOOTH3(4, 2)"),
        ("DELAY N", "DELAY N(1)", "DELAY3(4, 2)"),
        ("DELAYN", "DELAYN(1)", "DELAY N(4, 2, 4, 1)"),
        ("IF THEN ELSE", "if then_else(1)", "MAX(4, 2)"),
        ('"MAX"', '"MAX"(1)', "MIN(4, 7)"),
        ("GAME", "game(1)", "MAX(4, 2)"),
        ('"game"', "GAME (1)", "MAX(4, 2)"),
    ],
)
def test_a_macro_takes_the_calls_of_its_name_before_a_function(name, call, function):
    text = f":MACRO: {name}(x)\n{name} = x + 100 ~~|\n:END OF MACRO:\ny = {call} ~~|\n"
    m = read(text + f"z = {function} ~~|")
    assert m.run()["y"].iloc[-1] == 101 and m.run()["z"].iloc[-1] == 4
    (ident,) = m.macros
    assert mn.core.functions.canonical(ident) is None


def test_a_macro_and_a_variable_of_one_name():
    """A parenthesis after the name means the macro, and nothing else can."""
    m = read(":MACRO: FOO(x)\nFOO = x + 100 ~~|\n:END OF MACRO:\nfoo = FOO(1) ~~|\nb = foo+1 ~~|")
    assert m.run().iloc[0][["foo", "b"]].tolist() == [101, 102]
    assert ("name", "line 1", "FOO") in entries(m, "changed")  # it is FOO_2 in moniac


def test_the_inputs_of_a_macro_are_not_functions():
    m = read(":MACRO: M(max, step)\nM = max + STEP * 2 ~~|\n:END OF MACRO:\ny = M(1, 2) ~~|")
    assert m.run()["y"].iloc[0] == 5
    # an input with the name of a function that the macro calls: which one is it?
    m = read(":MACRO: M(step)\nM = step + STEP(1, 2) ~~|\n:END OF MACRO:\ny = M(1) ~~|\nk = 1 ~~|")
    assert [e[0] for e in entries(m, "skipped")] == [
        "macro_parameter_function",
        "macro_left_out",
        "macro_call",
    ]
    # an element of the macro is no table, so the call is the function
    m = read(":MACRO: M(a)\nM = step + STEP(1, 2) ~~|\nstep = a ~~|\n:END OF MACRO:\ny = M(5) ~~|")
    assert m.run()["y"].iloc[[0, -1]].tolist() == [5, 6]


def test_macros_and_subscripts():
    ranges = "r: a, b ~~|\nsub: a ~~|\nx[r] = 1, 2 ~~|\nk = 1 ~~|\n"
    plus = ":MACRO: M(v)\nM = v + 1 ~~|\n:END OF MACRO:\n"
    m = read(ranges + plus + "y[r] = M(x[r]) * x[b] ~~|\ntotal = M(SUM(x[r!])) ~~|\nz=M(x[a]) ~~|")
    assert m.run().iloc[0][["y[a]", "y[b]", "total", "z"]].tolist() == [4, 6, 4, 2]
    # state for every element
    m = read(ranges + SMOOTHED + "s[r] = MY SMOOTH(x[r] + Time, 2) ~~|")
    one = mn.read_vensim(text=SMOOTHED + "s = MY SMOOTH(2 + Time, 2) ~~|" + END).run()
    assert np.array_equal(m.run()["s[b]"], one["s"])


@pytest.mark.parametrize(
    "macro, what",
    [
        ("M(v)\nM = v[a] + 1 ~~|", "macro_subscript"),
        ("M(v[r])\nM = 1 ~~|", "macro_subscript"),
        ("M(v)\nM = w ~~|\nw[r] = 1 ~~|", "macro_subscript"),
        ("M(v)\nM = v ~~|\ninner: p, q ~~|", "macro_subscript"),
        ("M(v)\nM = SUM(v) ~~|", "macro_subscript"),
        ("M(v)\nM = v + x$ ~~|", "macro_outside"),
        ("M(v)\nM = v + r$ ~~|", "macro_outside"),
        ("M(v)\nM = INTEG(1, OK(v)) ~~|", "macro_initial"),
        ("M(v)\nM = QUEUE FIFO(v, 1) ~~|", "function_other"),
    ],
)
def test_what_a_macro_cannot_hold_leaves_it_and_its_callers_out(macro, what):
    text = (
        f"r: a, b ~~|\nx[r] = 1, 2 ~~|\nk = 1 ~~|\n:MACRO: {macro}\n:END OF MACRO:\n"
        ":MACRO: OK(v)\nOK = v ~~|\n:END OF MACRO:\n"
        ":MACRO: CALLER(v)\nCALLER = M(v) ~~|\n:END OF MACRO:\ny = CALLER(1) ~~|\nz = OK(1) ~~|"
    )
    m = read(text)
    skipped = entries(m, "skipped")
    assert skipped[0][0] == what
    assert [e[0] for e in skipped[-2:]] == ["macro_call", "macro_call"]
    assert list(m.macros) == ["OK"] and "y" not in m.elements and "z" in m.elements
    with pytest.raises(mn.ParseError):
        mn.read_vensim(text=text + END, strict=True)


def test_calls_that_moniac_cannot_hold_leave_the_variable_out():
    plus = "r: a, b ~~|\nx[r] = 1, 2 ~~|\n:MACRO: M(v)\nM = v + 1 ~~|\n:END OF MACRO:\n"
    m = read(plus + "y = SUM(M(x[r!])) ~~|\ns = INTEG(1, M(2)) ~~|")
    assert [e[:2] for e in entries(m, "skipped")] == [
        ("macro_sum", "line 6"),
        ("macro_initial", "line 7"),
    ]


def test_a_mark_in_a_description_or_a_comment_is_text():
    m = read(
        ":MACRO: M(x) {what\n:MACRO: is}\nM = x ~ :MACRO: ~ a :MACRO: and :END OF MACRO: |\n"
        ":END OF MACRO:\ny = M(2) ~ ~ see :MACRO: M |"
    )
    assert m.run()["y"].iloc[0] == 2
    assert m["y"].doc == "see :MACRO: M"
    # the lines after a mark that goes over line breaks (M10)
    for comment in ("{ :\n\n\nMACRO: }\n", "{ :END\n\nOF\nMACRO: }\n", "{a\n:MACRO: b\n}\n"):
        line = comment.count("\n") + 2
        with pytest.raises(mn.ParseError, match=f"^line {line}: 'k' is defined twice") as caught:
            mn.read_vensim(text=comment + "k = 1 ~~|\nk = 2 ~~|\n" + END)
        assert caught.value.line == line


@pytest.mark.parametrize(
    "text, line, words",
    [
        (":MACRO: M(x)\nM = x ~~|\n:END OF MACRO:\n:MACRO: m(x)\nM = x ~~|", 4, "twice"),
        ("k = 1 ~~|\n:MACRO: M(x)\n:MACRO: Q(x)\nQ = x ~~|", 3, "inside"),
        ("k = 1 ~~|\n:MACRO: M(x)\nM = x ~~|", 2, "no ':END OF MACRO:'"),
        ("k = 1 ~~|\n:END OF MACRO:", 2, "ends no macro"),
        ("k = 1 ~~|\n:MACRO: (x)\nM = x ~~|\n:END OF MACRO:", 2, "cannot read"),
        (":MACRO: M\nM = x ~~|\n:END OF MACRO:", 1, "cannot read"),
        (":MACRO: M(x : )\nM = x ~~|\n:END OF MACRO:", 1, "cannot read"),
        (":MACRO: M(x : y : z)\nM = x ~~|\n:END OF MACRO:", 1, "cannot read"),
        (":MACRO: M(x, )\nM = x ~~|\n:END OF MACRO:", 1, "cannot read"),
        (":MACRO: M(x-y)\nM = x ~~|\n:END OF MACRO:", 1, "double quotes"),
        (":MACRO: M(x, X)\nM = x ~~|\n:END OF MACRO:", 1, "twice"),
        (":MACRO: M(x)\nM = x ~~|\nx = 1 ~~|\n:END OF MACRO:", 3, "twice"),
        (":MACRO: M(x)\nK = x ~~|\n:END OF MACRO:", 1, "no equation for 'M'"),
        (":MACRO: M(x : y)\nM = x ~~|\n:END OF MACRO:", 1, "no equation for 'y'"),
        (":MACRO: M(x)\nM = x + other ~~|\n:END OF MACRO:\nother = 1 ~~|", 2, "'other'"),
        (":MACRO: M(x)\nM = other$ ~~|\n:END OF MACRO:", 2, "'other\\$'"),
        (':MACRO: M("x-y")\nM = x_y ~~|\n:END OF MACRO:', 2, "'x_y'"),
        (":MACRO: M(x)\nM = NOTHING(x) ~~|\n:END OF MACRO:", 2, "'NOTHING'"),
        (":MACRO: M(x)\nM = _PINK_WHITE(x) ~~|\n:END OF MACRO:", 2, "_PINK_WHITE"),
        (":MACRO: M(x)\nM = x + * 2 ~~|\n:END OF MACRO:", 2, "syntax"),
        (":MACRO: M(x)\nM = \u0663 ~~|\n:END OF MACRO:", 2, "\u0663"),
        (":MACRO: M(x)\nM = x * 1\u0663 ~~|\n:END OF MACRO:", 2, "1\u0663"),
        (":MACRO: M(x)\nM = t(x) ~~|\nt((0,0),(1,\u0663)) ~~|\n:END OF MACRO:", 3, "lookup"),
        (":MACRO: M(x)\nM = Q(x) ~~|\n:END OF MACRO:\n:MACRO: Q(x)\nQ = M(x) ~~|\n:END OF MACRO:", 1, "calls itself"),
        (":MACRO: M(x)\nM = x ~~|\n:END OF MACRO:\nm((0,0),(1,1)) ~~|", 4, "twice"),
        (":MACRO: M(x)\nM = x ~~|\n:END OF MACRO:\ny = M(1, 2) ~~|", 4, "takes 1 inputs"),
        (":MACRO: M(x)\nM = x ~~|\n:END OF MACRO:\ny = M() ~~|", 4, "takes 1 inputs"),
        (":MACRO: M(x)\nM = x ~~|\n:END OF MACRO:\ny = M(1 : z) ~~|", 4, "0 outputs"),
        (STATS + "y = STATS(1, 2) ~~|", 6, "2 outputs"),
        (STATS + "y = STATS(1, 2 : p) ~~|", 6, "names 1"),
        (STATS + "y = STATS(1, 2 : p, ) ~~|", 6, "cannot read"),
        (STATS + "y = STATS(1, 2 : p, q) ~~|\np = 1 ~~|", 7, "twice"),
        (':MACRO: "MY-M"(x)\n"MY-M" = x ~~|\n:END OF MACRO:\ny = MY_M(1) ~~|', 4, "'MY_M'"),
        ("k = 1\n:MACRO: M(x)\nM = x ~~|\n:END OF MACRO:", 1, "cannot read"),
    ],
)  # fmt: skip
def test_a_macro_that_the_file_writes_wrongly_is_an_error_with_its_line(text, line, words):
    with pytest.raises(mn.ParseError, match=words) as info:
        mn.read_vensim(text=text + "\n" + END)
    assert info.value.line == line and f"line {line}:" in str(info.value)
    mn.set_lang("ko")
    with pytest.raises(mn.ParseError, match=f"^{line}번째 줄: "):
        mn.read_vensim(text=text + "\n" + END)


# --------------------------------------------------------------------------
# what the review of the macros found (docs/blueprint/tasks/T11-modules-macros.md)
# --------------------------------------------------------------------------


def macro(header: str, *equations: str) -> str:
    return f":MACRO: {header}\n" + "".join(f"{e} ~~|\n" for e in equations) + ":END OF MACRO:\n"


def refused(text: str, line: int, *words: str) -> str:
    """The message, in English, of the error with ``line`` that ``text`` ends in; both
    languages have the words between quotes."""
    said = {}
    for lang, start in (("ko", f"{line}번째 줄: "), ("en", f"line {line}: ")):
        mn.set_lang(lang)
        try:
            with pytest.raises(mn.ParseError) as caught:
                mn.read_vensim(text=text + END)
        finally:
            mn.set_lang("en")
        said[lang] = str(caught.value)
        assert caught.value.line == line, said[lang]
        assert said[lang].startswith(start), said[lang]
    for word in words:
        assert word in said["en"], said["en"]
    return said["en"]


TAB = "tab((0,0),(1,5)) ~~|\nk = 50 ~~|\n"
Q = macro("Q(x)", "Q = x + 1000")


def test_a_macro_named_game_inside_a_macro_and_a_table_named_game():
    """M01, M14: ``GAME(x)`` is ``x`` only where no macro and no table has the name."""
    m = read(macro("GAME(x)", "GAME = x + 100") + macro("W(x)", "W = GAME(x) * 2") + "y=W(1) ~~|")
    assert m.run()["y"].iloc[0] == 202
    m = read("game((0,0),(1,5)) ~~|\ny = GAME(1) ~~|")
    assert m.run()["y"].iloc[0] == 5
    m = read(macro("M(a)", "M = GAME(a)", "Game((0,0),(1,7))") + "y = M(1) + GAME(3) ~~|")
    assert m.run()["y"].iloc[0] == 10
    m = read(macro("M(a)", "M = GAME(a + 1) * 2") + "y = M(1) ~~|")
    assert m.run()["y"].iloc[0] == 4


@pytest.mark.parametrize(
    "text, meant",
    [
        # the name of a macro of the file and ...
        (Q + macro("M(a)", "M = Q(a)", "Q((0,0),(1,5))"), (6, "'Q' is defined twice")),  # a table
        (Q + macro("M(a, Q)", "M = Q(a) + Q"), (4, "'Q'", "'M'", "input", "macro of the file")),
        (Q + macro("M(a, Q)", "M = a + Q"), 3),  # an input that nothing calls is an input
        (Q + macro("M(a)", "M = Q(a) + Q", "Q = 3"), 1004),  # a variable cannot be called
        (Q + macro("M(a : Q)", "M = Q(a) + Q", "Q = 3"), 1004),  # nor can an output
        (macro("MAX(x)", "MAX = x + 1000") + macro("M(a)", "M = MAX(a)"), 1001),  # a function
        # the name of a function and ...
        (macro("M(a)", "M = MAX(a)", "max((0,0),(1,5))"), 5),  # a table of the macro
        (macro("M(a)", "M = MAX(a, 0) + MAX", "max = 3"), 4),  # a variable
        (macro("M(a : max)", "M = MAX(a, 0) + MAX", "max = 3"), 4),  # an output
        (macro("M(a, max)", "M = MAX(a, 0) + max"), "macro_parameter_function"),  # an input
        (macro("M(a, max)", "M = a + max"), 3),
        # two names of one macro
        (macro("M(a, t)", "M = t(a)", "t((0,0),(1,5))"), (3, "'t' is defined twice")),
        (macro("M(a, t)", "M = a", "t = 1"), (3, "'t' is defined twice")),
        (macro("M(a)", "M = a", "t = 1", "t((0,0),(1,5))"), (4, "'t' is defined twice")),
        (macro("M(a : a)", "M = a"), (1, "twice")),
        # the name of a table of the model
        (TAB + macro("M(a, tab)", "M = a + tab"), 3),
        (TAB + macro("M(a)", "M = tab$(a)", "tab = 3"), 5),
        (TAB + macro("M(a)", "M = tab(a)"), (4, "'tab' is no variable of the macro")),
    ],
)  # fmt: skip
def test_what_a_name_means_in_a_macro_where_two_things_have_it(text, meant):
    """M02, M15 and the table of the guide: a number, an error or an entry, and never
    another meaning without a word."""
    header = text[text.index(":MACRO: M(") :].split("\n")[0]
    given = "1, 2" if "," in header else "1"
    call = f"y = M({given}{' : p' if ' : ' in header else ''}) ~~|"
    if isinstance(meant, tuple):
        refused(text + call, *meant)
    elif isinstance(meant, str):
        assert entries(read(text + call + "\nz = 1 ~~|"), "skipped")[0][0] == meant
    else:
        assert read(text + call).run()["y"].iloc[0] == meant


def test_an_input_that_is_a_macro_of_the_file_is_not_called_with_outputs_either():
    """M15: the value came from the input and the output from the macro."""
    q = macro("Q(x : o)", "Q = x + 1000", "o = x * 100")
    said = refused(
        TAB + q + macro("M(a, Q)", "M = Q(a : loc) + loc") + "y = M(1, tab) ~~|", 7, "'Q'", "'M'"
    )
    assert "Give the input another name" in said


@pytest.mark.parametrize(
    "text",
    [
        macro("M(a)", "M = a") + 'y = [(")-(1)] 5 + "\0009"(1) + 1 [(")-(1)] ~~|',
        macro("M(a)", "M = a") + 'y = [(")-(1)] 5 + "\000x"(1) + 1 [(")-(1)] ~~|',
        macro("M(a)", "M = a") + macro("W(a)", 'W = [(")-(1)] 5 + "\0009"(a) + 1 [(")-(1)]'),
        macro("M(a : o)", "M = a", "o = a")
        + 'z=M(1 : p) ~~|\ny = [(")-(1)] "\0000"(7) [(")-(1)] ~~|',
        macro("M(a : o)", "M = a", "o = a") + macro('W(x, "\0000")', "W = M(x : loc) + loc"),
        "y = 1 ~ ~ a note\000 |",
        "{\n\000}y = 1 ~~|",
    ],
)
def test_the_character_that_the_reader_keeps_for_itself_is_in_no_file(text):
    """M03, M08: the form in which the reader writes the call of an output."""
    refused(text, text[: text.index("\0")].count("\n") + 1, "U+0000")


@pytest.mark.parametrize("key", ["9", "x", "", "-1", "\u0661", "9" * 5000])
def test_a_number_of_no_output_is_an_error_where_it_is_used_too(key):
    from moniac.io.report import ImportReport
    from moniac.io.vensim import Reader

    reader = Reader(
        macro("M(a : o)", "M = a", "o = a") + "y = M(1 : p) ~~|" + END, ImportReport("vensim")
    )
    reader.read()
    with pytest.raises(mn.ParseError, match="^line 7: "):
        reader.macros.target(f'"\0{key}"', 7)


@pytest.mark.parametrize(
    "text, value",
    [
        # Q got one more parameter, so a call of it gets one more argument; the input does not
        ("k = 50 ~~|\n" + macro("Q 2(x)", "Q 2 = x + k$") + macro("M(a, Q_2)", "M = a + Q 2"), 3),
        (TAB + macro("OUT(v : o)", "OUT = v + k$", "o = v * 100")
         + macro("M(x, OUT o)", "M = OUT o(x)") + "y = M(1, tab) ~~|\nz = OUT(1 : p) ~~|", 5),
        (TAB + macro("tab 2(x)", "tab 2 = x + 1000 + k$")
         + macro("M(a, tab)", "M = tab(a) + tab$(a)") + "y = M(1, tab) ~~|", 10),
        ("k = 50 ~~|\n" + macro("Q(x)", "Q = x + k$") + macro("M(a, Q)", "M = Q(a)"), (5, "'Q'")),
        (macro("Q(x)", "Q = t(x)", "t((0,0),(1,9))") + macro("M(a, Q)", "M = Q(a)"), (5, "'Q'")),
        (TAB + macro("Q(x, M)", "Q = M(x)") + macro("M(a, Q)", "M = Q(a)"), (3, "'M'", "'Q'")),
        # the tests for a call of a macro are asked of calls of a macro only: a random
        # number, the initial value of a stock, a sum over a subscript
        (TAB + macro("OUT(v : o)", "OUT = v", "o = v * 100")
         + macro("DRAW(v)", "DRAW = v + RANDOM UNIFORM(0, 1, 1)")
         + macro("M(x, DRAW 2 : u)", "M = DRAW 2(x)", "u = x") + "y = M(1, tab : q) ~~|", 5),
        (TAB + macro("OUT(v : o)", "OUT = v + k$", "o = v * 100")
         + macro("M(x, OUT o)", "M = INTEG(0, OUT o(x))") + "y = M(1, tab) ~~|", 5),
        (TAB + macro("DRAW(v)", "DRAW = v + RANDOM UNIFORM(0, 1, 1)")
         + macro("M(x : u)", "M = tab$(x)", "u = DRAW table(x)", "DRAW table((0,0),(1,8))")
         + "y = M(1 : q) + q ~~|", 13),
    ],
)  # fmt: skip
def test_a_call_means_what_its_name_meant_when_it_was_read(text, value):
    """M16: the reader asked for the macro again by the identifier of the call, which an
    input, an added parameter or a table of the macro could have as well."""
    if isinstance(value, tuple):
        refused(text, *value)
        return
    if "\ny = " not in text:
        text += "y = M(1, 2) ~~|"
    m = read(text)
    assert not entries(m, "skipped") and m.run()["y"].iloc[0] == value
    names = {name.lower() for name in m.macros}
    for record in m.macro_records.values():
        assert not names & {n.lower() for n in (*record.params, *(e.name for e in record.elements))}


@pytest.mark.parametrize(
    "block",
    [
        macro("M(a)", "M = a", "tab[r]((0,0),(1,1))"),
        macro("M(a)", "M = a", "w[a] = 1", "w[b] = 2"),
        macro("M(q)", "M = q + ELMCOUNT(r)"),
        macro("M(q)", "M = q + a"),
        macro("M(q)", "M = q", "w[r] = other", "z = nothing here"),
    ],
)
def test_subscripts_in_a_macro_leave_it_out(block):
    """M09: these were an error about a name that is defined twice or not at all."""
    m = read("r: a, b ~~|\nx[r] = 3, 5 ~~|\n" + block + "y = M(1) ~~|\nk = 1 ~~|")
    assert [e[0] for e in entries(m, "skipped")] == [
        "macro_subscript",
        "macro_left_out",
        "macro_call",
    ]
    assert list(m.elements) == ["x", "k"]


def test_an_element_of_the_model_with_a_dollar_leaves_the_macro_out():
    m = read(
        "r: a, b ~~|\nx[r] = 3, 5 ~~|\n" + macro("M(q)", "M = q + a$") + "y = M(1) ~~|\nk=1 ~~|"
    )
    assert entries(m, "skipped")[0][0] == "macro_outside"


OUT = macro("OUT(v : o)", "OUT = v + 1", "o = v * 100")


def test_the_outputs_that_a_call_names():
    """M11."""
    ranges = "r: a, b ~~|\nx[r] = 3, 5 ~~|\n"
    for spaced in (
        'y = OUT(1 : "p[1]") ~~|',
        'y = OUT(1 :"p[1]") ~~|',
        'y = OUT(1 :\n "p[1]" ) ~~|',
    ):
        assert read(OUT + spaced + "\nz = 1 ~~|").run()["p_1"].iloc[0] == 100
    refused(ranges + OUT + "y[r] = OUT(x[r] : p[r] :EXCEPT: [a]) ~~|", 7, "cannot read")
    refused(OUT + 'y = OUT(1 : p") ~~|', 5, "cannot read")
    refused(OUT + 'y = OUT(1 : "p" q) ~~|', 5, "cannot read")
    for name in ("FINAL TIME", "initial_time", '"TIME STEP"', "Saveper", "Time", '"time"'):
        refused(OUT + f"y = OUT(1 : {name}) ~~|", 5, name.strip('"'), "setting of the time")


@pytest.mark.parametrize(
    "body, instead",
    [
        ("5 # + Time", "outside quotes"),
        ("1 if x > 1 else 2", "IF THEN ELSE(c, a, b)"),
        ("(1) if (x) else (2)", "IF THEN ELSE(c, a, b)"),
        ("MAX(1, 2,)", "a comma with nothing after it"),
        ("MAX(1, 2 , )", "a comma with nothing after it"),
        ("x ** 2", "'**', which is no text of Vensim. Vensim writes ^"),
        ("7 // 2", "INTEGER(a / b)"),
        ("7 % 2", "MODULO(a, b)"),
        ("IF THEN ELSE(x == 1, 2, 3)", "Vensim writes ="),
        ("IF THEN ELSE(x != 1, 2, 3)", "Vensim writes <>"),
        ("1_000", "Vensim writes 1000"),
        ("x + 1_0.5", "Vensim writes 10.5"),
        ("not (x)", ":NOT:"),
        ("(x) and (1)", ":AND:"),
        ("(x) or (1)", ":OR:"),
    ],
)
def test_text_that_only_python_reads_is_no_vensim(body, instead):
    """M14: the parser of moniac's equations takes these, and Vensim does not."""
    refused(f"x = 2 ~~|\ny = {body} ~~|", 2, "'y'", instead)
    refused(macro("M(x)", f"M = {body}") + "y = M(2) ~~|", 2, "'M'", instead)


def test_vensim_text_that_looks_like_that_is_read():
    for body, value in (
        ("if then else(x > 1 :and: :not: (x > 5), 5, 2)", 5),
        ("IF THEN ELSE(x<>1 :AND: x>=2 :Or: x<=0, 5, 2)", 5),
        ('"a # b" + "x ** 2" + or + "if"', 10),
        ("x_1 + x 1", 14),
        ("MODULO(7, 2) + 2^3 {a # b, }", 9),
    ):
        names = '"a # b" = 1 ~~|\n"x ** 2" = 2 ~~|\nor = 3 ~~|\n"if" = 4 ~~|\nx_1 = 7 ~~|\n'
        m = read(names + f"x = 2 ~ percent % ~ no # note, not and 1_000 |\ny = {body} ~~|")
        assert m.run()["y"].iloc[0] == value, body
    for text in ("t((0,0),(1_0,1)) ~~|", "r: a, b ~~|\nx[r] = 1_0, 2 ~~|"):
        with pytest.raises(mn.ParseError, match="line"):
            mn.read_vensim(text=text + END)


@pytest.mark.parametrize(
    "body, value",
    [
        ("if then else(x > 1 :and: :not: (x > 5), 5, 2)", 5),
        ("If Then Else(x > 1, 5, 2)", 5),
        ("IF THEN ELSE(x > 1, 5, 2)", 5),
        ("sample if true(x > 1, x * 3, 0)", 6),
        ("Sample If True(x > 1, x * 3, 0)", 6),
        ("delay fixed(x, 1, 7) + pulse train(0, 1, 2, 9)", 8),
    ],
)
def test_a_function_of_several_words_is_read_in_any_case_in_a_macro_too(body, value):
    """Vensim's names ignore case, and some of its functions hold the words ``if`` and
    ``else``: in a macro they are the function, as in an equation of the model, and no
    text of Python."""
    in_model = read(f"x = 2 ~~|\ny = {body} ~~|")
    in_macro = read(macro("M(x)", f"M = {body}") + "x = 2 ~~|\ny = M(x) ~~|")
    assert in_model.run()["y"].iloc[0] == value, body
    assert np.array_equal(in_macro.run()["y"].to_numpy(), in_model.run()["y"].to_numpy()), body
    # the word alone, in front of a parenthesis, is still no function of Vensim
    for word, instead in (("not", ":NOT:"), ("if", "IF THEN ELSE"), ("or", ":OR:")):
        refused(macro("M(x)", f"M = {word} (x)") + "y = M(2) ~~|", 2, "'M'", instead)


def test_the_entry_for_the_variables_that_a_macro_reads_names_all_of_them():
    m = read("k = 1 ~~|\nj = 2 ~~|\n" + macro("M()", "M = k$ + j$") + "y = M() ~~|")
    (entry,) = [e for e in m.meta["import"]["entries"] if e["what"] == "macro_parameter"]
    assert "k, j" in entry["message"]["en"] and "k, j" in entry["message"]["ko"]


def test_an_error_in_a_made_variable_of_the_model_has_its_line():
    """The lines of every element go to the check of the macros, not of the first only."""
    text = macro("M(a)", "M = " + " + ".join(["a"] * 60)) + "s = INTEG(M(1), 0) ~~|\n"
    import moniac.core.macros as core

    old, core.MAX_ELEMENTS = core.MAX_ELEMENTS, 0
    try:
        refused(text, 4)
    finally:
        core.MAX_ELEMENTS = old
