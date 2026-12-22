"""Functions of a lookup and of a data variable: LOOKUP_FORWARD, LOOKUP_BACKWARD,
LOOKUP_INVERT, LOOKUP_AREA and GET_DATA_AT_TIME, each against a closed form."""

import math
import warnings

import numpy as np
import pandas as pd
import pytest
from fn_helpers import DTS, close, covers, grid, model, run

import moniac as mn

# a hat: up from (0, 0) to (1, 2), flat to (3, 2), down to (4, 0)
HAT = "lookup hat = (0, 0), (1, 2), (3, 2), (4, 0)\nconst k = 1\naux x = k * time - 1\n"


def _hat(x):
    return np.interp(x, [0, 1, 3, 4], [0, 2, 2, 0])


def _hat_area(x):
    """The area under the hat from 0 to ``x``; the hat is 0 outside its points."""
    x = np.clip(np.asarray(x, dtype=float), 0, 4)
    up = np.minimum(x, 1) ** 2
    flat = 2 * np.clip(x - 1, 0, 2)
    down = np.clip(x - 3, 0, 1) * (2 + _hat(np.maximum(x, 3))) / 2
    return up + flat + down


@covers("LOOKUP_FORWARD", "LOOKUP_BACKWARD")
@pytest.mark.spec("FN-LOOKUP-5")
@pytest.mark.parametrize("dt", DTS)
def test_forward_and_backward_take_the_y_of_a_point(dt):
    df = run(HAT + "aux f = LOOKUP_FORWARD(hat, x)\naux b = LOOKUP BACKWARD(hat, x)", stop=6, dt=dt)
    x = grid(0, 6, dt) - 1
    xs, ys = np.array([0.0, 1, 3, 4]), np.array([0.0, 2, 2, 0])
    forward = ys[np.minimum(np.searchsorted(xs, x, side="left"), 3)]
    backward = ys[np.maximum(np.searchsorted(xs, x, side="right") - 1, 0)]
    close(df["f"], forward)
    close(df["b"], backward)
    at_points = df[np.isin(x, xs)]
    close(at_points["f"], at_points["b"].to_numpy())  # at a point both are its y


@covers("LOOKUP_INVERT")
@pytest.mark.spec("FN-LOOKUP-6")
@pytest.mark.parametrize("dt", DTS)
def test_invert_gives_the_smallest_x(dt):
    text = HAT + "aux y = time / 2 - 0.5\naux i = LOOKUP_INVERT(hat, y)\naux back = hat(i)"
    df = run(text, stop=6, dt=dt)
    y = grid(0, 6, dt) / 2 - 0.5
    # the rising side reaches every y from 0 to 2 first: x = y / 2; below 0 the first of
    # the lowest points (x = 0), above 2 the first of the highest (x = 1)
    close(df["i"], np.clip(y, 0, 2) / 2)
    inside = (y >= 0) & (y <= 2)
    close(df["back"][inside], y[inside])


@covers("LOOKUP_AREA")
@pytest.mark.spec("FN-LOOKUP-7")
@pytest.mark.parametrize("dt", DTS)
def test_area_is_the_integral_of_the_lookup(dt):
    text = HAT + "aux a = LOOKUP_AREA(hat, 0, x)\naux part = LOOKUP AREA(hat, x, 2.5)"
    df = run(text, stop=6, dt=dt)
    x = grid(0, 6, dt) - 1
    close(df["a"], _hat_area(x))
    close(df["part"], _hat_area(2.5) - _hat_area(x))
    assert df["a"].iloc[-1] == 6  # the whole hat


@covers("LOOKUP_FORWARD", "LOOKUP_BACKWARD", "LOOKUP_INVERT", "LOOKUP_AREA")
@pytest.mark.spec("FN-LOOKUP-5", "FN-LOOKUP-6", "FN-LOOKUP-7", "SEM-RUN-3")
def test_lookup_functions_in_an_ensemble():
    text = HAT + (
        "aux f = LOOKUP_FORWARD(hat, x)\naux b = LOOKUP_BACKWARD(hat, x)\n"
        "aux i = LOOKUP_INVERT(hat, x)\naux a = LOOKUP_AREA(hat, 0, x)"
    )
    m = model(text, stop=6, dt=0.5)
    ks = [0.5, 1.0, 1.5]
    ens = m.run({"k": ks})
    for n, k in enumerate(ks):
        one = m.run({"k": k})
        for column in ("f", "b", "i", "a"):
            close(ens[column][n], one[column].to_numpy())
        close(ens["a"][n], _hat_area(k * grid(0, 6, 0.5) - 1))


