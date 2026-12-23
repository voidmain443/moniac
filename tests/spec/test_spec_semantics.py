"""Rules of docs/en/spec/semantics.md: the time grid, initial values, the order of
equations, integration methods, values and runs."""

from __future__ import annotations

import math
import warnings

import numpy as np
import pandas as pd
import pytest

import moniac as mn

GROWTH = "stock s = 1\nflow f: -> s = s + time"


def run(text: str, **kw) -> pd.DataFrame:
    return mn.parse(text).run(**kw)


# --------------------------------------------------------------------------
# the time grid
# --------------------------------------------------------------------------


@pytest.mark.spec("SEM-TIME-1")
@pytest.mark.parametrize(
    "settings",
    [
        {"dt": 0},
        {"dt": -1},
        {"start": 5, "stop": 5},
        {"start": 6, "stop": 5},
        {"stop": math.inf},
        {"dt": math.nan},
    ],
)
def test_invalid_time_settings(settings):
    with pytest.raises(mn.SimulationError, match="time settings"):
        run(GROWTH, **settings)


@pytest.mark.spec("SEM-TIME-2")
@pytest.mark.parametrize("start,stop,dt", [(0, 1, 0.1), (1990, 2000, 0.25), (-1, 2, 0.3)])
def test_times_of_the_grid(start, stop, dt):
    df = run(GROWTH, start=start, stop=stop, dt=dt)
    n = round((stop - start) / dt)
    assert df.index.tolist() == [start + k * dt for k in range(n + 1)]


@pytest.mark.spec("SEM-TIME-3")
@pytest.mark.parametrize("dt,last,rows", [(0.35, 10.15, 30), (0.3, 9.9, 34), (0.4, 10.0, 26)])
def test_a_run_whose_length_is_not_a_whole_number_of_steps(dt, last, rows):
    df = run(GROWTH, stop=10, dt=dt)
    assert len(df) == rows
    assert df.index[-1] == pytest.approx(last)


@pytest.mark.spec("SEM-TIME-4")
def test_reserved_names_in_equations():
    df = run(
        "aux t = time\naux step = dt\naux first = initial_time\naux last = final_time\n"
        "aux every = saveper",
        start=1,
        stop=3,
        dt=0.5,
        saveper=1,
    )
    assert df["t"].tolist() == [1, 2, 3]
    assert set(df["step"]) == {0.5}
    assert set(df["first"]) == {1} and set(df["last"]) == {3} and set(df["every"]) == {1}


@pytest.mark.spec("SEM-TIME-5")
@pytest.mark.parametrize(
    "stop,dt,saveper,times",
    [
        (10, 1, 3, [0, 3, 6, 9, 10]),
        (2, 0.25, 0.6, [0, 0.5, 1, 1.5, 2]),
        (2, 1, 0.5, [0, 1, 2]),
        (2, 0.5, None, [0, 0.5, 1, 1.5, 2]),
    ],
)
def test_saved_times(stop, dt, saveper, times):
    df = run(GROWTH, stop=stop, dt=dt, saveper=saveper)
    assert df.index.tolist() == times
    full = run(GROWTH, stop=stop, dt=dt)
    assert df["s"].tolist() == full.loc[times, "s"].tolist()


@pytest.mark.spec("SEM-TIME-6")
@pytest.mark.parametrize(
    "dt,saveper,times",
    [
        (1, 3, [0, 3, 6, 9, 10]),
        (0.5, None, list(np.arange(0, 10.5, 0.5))),
        (1, 0.5, list(range(11))),
    ],
)
def test_saved_times_of_adaptive_methods(dt, saveper, times):
    df = run(GROWTH, stop=10, dt=dt, saveper=saveper, method="rk45")
    assert df.index.tolist() == times


@pytest.mark.spec("SEM-TIME-7")
@pytest.mark.parametrize("method", ["euler", "rk2", "rk4", "rk45"])
@pytest.mark.parametrize(
    "settings,named",
    [
        ({"saveper": math.inf}, "saveper is inf"),
        ({"dt": 1e-320}, "dt is 1e-320"),
        ({"dt": math.inf}, "dt is inf"),
        ({"dt": math.nan}, "dt=nan"),
        ({"dt": 0}, "dt=0"),
        ({"stop": math.inf}, "stop=inf"),
        ({"start": math.nan}, "start=nan"),
        ({"stop": -1}, "stop=-1"),
    ],
)
def test_time_settings_are_numbers_that_a_run_can_count_with(settings, named, method):
    with pytest.raises(mn.SimulationError, match=named):
        mn.parse(GROWTH).run(**{"stop": 10, **settings}, method=method)


# --------------------------------------------------------------------------
# initial values
# --------------------------------------------------------------------------


COMPUTED = "const a = 2\nconst b = a * 10\naux y = b"


@pytest.mark.spec("SEM-INIT-1")
def test_computed_constants():
    assert run(COMPUTED, stop=1)["y"].tolist() == [20, 20]
    assert run(COMPUTED, stop=1, a=3)["y"].tolist() == [30, 30]
    assert run(COMPUTED, stop=1, b=5)["y"].tolist() == [5, 5]
    assert run("aux y = b\nconst b = a * 10\nconst a = 2", stop=1)["y"].tolist() == [20, 20]


@pytest.mark.spec("SEM-INIT-2")
def test_constants_that_vary_in_time():
    assert run(COMPUTED, stop=2, a=lambda t: t + 1)["y"].tolist() == [10, 20, 30]
    series = pd.Series([1.0, 3.0], index=[0, 2])
    assert run(COMPUTED, stop=2, a=series)["y"].tolist() == [10, 20, 30]


@pytest.mark.spec("SEM-INIT-3")
def test_initial_values_follow_their_inputs():
    df = run("stock a = b0 * 2\naux b0 = c + time\nstock c = 5", start=3, stop=4)
    assert df["a"].iloc[0] == 16
    assert run("stock s = time\nflow f: -> s = 0", start=3, stop=4)["s"].tolist() == [3, 3]


@pytest.mark.spec("SEM-INIT-4")
@pytest.mark.parametrize(
    "text,error",
    [
        ("stock s = RANDOM_UNIFORM(0, 1)", mn.EquationError),
        ("stock s = SMOOTH(1, 2)", mn.EquationError),
        ("stock s = DELAY_FIXED(1, 2, 0)", mn.EquationError),
        ("const c = SMOOTH(1, 2)\naux y = c", mn.EquationError),
        ("const c = time\naux y = c", mn.ModelError),
        ("aux x = 1\nconst c = x\naux y = c", mn.ModelError),
    ],
)
def test_what_initial_values_may_not_use(text, error):
    with pytest.raises(error):
        run(text, stop=1)


