"""Rules of docs/en/spec/functions.md: calls, pure functions, time functions, lookups,
functions with memory and random numbers. tests/functions/ checks the same functions in
more detail; these tests follow the formulas of the specification."""

from __future__ import annotations

import math
import warnings

import numpy as np
import pandas as pd
import pytest

import moniac as mn


def run(text: str, **kw) -> pd.DataFrame:
    return mn.parse(text).run(**kw)


def first(equation: str, **consts) -> float:
    text = "".join(f"const {k} = {v}\n" for k, v in consts.items()) + f"aux y = {equation}"
    return run(text, stop=1)["y"].iloc[0]


# --------------------------------------------------------------------------
# calls
# --------------------------------------------------------------------------


@pytest.mark.spec("FN-CALL-1")
def test_what_a_call_refers_to():
    assert run("lookup step = (0, 5), (1, 7)\naux y = step(time)", stop=1)["y"].tolist() == [5, 7]
    assert first("max(1, 2) + Max(3, 4) + MAX(5, 6)") == 12

    @mn.vectorize
    def triple(x):
        return 3 * x

    m = mn.Model("py", stop=1)
    m.aux("y", triple(m.const("c", 2)))
    assert m.run()["y"].tolist() == [6, 6]
    with pytest.raises(mn.UndefinedNameError, match="SMOOTH"):
        run("aux y = SMOTH(1, 2)", stop=1)
    with pytest.raises(mn.ModelError, match="not a function"):
        run("const c = 1\naux y = c(2)", stop=1)


@pytest.mark.spec("FN-CALL-2")
@pytest.mark.parametrize(
    "equation,ok",
    [
        ("MIN(1)", False),
        ("MIN(1, 2, 3, 4)", True),
        ("AND(1)", True),
        ("OR(0, 0, 1)", True),
        ("STEP(1)", False),
        ("RAMP(1, 0)", True),
        ("RAMP(1, 0, 5, 6)", False),
        ("LOG(8)", False),
        ("SMOOTHN(time, 1, 0)", False),
        ("RANDOM_UNIFORM(0, 1, 2, 3)", False),
    ],
)
def test_numbers_of_arguments(equation, ok):
    if ok:
        run(f"aux y = {equation}", stop=1)
    else:
        with pytest.raises(mn.EquationError, match=equation.split("(")[0]):
            run(f"aux y = {equation}", stop=1)


@pytest.mark.spec("FN-CALL-2")
def test_a_lookup_takes_one_argument():
    with pytest.raises(mn.MoniacError):
        run("lookup g = (0, 1), (1, 2)\naux y = g(1, 2)", stop=1)


@pytest.mark.spec("FN-CALL-3")
def test_where_functions_may_appear():
    assert run("lookup g = (0, 1), (5, 6)\nstock s = g(2) + STEP(1, 0)", stop=1)["s"].tolist() == [
        4,
        4,
    ]
    assert run("stock s = INTEG(SMOOTH(time, 1), 0)", stop=1)["s"].tolist() == [0, 0]
    for bad in (
        "stock s = WITH_LOOKUP(2, ((0, 1), (5, 6)))",
        "aux y = INTEG(1, 2)",
        "aux y = 1 + INTEG(1, 2)",
        "stock s = SMOOTH(1, 2)",
        "stock s = RANDOM_UNIFORM(0, 1)",
        "const c = RANDOM_UNIFORM(0, 1)\naux y = c",
    ):
        with pytest.raises(mn.MoniacError):
            run(bad, stop=1)


@pytest.mark.spec("FN-CALL-3")
@pytest.mark.parametrize(
    "call", ["STEP(1, 2)", "1 + pulse(1, 2)", "RAMP(1, 0, 2)", "PULSE_TRAIN(0, 1, 2, 5)"]
)
def test_a_time_function_in_a_constant(call):
    with pytest.raises(mn.EquationError, match=r"\(\) changes with the time .* constant 'c'"):
        run(f"const c = {call}\naux y = c", stop=1)
    # a lookup of the same name is a lookup, and initial values may use time functions
    assert (
        run("lookup step = (0, 1), (1, 2)\nconst c = step(0.5)\naux y = c", stop=1)["y"][0] == 1.5
    )
    assert run("stock s = STEP(1, 0)\nflow f: -> s = 0", stop=1)["s"].tolist() == [1, 1]


