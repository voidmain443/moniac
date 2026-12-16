"""Time built-ins: STEP, PULSE, RAMP and PULSE_TRAIN.

``STEP``, ``PULSE`` and ``PULSE_TRAIN`` switch at the first step with
``time + dt/2 > start``: a start time between two steps goes to the nearer one, and a
pulse lasts at least one step. ``RAMP`` rises from ``start`` on.
"""

import numpy as np
import pytest
from fn_helpers import DTS, check_ensemble, close, covers, grid, run

import moniac as mn


def on(t, dt, start):
    return t + dt / 2 > start


TIME = """
const s = 3
aux y_step = STEP(5, s)
aux y_step_between = STEP(5, s - 0.7)
aux y_pulse = PULSE(s, 2)
aux y_pulse_zero = PULSE(s, 0)
aux y_ramp = RAMP(2, s, s + 3)
aux y_ramp_open = RAMP(2, s)
aux y_train = PULSE_TRAIN(s - 2, 1, 3, 10)
aux y_train_single = PULSE_TRAIN(s, 2, 0, s + 1)
stock area_step = 0
flow f_step: -> area_step = y_step
stock area_pulse = 0
flow f_pulse: -> area_pulse = y_pulse
stock area_train = 0
flow f_train: -> area_train = y_train
"""


def expected(dt):
    def pulse(t, s, width):
        tt = t + dt / 2
        return np.where((tt > s) & (tt < s + max(width, dt)), 1.0, 0.0)

    def ramp(t, s, slope, end=np.inf):
        return np.where(t > s, slope * (np.minimum(t, end) - s), 0.0)

    def train(t, start, width, interval, end):
        tt = t + dt / 2
        phase = np.mod(tt - start, interval)
        return np.where((tt > start) & (t < end) & (phase < max(width, dt)), 1.0, 0.0)

    return {
        "y_step": lambda t, s: np.where(on(t, dt, s), 5.0, 0.0),
        "y_step_between": lambda t, s: np.where(on(t, dt, s - 0.7), 5.0, 0.0),
        "y_pulse": lambda t, s: pulse(t, s, 2),
        "y_pulse_zero": lambda t, s: pulse(t, s, 0),
        "y_ramp": lambda t, s: ramp(t, s, 2, s + 3),
        "y_ramp_open": lambda t, s: ramp(t, s, 2),
        "y_train": lambda t, s: train(t, s - 2, 1, 3, 10),
        "y_train_single": lambda t, s: pulse(t, s, 2),
    }


@covers("STEP", "PULSE", "RAMP", "PULSE_TRAIN")
@pytest.mark.parametrize("dt", DTS)
def test_time_functions_match_their_definitions(dt):
    df = run(TIME, dt=dt)
    t = df.index.to_numpy()
    close(t, grid(0, 10, dt))
    for column, fn in expected(dt).items():
        close(df[column], fn(t, 3.0))


@covers("STEP", "PULSE", "RAMP", "PULSE_TRAIN")
def test_hand_worked_values_at_dt_1():
    df = run(TIME, dt=1)
    assert df["y_step"].tolist() == [0, 0, 0, 5, 5, 5, 5, 5, 5, 5, 5]
    # a start of 2.3 goes to the nearer step, 2
    assert df["y_step_between"].tolist() == [0, 0, 5, 5, 5, 5, 5, 5, 5, 5, 5]
    assert df["y_pulse"].tolist() == [0, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0]
    assert df["y_pulse_zero"].tolist() == [0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0]
    assert df["y_ramp"].tolist() == [0, 0, 0, 0, 2, 4, 6, 6, 6, 6, 6]
    assert df["y_ramp_open"].tolist() == [0, 0, 0, 0, 2, 4, 6, 8, 10, 12, 14]
    # pulses at 1, 4 and 7; one would start at 10, but the train ends there
    assert df["y_train"].tolist() == [0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 0]
    # an interval of 0 gives one pulse, like PULSE(3, 2), even past end = 4
    assert df["y_train_single"].tolist() == df["y_pulse"].tolist()


@covers("STEP", "PULSE", "PULSE_TRAIN")
@pytest.mark.parametrize("dt", DTS)
def test_integrals_do_not_depend_on_the_time_step(dt):
    df = run(TIME, dt=dt)
    # Euler: the stock at the end is the sum of dt * flow over every step but the last
    assert df["area_step"].iloc[-1] == pytest.approx(5 * (10 - 3))
    assert df["area_pulse"].iloc[-1] == pytest.approx(2)  # width 2, height 1
    assert df["area_train"].iloc[-1] == pytest.approx(3)  # three pulses of width 1


@covers("STEP", "PULSE", "RAMP", "PULSE_TRAIN")
@pytest.mark.parametrize("dt", DTS)
@pytest.mark.parametrize("column", sorted(expected(1.0)))
def test_time_functions_in_an_ensemble(dt, column):
    check_ensemble(TIME, "s", [3.0, 0.0, 4.5, 9.25], column, expected(dt)[column], dt=dt)


@covers("STEP", "PULSE")
@pytest.mark.parametrize("dt", DTS)
def test_first_and_last_step(dt):
    df = run("aux a = STEP(1, 0)\naux b = PULSE(0, 1)\naux c = PULSE(10, 1)", dt=dt)
    assert df["a"].iloc[0] == 1  # a step at the start time is on from the first step
    assert df["b"].iloc[0] == 1 and df["b"].iloc[-1] == 0
    assert df["c"].iloc[-1] == 1 and df["c"].iloc[:-1].eq(0).all()


@covers("PULSE_TRAIN")
@pytest.mark.parametrize("interval", [0, -1])
def test_pulse_train_without_repetition_gives_one_pulse(interval):
    df = run(f"aux p = PULSE_TRAIN(2, 3, {interval}, 1)\naux q = PULSE(2, 3)", dt=0.25)
    close(df["p"], df["q"].to_numpy())
    assert df["p"].sum() * 0.25 == pytest.approx(3)


@covers("PULSE_TRAIN")
def test_pulse_train_wider_than_its_interval_stays_on():
    df = run("aux p = PULSE_TRAIN(2, 5, 3, 8)", dt=0.5)
    t = df.index.to_numpy()
    close(df["p"], np.where((t >= 2) & (t < 8), 1.0, 0.0))


@covers("STEP", "PULSE", "RAMP", "PULSE_TRAIN")
@pytest.mark.parametrize("dt", DTS)
def test_python_functions_give_the_same_results(dt):
    m = mn.Model("time", stop=10, dt=dt)
    s = m.const("s", 3)
    m.aux("y_step", mn.step(5, s))
    m.aux("y_pulse", mn.pulse(s, 2))
    m.aux("y_ramp", mn.ramp(2, s, s + 3))
    m.aux("y_ramp_open", mn.ramp(2, s))
    m.aux("y_train", mn.pulse_train(s - 2, 1, 3, 10))
    ours, theirs = m.run(), run(TIME, dt=dt)
    for name in ("y_step", "y_pulse", "y_ramp", "y_ramp_open", "y_train"):
        close(ours[name], theirs[name].to_numpy())