@pytest.mark.spec("SEM-INIT-5")
@pytest.mark.parametrize(
    "text,cycle",
    [
        ("stock a = b\nstock b = a", "a → b → a"),
        ("const a = b + 1\nconst b = a + 1\naux y = a", "a → b → a"),
        ("aux a = SMOOTH(b, 1)\naux b = a + 1", "a(…) → b → a"),
    ],
)
def test_initial_values_in_a_circle(text, cycle):
    with pytest.raises(mn.ModelError, match="circle") as info:
        run(text, stop=1)
    assert cycle in str(info.value)


# --------------------------------------------------------------------------
# within a step
# --------------------------------------------------------------------------


@pytest.mark.spec("SEM-STEP-1")
def test_values_come_from_the_stocks_of_the_step():
    forward = "stock s = 1\nflow f: -> s = g\naux g = s * 2\naux h = g + s"
    backward = "aux h = g + s\naux g = s * 2\nflow f: -> s = g\nstock s = 1"
    a, b = run(forward, stop=3), run(backward, stop=3)
    pd.testing.assert_frame_equal(a[["s", "f", "g", "h"]], b[["s", "f", "g", "h"]])
    assert a["s"].tolist() == [1, 3, 9, 27]
    assert (a["g"] == 2 * a["s"]).all() and (a["h"] == a["g"] + a["s"]).all()


@pytest.mark.spec("SEM-STEP-2")
def test_the_rate_of_change_of_a_stock():
    df = run("stock s = 10\nflow a: -> s = 3\nflow b: -> s = 2\nflow c: s -> = 4", stop=2)
    assert df["s"].tolist() == [10, 11, 12]
    df = run("stock s = 10\nstock t = 0\nflow m: s -> t = 1", stop=2)
    assert df["s"].tolist() == [10, 9, 8] and df["t"].tolist() == [0, 1, 2]


@pytest.mark.spec("SEM-LOOP-1")
@pytest.mark.parametrize(
    "text,cycle",
    [
        ("aux a = b\naux b = c\naux c = a", "a → b → c → a"),
        ("stock s = 1\nflow f: -> s = g\naux g = f", "f → g → f"),
        ("aux a = TREND(b, 1, 0)\naux b = a + 1", "a(…) → b → a"),
        ("aux a = SAMPLE_IF_TRUE(1, b, 0)\naux b = a + 1", "a(…) → b → a"),
        ("aux a = FORECAST(b, 1, 1)\naux b = a + 1", "a(…) → b → a"),
    ],
)
def test_algebraic_loops(text, cycle):
    with pytest.raises(mn.AlgebraicLoopError, match="algebraic loop") as info:
        run(text, stop=1)
    assert cycle in str(info.value)


@pytest.mark.spec("SEM-LOOP-1")
@pytest.mark.parametrize(
    "function",
    [
        "SMOOTHI(b, 1, 0)",
        "SMOOTH3I(b, 1, 0)",
        "SMOOTHN(b, 1, 0, 2)",
        "DELAY1I(b, 1, 0)",
        "DELAY3I(b, 1, 0)",
        "DELAYN(b, 1, 0, 2)",
        "DELAY_FIXED(b, 1, 0)",
        "DELAY_CONVEYOR(b, 1, 0)",
        "DELAY_CONVEYOR(b, 1, 0, 2)",
        "NPV(b, 0.1, 0, 1)",
    ],
)
def test_loops_through_functions_with_memory(function):
    df = run(f"aux a = {function}\naux b = a + 1", stop=3)
    assert np.isfinite(df["a"]).all()


@pytest.mark.spec("SEM-LOOP-1")
def test_a_loop_through_a_stock():
    df = run("stock s = 1\nflow f: -> s = g\naux g = s * 0.5", stop=2)
    assert df["s"].tolist() == [1, 1.5, 2.25]


# --------------------------------------------------------------------------
# integration methods
# --------------------------------------------------------------------------


def rates(t: float, s: float) -> float:
    return s + t


@pytest.mark.spec("SEM-INT-1")
def test_euler():
    dt, s = 0.5, 1.0
    expected = [s]
    for k in range(4):
        s = s + dt * rates(k * dt, s)
        expected.append(s)
    assert run(GROWTH, stop=2, dt=dt)["s"].tolist() == pytest.approx(expected, rel=1e-15)


@pytest.mark.spec("SEM-INT-2")
def test_heun():
    dt, s = 0.5, 1.0
    expected = [s]
    for k in range(4):
        t = k * dt
        k1 = rates(t, s)
        k2 = rates(t + dt, s + dt * k1)
        s = s + dt / 2 * (k1 + k2)
        expected.append(s)
    assert run(GROWTH, stop=2, dt=dt, method="rk2")["s"].tolist() == pytest.approx(
        expected, rel=1e-14
    )


@pytest.mark.spec("SEM-INT-3")
def test_classical_runge_kutta():
    dt, s = 0.5, 1.0
    expected = [s]
    for k in range(4):
        t = k * dt
        k1 = rates(t, s)
        k2 = rates(t + dt / 2, s + dt / 2 * k1)
        k3 = rates(t + dt / 2, s + dt / 2 * k2)
        k4 = rates(t + dt, s + dt * k3)
        s = s + dt / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        expected.append(s)
    assert run(GROWTH, stop=2, dt=dt, method="rk4")["s"].tolist() == pytest.approx(
        expected, rel=1e-14
    )


@pytest.mark.spec("SEM-INT-4")
@pytest.mark.parametrize("method", ["rk2", "rk4"])
def test_recorded_values_are_those_of_the_first_stage(method):
    df = run(GROWTH + "\naux seen = time", stop=2, dt=0.5, method=method)
    assert (df["f"] == df["s"] + df.index).all()
    assert df["seen"].tolist() == df.index.tolist()


@pytest.mark.spec("SEM-INT-5")
@pytest.mark.parametrize("method", ["rk45", "rk23", "dop853", "radau", "bdf", "lsoda"])
def test_adaptive_methods(method):
    df = run("stock s = 1\nflow f: -> s = s", stop=1, method=method)
    assert df["s"].iloc[-1] == pytest.approx(math.e, rel=1e-5)


