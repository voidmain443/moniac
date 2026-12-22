"""Vensim's functions whose names moniac has too, as the Vensim reader takes them.

A file is never read with another meaning in silence: a call is moniac's function where
the specification gives it Vensim's meaning and order of arguments, and an entry of the
import report otherwise (FN-CONVEYOR-1, FN-QUEUE-1, FN-DIM-5, FN-DIM-6, FN-ALLOC-1).
"""

from __future__ import annotations

import pytest

import moniac as mn
from moniac.core import expr
from moniac.io import vensim_functions as vf

END = "\nINITIAL TIME = 0 ~~|\nFINAL TIME = 4 ~~|\nTIME STEP = 1 ~~|\nSAVEPER = TIME STEP ~~|\n"
# Vensim's names with blanks that the equation parser knew before T18, and names of values
BEFORE = {
    "IF THEN ELSE",
    "DELAY FIXED",
    "RANDOM NORMAL",
    "RANDOM UNIFORM",
    "PULSE TRAIN",
    "WITH LOOKUP",
    "SAMPLE IF TRUE",
    "PINK NOISE",
    "TIME STEP",
    "INITIAL TIME",
    "FINAL TIME",
}
RANGE = "r: a, b, c ~~|\nq: d, e ~~|\nx[r] = 3, 1, 2 ~~|\ns[r] = 2, 0, 1 ~~|\n"
GRID = RANGE + "g[q,r] = 3, 1, 2; 5, 9, 4 ~~|\np[r] = 1, 2, 3 ~~|\n"


def read(text: str) -> mn.Model:
    return mn.read_vensim(text + END)


def skipped(model: mn.Model) -> list[tuple[str, str]]:
    entries = model.meta["import"]["entries"]
    return [(e["what"], e["name"]) for e in entries if e["action"] == "skipped"]


def equation(model: mn.Model, name: str) -> mn.ir.Expr | None:
    return next(e.equation for e in model.to_ir().elements if e.name == name)


def last(model: mn.Model) -> dict[str, float]:
    return model.run().iloc[-1].to_dict()


def test_every_name_with_blanks_is_decided_for_vensim():
    names = {name.replace(" ", "_") for name in set(expr._MULTIWORD) - BEFORE}
    assert len(names) == 19
    decided = set(vf.OTHER_MEANING) | set(vf.ARGUMENTS)
    assert names == decided, "say in io/vensim_functions.py how Vensim's function is read"
    assert not set(vf.OTHER_MEANING) & set(vf.ARGUMENTS)


@pytest.mark.parametrize(
    "call",
    ["DELAY CONVEYOR(inflow, 3, 5)", "QUEUE FIFO(inflow, 2)", "delay_conveyor(inflow, 3, 5)"],
)
def test_the_conveyor_and_the_queue_of_vensim_are_not_moniacs(call):
    text = f"inflow = 1 ~~|\ny = {call} ~~|\nz = inflow * 2 ~~|"
    m = read(text)
    assert skipped(m) == [("function_other", "y")]
    assert "y" not in m.elements and last(m) == {"z": 2.0}
    entry = m.meta["import"]["entries"][0]["message"]
    shown = vf.shown(call.split("(")[0])
    assert f"'y' calls {shown}" in entry["en"] and "conveyor and queue" in entry["en"]
    assert shown in entry["ko"] and entry["ko"].endswith("뺐습니다")
    with pytest.raises(mn.ParseError, match=shown):
        mn.read_vensim(text + END, strict=True)


def test_a_variable_of_the_file_with_such_a_name_is_the_variable():
    m = read("Queue Fifo((0,0),(1,2)) ~~|\ny = Queue Fifo(0.5) ~~|")
    assert skipped(m) == [] and last(m) == {"y": 1.0}


