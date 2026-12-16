"""Built-ins the compiler handles itself: INTEG (a stock) and WITH_LOOKUP (a table)."""

import math

import numpy as np
import pytest
from fn_helpers import DTS, check_ensemble, close, covers, model, run

import moniac as mn

INTEG = """
const r = 0.1
const k = 2
x = INTEG(r * x, 1)
level = INTEG(k - level / 4, 0)
"""


def integ_expected(dt):
    return {
        # Euler: compound growth (1 + r dt)^n
        "x": lambda t, r: (1 + r * dt) ** np.round(t / dt),
        # Euler on a first-order goal seeker: 4k - 4k (1 - dt/4)^n with k = 2
        "level": lambda t, r: 8 - 8 * (1 - dt / 4) ** np.round(t / dt),
    }


@covers("INTEG")
@pytest.mark.parametrize("dt", DTS)
def test_integ_matches_euler_steps(dt):
    df = run(INTEG, dt=dt, stop=10)
    t = df.index.to_numpy()
    for column, fn in integ_expected(dt).items():
        close(df[column], fn(t, 0.1), rtol=1e-12)
    assert df["x"].iloc[0] == 1 and df["level"].iloc[0] == 0


@covers("INTEG")
@pytest.mark.parametrize("dt", DTS)
def test_integ_in_an_ensemble(dt):
    check_ensemble(INTEG, "r", [0.1, -0.2, 0.0], "x", integ_expected(dt)["x"], dt=dt)


@covers("INTEG")
@pytest.mark.parametrize("method, tol", [("rk2", 1e-3), ("rk4", 1e-7)])
def test_integ_with_runge_kutta_approaches_the_exponential(method, tol):
    df = run(INTEG, dt=0.25, stop=10, method=method)
    assert df["x"].iloc[-1] == pytest.approx(math.e, rel=tol)


@covers("INTEG")
def test_integ_is_a_stock_and_only_a_stock():
    m = mn.parse("x = INTEG(1, 5)\n@sim stop=2")
    assert m.stocks == ["x"]
    with pytest.raises(mn.EquationError, match="INTEG"):
        run("aux y = 1 + INTEG(1, 0)", stop=2)


LOOKUP = """
const a = 0
lookup g = (0, 0), (2, 4), (4, 2), (6, 2)
aux y = g(time - a)
aux w = WITH_LOOKUP(time - a, ((0, 0), (2, 4), (4, 2), (6, 2)))
aux w_vensim = WITH LOOKUP(time - a, ([(0,0)-(6,4)], (0,0), (2,4), (4,2), (6,2)))
aux w_one = WITH_LOOKUP(time, ((3, 7),))
"""

POINTS = ([0, 2, 4, 6], [0, 4, 2, 2])


def lookup_expected():
    def table(t, a):
        return np.interp(t - a, *POINTS)  # linear inside, end values held outside

    return {"y": table, "w": table, "w_vensim": table, "w_one": lambda t, a: np.full_like(t, 7.0)}


@covers("WITH_LOOKUP")
@pytest.mark.parametrize("dt", DTS)
def test_lookups_interpolate_and_hold_the_end_values(dt):
    df = run(LOOKUP, dt=dt, stop=10)
    t = df.index.to_numpy()
    for column, fn in lookup_expected().items():
        close(df[column], fn(t, 0.0))
    assert df["w"].iloc[0] == 0 and df["w"].iloc[-1] == 2  # first and last step
    if dt == 0.25:
        assert df["w"].loc[1.0] == 2 and df["w"].loc[3.0] == 3


@covers("WITH_LOOKUP")
@pytest.mark.parametrize("dt", DTS)
@pytest.mark.parametrize("column", ["y", "w", "w_vensim"])
def test_lookups_in_an_ensemble(dt, column):
    check_ensemble(LOOKUP, "a", [0.0, -1.5, 3.0], column, lookup_expected()[column], dt=dt)


@covers("WITH_LOOKUP")
def test_python_interp_gives_the_same_results():
    m = mn.Model("lookup", stop=10, dt=0.25)
    a = m.const("a", 0)
    m.aux("w", mn.interp(mn.time - a, *POINTS))
    close(m.run()["w"], run(LOOKUP, dt=0.25, stop=10)["w"].to_numpy())
    assert model(LOOKUP).compiled is not None
