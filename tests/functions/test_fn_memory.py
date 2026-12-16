"""Built-ins with memory: TREND, FORECAST, INITIAL, NPV and SAMPLE_IF_TRUE.

``TREND(x, tau, g0)`` keeps an average ``S`` of ``x`` with ``S' = (x - S) / tau``, starting
at ``x0 / (1 + g0 tau)``, and returns ``(x - S) / (S tau)``. ``FORECAST(x, tau, h)`` is
``x (1 + TREND(x, tau, 0) h)``. ``NPV`` discounts with ``df' = -rate df``.
"""

import numpy as np
import pytest
from fn_helpers import DTS, check_ensemble, close, covers, grid, run, step_input

import moniac as mn

GROWTH = """
const r = 0.1
const tau = 3
stock x = 1
flow g: -> x = r * x
aux tr = TREND(x, tau, r)
aux tr0 = TREND(x, tau, 0)
aux fc = FORECAST(x, tau, 5)
aux fc0 = FORECAST(x, tau, 0)
"""


def growth(t, r, dt, tau=3.0):
    """Euler: x, and the average S that TREND(x, tau, 0) and FORECAST keep."""
    k = np.round(t / dt)
    x = (1 + r * dt) ** k
    s = np.empty_like(x)
    s[0] = x[0]
    for i in range(1, len(x)):
        s[i] = s[i - 1] + dt * (x[i - 1] - s[i - 1]) / tau
    return x, s


def expected(dt):
    def trend0(t, r):
        x, s = growth(t, r, dt)
        return (x - s) / (s * 3.0)

    return {
        # starting at the trend of an exponential keeps TREND exactly on it, at any dt
        "tr": lambda t, r: np.full_like(t, r),
        "tr0": trend0,
        "fc": lambda t, r: growth(t, r, dt)[0] * (1 + trend0(t, r) * 5),
        "fc0": lambda t, r: growth(t, r, dt)[0],
    }


@covers("TREND", "FORECAST")
@pytest.mark.parametrize("dt", DTS)
def test_trend_and_forecast_of_exponential_growth(dt):
    df = run(GROWTH, dt=dt, stop=30)
    t = df.index.to_numpy()
    for column, fn in expected(dt).items():
        close(df[column], fn(t, 0.1), rtol=1e-11)
    assert df["tr0"].iloc[0] == 0  # the first step: the initial trend
    assert df["tr0"].iloc[-1] == pytest.approx(0.1, rel=0.01)  # and it converges to r
    # FORECAST is the input extrapolated with TREND(x, tau, 0)
    close(df["fc"], df["x"] * (1 + df["tr0"] * 5))


@covers("TREND", "FORECAST")
@pytest.mark.parametrize("dt", DTS)
@pytest.mark.parametrize("column", sorted(expected(1.0)))
def test_trend_and_forecast_in_an_ensemble(dt, column):
    check_ensemble(
        GROWTH, "r", [0.1, -0.05, 0.0], column, expected(dt)[column], dt=dt, stop=30, rtol=1e-11
    )


@covers("TREND", "FORECAST")
def test_trend_of_zero_is_zero():
    df = run("aux z = 0 * time\naux tr = TREND(z, 2, 0)\naux fc = FORECAST(z, 2, 4)", stop=3)
    assert df["tr"].tolist() == [0, 0, 0, 0] and df["fc"].tolist() == [0, 0, 0, 0]


INITIAL = """
const a = 2
stock s = 1
flow f: -> s = s * 0.5
aux i_expr = INITIAL(5 + time)
aux i_stock = INITIAL(s)
aux i_param = INITIAL(a * 2 + s)
"""


