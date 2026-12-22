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