@pytest.mark.spec("SEM-INT-5")
@pytest.mark.parametrize(
    "equation",
    [
        "RANDOM_UNIFORM(0, 1)",
        "RANDOM_NORMAL(0, 1, 0, 1)",
        "PINK_NOISE(0, 1, 1)",
        "RANDOM_EXPONENTIAL(0, 9, 0, 1)",
        "RANDOM_POISSON(0, 9, 2, 0, 1)",
        "RANDOM_GAMMA(0, 9, 2, 0, 1)",
        "RANDOM_BETA(0, 9, 2, 2, 0, 1)",
        "RANDOM_BINOMIAL(0, 9, 0.5, 4, 0, 1)",
        "RANDOM_WEIBULL(0, 9, 2, 0, 1)",
        "RANDOM_TRIANGULAR(0, 9, 1, 2, 3)",
        "DELAY_FIXED(time, 1, 0)",
        "DELAY_CONVEYOR(time, 1, 0)",
        "QUEUE_FIFO(time, 1)",
        "SAMPLE_IF_TRUE(time > 1, time, 0)",
        "dt",
        "TIME_STEP",
    ],
)
def test_what_adaptive_methods_cannot_run(equation):
    with pytest.raises(mn.SimulationError, match="cannot run"):
        run(f"aux y = {equation}", stop=1, method="rk45")


@pytest.mark.spec("SEM-INT-6")
def test_an_adaptive_method_that_stops_early():
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        df = run("stock s = 1\nflow f: -> s = s * s", stop=3, method="rk45")
    assert any("rk45 stopped at t=1" in str(w.message) for w in caught)
    assert np.isnan(df.loc[2:, "s"]).all()


# --------------------------------------------------------------------------
# values
# --------------------------------------------------------------------------


@pytest.mark.spec("SEM-VAL-1")
@pytest.mark.parametrize(
    "equation,value",
    [
        ("1 / z", math.inf),
        ("-1 / z", -math.inf),
        ("z / z", math.nan),
        ("one / z ** -1", 0.0),
        ("z ** -1", math.inf),
        ("(-8) * one ** (1 / 3)", -8.0),
        ("(-8 * one) ** (1 / 3)", math.nan),
        ("(10 * one) ** 400", math.inf),
        ("LN(z)", -math.inf),
        ("SQRT(-one)", math.nan),
        ("EXP(1000 * one)", math.inf),
        ("z // z", math.nan),
        ("one % z", math.nan),
    ],
)
def test_ieee_arithmetic(equation, value):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", mn.SimulationWarning)
        got = run(f"const z = 0\nconst one = 1\naux y = {equation}", stop=1)["y"].iloc[0]
    assert got == value or (math.isnan(value) and math.isnan(got))


LITERAL_ARITHMETIC = [
    ("1 / 0", math.inf),
    ("0 ** -1", math.inf),
    ("(-8) ** (1 / 3)", math.nan),
    ("10 ** 400", math.inf),
    ("1" + "0" * 400, math.inf),
    ("-1" + "0" * 400 + " * 2", -math.inf),
    ("-(1 / 0) * 2", -math.inf),
    ("1 % 0 + 1", math.nan),
    ("2 ** 0.5 * 2 ** 0.5", 2.0000000000000004),
    ("1 / (PI - PI)", math.inf),
    ("1 / (dt - dt)", math.inf),
    ("1 / (INITIAL_TIME - INITIAL_TIME)", math.inf),
    ("1 / (FINAL_TIME - FINAL_TIME)", math.inf),
    ("1 / (SAVEPER - SAVEPER)", math.inf),
]


def _same(got: float, value: float) -> bool:
    return got == value or (math.isnan(value) and math.isnan(got))


@pytest.mark.spec("SEM-VAL-1")
@pytest.mark.parametrize("equation,value", LITERAL_ARITHMETIC)
def test_ieee_arithmetic_on_literals(equation, value):
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)  # NumPy's warnings stay off
        warnings.simplefilter("ignore", mn.SimulationWarning)
        got = run(f"aux y = {equation}", stop=1)["y"].iloc[0]
    assert _same(got, value)


@pytest.mark.spec("SEM-VAL-1")
@pytest.mark.parametrize("equation,value", LITERAL_ARITHMETIC)
def test_ieee_arithmetic_in_constants_and_initial_values(equation, value):
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        warnings.simplefilter("ignore", mn.SimulationWarning)
        m = mn.parse(f"const c = {equation}\nstock s = {equation}\nflow f: -> s = 0\naux y = c")
        df = m.run(stop=1)
        params = m.params
    assert _same(df["y"].iloc[0], value)
    assert _same(df["s"].iloc[0], value)
    assert _same(params["c"], value)


def _first_value(text: str, ensemble: bool) -> float:
    """The first value of ``y`` in a model with the stock ``s = 1``: from one run, or
    from an ensemble, where ``s`` is an array and the runs must agree."""
    model = mn.parse("stock s = 1\nflow f: -> s = k * 0\nconst k = 1\n" + text)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", mn.SimulationWarning)
        if not ensemble:
            return float(model.run(stop=1)["y"].iloc[0])
        values = np.asarray(model.run(stop=1, k=np.array([1.0, 2.0, 3.0]))["y"])[0]
    assert len(values) == 3 and all(_same(float(v), float(values[0])) for v in values)
    return float(values[0])


def _close(got: float, value: float) -> bool:
    return _same(got, value) or got == pytest.approx(value, rel=1e-12)