@pytest.mark.spec("FN-CALL-4")
@pytest.mark.parametrize(
    "equation",
    [
        "SMOOTH(x, time=3)",
        "SMOOTHI(x, 3, initial=0)",
        "SMOOTHN(x, 3, 0, order=2)",
        "DELAY1(x, x > 1)",
        "DELAY_FIXED(x, 1, init=0)",
        "TREND(x, 3, init=0)",
        "FORECAST(x, 3, horizon=2)",
        "NPV(x, rate=0.1, 0, 1)",
        "NPV(x, 0.1, 0, factor=1)",
    ],
)
def test_no_comparison_where_a_time_is_expected(equation):
    text = "const time_ = 1\naux x = 1 + time".replace("time_", "rate")
    with pytest.raises(mn.EquationError, match="comparison"):
        run(
            f"{text}\nconst initial = 0\nconst order = 1\nconst init = 0\n"
            f"const horizon = 1\nconst factor = 1\naux y = {equation}",
            stop=1,
        )


@pytest.mark.spec("FN-CALL-4")
def test_comparisons_elsewhere():
    df = run(
        "aux x = time\naux y = SMOOTH(x > 1, 2) + SAMPLE_IF_TRUE(x = 1, x, 0) + (x == 2) * 3",
        stop=2,
    )
    assert df["y"].tolist() == [0, 1, 4]


# --------------------------------------------------------------------------
# pure functions
# --------------------------------------------------------------------------


@pytest.mark.spec("FN-MATH-1")
@pytest.mark.parametrize(
    "equation,value",
    [
        ("ABS(-2.5)", 2.5),
        ("SQRT(2)", math.sqrt(2)),
        ("SIGN(-3)", -1),
        ("SIGN(0)", 0),
        ("SIGN(0.1)", 1),
        ("INTEGER(-2.7)", -2),
        ("INTEGER(2.7)", 2),
        ("MIN(3, 1, 2)", 1),
        ("MAX(3, 1, 2)", 3),
    ],
)
def test_functions_with_an_exact_result(equation, value):
    assert first(equation) == value


@pytest.mark.spec("FN-MATH-1")
@pytest.mark.parametrize(
    "equation,value",
    [
        ("EXP(1)", math.e),
        ("LN(10)", math.log(10)),
        ("LOG(8, 2)", 3.0),
        ("LOG10(1000)", 3.0),
        ("SIN(1)", math.sin(1)),
        ("COS(1)", math.cos(1)),
        ("TAN(1)", math.tan(1)),
        ("ARCSIN(0.5)", math.asin(0.5)),
        ("ARCCOS(0.5)", math.acos(0.5)),
        ("ARCTAN(2)", math.atan(2)),
        ("TANH(0.5)", math.tanh(0.5)),
        ("POWER(2, 0.5)", math.sqrt(2)),
        ("POWER(2, -1)", 0.5),
    ],
)
def test_functions_of_the_math_library(equation, value):
    # numpy and Python's math module may take different libraries (numpy's SIMD code on
    # Linux gives ARCCOS(0.5) one unit in the last place below math.acos(0.5))
    assert abs(first(equation) - value) <= 4 * math.ulp(value)


@pytest.mark.spec("FN-MATH-1")
def test_outside_the_domain():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", mn.SimulationWarning)
        assert math.isnan(first("SQRT(-1)"))
        assert first("LN(0)") == -math.inf
        assert math.isnan(first("ARCSIN(2)"))


@pytest.mark.spec("FN-MATH-2")
def test_xidz_and_zidz():
    assert first("XIDZ(1, 0, 7)") == 7
    assert first("XIDZ(1, 4, 7)") == 0.25
    assert first("ZIDZ(1, 0)") == 0
    assert first("ZIDZ(3, 2)") == 1.5


@pytest.mark.spec("FN-MATH-3")
@pytest.mark.parametrize(
    "x,q,value", [(7.3, 2, 6), (-7.3, 2, -6), (7.3, 0, 7.3), (7.3, -2, 7.3), (0.75, 0.25, 0.75)]
)
def test_quantum(x, q, value):
    assert first(f"QUANTUM({x}, {q})") == value