def test_functions_with_vensims_meaning_are_read():
    m = read(
        "inflow = 3 ~~|\nt((0,0),(1,2),(2,3)) ~~|\n"
        "a = ACTIVE INITIAL(inflow * 2, 7) ~~|\n"
        "f = LOOKUP FORWARD(t, 0.5) ~~|\nb = LOOKUP BACKWARD(t, 0.5) ~~|\n"
        "i = LOOKUP INVERT(t, 2.5) ~~|\narea = LOOKUP AREA(t, 0, 2) ~~|\n"
        "e = RANDOM EXPONENTIAL(0, 10, 0, 1, 3) ~~|\n"
        "po = RANDOM POISSON(0, 10, 2, 0, 1, 3) ~~|\n"
        "ga = RANDOM GAMMA(0, 10, 2, 0, 1, 3) ~~|\n"
        "be = RANDOM BETA(0, 1, 2, 3, 0, 1, 3) ~~|\n"
        "bi = RANDOM BINOMIAL(0, 10, 0.5, 4, 0, 1, 3) ~~|\n"
        "w = RANDOM WEIBULL(0, 10, 2, 0, 1, 3) ~~|\n"
        "tr = RANDOM TRIANGULAR(0, 10, 1, 2, 3, 3) ~~|"
    )
    assert skipped(m) == []
    out = last(m)
    assert (out["a"], out["f"], out["b"], out["i"], out["area"]) == (6, 2, 0, 1.5, 3.5)
    same = mn.parse(
        "aux e = RANDOM_EXPONENTIAL(0, 10, 0, 1, 3)\naux tr = RANDOM_TRIANGULAR(0, 10, 1, 2, 3, 3)\n"
        "aux be = RANDOM_BETA(0, 1, 2, 3, 0, 1, 3)\n",
    )
    for name in ("e", "tr", "be"):
        assert equation(m, name) == equation(same, name)
        assert 0 <= out[name] <= 10


@pytest.mark.parametrize(
    ("call", "expected"),
    [
        ("ACTIVE INITIAL(1)", 2),
        ("LOOKUP AREA(t, 0)", 3),
        ("RANDOM EXPONENTIAL(0, 10, 0, 1)", 5),  # Vensim always writes the seed
        ("RANDOM TRIANGULAR(0, 10, 1, 2, 3)", 6),
        ("VECTOR SELECT(s[r!], x[r!], 0, 0)", 5),
        ("ALLOCATE BY PRIORITY(x[r], x[r], 1, 4)", 5),  # moniac's own four are not Vensim's
        ("GET DATA AT TIME(t)", 2),
    ],
)
def test_a_call_with_another_number_of_arguments_than_vensims_is_reported(call, expected):
    m = read(RANGE + f"t((0,0),(1,2)) ~~|\ny = {call} ~~|")
    assert skipped(m) == [("function_arguments", "y")]
    message = m.meta["import"]["entries"][0]["message"]
    assert f"Vensim's function takes {expected}" in message["en"]
    assert f"{expected}개입니다" in message["ko"]


def test_fn_dim_5_vector_select_of_vensim_weights_with_the_selection():
    # Vensim's actions 0 to 4: sum, product, smallest, largest and mean of selection * x
    weighted = [8, 12, 2, 6, 4]
    plain = [5, 6, 2, 3, 2.5]  # its actions 6 to 10: the same of x, moniac's 0 to 4
    for action, value in [*enumerate(weighted), *enumerate(plain, start=6)]:
        m = read(RANGE + f"y = VECTOR SELECT(s[r!], x[r!], -1, {action}, 0) ~~|")
        assert skipped(m) == [] and last(m)["y"] == value, action
    m = read(RANGE + "y = VECTOR SELECT(s[r!], x[r!], -1, 0, 0) ~~|")
    assert str(equation(m, "y")) == "VECTOR_SELECT(s[r!], s[r!] * x[r!], -1, 0)"
    m = read(RANGE + "y = VECTOR SELECT(s[r!], x[r!], -1, 8, 0) ~~|")
    assert str(equation(m, "y")) == "VECTOR_SELECT(s[r!], x[r!], -1, 2)"
    m = read(RANGE + "n[r] = 0, 0, 0 ~~|\ny = VECTOR SELECT(n[r!], x[r!], -1, 3, 0) ~~|")
    assert last(m)["y"] == -1  # nothing selected: the value for that


@pytest.mark.parametrize(
    ("arguments", "what"),
    [
        ("-1, 5, 0", "vector_select_action"),  # the product of x ^ selection
        ("-1, 11, 0", "vector_select_action"),
        ("-1, 2.5, 0", "vector_select_action"),
        ("-1, Time + 6, 0", "vector_select_action"),  # computed during the run
        ("-1, x[a], 0", "vector_select_action"),
        ("-1, 2, 1", "vector_select_error"),  # Vensim stops the run; moniac does not
        ("-1, 2, 3", "vector_select_error"),
        ("-1, 2, x[a]", "vector_select_error"),
    ],
)
def test_fn_dim_5_a_vector_select_that_moniac_cannot_mean_is_reported(arguments, what):
    m = read(RANGE + f"y = VECTOR SELECT(s[r!], x[r!], {arguments}) ~~|")
    assert skipped(m) == [(what, "y")] and "y" not in m.elements
    message = m.meta["import"]["entries"][0]["message"]
    assert "VECTOR SELECT" in message["en"] and message["ko"].endswith("뺐습니다")