# Where a number of Python or a whole number of NumPy would compute in the place of a
# double: a variable that is one literal, and what a function hands back
NOT_DOUBLES_ON_THEIR_OWN = [
    ("aux a = 0\naux y = 1 / a", math.inf),
    ("aux a = 0.0\naux y = -1 / a", -math.inf),
    ("aux a = 0\naux y = a ** -1", math.inf),
    ("aux a = 5\naux y = a % 0", math.nan),
    ("aux a = 5\naux y = a // 0", math.inf),
    ("aux a = 10\naux y = a ** 400", math.inf),
    ("aux a = 9\naux y = a ** a ** 7", math.inf),
    ("aux a = 3\naux y = a ** 50", 3.0**50),
    ("aux a = 7\naux b = 2\naux y = a // b + a % b + a / b", 7.5),
    ("aux y = 1 / MAX(0, -s)", math.inf),
    ("aux y = 1 / MIN(0, s)", math.inf),
    ("aux y = MAX(2, 3) / 0", math.inf),
    ("aux y = MAX(9, 9) ** MAX(9, 9) ** 7", math.inf),
    ("aux y = 1 / IF_THEN_ELSE(s > 5, 1, 0)", math.inf),
    ("aux y = 1 / (1 if s > 5 else 0)", math.inf),
    ("aux y = (9 if s > 0 else 9) ** 400", math.inf),
    ("aux y = 1 / STEP(1, 5)", math.inf),
    ("aux y = 1 / RAMP(1, 5)", math.inf),
    ("aux y = 1 / PULSE(5, 1)", math.inf),
    ("aux y = 1 / PULSE_TRAIN(5, 1, 3, 9)", math.inf),
    ("aux y = 1 / QUANTUM(0.5, 1)", math.inf),
    ("aux y = QUANTUM(1 / (s - 1), 2)", math.inf),
    ("aux y = QUANTUM((s - 1) / (s - 1), 2)", math.nan),
    ("aux y = QUANTUM(7.5 * s, 2) + QUANTUM(-7.5, 2 * s) + QUANTUM(s, 0)", 1),
    ("aux y = 1 / XIDZ(1, 0, 0)", math.inf),
    ("aux y = 1 / ZIDZ(s, 0)", math.inf),
    ("aux y = 1 / RANDOM_UNIFORM(0, 0, 1)", math.inf),
    ("aux y = 1 / WITH_LOOKUP(0 * s, [(0, 0), (1, 1)])", math.inf),
    ("aux y = SMOOTH(1 / STEP(1, 5), 2)", math.inf),
    ("aux y = 1 / DELAY_FIXED(0, 2, 0)", math.inf),
    ("aux y = 1 / SAMPLE_IF_TRUE(s > 5, 1, 0)", math.inf),
    ("aux y = ABS(-3) ** 50", 3.0**50),
    ("aux y = ROUND(10) ** 20", 1e20),
    ("aux y = ABS(2) ** -1", 0.5),
    ("aux y = SIGN(-3) ** -1", -1.0),
    ("aux y = MODULO(7, 4) ** -2", 1 / 9),
    ("aux y = INTEGER(7) ** -1", 1 / 7),
    ("const c = MAX(0, 0)\naux y = 1 / c", math.inf),
    ("aux y = 1 / TIME", math.inf),
    ("lookup t = (0, 0), (1, 1)\naux y = 1 / LOOKUP_FORWARD(t, 0 * s)", math.inf),
    ("lookup t = (0, 0), (1, 1)\naux y = 1 / LOOKUP_BACKWARD(t, s / 2)", math.inf),
    ("lookup t = (0, 0), (1, 1)\naux y = 1 / LOOKUP_INVERT(t, 0 * s)", math.inf),
    ("lookup t = (0, 3), (1, 3)\naux y = 1 / LOOKUP_AREA(t, s, s)", math.inf),
    ("lookup t = (0, 3), (1, 3)\naux y = LOOKUP_AREA(t, 0, s) ** 50", 3.0**50),
    ("data series = 0\naux y = 1 / GET_DATA_AT_TIME(series, s)", math.inf),
    ("aux y = 1 / RANDOM_EXPONENTIAL(0, 0, 1, 1)", math.inf),
    ("aux y = 1 / RANDOM_POISSON(0, 0, 3, 1, 1)", math.inf),
    ("aux y = RANDOM_POISSON(3, 3, 3, 0, 1) ** 50", 3.0**50),
    ("aux y = 1 / RANDOM_GAMMA(0, 0, 2, 1, 1)", math.inf),
    ("aux y = 1 / RANDOM_BETA(0, 0, 2, 2, 1, 1)", math.inf),
    ("aux y = 1 / RANDOM_BINOMIAL(0, 0, 0.5, 4, 1, 1)", math.inf),
    ("aux y = RANDOM_BINOMIAL(-INF, INF, 1, 3, 0, 1) ** 50", 3.0**50),
    ("aux y = 1 / RANDOM_WEIBULL(0, 0, 2, 1, 1)", math.inf),
    ("aux y = 1 / RANDOM_TRIANGULAR(0, 0, 1, 2, 3)", math.inf),
    ("aux y = 1 / RANDOM_POISSON(0, 9, -s, 0, 1)", math.nan),
    ("aux y = 1 / DELAY_CONVEYOR(0, 2, 0)", math.inf),
    ("aux y = 1 / DELAY_CONVEYOR(s, 2, 0, 5)", math.inf),
    ("aux y = 1 / QUEUE_FIFO(0, 1)", math.inf),
    ("aux y = 1 / QUEUE_FIFO(s, 0, 4)", math.inf),
    ("aux y = 1 / ACTIVE_INITIAL(0, 5)", math.inf),
    ("aux y = ACTIVE_INITIAL(3, 5) ** 50", 3.0**50),
    ("aux y = ACTIVE_INITIAL(s > 0, 5) + QUEUE_FIFO(s > 0, 9)", 2),
]


@pytest.mark.spec("SEM-VAL-1")
@pytest.mark.parametrize("ensemble", [False, True], ids=["one run", "ensemble"])
@pytest.mark.parametrize("text,value", NOT_DOUBLES_ON_THEIR_OWN)
def test_ieee_arithmetic_on_literal_variables_and_results_of_functions(text, value, ensemble):
    assert _close(_first_value(text, ensemble), value)


@pytest.mark.spec("SEM-VAL-1")
def test_the_generated_code_computes_with_doubles():
    from moniac.core.functions import _as_float

    double = np.float64(2.5)
    assert _as_float(double) is double
    for plain in (3, 2.5, True, False, np.True_, np.int64(-3), np.float16(0.5), np.array(4)):
        got = _as_float(plain)
        assert type(got) is np.float64 and got == plain
    assert _as_float(10**400) == math.inf and _as_float(-(10**400)) == -math.inf
    doubles = np.array([1.0, 2.0])
    assert _as_float(doubles) is doubles
    for array in (np.array([1, 2]), np.array([True, False]), np.array([1, 2], dtype=np.float32)):
        got = _as_float(array)
        assert got.dtype == np.float64 and got.tolist() == array.tolist()
    # in the code of a model: a variable, a call and a comparison are doubles
    source = mn.parse("stock s = 1\nflow f: -> s = MAX(0, s) + (s > 0)\naux a = 0").source()
    assert "v_f = _as_float(_F_MAX(0.0, v_s)) + _as_float(v_s > 0)" in source
    assert "v_a = _np.float64(0)" in source
    # and a value that is only tested for being true is left as it is
    tested = mn.parse("stock s = 1\nflow f: -> s = 1 if s > 0 and not s > 5 else EXP(s)").source()
    assert (
        "_as_float(_F_IF_THEN_ELSE(_F_AND(v_s > 0, _F_NOT(v_s > 5)), 1.0, _F_EXP(v_s)))" in tested
    )


