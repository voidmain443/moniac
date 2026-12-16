"""Mathematical built-ins: each against NumPy's closed form, at two time steps, in an
ensemble, and at hand-worked edge values."""

import numpy as np
import pytest
from fn_helpers import DTS, check_ensemble, close, covers, grid, model, run

import moniac as mn

MATH = """
const a = 0.5
aux x = a * (time - 4)
aux u = 1 + time
aux y_abs = ABS(x)
aux y_exp = EXP(x)
aux y_ln = LN(u)
aux y_log = LOG(u, 2)
aux y_log10 = LOG10(u)
aux y_sqrt = SQRT(u)
aux y_sin = SIN(x)
aux y_cos = COS(x)
aux y_tan = TAN(x)
aux y_arcsin = ARCSIN(x / 10)
aux y_arccos = ARCCOS(x / 10)
aux y_arctan = ARCTAN(x)
aux y_tanh = TANH(x)
aux y_sign = SIGN(x)
aux y_integer = INTEGER(x)
aux y_round = ROUND(x)
aux y_modulo = MODULO(x, 1.5)
aux y_power = POWER(u, a)
aux y_quantum = QUANTUM(x, 0.75)
aux y_min = MIN(x, 1, a)
aux y_max = MAX(x, -1, a)
aux y_xidz = XIDZ(1, x, -7)
aux y_zidz = ZIDZ(1, x)
"""


def _x(t, a):
    return a * (t - 4)


EXPECTED = {
    "y_abs": lambda t, a: np.abs(_x(t, a)),
    "y_exp": lambda t, a: np.exp(_x(t, a)),
    "y_ln": lambda t, a: np.log(1 + t),
    "y_log": lambda t, a: np.log2(1 + t),
    "y_log10": lambda t, a: np.log10(1 + t),
    "y_sqrt": lambda t, a: np.sqrt(1 + t),
    "y_sin": lambda t, a: np.sin(_x(t, a)),
    "y_cos": lambda t, a: np.cos(_x(t, a)),
    "y_tan": lambda t, a: np.tan(_x(t, a)),
    "y_arcsin": lambda t, a: np.arcsin(_x(t, a) / 10),
    "y_arccos": lambda t, a: np.arccos(_x(t, a) / 10),
    "y_arctan": lambda t, a: np.arctan(_x(t, a)),
    "y_tanh": lambda t, a: np.tanh(_x(t, a)),
    "y_sign": lambda t, a: np.sign(_x(t, a)),
    "y_integer": lambda t, a: np.trunc(_x(t, a)),
    "y_round": lambda t, a: np.round(_x(t, a)),
    "y_modulo": lambda t, a: np.mod(_x(t, a), 1.5),
    "y_power": lambda t, a: (1 + t) ** a,
    "y_quantum": lambda t, a: 0.75 * np.trunc(_x(t, a) / 0.75),
    "y_min": lambda t, a: np.minimum(np.minimum(_x(t, a), 1), a),
    "y_max": lambda t, a: np.maximum(np.maximum(_x(t, a), -1), a),
    "y_xidz": lambda t, a: np.where(_x(t, a) == 0, -7.0, 1 / np.where(_x(t, a) == 0, 1, _x(t, a))),
    "y_zidz": lambda t, a: np.where(_x(t, a) == 0, 0.0, 1 / np.where(_x(t, a) == 0, 1, _x(t, a))),
}

ALL_MATH = (
    "ABS EXP LN LOG LOG10 SQRT SIN COS TAN ARCSIN ARCCOS ARCTAN TANH SIGN INTEGER ROUND "
    "MODULO POWER QUANTUM MIN MAX XIDZ ZIDZ"
).split()


@covers(*ALL_MATH)
@pytest.mark.parametrize("dt", DTS)
def test_math_functions_match_numpy(dt):
    df = run(MATH, dt=dt)
    t = df.index.to_numpy()
    close(t, grid(0, 10, dt))
    assert 0.0 in set(_x(t, 0.5)), "the run must pass through x = 0 (SIGN, XIDZ, ZIDZ)"
    for column, expected in EXPECTED.items():
        close(df[column], expected(t, 0.5))


@covers(*ALL_MATH)
@pytest.mark.parametrize("dt", DTS)
@pytest.mark.parametrize("column", sorted(EXPECTED))
def test_math_functions_in_an_ensemble(dt, column):
    check_ensemble(MATH, "a", [0.5, 1.0, -0.25], column, EXPECTED[column], dt=dt)