@covers("LOOKUP_FORWARD", "LOOKUP_BACKWARD", "LOOKUP_INVERT", "LOOKUP_AREA")
@pytest.mark.spec("FN-LOOKUP-5", "FN-LOOKUP-6", "FN-LOOKUP-7")
@pytest.mark.parametrize(
    "equation,value",
    [
        ("LOOKUP_FORWARD(hat, -INF)", 0),
        ("LOOKUP_FORWARD(hat, INF)", 0),
        ("LOOKUP_FORWARD(hat, 0.5)", 2),
        ("LOOKUP_BACKWARD(hat, 0.5)", 0),
        ("LOOKUP_BACKWARD(hat, 3.5)", 2),
        ("LOOKUP_FORWARD(hat, 0 / z)", math.nan),
        ("LOOKUP_BACKWARD(hat, 0 / z)", math.nan),
        ("LOOKUP_INVERT(hat, INF)", 1),
        ("LOOKUP_INVERT(hat, -INF)", 0),
        ("LOOKUP_INVERT(hat, 2)", 1),
        ("LOOKUP_INVERT(hat, 0 / z)", math.nan),
        ("LOOKUP_INVERT(one, 7)", 5),
        ("LOOKUP_INVERT(fall, 1)", 3),
        ("LOOKUP_AREA(hat, -INF, INF)", 6),
        ("LOOKUP_AREA(hat, 4, 1)", -5),
        ("LOOKUP_AREA(hat, 2, 2)", 0),
        ("LOOKUP_AREA(hat, 0 / z, 1)", math.nan),
        ("LOOKUP_AREA(fall, 0, INF)", math.inf),
        ("LOOKUP_AREA(fall, INF, INF)", 0),  # no width, no area, also at infinity
        ("LOOKUP_AREA(fall, -INF, -INF)", 0),
        ("LOOKUP_AREA(fall, -INF, INF)", math.inf),
        ("LOOKUP_AREA(one, 0, 2)", 6),
        ("LOOKUP_FORWARD(one, 9)", 3),
    ],
)
def test_lookup_functions_at_the_ends_and_with_infinity_and_nan(equation, value):
    text = HAT + "lookup one = (5, 3)\nlookup fall = (0, 4), (4, 0), (6, 1)\nconst z = 0\n"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", mn.SimulationWarning)
        got = run(text + f"aux v = {equation}", stop=1)["v"].iloc[0]
    assert got == value or (math.isnan(value) and math.isnan(got))


@covers("LOOKUP_AREA", "LOOKUP_INVERT")
@pytest.mark.spec("FN-LOOKUP-7", "FN-LOOKUP-2", "FN-LOOKUP-4")
def test_lookup_functions_follow_the_points_of_the_run_and_extrapolation():
    m = mn.Model("m", stop=1)
    line = m.lookup("line", [(0, 0), (2, 2)], extrapolate=True)
    m.aux("a", mn.lookup_area(line, 0, 4))
    m.aux("i", mn.lookup_invert(line, 5))
    df = m.run()
    assert df["a"].iloc[0] == 8  # the line goes on past its last point: 4 * 4 / 2
    assert df["i"].iloc[0] == 2  # the inverse reads the points alone
    other = m.run({"line": [(0, 0), (2, 4)]})
    assert other["a"].iloc[0] == 16


@covers("LOOKUP_FORWARD", "GET_DATA_AT_TIME")
@pytest.mark.spec("FN-CALL-5")
@pytest.mark.parametrize(
    "equation,message",
    [
        ("LOOKUP_FORWARD(k, 1)", "name of a lookup"),
        ("LOOKUP_INVERT(hat(1), 1)", "name of a lookup"),
        ("LOOKUP_AREA(2, 0, 1)", "name of a lookup"),
        ("GET_DATA_AT_TIME(k, 1)", "name of a data variable"),
        ("GET_DATA_AT_TIME(hat, 1)", "must be called"),
        ("hat + 1", "must be called"),
        ("LOOKUP_FORWARD(hat, hat)", "must be called"),
    ],
)
def test_the_first_argument_names_a_lookup_or_a_data_variable(equation, message):
    with pytest.raises(mn.MoniacError, match=message):
        run(HAT + f"aux v = {equation}", stop=1)


SERIES = pd.Series([10.0, 30.0, 20.0], index=[0.0, 2.0, 6.0])
DATA = "data d\nconst lag = 1\naux g = GET_DATA_AT_TIME(d, time - lag)\n"