@pytest.mark.spec("SEM-VAL-1")
def test_ieee_arithmetic_wherever_an_equation_is_computed():
    """Computed constants, the links, a value set during a run and the search for an
    equilibrium compute with doubles too, whatever numbers they are handed."""
    text = (
        "const z = 0\nconst k = 1 / z\nconst j = MAX(z, 0) ** -1\nconst b = (z > -1) + (z > -2)\n"
        "stock s = 1\nflow f: -> s = s / TIME - s / z\naux y = s / (TIME - 1) + (s > 0)\n"
    )
    model = mn.parse(text)
    assert model.params == {"z": 0, "k": math.inf, "j": math.inf, "b": 2}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", mn.SimulationWarning)
        assert model.run(stop=3)["y"].iloc[0] == 0
        links = model.links(run_kwargs={"stop": 3})
        assert {(r.source, r.target) for r in links.itertuples()} >= {("s", "y"), ("z", "f")}
        assert list(model.loops(run_kwargs={"stop": 3}).index)

        game = mn.parse("stock s = 1\nflow f: -> s = 0\nconst z = 1\naux y = 1 / z + (z > 0)")
        sim = mn.Simulator(game, stop=2)
        sim.set(z=0)  # a whole number of Python
        sim.step()
        assert sim.history["y"].tolist() == [math.inf, math.inf]
        assert game.run(stop=1, z=False)["y"].tolist() == [math.inf, math.inf]

    still = mn.parse("stock s = 1\nflow f: -> s = (5 - s) * MIN(1, 1 / TIME)")
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)  # NumPy's warnings stay off
        found = still.equilibrium()  # at time 0, where 1 / TIME is an infinity
    assert found.success and found.stocks["s"] == pytest.approx(5)


def test_calls_inside_calls_are_generated_in_one_pass(monkeypatch):
    """The code generator visits each part of an equation once: visiting the condition
    of ``IF_THEN_ELSE`` twice would double the work at every level."""
    from moniac.core import compiler

    visits = 0
    visit = compiler._CodeGen.visit

    def counted(self, expr):
        nonlocal visits
        visits += 1
        return visit(self, expr)

    monkeypatch.setattr(compiler._CodeGen, "visit", counted)
    depth = 18
    equation = "s > 0"
    for _ in range(depth):
        equation = f"IF_THEN_ELSE(AND({equation}, NOT(OR(s < 9, 0))), 1, 0)"
    model = mn.parse(f"stock s = 1\nflow f: -> s = 0\naux y = {equation}")
    visits = 0
    model.compiled.code(model.compiled.nodes["y"].expr)
    assert visits < 40 * depth
    assert model.run(stop=1)["y"].tolist() == [0, 0]


@pytest.mark.spec("SEM-VAL-2")
def test_a_warning_names_the_first_value_that_is_not_finite():
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        df = run("const z = 0\nstock s = 1\nflow f: -> s = 1\naux y = 1 / (s - 2) + z", stop=3)
    messages = [str(w.message) for w in caught if issubclass(w.category, mn.SimulationWarning)]
    assert len(messages) == 1
    assert "'y' at time 1" in messages[0]
    assert df["y"].tolist() == [-1, math.inf, 1, 0.5]


@pytest.mark.spec("SEM-VAL-3")
@pytest.mark.parametrize(
    "equation,value",
    [
        ("2 < 3", 1),
        ("2 > 3", 0),
        ("2 and 3", 1),
        ("0 or 0", 0),
        ("not 0.5", 0),
        ("AND(2, -1)", 1),
        ("OR(0, 0.1)", 1),
        ("NOT(-3)", 0),
        ("IF_THEN_ELSE(0.5, 1, 2)", 1),
        ("IF_THEN_ELSE(-0.5, 1, 2)", 1),
        ("IF_THEN_ELSE(0, 1, 2)", 2),
        ("1 if 0.0 else 2", 2),
    ],
)
def test_truth_values(equation, value):
    assert run(f"aux y = {equation}", stop=1)["y"].iloc[0] == value


# A truth value is the number 1 or 0 wherever an equation computes with it
TRUTH_VALUES_AS_NUMBERS = [
    ("aux y = (s > 0) + (s > 0)", 2),
    ("aux y = (s > 0) - (s > 0)", 0),
    ("aux y = -(s > 0)", -1),
    ("aux y = 5 - (s > 0)", 4),
    ("aux y = (s > 0) * 5", 5),
    ("aux y = (s > 0) / (s > 5)", math.inf),
    ("aux y = (s > 0) ** -1 + (s > 0) // 1 + (s > 0) % 2", 3),
    ("aux y = (s > 0 and s < 5) + (s > 0)", 2),
    ("aux y = (s > 0 or s > 5) + (s > 0)", 2),
    ("aux y = (not s > 5) + (s > 0)", 2),
    ("aux y = (0 < s < 5) + (s > 0)", 2),
    ("aux y = AND(s > 0, s < 5) + OR(s > 0, 0)", 2),
    ("aux y = 1 / AND(1, 0)", math.inf),
    ("aux y = 1 / NOT(s)", math.inf),
    ("aux y = -NOT(0)", -1),
    ("aux y = (1 > 0) + (2 > 0)", 2),
    ("aux y = 1 / (1 > 2)", math.inf),
    ("aux big = s > 0\naux old = s < 5\naux y = big + old", 2),
    ("aux big = s > 0\naux y = -big", -1),
    ("aux big = s > 0\naux y = EXP(big)", math.e),
    ("aux y = EXP(s > 0)", math.e),
    ("aux y = SQRT(s > 0) + LN(s > 0) + SIN(s > 5)", 1),
    ("aux y = ABS(s > 0) + MAX(s > 0, s > 5) + MIN(1, s > 0)", 3),
    ("aux y = IF_THEN_ELSE(s > 0, s > 0, 0) + IF_THEN_ELSE(s > 5, 0, s > 0)", 2),
    ("const c = 2 > 1\naux y = c + c", 2),
]


@pytest.mark.spec("SEM-VAL-3")
@pytest.mark.parametrize("ensemble", [False, True], ids=["one run", "ensemble"])
@pytest.mark.parametrize("text,value", TRUTH_VALUES_AS_NUMBERS)
def test_truth_values_compute_as_numbers(text, value, ensemble):
    assert _close(_first_value(text, ensemble), value)


# A model with dimensions is computed by code of its own, so the same cases are computed
# there: as single values beside a variable with dimensions, and for every element
_BESIDE_DIMENSIONS = (
    "dim d: a, b\nstock z[d] = 1\nflow g[d]: -> z = 0\n"
    "stock s = 1\nflow f: -> s = k * 0\nconst k = 1\n"
)
_EVERY_ELEMENT = (
    "dim d: a, b\ndim e: p, q, r\nstock s[d] = 1\nflow f[d]: -> s = k * 0\nconst k = 1\n"
    "const w[d, e] = 1, 2, 3; 4, 5, 6\n"
)