@pytest.mark.spec("FN-MATH-4")
@pytest.mark.parametrize(
    "a,b,value", [(7, 3, 1), (-7, 3, 2), (7, -3, -2), (-9.1, 3, 2.9), (6, 3, 0)]
)
def test_modulo(a, b, value):
    assert first(f"MODULO({a}, {b})") == pytest.approx(value, abs=1e-12)
    assert first("MODULO(a, b)", a=a, b=b) == first("a % b", a=a, b=b)


@pytest.mark.spec("FN-MATH-5")
@pytest.mark.parametrize(
    "x,value", [(2.5, 2), (3.5, 4), (-2.5, -2), (0.5, 0), (1.5, 2), (2.4, 2), (-2.6, -3)]
)
def test_round_half_to_even(x, value):
    assert first(f"ROUND({x})") == value


@pytest.mark.spec("FN-LOGIC-1")
@pytest.mark.parametrize(
    "equation,value",
    [
        ("IF_THEN_ELSE(1, 2, 3)", 2),
        ("IF_THEN_ELSE(0, 2, 3)", 3),
        ("AND(1, 2, 3)", 1),
        ("AND(1, 0, 3)", 0),
        ("OR(0, 0)", 0),
        ("OR(0, 2)", 1),
        ("NOT(0)", 1),
        ("NOT(2)", 0),
    ],
)
def test_logic(equation, value):
    assert first(equation) == value


# --------------------------------------------------------------------------
# time functions
# --------------------------------------------------------------------------


def series(equation: str, **kw) -> list[float]:
    kw.setdefault("stop", 4)
    return run(f"aux y = {equation}", **kw)["y"].tolist()


@pytest.mark.spec("FN-TIME-1")
def test_step():
    assert series("STEP(5, 2)") == [0, 0, 5, 5, 5]
    assert series("STEP(5, 1.4)") == [0, 5, 5, 5, 5]  # the nearer step
    assert series("STEP(5, 1.6)") == [0, 0, 5, 5, 5]
    assert series("STEP(5, 0.6)", dt=0.5, stop=1) == [0, 5, 5]
    assert series("STEP(5, 0.8)", dt=0.5, stop=1) == [0, 0, 5]


@pytest.mark.spec("FN-TIME-2")
def test_pulse():
    assert series("PULSE(1, 2)") == [0, 1, 1, 0, 0]
    assert series("PULSE(1, 0.1)") == [0, 1, 0, 0, 0]  # at least one step
    assert series("PULSE(1, 0)") == [0, 1, 0, 0, 0]
    assert series("PULSE(1, 1)", dt=0.25, stop=2) == [0, 0, 0, 0, 1, 1, 1, 1, 0]


@pytest.mark.spec("FN-TIME-3")
def test_pulse_train():
    assert series("PULSE_TRAIN(1, 1, 3, 20)", stop=10) == [0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1]
    assert series("PULSE_TRAIN(1, 1, 3, 7)", stop=10) == [0, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0]
    for interval in (0, -2):
        assert series(f"PULSE_TRAIN(1, 2, {interval}, 0)", stop=6) == [0, 1, 1, 0, 0, 0, 0]


@pytest.mark.spec("FN-TIME-4")
def test_a_pulse_that_has_started_stops_at_the_end():
    assert series("PULSE_TRAIN(1, 2, 5, 7)", stop=9) == [0, 1, 1, 0, 0, 0, 1, 0, 0, 0]


@pytest.mark.spec("FN-TIME-5")
def test_ramp():
    assert series("RAMP(2, 1, 3)") == [0, 0, 2, 4, 4]
    assert series("RAMP(2, 1)") == [0, 0, 2, 4, 6]
    assert series("RAMP(2, 1)", dt=0.5, stop=2) == [0, 0, 0, 1, 2]


@pytest.mark.spec("FN-TIME-6")
@pytest.mark.parametrize("method,added", [("euler", 100), ("rk2", 100), ("rk4", 250 / 3)])
def test_time_functions_at_the_stages(method, added):
    df = run("stock s = 0\nflow f: -> s = 100 * PULSE(3, 1)", stop=6, dt=0.25, method=method)
    assert df["s"].iloc[-1] == pytest.approx(added, rel=1e-12)


