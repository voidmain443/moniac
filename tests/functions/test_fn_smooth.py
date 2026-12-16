"""Smoothing built-ins: SMOOTH, SMOOTHI, SMOOTH3, SMOOTH3I and SMOOTHN.

The hand calculation is ``smooth_chain``: Euler steps of n first-order smooths in a row,
each with time ``tau / n``. For one stage and a step input it has the closed form
``20 - 10 (1 - dt/tau)^k``, k steps after the step.
"""

import warnings

import numpy as np
import pytest
from fn_helpers import DTS, check_ensemble, close, covers, model, run, smooth_chain, step_input

import moniac as mn

SMOOTH = """
const tau = 4
aux x = 10 + STEP(10, 2)
aux s1 = SMOOTH(x, tau)
aux s1i = SMOOTHI(x, tau, 0)
aux s3 = SMOOTH3(x, tau)
aux s3i = SMOOTH3I(x, tau, 0)
aux sn5 = SMOOTHN(x, tau, 0, 5)
aux sn1 = SMOOTHN(x, tau, 0, 1)
aux sn3 = SMOOTHN(x, tau, 0, 3)
"""


def expected(dt):
    def x(t):
        return step_input(t, dt, 10, 10, 2)

    return {
        "s1": lambda t, tau: smooth_chain(x(t), tau, 1, 10, dt),
        "s1i": lambda t, tau: smooth_chain(x(t), tau, 1, 0, dt),
        "s3": lambda t, tau: smooth_chain(x(t), tau, 3, 10, dt),
        "s3i": lambda t, tau: smooth_chain(x(t), tau, 3, 0, dt),
        "sn5": lambda t, tau: smooth_chain(x(t), tau, 5, 0, dt),
        "sn1": lambda t, tau: smooth_chain(x(t), tau, 1, 0, dt),
        "sn3": lambda t, tau: smooth_chain(x(t), tau, 3, 0, dt),
    }


@covers("SMOOTH", "SMOOTHI", "SMOOTH3", "SMOOTH3I", "SMOOTHN")
@pytest.mark.parametrize("dt", DTS)
def test_smooths_match_euler_steps(dt):
    df = run(SMOOTH, dt=dt, stop=20)
    t = df.index.to_numpy()
    for column, fn in expected(dt).items():
        close(df[column], fn(t, 4.0))
    # closed form of the first-order smooth, and the first and last step
    k = np.maximum(0, np.round((t - 2) / dt))
    close(df["s1"], np.where(t < 2, 10.0, 20 - 10 * (1 - dt / 4) ** k))
    assert df["s1"].iloc[0] == 10 and df["s1i"].iloc[0] == 0 and df["s3i"].iloc[0] == 0
    # SMOOTHN with order 1 and 3 is SMOOTHI and SMOOTH3I
    close(df["sn1"], df["s1i"].to_numpy())
    close(df["sn3"], df["s3i"].to_numpy())


@covers("SMOOTH", "SMOOTH3")
def test_smooths_approach_the_continuous_solution():
    dt = 1 / 64
    df = run(SMOOTH, dt=dt, stop=20)
    t = df.index.to_numpy()
    s = np.clip(t - 2, 0, None) / 4
    close(df["s1"], np.where(t < 2, 10, 20 - 10 * np.exp(-s)), rtol=0, atol=0.03)
    third = 20 - 10 * np.exp(-3 * s) * (1 + 3 * s + (3 * s) ** 2 / 2)
    close(df["s3"], np.where(t < 2, 10, third), rtol=0, atol=0.05)


@covers("SMOOTH", "SMOOTHI", "SMOOTH3", "SMOOTH3I", "SMOOTHN")
@pytest.mark.parametrize("dt", DTS)
@pytest.mark.parametrize("column", sorted(expected(1.0)))
def test_smooths_in_an_ensemble(dt, column):
    check_ensemble(SMOOTH, "tau", [4.0, 1.0, 7.5], column, expected(dt)[column], dt=dt, stop=20)


@covers("SMOOTH", "SMOOTH3")
@pytest.mark.parametrize("dt", DTS)
def test_smoothing_time_that_changes_in_the_middle(dt):
    text = "aux tau = 4 + STEP(-3, 6)\naux x = 10 + STEP(10, 2)\naux s1 = SMOOTH(x, tau)\naux s3 = SMOOTH3(x, tau)"
    df = run(text, dt=dt, stop=20)
    t = df.index.to_numpy()
    x, tau = step_input(t, dt, 10, 10, 2), step_input(t, dt, 4, -3, 6)
    close(df["s1"], smooth_chain(x, tau, 1, 10, dt))
    close(df["s3"], smooth_chain(x, tau, 3, 10, dt))
    # a smooth has no jump when its time changes: one Euler step apart at most
    i = int(round(6 / dt))
    assert abs(df["s1"].iloc[i] - df["s1"].iloc[i - 1]) < dt * 10 / 4 + 1e-12


@covers("SMOOTH", "SMOOTHI", "SMOOTH3")
def test_zero_or_negative_smoothing_time():
    with pytest.warns(mn.SimulationWarning):
        df = run("aux x = 10\naux s = SMOOTH(x, 0)", stop=3)
    assert df["s"].iloc[0] == 10 and not np.isfinite(df["s"].iloc[1:]).any()
    # a negative time moves the output away from the input (T51 to decide)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        df = run("aux x = 10\naux s = SMOOTHI(x, -2, 9)\naux s3 = SMOOTH3(x + time, -1)", stop=5)
    close(df["s"], 10 - (1 + 0.5) ** np.arange(6))
    assert df["s3"].iloc[-1] < -100  # the input rises to 15; the output runs away


@covers("SMOOTHN")
@pytest.mark.parametrize("order", ["2.5", "0", "-1", "order"])
def test_smoothn_needs_a_whole_number_order(order):
    m = model(f"const order = 2.5\naux s = SMOOTHN(time, 2, 0, {order})")
    with pytest.raises(mn.EquationError, match="order must be a positive whole number"):
        m.run()


@covers("SMOOTH", "SMOOTHI", "SMOOTH3", "SMOOTH3I", "SMOOTHN")
@pytest.mark.parametrize("dt", DTS)
def test_python_smooth_gives_the_same_results(dt):
    m = mn.Model("smooth", stop=20, dt=dt)
    tau = m.const("tau", 4)
    x = m.aux("x", 10 + mn.step(10, 2))
    m.aux("s1", mn.smooth(x, tau))
    m.aux("s1i", mn.smooth(x, tau, initial=0))
    m.aux("s3", mn.smooth(x, tau, order=3))
    m.aux("s3i", mn.smooth(x, tau, order=3, initial=0))
    m.aux("sn5", mn.smooth(x, tau, order=5, initial=0))
    ours, theirs = m.run(), run(SMOOTH, dt=dt, stop=20)
    for name in ("s1", "s1i", "s3", "s3i", "sn5"):
        close(ours[name], theirs[name].to_numpy())
