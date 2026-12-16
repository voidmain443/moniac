"""Delay built-ins: DELAY1, DELAY1I, DELAY3, DELAY3I, DELAYN and DELAY_FIXED.

The hand calculation for material delays is ``material_chain``: Euler steps of n stages,
each holding material and passing on ``stage / (tau / n)``. A material delay starts with
``init * tau / n`` in every stage, so its output starts at ``init``. ``DELAY_FIXED``
returns the input exactly ``tau`` time units ago, ``init`` before that.
"""

import warnings

import numpy as np
import pytest
from fn_helpers import (
    DTS,
    check_ensemble,
    close,
    covers,
    material_chain,
    model,
    run,
    smooth_chain,
    step_input,
)

import moniac as mn

DELAY = """
const tau = 4
aux x = 10 + STEP(10, 2)
aux d1 = DELAY1(x, tau)
aux d1i = DELAY1I(x, tau, 0)
aux d3 = DELAY3(x, tau)
aux d3i = DELAY3I(x, tau, 0)
aux dn6 = DELAYN(x, tau, 0, 6)
aux dn1 = DELAYN(x, tau, 0, 1)
aux dn3 = DELAYN(x, tau, 0, 3)
aux dfix = DELAY_FIXED(x, tau, 5)
aux sm3 = SMOOTH3(x, tau)
"""


def expected(dt):
    def x(t):
        return step_input(t, dt, 10, 10, 2)

    def chain(n, init):
        return lambda t, tau: material_chain(x(t), tau, n, init, dt)[0]

    return {
        "d1": chain(1, 10),
        "d1i": chain(1, 0),
        "d3": chain(3, 10),
        "d3i": chain(3, 0),
        "dn6": chain(6, 0),
        "dn1": chain(1, 0),
        "dn3": chain(3, 0),
        "dfix": lambda t, tau: np.where(t - tau < -1e-9, 5.0, np.interp(t - tau, t, x(t))),
    }


@covers("DELAY1", "DELAY1I", "DELAY3", "DELAY3I", "DELAYN", "DELAY_FIXED")
@pytest.mark.parametrize("dt", DTS)
def test_delays_match_euler_steps(dt):
    df = run(DELAY, dt=dt, stop=20)
    t = df.index.to_numpy()
    for column, fn in expected(dt).items():
        close(df[column], fn(t, 4.0))
    # closed forms: the first-order delay of a step, and the pipeline
    k = np.maximum(0, np.round((t - 2) / dt))
    close(df["d1"], np.where(t < 2, 10.0, 20 - 10 * (1 - dt / 4) ** k))
    close(df["dfix"], np.where(t < 4, 5.0, np.where(t < 6, 10.0, 20.0)))
    # the first step, and the identities between the forms
    assert df["d1i"].iloc[0] == 0 and df["d3"].iloc[0] == 10 and df["dfix"].iloc[0] == 5
    close(df["dn1"], df["d1i"].to_numpy())
    close(df["dn3"], df["d3i"].to_numpy())
    close(df["d3"], df["sm3"].to_numpy())  # with a constant delay time DELAY3 is SMOOTH3


@covers("DELAY1", "DELAY1I", "DELAY3", "DELAY3I", "DELAYN", "DELAY_FIXED")
@pytest.mark.parametrize("dt", DTS)
@pytest.mark.parametrize("column", sorted(expected(1.0)))
def test_delays_in_an_ensemble(dt, column):
    check_ensemble(DELAY, "tau", [4.0, 1.0, 7.5], column, expected(dt)[column], dt=dt, stop=20)


@covers("DELAY3", "DELAYN")
@pytest.mark.parametrize("dt", DTS)
@pytest.mark.parametrize("delay, tau, n", [("DELAY3(x, 3)", 3, 3), ("DELAYN(x, 6, 0, 4)", 6, 4)])
def test_material_delays_conserve_material(dt, delay, tau, n):
    text = f"""
    aux x = 10 * PULSE(1, 2)
    aux d = {delay}
    stock sent = 0
    flow f_in: -> sent = x
    stock arrived = 0
    flow f_out: -> arrived = d
    """
    df = run(text, dt=dt, stop=60)
    t = df.index.to_numpy()
    out, transit = material_chain(10 * ((t + dt / 2 > 1) & (t + dt / 2 < 3)), tau, n, 0, dt)
    close(df["d"], out)
    # what was sent and has not arrived is exactly the material inside the delay
    close(df["sent"] - df["arrived"], transit - transit[0], atol=1e-10)
    assert df["sent"].iloc[-1] == pytest.approx(20)
    assert df["arrived"].iloc[-1] == pytest.approx(20, abs=1e-6)