@pytest.mark.spec("FN-TIME-7")
@pytest.mark.parametrize(
    "method,width,added",
    [("rk45", 0.25, 0), ("rk45", 1, 100), ("lsoda", 0.25, 0), ("lsoda", 1, 0)],
)
def test_adaptive_methods_and_short_pulses(method, width, added):
    text = f"stock s = 0\nflow f: -> s = 100 * PULSE(3, {width})"
    df = run(text, stop=10, dt=0.25, method=method)
    assert df["s"].iloc[-1] == pytest.approx(added, abs=0.01)


@pytest.mark.spec("FN-TIME-7")
def test_adaptive_methods_switch_at_the_time():
    df = run("stock s = 0\nflow f: -> s = STEP(1, 2.5)", stop=5, method="rk45")
    assert df["s"].iloc[-1] == pytest.approx(2.5, abs=1e-6)


# --------------------------------------------------------------------------
# lookups
# --------------------------------------------------------------------------


@pytest.mark.spec("FN-LOOKUP-1")
def test_lookups():
    text = "lookup g = (2, 4), (0, 0), (4, 0)\naux y = g(x)\nconst x = 0"
    for x, value in [(-1, 0), (0, 0), (1, 2), (2, 4), (3, 2), (4, 0), (9, 0)]:
        assert run(text, stop=1, x=x)["y"].iloc[0] == value
    assert run("aux y = g(time)\nlookup g = (3, 7),", stop=1)["y"].tolist() == [7, 7]


@pytest.mark.spec("FN-LOOKUP-2")
def test_lookups_that_extrapolate():
    m = mn.Model("x", stop=4)
    m.lookup("g", [(1, 1), (2, 3)], extrapolate=True)
    m.aux("y", "g(time)")
    assert m.run()["y"].tolist() == [-1, 1, 3, 5, 7]


@pytest.mark.spec("FN-LOOKUP-3")
def test_with_lookup():
    assert series("WITH_LOOKUP(time, ((1, 0), (3, 4)))") == [0, 0, 2, 4, 4]


@pytest.mark.spec("FN-LOOKUP-4")
def test_a_run_with_other_points():
    text = "lookup g = (0, 0), (4, 4)\naux y = g(time)"
    assert run(text, stop=2, g=[(0, 10), (4, 14)])["y"].tolist() == [10, 11, 12]
    assert run(text, stop=2)["y"].tolist() == [0, 1, 2]


# --------------------------------------------------------------------------
# functions with memory
# --------------------------------------------------------------------------


@pytest.mark.spec("FN-STATE-1")
def test_each_call_keeps_its_own_state():
    m = mn.parse(
        "aux a = SMOOTH(STEP(1, 1), 2) + SMOOTH(STEP(1, 1), 2)\naux b = SMOOTH(STEP(1, 1), 2)"
    )
    df = m.run(stop=5)
    assert (df["a"] == 2 * df["b"]).all()
    expanded = m.explain(stage="expanded").ir
    hidden = [e for e in expanded.elements if e.name.startswith("__")]
    owners = [e.owner for e in hidden if e.kind == "stock"]
    assert owners == ["a", "a", "b"]


def euler_chain(x, tau: float, init: float, n: int, dt: float, steps: int) -> list[float]:
    """The stocks of FN-SMOOTH-1, integrated with Euler; the value is the last stock."""
    s = [init] * n
    out = [s[-1]]
    for k in range(steps):
        prev = [x(k * dt)] + s[:-1]
        s = [si + dt * (p - si) / (tau / n) for si, p in zip(s, prev, strict=True)]
        out.append(s[-1])
    return out


@pytest.mark.spec("FN-SMOOTH-1")
@pytest.mark.parametrize(
    "call,init,n",
    [
        ("SMOOTH(x, 4)", None, 1),
        ("SMOOTHI(x, 4, 7)", 7, 1),
        ("SMOOTH3(x, 4)", None, 3),
        ("SMOOTH3I(x, 4, 7)", 7, 3),
        ("SMOOTHN(x, 4, 7, 5)", 7, 5),
    ],
)
def test_smoothing(call, init, n):
    def x(t):
        return 2.0 + (10.0 if t >= 2 else 0.0)

    df = run(f"aux x = 2 + STEP(10, 2)\naux y = {call}", stop=10, dt=0.5)
    expected = euler_chain(x, 4, 2.0 if init is None else init, n, 0.5, 20)
    assert df["y"].tolist() == pytest.approx(expected, rel=1e-12)