@covers("INITIAL")
@pytest.mark.parametrize("dt", DTS)
@pytest.mark.parametrize("method", ["euler", "rk4"])
def test_initial_keeps_the_value_at_the_start(dt, method):
    df = run(INITIAL, dt=dt, start=3, stop=8, method=method)
    close(df.index.to_numpy(), grid(3, 8, dt))
    assert set(df["i_expr"]) == {8.0}  # 5 + the start time, from the first to the last step
    assert set(df["i_stock"]) == {1.0}
    assert set(df["i_param"]) == {5.0}
    assert df["s"].iloc[-1] > 1  # while the stock itself grows


@covers("INITIAL")
@pytest.mark.parametrize("dt", DTS)
def test_initial_in_an_ensemble(dt):
    check_ensemble(INITIAL, "a", [2.0, -1.0, 0.5], "i_param", lambda t, a: 2 * a + 1 + 0 * t, dt=dt)


NPV = """
const r = 0.1
aux stream = 100
aux npv = NPV(stream, r, 50, 1)
aux npv_half = NPV(stream, r, 0, 0.5)
aux npv_step = NPV(STEP(100, 2), r, 0, 1)
"""


def npv_expected(dt):
    def discounted(t, r, flows, init=0.0, factor=1.0):
        k = np.round(t / dt).astype(int)
        df = (1 - r * dt) ** k
        return init + factor * np.concatenate(([0.0], np.cumsum(dt * flows * df)[:-1]))

    return {
        "npv": lambda t, r: discounted(t, r, np.full_like(t, 100.0), 50),
        "npv_half": lambda t, r: discounted(t, r, np.full_like(t, 100.0), 0, 0.5),
        "npv_step": lambda t, r: discounted(t, r, step_input(t, dt, 0, 100, 2)),
    }


@covers("NPV")
@pytest.mark.parametrize("dt", DTS)
def test_npv_matches_the_discounted_sum(dt):
    df = run(NPV, dt=dt, stop=20)
    t = df.index.to_numpy()
    for column, fn in npv_expected(dt).items():
        close(df[column], fn(t, 0.1), rtol=1e-11)
    # the closed form of a constant stream: 50 + 100 (1 - (1 - r dt)^k) / r
    close(df["npv"], 50 + 100 * (1 - (1 - 0.1 * dt) ** np.round(t / dt)) / 0.1, rtol=1e-11)
    assert df["npv"].iloc[0] == 50 and df["npv_step"].iloc[0] == 0


@covers("NPV")
def test_npv_approaches_continuous_discounting():
    dt = 1 / 64
    df = run(NPV, dt=dt, stop=20)
    t = df.index.to_numpy()
    close(df["npv"], 50 + 100 * (1 - np.exp(-0.1 * t)) / 0.1, rtol=2e-3)


@covers("NPV")
@pytest.mark.parametrize("dt", DTS)
@pytest.mark.parametrize("column", sorted(npv_expected(1.0)))
def test_npv_in_an_ensemble(dt, column):
    # a rate of 0 is the plain sum of the stream
    check_ensemble(
        NPV, "r", [0.1, 0.0, 0.25], column, npv_expected(dt)[column], dt=dt, stop=20, rtol=1e-11
    )


SAMPLE = """
const lo = 3
aux c = AND(time >= lo, time < 5)
aux x = 2 * time
aux s = SAMPLE_IF_TRUE(c, x, -1)
aux s_first = SAMPLE_IF_TRUE(time < 1, x, -1)
aux s_never = SAMPLE_IF_TRUE(time < -1, x, -1)
"""


def held(cond, x, init):
    out, value = np.empty_like(x), init
    for k in range(len(x)):
        if cond[k]:
            value = x[k]
        out[k] = value
    return out


def sample_expected():
    return {
        "s": lambda t, lo: held((t >= lo) & (t < 5), 2 * t, -1.0),
        "s_first": lambda t, lo: held(t < 1, 2 * t, -1.0),
        "s_never": lambda t, lo: np.full_like(t, -1.0),
    }