def _series(t):
    return np.interp(t, SERIES.index, SERIES.to_numpy())


@covers("GET_DATA_AT_TIME")
@pytest.mark.spec("FN-DATA-1")
@pytest.mark.parametrize("dt", DTS)
def test_get_data_at_time_reads_the_series_at_another_time(dt):
    text = DATA + "aux ahead = GET DATA AT TIME(d, 2 * time)\nstock s = GET_DATA_AT_TIME(d, 4)\n"
    df = run(text + "flow f: -> s = 0", stop=8, dt=dt, data={"d": SERIES})
    t = grid(0, 8, dt)
    close(df["g"], _series(t - 1))
    close(df["ahead"], _series(2 * t))
    close(df["d"], _series(t))
    assert (df["s"] == 25).all()  # an initial value may read the data


@covers("GET_DATA_AT_TIME")
@pytest.mark.spec("FN-DATA-1", "SEM-RUN-3")
def test_get_data_at_time_in_an_ensemble_and_at_its_edges():
    m = model(DATA + "const z = 0\naux far = GET_DATA_AT_TIME(d, INF)\n"
              "aux early = GET_DATA_AT_TIME(d, -INF)\naux no = GET_DATA_AT_TIME(d, 0 / z)",
              stop=8, dt=0.5)  # fmt: skip
    lags = [0.0, 1.0, 2.5]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", mn.SimulationWarning)
        ens = m.run({"lag": lags}, data={"d": SERIES})
    t = grid(0, 8, 0.5)
    for n, lag in enumerate(lags):
        close(ens["g"][n], _series(t - lag))
    assert (ens["far"].to_numpy() == 20).all() and (ens["early"].to_numpy() == 10).all()
    assert np.isnan(ens["no"].to_numpy()).all()
    # a function of time in the place of a series
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", mn.SimulationWarning)  # 3 * INF
        df = m.run(data={"d": lambda time: 3 * time}, lag=2)
    close(df["g"], 3 * (t - 2))


@covers("LOOKUP_FORWARD", "LOOKUP_BACKWARD", "LOOKUP_INVERT", "LOOKUP_AREA", "GET_DATA_AT_TIME")
def test_python_functions_build_the_same_equations():
    m = mn.Model("m", stop=6, dt=0.5)
    hat = m.lookup("hat", [(0, 0), (1, 2), (3, 2), (4, 0)])
    d = m.data("d", SERIES)
    x = m.aux("x", mn.time - 1)
    m.aux("f", mn.lookup_forward(hat, x))
    m.aux("b", mn.lookup_backward(hat, x))
    m.aux("i", mn.lookup_invert(hat, x))
    m.aux("a", mn.lookup_area(hat, 0, x))
    m.aux("g", mn.get_data_at_time(d, mn.time - 1))
    assert m["a"].equation == "LOOKUP_AREA(hat, 0, x)"
    again = mn.parse(m.to_markdown())
    close(again.run(data={"d": SERIES}).to_numpy(), m.run().to_numpy())
    close(m.run()["a"], _hat_area(grid(0, 6, 0.5) - 1))
    with pytest.raises(TypeError, match="lookup"):
        mn.lookup_invert(x, 1)
    with pytest.raises(TypeError, match="data variable"):
        mn.get_data_at_time(3, 1)
    # an adaptive method runs them: they keep nothing from step to step
    assert np.isfinite(m.run(method="rk45").to_numpy()).all()


@covers("LOOKUP_FORWARD", "LOOKUP_BACKWARD", "LOOKUP_INVERT", "LOOKUP_AREA")
@pytest.mark.spec("FN-CALL-3", "LANG-DEF-6")
def test_lookup_functions_in_computed_constants_and_initial_values():
    text = HAT + (
        "const c = LOOKUP_AREA(hat, 0, k) + LOOKUP_INVERT(hat, k) + LOOKUP_FORWARD(hat, 0.5)"
        " + LOOKUP_BACKWARD(hat, 0.5)\nstock s = LOOKUP_AREA(hat, 0, c)\nflow f: -> s = 0\n"
    )
    m = model(text, stop=1)
    assert m.params["c"] == 3.5  # 1 + 0.5 + 2 + 0
    assert m.run()["s"].iloc[0] == _hat_area(3.5)
    ens = m.run({"k": [0.5, 1.0]})
    close(ens["s"].iloc[0], _hat_area([2.5, 3.5]))
    with pytest.raises(mn.ModelError, match="may only use numbers and other constants"):
        run("data d = 3\nconst c = GET_DATA_AT_TIME(d, 1)\naux y = c", stop=1)