@pytest.mark.spec("FN-SMOOTH-1")
def test_the_python_api_for_smoothing():
    m = mn.Model("s", stop=10, dt=0.5)
    x = m.aux("x", 2 + mn.step(10, 2))
    m.aux("y", mn.smooth(x, 4, initial=7, order=3))
    pd.testing.assert_series_equal(
        m.run()["y"],
        run("aux x = 2 + STEP(10, 2)\naux y = SMOOTH3I(x, 4, 7)", stop=10, dt=0.5)["y"],
    )


@pytest.mark.spec("FN-SMOOTH-2")
@pytest.mark.parametrize(
    "order,ok",
    [("2", True), ("n", True), ("0", False), ("1.5", False), ("time", False), ("k", False)],
)
def test_orders(order, ok):
    text = f"const n = 2\nconst k = n * 1\naux y = SMOOTHN(time, 2, 0, {order}) + DELAYN(time, 2, 0, {order})"
    if ok:
        run(text, stop=1)
    else:
        with pytest.raises(mn.MoniacError):
            run(text, stop=1)


@pytest.mark.spec("FN-STATE-2")
def test_the_hidden_elements_of_one_model_have_a_limit(monkeypatch):
    from moniac.core import stateful

    text = "aux x = 1\naux y = SMOOTHN(x + 1, 2, 0, 4) + DELAYN(x, 2, 0, 3)"
    expanded = mn.parse(text).explain(stage="expanded").ir
    hidden = [e for e in expanded.elements if e.name.startswith("__")]
    assert len(hidden) == (4 + 1) + 2 * 3  # the stages, and the argument that is no name
    monkeypatch.setattr(stateful, "MAX_HIDDEN", 11)
    run(text, stop=1)
    monkeypatch.setattr(stateful, "MAX_HIDDEN", 10)
    with pytest.raises(mn.ModelError, match="'y'.*DELAYN.*at most 10 "):
        run(text, stop=1)
    monkeypatch.undo()
    with pytest.raises(mn.ModelError, match="'y'.*SMOOTHN.*100000"):
        run("aux x = 1\naux y = SMOOTHN(x, 2, 0, 100001)", stop=1)
    with pytest.raises(mn.EquationError):
        run("aux x = 1\naux y = SMOOTHN(x, 2, 0, 1e999)", stop=1)


@pytest.mark.spec("FN-DELAY-1")
@pytest.mark.parametrize(
    "call,init,n",
    [
        ("DELAY1(x, 4)", None, 1),
        ("DELAY1I(x, 4, 7)", 7, 1),
        ("DELAY3(x, 4)", None, 3),
        ("DELAY3I(x, 4, 7)", 7, 3),
        ("DELAYN(x, 4, 7, 5)", 7, 5),
    ],
)
def test_material_delays(call, init, n):
    dt, steps, tau = 0.5, 20, 4.0
    init = 2.0 if init is None else init
    stocks = [init * tau / n] * n
    expected, total_in, total_out = [], 0.0, 0.0
    for k in range(steps + 1):
        t = k * dt
        x = 2.0 + (10.0 if t >= 2 else 0.0)
        outs = [s / (tau / n) for s in stocks]
        expected.append(outs[-1])
        ins = [x] + outs[:-1]
        stocks = [s + dt * (i - o) for s, i, o in zip(stocks, ins, outs, strict=True)]
        total_in, total_out = total_in + dt * x, total_out + dt * outs[-1]
    df = run(f"aux x = 2 + STEP(10, 2)\naux y = {call}", stop=10, dt=dt)
    assert df["y"].tolist() == pytest.approx(expected, rel=1e-12)
    # nothing is lost: what came in and has not come out is in the stocks
    assert sum(stocks) == pytest.approx(n * init * tau / n + total_in - total_out)


@pytest.mark.spec("FN-DELAY-2")
def test_delay_times_of_zero_or_less():
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        zero = run("aux y = SMOOTH(1 + STEP(1, 1), 0)", stop=3)
    assert not np.isfinite(zero["y"].iloc[-1])
    assert any(issubclass(w.category, mn.SimulationWarning) for w in caught)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        negative = run("aux y = DELAY1(1 + STEP(1, 1), -2)", stop=3)
    assert not caught
    assert abs(negative["y"].iloc[-1] - 2) > abs(negative["y"].iloc[1] - 2)