def test_fn_dim_6_sort_order_and_rank_work_along_the_last_subscript():
    m = read(
        GRID + "o[r] = VECTOR SORT ORDER(x[r], 1) ~~|\nk[r] = VECTOR RANK(x[r], 1) ~~|\n"
        "og[q,r] = VECTOR SORT ORDER(g[q,r], 1) ~~|\nkg[q,r] = VECTOR RANK(g[q,r], -1) ~~|\n"
        "part[d,r] = VECTOR RANK(g[d,r], 1) ~~|\npart[e,r] = VECTOR RANK(g[e,r], 0) ~~|"
    )
    assert skipped(m) == []
    assert str(equation(m, "og")) == "VECTOR_SORT_ORDER(g[q, r!], 1)"
    df = m.run().iloc[-1]
    assert [df[f"o[{e}]"] for e in "abc"] == [1, 2, 0]  # counted from 0, as in Vensim
    assert [df[f"k[{e}]"] for e in "abc"] == [3, 1, 2]  # counted from 1
    assert [df[f"og[e,{e}]"] for e in "abc"] == [2, 0, 1]
    assert [df[f"kg[d,{e}]"] for e in "abc"] == [1, 3, 2]  # descending
    assert [df[f"part[d,{e}]"] for e in "abc"] == [3, 1, 2]
    assert [df[f"part[e,{e}]"] for e in "abc"] == [2, 1, 3]


@pytest.mark.parametrize(
    "definition",
    [
        "y[r] = VECTOR RANK(x[r] * 2, 1)",  # not a variable: no last subscript
        "y[q] = VECTOR RANK(g[q,a], 1)",  # the last subscript is one element
        "y[q,r] = VECTOR SORT ORDER(g[q!,r], 1)",  # a mark of the file elsewhere
        "y[q] = VECTOR SORT ORDER(g[q,r], 1)",  # the left side lacks the range
        "y[r] = ALLOCATE BY PRIORITY(x[r] + 1, p[r], 3, 1, 4)",
    ],
)
def test_fn_dim_6_a_call_along_something_else_is_reported(definition):
    m = read(GRID + definition + " ~~|")
    assert skipped(m) == [("vector_along", "y")]
    message = m.meta["import"]["entries"][0]["message"]
    assert "last subscript" in message["en"] and "마지막 첨자" in message["ko"]


def test_fn_alloc_1_allocate_by_priority_takes_vensims_five_arguments():
    m = read(
        GRID + "y[r] = ALLOCATE BY PRIORITY(x[r], p[r], ELMCOUNT(r), 1, 4) ~~|\n"
        "z[q,r] = ALLOCATE BY PRIORITY(g[q,r], p[r], 3, 1, 4) ~~|"
    )
    assert skipped(m) == []
    assert str(equation(m, "z")) == "ALLOCATE_BY_PRIORITY(g[q, r!], p, 3, 1, 4)"
    same = mn.parse(
        "dim r: a, b, c\ndim q: d, e\nconst g[q, r] = 3, 1, 2; 5, 9, 4\nconst p[r] = 1, 2, 3\n"
        "aux z[q, r] = ALLOCATE_BY_PRIORITY(g[q, r!], p, 1, 4)\n",
    )
    ours, theirs = last(m), last(same)
    assert all(ours[column] == theirs[column] for column in theirs if column.startswith("z["))
    assert sum(last(m)[f"y[{e}]"] for e in "abc") == pytest.approx(4)


@pytest.mark.spec("LANG-EXPR-3")
def test_comparisons_in_a_row_need_parentheses_in_a_vensim_file():
    """Vensim's documentation gives the comparisons one level and says nothing of how a
    row of them is grouped; in moniac the same text is a chain. No silent choice."""
    for row in ("3 > 2 > 1", "1 = 1 > 0", "0 < Time <= 4", "a <> 1 = 1"):
        with pytest.raises(mn.ParseError, match=r"line 2: .*'y' has comparisons in a row"):
            read(f"a = 1 ~~|\ny = IF THEN ELSE({row}, 1, 0) ~~|")
    cases = {
        "(3 > 2) > 1": 0,
        "3 > (2 > 1)": 1,
        "3 > 2 :AND: 2 > 1": 1,
        "(0 < Time) = 1": 1,
    }
    for text, value in cases.items():
        m = read(f"y = IF THEN ELSE({text}, 1, 0) ~~|")
        assert last(m)["y"] == value, text
        assert last(mn.parse(m.to_markdown()))["y"] == value, text