def _first_values(model: mn.Model, ensemble: bool) -> list[float]:
    """The first value of ``y``, or of each of its elements, in every run."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", mn.SimulationWarning)
        if not ensemble:
            frame = model.run(stop=1)
            return [float(frame[c].iloc[0]) for c in frame.columns if c.split("[")[0] == "y"]
        runs = model.run(stop=1, k=np.array([1.0, 2.0, 3.0]))
    names = [n for n in runs.names if n.split("[")[0] == "y"]
    return [float(v) for n in names for v in np.asarray(runs[n])[0]]


@pytest.mark.spec("SEM-VAL-1", "SEM-VAL-3")
@pytest.mark.parametrize("ensemble", [False, True], ids=["one run", "ensemble"])
@pytest.mark.parametrize("every", [False, True], ids=["beside dimensions", "every element"])
@pytest.mark.parametrize("text,value", NOT_DOUBLES_ON_THEIR_OWN + TRUTH_VALUES_AS_NUMBERS)
def test_values_are_doubles_in_a_model_with_dimensions(text, value, every, ensemble):
    if every:  # every variable of the case gets the dimension d
        text = "\n".join(
            line.replace(" =", "[d] =", 1) if line.startswith(("aux ", "const ")) else line
            for line in text.split("\n")
        )
        model = mn.parse(_EVERY_ELEMENT + text)
    else:
        model = mn.parse(_BESIDE_DIMENSIONS + text)
    got = _first_values(model, ensemble)
    assert len(got) == (2 if every else 1) * (3 if ensemble else 1)
    assert all(_close(v, value) for v in got)


# What only a model with dimensions has: the functions over dimensions, the number of
# elements, one element picked out, and constants given element by element
DOUBLES_OVER_DIMENSIONS = [
    ("aux y = SUM(s[d!] > 0) / 0", math.inf),
    ("aux y = 1 / SUM(s[d!] > 5)", math.inf),
    ("aux y = SUM(s[d!] > 0) + SUM(s[d!] < 5)", 4),
    ("aux y = PROD(s[d!] > 0) / PROD(s[d!] > 5)", math.inf),
    ("aux y = PROD(w[d!, e!] * 10) ** 400", math.inf),
    ("aux y = VMAX(w[d!, e!]) ** 400", math.inf),
    ("aux y = 1 / VMIN(s[d!] - 1)", math.inf),
    ("aux y = SUM(w[d!, e!] > 3) ** -1", 1 / 3),
    ("aux y = SUM(w[d!, e!]) // 0 + SUM(s[d!]) % 2", math.inf),
    ("aux y = ELMCOUNT(d) / 0", math.inf),
    ("aux y = -ELMCOUNT(d) / 0", -math.inf),
    ("aux y = ELMCOUNT(d) ** 2000", math.inf),
    ("aux y = ELMCOUNT(d) % 0", math.nan),
    ("aux y = ELMCOUNT(d) // 0", math.inf),
    ("aux y = 1 / (ELMCOUNT(d) - ELMCOUNT(d))", math.inf),
    ("aux y = ELMCOUNT(e) ** -1", 1 / 3),
    ("aux y = s[a] / (s[b] - 1)", math.inf),
    ("aux y = (s[a] > 0) + (s[b] > 0)", 2),
    ("aux y = -(s[a] > 0)", -1),
    ("aux y = (w[a, p] > 0) / (w[b, r] > 9)", math.inf),
    ("aux y[d] = SUM(w[d, e!] > 0) / (s - 1)", math.inf),
    ("aux y[d] = ELMCOUNT(e) / (s - 1)", math.inf),
    ("aux y[d] = (SUM(w[d, e!]) > 0) + (s > 0)", 2),
    ("aux y[e] = SUM(w[d!, e] > 0) ** -1", 0.5),
    ("aux y[d] = 1 / (s[a] - 1)", math.inf),
    ("aux y[d] = 7 // 2 + 7 % 2 + 7 / 2", 7.5),
    ("aux y[d] = 1 / 0", math.inf),
    ("aux y[d] = 10 ** 400", math.inf),
    ("const c[d] = 0, 0\naux y[d] = 1 / c", math.inf),
    ("const c[d] = 3, 3\naux y[d] = c ** 50", 3.0**50),
    ("const c[d] = 3, 3\naux y = c[a] ** 50 / (c[b] - 3)", math.inf),
    ("aux y[d] = s[b] if s[a] > 5 else 1 / (s - 1)", math.inf),
    ("aux y[d] = IF_THEN_ELSE(s > 5, s[a], 1 / (s - 1))", math.inf),
    ("aux y = 1 / VECTOR_SELECT(s[d!] > 5, s[d!], 0, 0)", math.inf),
    ("aux y = VECTOR_SELECT(s[d!] > 0, w[d!, e!] > 3, 0, 0) ** -1", 1 / 3),
    ("aux y[d] = 1 / VECTOR_SELECT(w[d, e!] > 9, w[d, e!], 0, 3)", math.inf),
    ("aux y[d] = VECTOR_SELECT(w[d, e!] > 0, w[d, e!] > 0, 0, 4) ** -1 + (s > 0)", 2),
    ("aux y[d] = 1 / (VECTOR_RANK(s, 1) - VECTOR_SORT_ORDER(s, 1) - 1)", math.inf),
    ("aux y[d] = (VECTOR_RANK(s, 1) - VECTOR_SORT_ORDER(s, 1)) ** -1 + (s > 0)", 2),
    ("aux y[d] = VECTOR_RANK(s, s > 5) - VECTOR_SORT_ORDER(s, s > 0) + (s > 0)", 2),
    ("aux y[d] = 1 / ALLOCATE_BY_PRIORITY(s, s, 1, 0)", math.inf),
    ("aux y[d] = ALLOCATE_BY_PRIORITY(s > 0, s > 0, 1, 9) + (s > 0)", 2),
    ("aux y[d] = ALLOCATE_BY_PRIORITY(3 * s, s, 0, 6) ** 50", 3.0**50),
]


@pytest.mark.spec("SEM-VAL-1", "SEM-VAL-3")
@pytest.mark.parametrize("ensemble", [False, True], ids=["one run", "ensemble"])
@pytest.mark.parametrize("text,value", DOUBLES_OVER_DIMENSIONS)
def test_values_over_dimensions_are_doubles(text, value, ensemble):
    got = _first_values(mn.parse(_EVERY_ELEMENT + text), ensemble)
    assert got and all(_close(v, value) for v in got)


@pytest.mark.spec("SEM-VAL-1")
def test_the_code_of_a_model_with_dimensions_computes_with_doubles():
    model = mn.parse(_EVERY_ELEMENT + "aux y[d, e] = w ** 400 * (s > 0)\naux n = ELMCOUNT(e)")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", mn.SimulationWarning)
        frame = model.run(stop=1)
    powers = [1.0, 2.0**400, 3.0**400, 4.0**400, 5.0**400, math.inf]
    assert [frame[f"y[{d},{e}]"].iloc[0] for d in "ab" for e in "pqr"] == powers
    assert frame.to_numpy().dtype == np.float64 and frame["n"].iloc[0] == 3.0
    source = model.source()
    assert "_np.float64(3)" in source  # the number of elements is a double, not a count
    assert "_as_float(v_s > 0)" in source  # and so is a truth value that is computed with


@pytest.mark.spec("SEM-VAL-4")
def test_the_branch_not_taken():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        df = run(
            "const a = 0\naux y = IF_THEN_ELSE(a > 0, 1 / a, 0)\naux w = LN(a) if a > 0 else -1",
            stop=1,
        )
    assert df["y"].tolist() == [0, 0] and df["w"].tolist() == [-1, -1]


@pytest.mark.spec("SEM-VAL-5")
@pytest.mark.parametrize(
    "equation,value",
    [
        ("-7 // 2", -4),
        ("7 // 2", 3),
        ("-7 % 3", 2),
        ("7 % -3", -2),
        ("7.5 % 2", 1.5),
        ("2 ** 0.5", math.sqrt(2)),
        ("one * -7 // 2", -4),
        ("one * -7 % 3", 2),
    ],
)
def test_floor_division_and_remainder(equation, value):
    assert run(f"const one = 1\naux y = {equation}", stop=1)["y"].iloc[0] == value


# --------------------------------------------------------------------------
# runs
# --------------------------------------------------------------------------


@pytest.mark.spec("SEM-RUN-1")
def test_the_columns_of_a_run():
    text = "aux y = SMOOTH(c, 1)\nconst c = 2\nstock s = 1\nflow f: -> s = y\ndata d = 1"
    df = run(text, stop=1)
    assert df.index.name == "time"
    assert list(df.columns) == ["y", "s", "f", "d"]
    assert list(run(text, stop=1, include_constants=True).columns) == ["y", "s", "f", "d", "c"]


@pytest.mark.spec("SEM-RUN-2")
def test_what_a_run_may_change():
    text = "const rate = 1\nlookup g = (0, 0), (1, 1)\ndata d\naux y = rate + g(time) + d"
    df = run(text, stop=1, rate=2, g=[(0, 5), (1, 5)], data={"d": pd.Series([1.0], index=[0])})
    assert df["y"].tolist() == [8, 8]
    with pytest.raises(mn.ModelError, match="Did you mean 'rate'"):
        run(text, stop=1, rat=2)
    with pytest.raises(mn.ModelError):
        run(text, stop=1, y=2)


@pytest.mark.spec("SEM-RUN-3")
def test_ensembles():
    text = "const a = 1\nconst b = 1\nstock s = 0\nflow f: -> s = a * b + s * 0.1"
    runs = mn.parse(text).run(a=[1, 2, 3], b=np.array([4, 5, 6]), stop=3)
    assert np.asarray(runs).shape[2] == 3
    for params, single in runs.runs():
        alone = run(text, stop=3, a=params["a"], b=params["b"])
        pd.testing.assert_frame_equal(single, alone, check_names=False, check_like=True)
    with pytest.raises(mn.ModelError, match="same length"):
        mn.parse(text).run(a=[1, 2], b=[1, 2, 3], stop=1)


@pytest.mark.spec("SEM-RUN-4")
def test_series_of_inputs():
    series = pd.Series([1.0, np.nan, 3.0], index=[1, 2, 3])
    df = run("data d\naux y = d", stop=4, data={"d": series})
    assert df["y"].tolist() == [1, 1, 2, 3, 3]
    dates = pd.Series([1.0, 3.0], index=pd.to_datetime(["2000-01-01", "2002-01-01"]))
    df = run("data d\naux y = d", start=2000, stop=2002, data={"d": dates})
    assert df["y"].tolist() == pytest.approx([1, 2, 3], abs=0.01)


@pytest.mark.spec("SEM-RUN-5")
def test_a_run_saves_a_limited_number_of_values(monkeypatch):
    from moniac.core import integrator

    assert integrator.MAX_SAVED == 100_000_000
    model = mn.parse("const k = 1\nstock s = 0\nflow f: -> s = k")  # columns s and f
    with pytest.raises(mn.SimulationError, match="would save 400000002 values") as caught:
        model.run(stop=200_000_000)  # 200,000,001 rows of two columns
    for part in ("start=0.0", "stop=200000000.0", "dt=1.0", "saveper=1.0", "raise saveper"):
        assert part in str(caught.value)
    with pytest.raises(mn.SimulationError, match="would save"):
        model.run(stop=200_000_000, method="rk45")
    monkeypatch.setattr(integrator, "MAX_SAVED", 2 * 11 * 3)
    assert "3 runs" in repr(model.run(stop=10, k=[1, 2, 3]))  # rows x columns x members: the limit
    with pytest.raises(mn.SimulationError, match="11 rows, 2 columns, 4 member"):
        model.run(stop=10, k=[1, 2, 3, 4])
    # what is saved counts, not the steps: 100,000 steps and three rows
    monkeypatch.setattr(integrator, "MAX_SAVED", 6)
    df = model.run(stop=100_000, saveper=50_000)
    assert df.index.tolist() == [0, 50_000, 100_000] and df["s"].iloc[-1] == 100_000


@pytest.mark.spec("SEM-DIM-7")
def test_an_equation_computes_a_limited_number_of_numbers_at_a_time(monkeypatch):
    from moniac.core import dims

    assert dims.MAX_NUMBERS == 10_000_000
    head = "dim a: a1, a2, a3\ndim b: b1, b2\ndim c: c1, c2\nconst x[a, b] = 1\nconst y[c] = 2\n"
    marked = head + "aux t = SUM(x[a!, b!] * y[c!])"  # 3 x 2 x 2 numbers, and one value
    whole = head + "aux z[a, b, c] = x[a, b] * y[c]"
    monkeypatch.setattr(dims, "MAX_NUMBERS", 12)
    assert run(marked, stop=1)["t"].iloc[-1] == 24
    assert run(whole, stop=1)["z[a3,b2,c2]"].iloc[-1] == 2
    monkeypatch.setattr(dims, "MAX_NUMBERS", 11)
    with pytest.raises(
        mn.DimensionError, match=r"'t' computes 12 numbers.*\[a, b, c\].*at most 11"
    ):
        run(marked, stop=1)
    with pytest.raises(mn.DimensionError, match="'z' computes 12 numbers"):
        run(whole, stop=1)
    # each expression is counted alone: two sums of six numbers are not twelve at a time
    assert run(head + "aux t = SUM(x[a!, b!]) + SUM(x[a!, b!])", stop=1)["t"].iloc[-1] == 12


@pytest.mark.spec("SEM-DIM-8")
def test_the_variables_of_a_model_hold_a_limited_number_of_values(monkeypatch):
    from moniac.core import dims

    assert dims.MAX_VALUES == 2_000_000
    head = "dim a: a1, a2, a3\ndim b: b1, b2\n"
    rest = "stock s[a] = 0\nflow f[a]: -> s = k[a, b1]\naux x = SUM(s[a!])\n"
    # k has 6 values, s and f have 3 each; x, without dimensions, is not counted
    given = {
        "const k[a, b] = 1\n": 3,  # an equation for every element
        "const k[a, b] = 1, 2; 3, 4; 5, 6\n": 9,  # a list
        "const k[a1, b] = 1\nconst k[a2, b] = 2, 3\nconst k[a3, b] = 4\n": 7,  # numbers by part
        "aux k[a1, b] = time\naux k[a2, b] = 2\naux k[a3, b] = 4\n": 6,  # equations by part
    }
    for k, x in given.items():
        monkeypatch.setattr(dims, "MAX_VALUES", 12)
        assert run(head + k + rest, stop=1)["x"].iloc[-1] == x
        monkeypatch.setattr(dims, "MAX_VALUES", 11)
        with pytest.raises(
            mn.DimensionError, match=r"'f' has 3 values.*\[a\].*before it have 9.*at most 11"
        ):
            run(head + k + rest, stop=1)
    # the hidden elements of a stateful function count as the variables do: the input
    # of the smooth and its stock, 3 values each, besides the 3 of x and the 3 of y
    smooth = head + "aux x[a] = time\naux y[a] = SMOOTH(x[a], 2)\n"
    monkeypatch.setattr(dims, "MAX_VALUES", 12)
    assert run(smooth, stop=2)["y[a3]"].iloc[-1] == 0.5
    monkeypatch.setattr(dims, "MAX_VALUES", 8)
    with pytest.raises(mn.DimensionError, match="a hidden variable of 'y' has 3 values"):
        run(smooth, stop=1)
    # the count comes from the sizes of the dimensions, before an array is made
    names = ", ".join(f"d{i}" for i in range(1, 16))
    wide = "".join(f"dim d{i}: p{i}, q{i}\n" for i in range(16))
    wide += f"const z[p0, {names}] = 1\nconst z[q0, {names}] = 2\n"
    monkeypatch.setattr(dims, "MAX_VALUES", 2**16 - 1)
    with pytest.raises(mn.DimensionError, match="line 17: 'z' has 65536 values"):
        mn.parse(wide)
    mn.set_lang("ko")
    with pytest.raises(mn.DimensionError, match="'z'의 값은 65536개입니다.*모두 합쳐 65535개까지"):
        mn.parse(wide)


@pytest.mark.spec("SEM-DIM-9")
def test_a_variable_and_an_expression_have_a_limited_number_of_dimensions():
    import json

    from moniac.core import dims

    assert dims.MAX_DIMS == 16

    def head(n: int) -> str:  # the first dimension has two elements, the others one
        return "dim d0: p, q\n" + "".join(f"dim d{i}: e{i}\n" for i in range(1, n))

    def over(n: int, first: str = "d0") -> str:
        return ", ".join([first] + [f"d{i}" for i in range(1, n)])

    def joined(n: int) -> str:  # n constants of one dimension each, in one sum
        constants = "".join(f"const a{i}[d{i}] = 2\n" for i in range(n))
        return (
            head(n)
            + constants
            + "aux t = SUM("
            + " * ".join(f"a{i}[d{i}!]" for i in range(n))
            + ")"
        )

    # sixteen dimensions: a variable over them, and an expression that brings them together
    column = "x[q," + ",".join(f"e{i}" for i in range(1, 16)) + "]"
    assert run(head(16) + f"aux x[{over(16)}] = time * 2", stop=1)[column].iloc[-1] == 2
    assert run(joined(16), stop=1)["t"].iloc[-1] == 2 * 2**16
    # seventeen, however the variable is defined
    for body in (
        f"aux x[{over(17)}] = time",
        f"const x[{over(17)}] = 1",
        f"const x[{over(17)}] = 1, 2",
        f"stock x[{over(17)}] = 0",
        f"const x[{over(17, 'p')}] = 1",
        f"aux x[{over(17, 'p')}] = time",
    ):
        with pytest.raises(
            mn.DimensionError,
            match="line 18: 'x' has 17 dimensions; a variable may have at most 16",
        ):
            mn.parse(head(17) + body)
    with pytest.raises(
        mn.DimensionError,
        match="line 35: equation of 't' brings 17 dimensions together in one expression"
        ".*at most 16 dimensions at a time",
    ):
        mn.parse(joined(17))
    # a program, with the dimensions given or taken from the equation
    m = mn.Model("built")
    many = [mn.Dim("d0", ["p", "q"])] + [mn.Dim(f"d{i}", [f"e{i}"]) for i in range(1, 17)]
    with pytest.raises(mn.DimensionError, match="'x' has 17 dimensions"):
        m.aux("x", mn.time, dims=many)
    built = mn.Model("built")
    for i, d in enumerate(many):
        built.const(f"a{i}", 2, dims=d)
    built.aux("y", " * ".join(f"a{i}[d{i}]" for i in range(17)))
    with pytest.raises(mn.DimensionError, match="'y' has 17 dimensions"):
        built.compiled  # noqa: B018  (the variable has the dimensions of its equation)
    # an IR document
    document = json.loads(mn.parse(head(16) + f"aux x[{over(16)}] = time").to_ir().to_json())
    document["dims"].append({"name": "d16", "elements": ["e16"]})
    document["elements"][0]["dims"].append("d16")
    with pytest.raises(mn.DimensionError, match="'x' has 17 dimensions"):
        mn.from_ir(mn.ir.Model.from_json(json.dumps(document)))
    mn.set_lang("ko")
    with pytest.raises(
        mn.DimensionError,
        match="18번째 줄: 'x'의 차원은 17개입니다. 변수 하나의 차원은 16개까지입니다",
    ):
        mn.parse(head(17) + f"aux x[{over(17)}] = time")
    with pytest.raises(mn.DimensionError, match="'t' 식의 한 표현식에서 차원 17개가 만납니다"):
        mn.parse(joined(17))