@pytest.mark.spec("FN-FIXED-1")
@pytest.mark.parametrize("method", ["euler", "rk2", "rk4"])
def test_pipeline_delay(method):
    df = run("aux x = time * time\naux y = DELAY_FIXED(x, 2, -1)", stop=6, method=method)
    assert df["y"].tolist() == [-1, -1, 0, 1, 4, 9, 16]


@pytest.mark.spec("FN-FIXED-1")
def test_a_delay_read_at_every_step():
    df = run("aux d = IF_THEN_ELSE(time < 4, 1, 2)\naux y = DELAY_FIXED(time * 10, d, -1)", stop=6)
    assert df["y"].tolist() == [-1, 0, 10, 20, 20, 30, 40]


@pytest.mark.spec("FN-FIXED-2")
def test_delays_between_steps_and_of_zero_or_less():
    df = run("aux y = DELAY_FIXED(time * 10, 1.5, -1)", stop=4)
    assert df["y"].tolist() == [-1, -1, 5, 15, 25]
    for delay in ("0", "-1"):
        df = run(f"aux y = DELAY_FIXED(time * 10, {delay}, -1)", stop=3)
        assert df["y"].tolist() == [-1, 0, 10, 20]


@pytest.mark.spec("FN-TREND-1")
def test_trend():
    dt, tau, g0 = 0.5, 3.0, 0.02
    df = run(f"aux x = 5 * EXP(0.1 * time)\naux y = TREND(x, {tau}, {g0})", stop=10, dt=dt)
    s = 5 / (1 + g0 * tau)
    expected = []
    for k in range(21):
        x = 5 * math.exp(0.1 * k * dt)
        expected.append((x - s) / (s * tau))
        s += dt * (x - s) / tau
    assert df["y"].tolist() == pytest.approx(expected, rel=1e-12)
    assert df["y"].iloc[0] == pytest.approx(g0)


@pytest.mark.spec("FN-FORECAST-1")
def test_forecast():
    dt, tau, h = 0.5, 3.0, 4.0
    df = run(f"aux x = 5 + time\naux y = FORECAST(x, {tau}, {h})", stop=10, dt=dt)
    s = 5.0
    expected = []
    for k in range(21):
        x = 5 + k * dt
        expected.append(x * (1 + (x - s) / (s * tau) * h))
        s += dt * (x - s) / tau
    assert df["y"].tolist() == pytest.approx(expected, rel=1e-12)


@pytest.mark.spec("FN-INITIAL-1")
@pytest.mark.parametrize("method", ["euler", "rk4", "rk45"])
def test_initial(method):
    df = run("aux y = INITIAL(time * 2 + 1)", start=3, stop=6, method=method)
    assert df["y"].tolist() == pytest.approx([7, 7, 7, 7])


@pytest.mark.spec("FN-NPV-1")
@pytest.mark.parametrize("dt", [1, 0.25])
def test_npv(dt):
    df = run("aux y = NPV(100, 0.1, 50, 0.5)", stop=5, dt=dt)
    n = round(5 / dt)
    d = [(1 - 0.1 * dt) ** k for k in range(n + 1)]
    expected = [50 + sum(100 * 0.5 * dt * d[j] for j in range(k)) for k in range(n + 1)]
    assert df["y"].tolist() == pytest.approx(expected, rel=1e-12)


@pytest.mark.spec("FN-SAMPLE-1")
def test_sample_if_true():
    df = run("aux y = SAMPLE_IF_TRUE(MODULO(time, 3) = 0, time * 2, -1)", stop=7)
    assert df["y"].tolist() == [0, 0, 0, 6, 6, 6, 12, 12]
    df = run("aux y = SAMPLE_IF_TRUE(time >= 2, time, -1)", stop=3)
    assert df["y"].tolist() == [-1, -1, 2, 3]


# --------------------------------------------------------------------------
# random numbers
# --------------------------------------------------------------------------


RANDOM = "aux u = RANDOM_UNIFORM(2, 5)\naux n = RANDOM_NORMAL(-100, 100, 3, 0.5)"


@pytest.mark.spec("FN-RAND-1")
def test_distributions():
    df = run(RANDOM, stop=20000)
    assert ((df["u"] >= 2) & (df["u"] < 5)).all()
    assert df["u"].mean() == pytest.approx(3.5, abs=0.03)
    assert df["n"].mean() == pytest.approx(3, abs=0.02)
    assert df["n"].std() == pytest.approx(0.5, abs=0.02)
    seeded = run("aux a = RANDOM_UNIFORM(0, 1)\naux b = RANDOM_UNIFORM(0, 1, 0)", stop=5)
    assert seeded["a"].tolist() != seeded["b"].tolist()  # two calls, two streams


