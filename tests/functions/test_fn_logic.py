"""Logical built-ins: IF_THEN_ELSE, AND, OR, NOT, against hand-written truth tables."""

import numpy as np
import pytest
from fn_helpers import DTS, check_ensemble, close, covers, run

import moniac as mn

LOGIC = """
const a = 3
aux c_if = IF_THEN_ELSE(time > a, 1, -1)
aux c_and = IF_THEN_ELSE(AND(time >= 2, time <= a), 10, 0)
aux c_or = IF_THEN_ELSE(OR(time < 2, time > a + 2), 1, 0)
aux c_not = IF_THEN_ELSE(NOT(time > a), 1, 0)
aux c_vensim = IF THEN ELSE(time > a :AND: time < 8, 1, 0)
aux c_and3 = AND(time > 1, time > 2, time > a)
aux c_or1 = OR(time > a)
aux c_nested = IF_THEN_ELSE(time < 2, 0, IF_THEN_ELSE(time < a, 1, 2))
"""

EXPECTED = {
    "c_if": lambda t, a: np.where(t > a, 1.0, -1.0),
    "c_and": lambda t, a: np.where((t >= 2) & (t <= a), 10.0, 0.0),
    "c_or": lambda t, a: np.where((t < 2) | (t > a + 2), 1.0, 0.0),
    "c_not": lambda t, a: np.where(~(t > a), 1.0, 0.0),
    "c_vensim": lambda t, a: np.where((t > a) & (t < 8), 1.0, 0.0),
    "c_and3": lambda t, a: ((t > 1) & (t > 2) & (t > a)).astype(float),
    "c_or1": lambda t, a: (t > a).astype(float),
    "c_nested": lambda t, a: np.where(t < 2, 0.0, np.where(t < a, 1.0, 2.0)),
}


@covers("IF_THEN_ELSE", "AND", "OR", "NOT")
@pytest.mark.parametrize("dt", DTS)
def test_logic_matches_truth_tables(dt):
    df = run(LOGIC, dt=dt)
    t = df.index.to_numpy()
    for column, expected in EXPECTED.items():
        close(df[column], expected(t, 3.0))
    # the first and the last step
    assert df["c_if"].iloc[0] == -1 and df["c_if"].iloc[-1] == 1
    assert df["c_not"].iloc[0] == 1 and df["c_not"].iloc[-1] == 0


@covers("IF_THEN_ELSE", "AND", "OR", "NOT")
@pytest.mark.parametrize("dt", DTS)
@pytest.mark.parametrize("column", sorted(EXPECTED))
def test_logic_in_an_ensemble(dt, column):
    check_ensemble(LOGIC, "a", [3.0, 0.5, 7.25], column, EXPECTED[column], dt=dt)


@covers("IF_THEN_ELSE")
def test_both_branches_are_computed_but_only_one_is_used():
    # 1/x is infinite where x = 0, but that branch is not chosen there: no warning
    df = run("aux x = time - 2\naux y = IF_THEN_ELSE(x = 0, 0, 1 / x)", stop=4)
    assert df["y"].tolist() == [-0.5, -1.0, 0.0, 1.0, 0.5]


@covers("AND", "OR", "NOT", "IF_THEN_ELSE")
def test_python_operators_give_the_same_results():
    m = mn.Model("logic", stop=10, dt=0.25)
    a = m.const("a", 3)
    t = mn.time
    m.aux("c_if", mn.where(t > a, 1, -1))
    m.aux("c_and", mn.where((t >= 2) & (t <= a), 10, 0))
    m.aux("c_or", mn.where((t < 2) | (t > a + 2), 1, 0))
    m.aux("c_not", mn.where(~(t > a), 1, 0))
    ours, theirs = m.run(), run(LOGIC, dt=0.25)
    for name in ("c_if", "c_and", "c_or", "c_not"):
        close(ours[name], theirs[name].to_numpy())