@pytest.mark.spec("LANG-LIMIT-1")
def test_a_variable_given_for_a_subrange_is_not_written_as_markdown_that_does_not_read():
    """``z[sub] = x[sub] * 2`` is a variable over ``sub`` with a part for each element,
    and an element of two ranges cannot stand in the head of a definition."""
    from moniac import ir

    ranges = "all: a, b, c ~~|\nsub: a, b ~~|\n"
    m = read(ranges + "x[all] = 1, 2, 3 ~~|\nz[sub] = x[sub] * 2 ~~|\ny = z[a] + z[b] ~~|")
    assert last(m)["y"] == 6
    with pytest.raises(mn.ModelError, match="'z' is defined for the element 'a'.*all, sub"):
        m.to_markdown()
    for again in (
        mn.read_xmile(text=m.to_xmile()),
        mn.from_ir(ir.Model.from_json(m.to_ir().to_json())),
    ):
        assert last(again)["y"] == 6
    # what reads back is written: one dimension, or a variable given for its whole range
    for body, value in (
        ("x[sub] = 1 ~~|\nx[c] = 2 ~~|\ny = SUM(x[all!]) ~~|", 4),
        ("x[sub] = 1 ~~|\ny = SUM(x[sub!]) ~~|", 2),
        ("x[all] = 1 ~~|\ny = x[a] ~~|", 1),
    ):
        m = read(ranges + body)
        assert last(m)["y"] == value and last(mn.parse(m.to_markdown()))["y"] == value


@pytest.mark.parametrize("name", ["DELAY CONVEYOR", "delay conveyor", '"Delay Conveyor"'])
def test_a_variable_named_like_a_function_leaves_the_function_its_meaning(name):
    """Only a table of the file is called in place of a function (FN-CALL-1). Another
    variable with the name of a function changes nothing of what a call means."""
    alone = read("x = 4 ~~|\ny = DELAY CONVEYOR(x, 2, 0) ~~|")
    m = read(f"x = 4 ~~|\n{name} = 7 ~~|\ny = DELAY CONVEYOR(x, 2, 0) ~~|")
    assert skipped(alone) == skipped(m) == [("function_other", "y")]  # FN-CONVEYOR-1
    assert "y" not in m.elements and len(m.elements) == len(alone.elements) + 1


@pytest.mark.parametrize(
    ("name", "call", "what"),
    [
        ("QUEUE FIFO", "QUEUE FIFO(x, 2)", "function_other"),
        ("ACTIVE INITIAL", "ACTIVE INITIAL(1)", "function_arguments"),
        ("RANDOM EXPONENTIAL", "RANDOM EXPONENTIAL(0, 10, 0, 1)", "function_arguments"),
        ("VECTOR SELECT", "VECTOR SELECT(s[r!], x[r!], 0, 0)", "function_arguments"),
        ("VECTOR SELECT", "VECTOR SELECT(s[r!], x[r!], -1, 5, 0)", "vector_select_action"),
        ("VECTOR SELECT", "VECTOR SELECT(s[r!], x[r!], -1, 2, 1)", "vector_select_error"),
    ],
)
def test_a_variable_named_like_a_function_does_not_hide_what_is_reported(name, call, what):
    alone = read(RANGE + f"y = {call} ~~|")
    m = read(RANGE + f"{name} = 7 ~~|\ny = {call} ~~|")
    assert skipped(alone) == skipped(m) == [(what, "y")]


def test_vector_select_and_the_functions_along_a_subscript_beside_a_variable_of_their_name():
    # Vensim's action 0 weights the values with the selection: 2 * 3 + 0 * 1 + 1 * 2
    for extra in ("", "VECTOR SELECT = 7 ~~|\n", "vector select = 7 ~~|\n"):
        m = read(RANGE + extra + "y = VECTOR SELECT(s[r!], x[r!], -1, 0, 0) ~~|")
        assert skipped(m) == [] and last(m)["y"] == 8, extra
        assert "s[r!] * x[r!]" in str(equation(m, "y"))
    for extra in ("", "VECTOR SORT ORDER = 7 ~~|\n"):
        m = read(RANGE + extra + "o[r] = VECTOR SORT ORDER(x[r], 1) ~~|\ny = o[a] ~~|")
        assert skipped(m) == [] and last(m)["y"] == 1, extra
    # a table of the file is still called before the function of its name
    m = read("x = 0.5 ~~|\nXIDZ((0,0),(1,10)) ~~|\ny = XIDZ(x) ~~|")
    assert last(m)["y"] == 5 and [e["what"] for e in m.meta["import"]["entries"]] == ["name"]