@pytest.mark.spec("FN-RAND-2")
@pytest.mark.parametrize("method", ["euler", "rk2", "rk4"])
def test_one_draw_per_step(method):
    text = "aux r = RANDOM_UNIFORM(0, 1)\naux twice = r + r\nstock s = 0\nflow f: -> s = r"
    df = run(text, stop=5, method=method)
    assert (df["twice"] == 2 * df["r"]).all()
    assert df["s"].iloc[-1] == pytest.approx(df["r"].iloc[:-1].sum(), rel=1e-12)
    other = run(text.replace("(0, 1)", "(0, 1, 7)"), stop=5, method=method)
    assert other["r"].tolist() != df["r"].tolist()


@pytest.mark.spec("FN-RAND-3")
def test_rng():
    a, b = run(RANDOM, stop=5, rng=3), run(RANDOM, stop=5, rng=3)
    pd.testing.assert_frame_equal(a, b)
    assert a.attrs["rng"] == 3
    assert run(RANDOM, stop=5).equals(run(RANDOM, stop=5, rng=0))
    fresh = run(RANDOM, stop=5, rng=None)
    pd.testing.assert_frame_equal(fresh, run(RANDOM, stop=5, rng=fresh.attrs["rng"]))
    gen = run(RANDOM, stop=5, rng=np.random.default_rng(42))
    pd.testing.assert_frame_equal(gen, run(RANDOM, stop=5, rng=gen.attrs["rng"]))


@pytest.mark.spec("FN-RAND-3")
def test_the_streams():
    df = run(
        "aux u = RANDOM_UNIFORM(2, 5, 9)\naux n = RANDOM_NORMAL(-1, 1, 0, 0.3)", stop=3, rng=-4
    )
    u = np.random.default_rng([4, 1, 9])
    n = np.random.default_rng([4, 2, 0])
    assert df["u"].tolist() == [u.uniform(2, 5, None) for _ in range(4)]
    assert df["n"].tolist() == [float(np.clip(n.normal(0, 0.3, None), -1, 1)) for _ in range(4)]


@pytest.mark.spec("FN-RAND-4")
def test_ensembles_draw_for_each_run():
    text = "const a = 1\naux y = a * RANDOM_UNIFORM(0, 1)"
    runs = mn.parse(text).run(a=[1, 1, 1], stop=3)
    finals = [run_["y"].tolist() for _, run_ in runs.runs()]
    assert finals[0] != finals[1] != finals[2]
    stream = np.random.default_rng([0, 1, 0])
    draws = [stream.uniform(0, 1, 3) for _ in range(4)]
    assert finals[1] == [float(d[1]) for d in draws]
    replicates = mn.parse(text).run(replicates=3, stop=3)
    assert [r["y"].tolist() for _, r in replicates.runs()] == finals


@pytest.mark.spec("FN-RAND-5")
def test_normal_draws_are_clipped():
    df = run("aux n = RANDOM_NORMAL(-100, 10, 5, 5)", stop=20000)
    assert df["n"].max() == 10
    assert (df["n"] == 10).mean() == pytest.approx(0.158, abs=0.01)


@pytest.mark.spec("FN-NOISE-1")
@pytest.mark.parametrize("dt", [1, 0.25])
def test_pink_noise(dt):
    df = run("aux p = PINK_NOISE(10, 2, 3, 5)", stop=40000, dt=dt, saveper=1)
    assert df["p"].iloc[0] == 10
    assert df["p"].mean() == pytest.approx(10, abs=0.1)
    assert df["p"].std() == pytest.approx(2, rel=0.05)
    white = np.random.default_rng([0, 1, 5])
    a = dt / 3
    p = 10.0
    for _ in range(3):
        w = 10 + 2 * math.sqrt((2 - a) / a) * white.standard_normal(None)
        p = p + dt * (w - p) / 3
    short = run("aux p = PINK_NOISE(10, 2, 3, 5)", stop=3 * dt, dt=dt)
    assert short["p"].iloc[-1] == pytest.approx(p, rel=1e-12)