@covers("ROUND", "INTEGER", "MODULO", "QUANTUM", "POWER", "SIGN", "LOG", "MIN", "MAX")
@covers("XIDZ", "ZIDZ", "ABS")
def test_hand_worked_values():
    cases = {
        "ROUND(2.5)": 2.0,  # half to even, NumPy's rule
        "ROUND(3.5)": 4.0,
        "ROUND(-2.5)": -2.0,
        "ROUND(2.4999)": 2.0,
        "INTEGER(-9.1)": -9.0,  # toward zero
        "INTEGER(9.9)": 9.0,
        "MODULO(7, 3)": 1.0,
        "MODULO(-9.1, 3)": 2.9,  # floored: the sign of the divisor (Vensim gives -0.1)
        "MODULO(7, -3)": -2.0,
        "QUANTUM(7.9, 2)": 6.0,
        "QUANTUM(-7.9, 2)": -6.0,  # toward zero
        "QUANTUM(5, 0)": 5.0,  # a step of zero or less leaves the value
        "QUANTUM(5, -3)": 5.0,
        "POWER(2, -1)": 0.5,
        "POWER(2, 10)": 1024.0,
        "SIGN(0)": 0.0,
        "SIGN(-3)": -1.0,
        "ABS(-0.0)": 0.0,
        "LOG(8, 2)": 3.0,
        "LOG(0.01, 10)": -2.0,
        "MIN(3, 1, 2)": 1.0,
        "MAX(3, 1, 2)": 3.0,
        "MIN(-1, -1)": -1.0,
        "XIDZ(1, 0, 7)": 7.0,
        "XIDZ(6, 3, 7)": 2.0,
        "ZIDZ(1, 0)": 0.0,
        "ZIDZ(-6, 3)": -2.0,
    }
    text = "\n".join(f"aux c{i} = {expr}" for i, expr in enumerate(cases))
    df = run(text, stop=1)
    for i, (expr, value) in enumerate(cases.items()):
        assert df[f"c{i}"].tolist() == pytest.approx([value, value], abs=1e-12), expr


@covers("LN", "SQRT", "ARCSIN", "ARCCOS", "POWER", "LOG", "LOG10")
@pytest.mark.parametrize(
    "expr",
    [
        "LN(0)",
        "LN(-1)",
        "SQRT(-1)",
        "ARCSIN(2)",
        "ARCCOS(-2)",
        "POWER(-8, 1/3)",
        "LOG(5, 1)",
        "LOG10(0)",
    ],
)
def test_values_outside_the_domain_warn(expr):
    with pytest.warns(mn.SimulationWarning, match="NaN or infinity"):
        df = run(f"aux y = {expr}", stop=1)
    assert not np.isfinite(df["y"]).any()


@covers("XIDZ", "ZIDZ", "MIN", "MAX")
def test_zero_divisors_and_bounds_in_an_ensemble():
    text = "const b = 1\naux x = XIDZ(6, b, -1)\naux z = ZIDZ(6, b)\naux lo = MIN(b, time)\naux hi = MAX(b, time)"
    ens = model(text, stop=3).run({"b": [0.0, 2.0, -3.0]})
    assert ens["x"].iloc[0].tolist() == [-1.0, 3.0, -2.0]
    assert ens["z"].iloc[0].tolist() == [0.0, 3.0, -2.0]
    assert ens["lo"].iloc[-1].tolist() == [0.0, 2.0, -3.0]
    assert ens["hi"].iloc[0].tolist() == [0.0, 2.0, 0.0]


@covers("EXP", "LN", "LOG", "SQRT", "SIN", "COS", "TAN", "ARCSIN", "ARCCOS", "ARCTAN", "TANH")
@covers("SIGN", "INTEGER", "ROUND", "QUANTUM", "XIDZ", "ZIDZ", "MIN", "MAX", "ABS", "LOG10")
@covers("MODULO", "POWER")
@pytest.mark.parametrize("dt", DTS)
def test_python_functions_give_the_same_results(dt):
    m = mn.Model("math", stop=10, dt=dt)
    a = m.const("a", 0.5)
    x = m.aux("x", a * (mn.time - 4))
    u = m.aux("u", 1 + mn.time)
    pairs = {
        "y_abs": abs(x),
        "y_exp": mn.exp(x),
        "y_ln": mn.log(u),
        "y_log": mn.log(u, 2),
        "y_log10": mn.log10(u),
        "y_sqrt": mn.sqrt(u),
        "y_sin": mn.sin(x),
        "y_cos": mn.cos(x),
        "y_tan": mn.tan(x),
        "y_arcsin": mn.arcsin(x / 10),
        "y_arccos": mn.arccos(x / 10),
        "y_arctan": mn.arctan(x),
        "y_tanh": mn.tanh(x),
        "y_sign": mn.sign(x),
        "y_integer": mn.trunc(x),
        "y_round": mn.round(x),
        "y_modulo": x % 1.5,
        "y_power": u**a,
        "y_quantum": mn.quantum(x, 0.75),
        "y_min": mn.minimum(x, 1, a),
        "y_max": mn.maximum(x, -1, a),
        "y_xidz": mn.xidz(1, x, -7),
        "y_zidz": mn.zidz(1, x),
    }
    for name, expr in pairs.items():
        m.aux(name, expr)
    ours, theirs = m.run(), run(MATH, dt=dt)
    for name in pairs:
        close(ours[name], theirs[name].to_numpy())