@covers("SAMPLE_IF_TRUE")
@pytest.mark.parametrize("dt", DTS)
def test_sample_if_true_holds_the_last_sample(dt):
    df = run(SAMPLE, dt=dt)
    t = df.index.to_numpy()
    for column, fn in sample_expected().items():
        close(df[column], fn(t, 3.0))
    assert df["s"].iloc[-1] == 2 * (5 - dt)  # the last step with the condition true
    assert df["s_first"].iloc[0] == 0  # true at the first step: the input itself


@covers("SAMPLE_IF_TRUE")
@pytest.mark.parametrize("dt", DTS)
@pytest.mark.parametrize("column", sorted(sample_expected()))
def test_sample_if_true_in_an_ensemble(dt, column):
    check_ensemble(SAMPLE, "lo", [3.0, 0.0, 6.0], column, sample_expected()[column], dt=dt)


@pytest.mark.spec("FN-SAMPLE-1")
@covers("SAMPLE_IF_TRUE")
@pytest.mark.parametrize("method", ["rk2", "rk4"])
def test_sample_if_true_with_runge_kutta(method):
    df = run(SAMPLE, dt=1, stop=8, method=method)
    assert df["s"].tolist() == [-1, -1, -1, 6, 8, 8, 8, 8, 8]


@covers("SAMPLE_IF_TRUE")
def test_sample_if_true_is_a_held_value_updated_once_per_step():
    m = mn.parse(SAMPLE + "@sim stop=8 dt=1")
    hidden = [e for e in m.explain(stage="expanded").ir.elements if e.owner == "s"]
    assert [(e.kind, e.equation.func, e.equation.site) for e in hidden] == [
        ("aux", "SAMPLE_IF_TRUE", 1)
    ]
    assert "SAMPLE_IF_TRUE" not in m.compiled.stock_names
    with pytest.raises(mn.SimulationError, match="SAMPLE_IF_TRUE"):
        m.run(method="rk45")


@covers("SAMPLE_IF_TRUE")
def test_sample_if_true_in_the_simulator():
    m = mn.parse("const on = 0\naux s = SAMPLE_IF_TRUE(on > 0, time, -1)\n@sim stop=6 dt=1")
    sim = m.simulator(method="rk4")
    sim.advance(3)
    sim.set(on=1)  # the step is computed again: it samples now
    assert sim["s"] == 3
    sim.set(on=0)  # and again: back to the value held before this step
    assert sim["s"] == -1
    sim.set(on=1)
    sim.advance(1)
    assert sim["s"] == 4
    sim.set(on=0)  # off at t = 4: the value sampled at t = 3 stays
    sim.run_to_end()
    assert sim.history["s"].tolist() == [-1, -1, -1, 3, 3, 3, 3]


@covers("TREND", "FORECAST", "INITIAL", "NPV", "SAMPLE_IF_TRUE")
@pytest.mark.parametrize("dt", DTS)
def test_python_functions_give_the_same_results(dt):
    m = mn.Model("memory", stop=20, dt=dt)
    r, tau = m.const("r", 0.1), m.const("tau", 3)
    x = m.stock("x", 1)
    m.flow("g", r * x, target=x)
    m.aux("tr0", mn.trend(x, tau))
    m.aux("fc", mn.forecast(x, tau, 5))
    m.aux("i", mn.initial(x + mn.time))
    m.aux("npv", mn.npv(100, r, 50, 1))
    m.aux("s", mn.sample_if_true((mn.time >= 3) & (mn.time < 5), 2 * mn.time, -1))
    text = (
        GROWTH
        + "aux i = INITIAL(x + time)\naux npv = NPV(100, r, 50, 1)\n"
        + "aux s = SAMPLE_IF_TRUE(AND(time >= 3, time < 5), 2 * time, -1)"
    )
    ours, theirs = m.run(), run(text, dt=dt, stop=20)
    for name in ("tr0", "fc", "i", "npv", "s"):
        close(ours[name], theirs[name].to_numpy())