@covers("DELAY1", "DELAY3")
@pytest.mark.parametrize("dt", DTS)
def test_delay_time_that_changes_in_the_middle(dt):
    text = (
        "aux tau = 4 + STEP(-2, 6)\naux x = 10 + STEP(10, 2)\n"
        "aux d1 = DELAY1(x, tau)\naux d3 = DELAY3(x, tau)\naux s1 = SMOOTH(x, tau)"
    )
    df = run(text, dt=dt, stop=20)
    t = df.index.to_numpy()
    x, tau = step_input(t, dt, 10, 10, 2), step_input(t, dt, 4, -2, 6)
    close(df["d1"], material_chain(x, tau, 1, 10, dt)[0])
    close(df["d3"], material_chain(x, tau, 3, 10, dt)[0])
    close(df["s1"], smooth_chain(x, tau, 1, 10, dt))
    # halving the delay time empties a material delay twice as fast at once;
    # an information delay (SMOOTH) has no such jump
    i = int(round(6 / dt))
    assert df["d1"].iloc[i] > 1.9 * df["d1"].iloc[i - 1]
    assert df["s1"].iloc[i] < 1.1 * df["s1"].iloc[i - 1]


@covers("DELAY_FIXED")
@pytest.mark.parametrize("dt", DTS)
def test_delay_fixed_with_an_input_that_changes_during_the_delay(dt):
    df = run("aux x = STEP(1, 3) - STEP(1, 4)\naux d = DELAY_FIXED(x, 2.5, -1)", dt=dt, stop=10)
    t = df.index.to_numpy()
    x = step_input(t, dt, 0, 1, 3) - step_input(t, dt, 0, 1, 4)
    close(df["d"], np.where(t < 2.5, -1.0, np.interp(t - 2.5, t, x)))
    if dt == 0.25:  # 2.5 is ten steps: the block of input arrives whole, 2.5 later
        close(df["d"], np.where(t < 2.5, -1.0, np.where((t >= 5.5) & (t < 6.5), 1.0, 0.0)))


@covers("DELAY_FIXED")
def test_delay_fixed_edge_cases():
    text = """
    aux d0 = DELAY_FIXED(time, 0, -1)
    aux dneg = DELAY_FIXED(time, -2, -1)
    aux d15 = DELAY_FIXED(time, 1.5, -1)
    aux dvar = DELAY_FIXED(time, time / 2, 4)
    """
    df = run(text, stop=6)
    # a delay of zero or less gives the input of the previous step
    assert df["d0"].tolist() == [-1, 0, 1, 2, 3, 4, 5]
    assert df["dneg"].tolist() == df["d0"].tolist()
    # between two steps moniac interpolates (Vensim rounds to whole steps)
    assert df["d15"].tolist() == [-1, -1, 0.5, 1.5, 2.5, 3.5, 4.5]
    # the delay time is read again at every step
    assert df["dvar"].tolist()[2:] == [1.0, 1.5, 2.0, 2.5, 3.0]


@covers("DELAY_FIXED")
@pytest.mark.parametrize("method", ["rk2", "rk4"])
def test_delay_fixed_stores_one_input_per_step_with_any_method(method):
    text = "aux x = time * time\naux d = DELAY_FIXED(x, 2, 0)"
    close(run(text, dt=0.5, method=method)["d"], run(text, dt=0.5)["d"].to_numpy())


@covers("DELAY_FIXED")
def test_delay_fixed_with_a_later_start_time():
    df = run("aux d = DELAY_FIXED(time, 2, 0)", start=5, stop=10)
    assert df["d"].tolist() == [0, 0, 5, 6, 7, 8]


@covers("DELAY1", "DELAY3", "DELAYN")
def test_zero_or_negative_delay_time():
    with pytest.warns(mn.SimulationWarning):
        df = run("aux d1 = DELAY1(10, 0)\naux d3 = DELAY3(10, 0)", stop=3)
    assert not np.isfinite(df[["d1", "d3"]].to_numpy()).any()
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        df = run("aux d = DELAY1I(10 + time, -2, 0)", stop=6)
    assert abs(df["d"].iloc[-1]) > 100  # runs away (T51 to decide)


@covers("DELAYN")
@pytest.mark.parametrize("order", ["2.5", "0", "order"])
def test_delayn_needs_a_whole_number_order(order):
    m = model(f"const order = 2.5\naux d = DELAYN(time, 2, 0, {order})")
    with pytest.raises(mn.EquationError, match="order must be a positive whole number"):
        m.run()


@covers("DELAY1", "DELAY1I", "DELAY3", "DELAY3I", "DELAYN", "DELAY_FIXED")
@pytest.mark.parametrize("dt", DTS)
def test_python_delay_gives_the_same_results(dt):
    m = mn.Model("delay", stop=20, dt=dt)
    tau = m.const("tau", 4)
    x = m.aux("x", 10 + mn.step(10, 2))
    m.aux("d1", mn.delay(x, tau))
    m.aux("d1i", mn.delay(x, tau, initial=0))
    m.aux("d3", mn.delay(x, tau, order=3))
    m.aux("d3i", mn.delay(x, tau, order=3, initial=0))
    m.aux("dn6", mn.delay(x, tau, order=6, initial=0))
    m.aux("dfix", mn.delay_fixed(x, tau, 5))
    ours, theirs = m.run(), run(DELAY, dt=dt, stop=20)
    for name in ("d1", "d1i", "d3", "d3i", "dn6", "dfix"):
        close(ours[name], theirs[name].to_numpy())
