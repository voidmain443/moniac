"""Conveyors, queues and initial values: DELAY_CONVEYOR, QUEUE_FIFO and ACTIVE_INITIAL.

The hand calculations are the recurrences of the rules: a belt of ``n`` steps gives back
what it took ``n`` steps before, and a queue lets at most its rate pass. Both keep what
does not pass, so the stock that the input fills and the function drains holds exactly
what is inside them.
"""

import math
import warnings

import numpy as np
import pytest
from fn_helpers import DTS, close, covers, grid, model, run

import moniac as mn

WAVE = "aux x = 6 + 5 * SIN(time) + STEP(8, 3) - STEP(10, 9)\n"


def _wave(t, dt):
    return 6 + 5 * np.sin(t) + np.where(t + dt / 2 > 3, 8, 0) - np.where(t + dt / 2 > 9, 10, 0)


def conveyor(x, n, init, capacity, dt):
    """Outflow, amount on the belt and amount waiting, step by step (FN-CONVEYOR-1, -3)."""
    taken, out, belt, waiting = [], [], [init * n * dt], [0.0]
    for k, xk in enumerate(x):
        o = taken[k - n] if k >= n else init
        room = max((capacity - belt[-1]) / dt + o, 0.0)
        t = min(xk + waiting[-1] / dt, room)
        out.append(o)
        taken.append(t)
        belt.append(belt[-1] + dt * (t - o))
        waiting.append(max(waiting[-1] + dt * (xk - t), 0.0))
    return np.array(out), np.array(belt[:-1]), np.array(waiting[:-1])


def queue(x, rate, init, dt):
    """Outflow and amount waiting of a queue, step by step (FN-QUEUE-1)."""
    out, waiting = [], [init]
    for xk, rk in zip(x, np.broadcast_to(rate, np.shape(x))):
        o = min(max(rk, 0.0), waiting[-1] / dt + xk)
        out.append(o)
        waiting.append(waiting[-1] + dt * (xk - o))
    return np.array(out), np.array(waiting[:-1])


# ---- DELAY_CONVEYOR ---------------------------------------------------------

BELT = WAVE + (
    "const transit = 2\nconst capacity = 20\n"
    "aux free = DELAY_CONVEYOR(x, transit, 4)\naux fixed = DELAY_FIXED(x, transit, 4)\n"
    "aux full = DELAY CONVEYOR(x, transit, 4, capacity)\n"
    "stock inside = 4 * transit\nflow arriving: -> inside = x\nflow leaving: inside -> = full\n"
)


@covers("DELAY_CONVEYOR")
@pytest.mark.spec("FN-CONVEYOR-1", "FN-CONVEYOR-4")
@pytest.mark.parametrize("dt", DTS)
def test_a_conveyor_without_a_capacity_is_a_fixed_delay(dt):
    df = run(BELT, stop=14, dt=dt)
    t = grid(0, 14, dt)
    n = int(2 / dt)
    expected = np.concatenate([np.full(n, 4.0), _wave(t, dt)[:-n]])
    close(df["free"], expected)
    close(df["free"], df["fixed"].to_numpy())


@covers("DELAY_CONVEYOR")
@pytest.mark.spec("FN-CONVEYOR-3", "FN-CONSERVE-1")
@pytest.mark.parametrize("dt", DTS)
def test_a_conveyor_with_a_capacity_keeps_what_does_not_fit(dt):
    df = run(BELT, stop=14, dt=dt)
    x = _wave(grid(0, 14, dt), dt)
    out, belt, waiting = conveyor(x, int(2 / dt), 4.0, 20.0, dt)
    close(df["full"], out, atol=1e-9)
    assert belt.max() <= 20 + 1e-9 and waiting.max() > 1  # the belt is full for a while
    # nothing is lost: the stock that x fills and the function drains is what is on the
    # belt and in front of it
    close(df["inside"], belt + waiting, atol=1e-9)
    close(
        df["x"].sum() * dt + 8,
        df["full"].sum() * dt + df["inside"].iloc[-1] + dt * (x[-1] - out[-1]),
    )


@covers("DELAY_CONVEYOR")
@pytest.mark.spec("FN-CONVEYOR-1", "FN-CONVEYOR-3", "FN-CONSERVE-1", "SEM-RUN-3")
def test_a_conveyor_in_an_ensemble():
    m = model(BELT, stop=14, dt=0.5)
    x = _wave(grid(0, 14, 0.5), 0.5)
    capacities = [5.0, 20.0, 1e9]
    ens = m.run({"capacity": capacities})
    for i, capacity in enumerate(capacities):
        out, belt, waiting = conveyor(x, 4, 4.0, capacity, 0.5)
        close(ens["full"][i], out, atol=1e-9)
        close(ens["inside"][i], belt + waiting, atol=1e-9)
        close(ens["full"][i], m.run({"capacity": capacity})["full"].to_numpy())
    transits = [1.0, 2.0, 3.5]  # a belt of its own length for every run
    ens = m.run({"transit": transits})
    for i, transit in enumerate(transits):
        out, belt, waiting = conveyor(x, int(transit / 0.5), 4.0, 20.0, 0.5)
        close(ens["full"][i], out, atol=1e-9)
        close(ens["inside"][i], belt + waiting, atol=1e-9)
        close(ens["free"][i], m.run({"transit": transit})["free"].to_numpy())


@covers("DELAY_CONVEYOR")
@pytest.mark.spec("FN-CONVEYOR-2")
def test_the_length_of_a_conveyor_is_read_at_the_start_in_whole_steps():
    text = WAVE + "aux tau = {}\naux y = DELAY_CONVEYOR(x, tau, 0)\n"
    x = _wave(grid(0, 8, 0.5), 0.5)

    def shifted(n):
        return np.concatenate([np.zeros(n), x[:-n]])

    close(run(text.format("1.2"), stop=8, dt=0.5)["y"], shifted(2))  # 2.4 steps: 2
    close(run(text.format("1.3"), stop=8, dt=0.5)["y"], shifted(3))  # 2.6 steps: 3
    close(run(text.format("0"), stop=8, dt=0.5)["y"], shifted(1))  # at least one step
    close(run(text.format("-4"), stop=8, dt=0.5)["y"], shifted(1))
    close(run(text.format("1 + time"), stop=8, dt=0.5)["y"], shifted(2))  # read at the start


@covers("DELAY_CONVEYOR")
@pytest.mark.spec("FN-CONVEYOR-2")
@pytest.mark.parametrize("transit", ["1e12", "INF", "z / z", "2e7 * dt"])
def test_a_conveyor_that_is_too_long_is_an_error_before_it_exists(transit):
    text = f"const z = 0\naux x = 1\naux y = DELAY_CONVEYOR(x, {transit}, 0)"
    with pytest.raises(mn.SimulationError, match="DELAY_CONVEYOR"):
        run(text, stop=2, dt=1)
    with pytest.raises(mn.SimulationError, match="DELAY_CONVEYOR"):
        model(text, stop=2).run({"z": [0.0, 0.0]})
    # the longest belt that the rule allows is laid without storing its steps
    df = run("aux x = 1\naux y = DELAY_CONVEYOR(x, 1e7, 3)", stop=3, dt=1)
    assert (df["y"] == 3).all()


@covers("DELAY_CONVEYOR")
@pytest.mark.spec("FN-CONVEYOR-3")
def test_a_conveyor_at_the_edges_of_its_capacity():
    text = (
        "const z = 0\naux x = 2\n"
        "aux over = DELAY_CONVEYOR(x, 3, 5, 6)\n"  # starts with 15 on a belt for 6
        "aux shut = DELAY_CONVEYOR(x, 2, 0, 0)\naux less = DELAY_CONVEYOR(x, 2, 1, -5)\n"
        "aux open = DELAY_CONVEYOR(x, 2, 0, INF)\naux nan = DELAY_CONVEYOR(x, 2, 1, z / z)\n"
        "aux back = DELAY_CONVEYOR(-x, 2, 0, 50)\n"
    )
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", mn.SimulationWarning)
        df = run(text, stop=8)
    out, belt, _ = conveyor(np.full(9, 2.0), 3, 5.0, 6.0, 1.0)
    close(df["over"], out)
    # it takes what brings the belt to its capacity once what leaves has left: 0, 1, 5
    assert df["over"].tolist()[:6] == [5, 5, 5, 0, 1, 5]
    assert belt[:3].tolist() == [15, 10, 6] and belt[2:].max() == 6
    assert (df["shut"] == 0).all()  # a capacity of 0 or less takes nothing
    assert df["less"].tolist() == [1, 1, 0, 0, 0, 0, 0, 0, 0]
    assert df["open"].tolist() == [0, 0, 2, 2, 2, 2, 2, 2, 2]
    assert df["nan"].tolist()[:2] == [1, 1] and np.isnan(df["nan"].iloc[2:]).all()
    assert df["back"].tolist() == [0, 0, -2, -2, -2, -2, -2, -2, -2]  # an input below 0 passes


@covers("DELAY_CONVEYOR", "QUEUE_FIFO")
@pytest.mark.spec("SEM-INT-4", "SEM-INT-5")
@pytest.mark.parametrize("method", ["rk2", "rk4"])
def test_conveyors_and_queues_move_once_per_step(method):
    text = BELT + "aux q = QUEUE_FIFO(x, 7, 3)\n"
    euler, other = run(text, stop=14, dt=0.5), run(text, stop=14, dt=0.5, method=method)
    for column in ("free", "full", "q"):  # they read the input of the first stage
        close(other[column], euler[column].to_numpy())
    for adaptive in ("rk45", "lsoda"):
        with pytest.raises(mn.SimulationError, match="DELAY_CONVEYOR, QUEUE_FIFO"):
            run(text, stop=14, dt=0.5, method=adaptive)


@covers("DELAY_CONVEYOR", "QUEUE_FIFO")
@pytest.mark.spec("FN-DIM-3", "SEM-DIM-2")
def test_conveyors_and_queues_keep_state_for_every_element():
    text = (
        "dim r: a, b\nconst transit[r] = 1, 2\nconst capacity[r] = 9, 30\nconst rate[r] = 4, 8\n"
        "aux x[r] = 6 + 5 * SIN(time) + STEP(8, 3) - STEP(10, 9)\n"
        "aux y[r] = DELAY_CONVEYOR(x, transit, 4, capacity)\naux q[r] = QUEUE_FIFO(x, rate, 3)\n"
    )
    df = run(text, stop=14, dt=0.5)
    x = _wave(grid(0, 14, 0.5), 0.5)
    for element, transit, capacity, rate in (("a", 1, 9.0, 4.0), ("b", 2, 30.0, 8.0)):
        close(
            df[f"y[{element}]"], conveyor(x, int(transit / 0.5), 4.0, capacity, 0.5)[0], atol=1e-9
        )
        close(df[f"q[{element}]"], queue(x, rate, 3.0, 0.5)[0], atol=1e-9)
    ens = model(text, stop=14, dt=0.5).run(replicates=3)
    close(ens["y[b]"][2], df["y[b]"].to_numpy())


# ---- QUEUE_FIFO -------------------------------------------------------------

QUEUE = WAVE + (
    "const rate = 7\naux out = QUEUE_FIFO(x, rate, 3)\naux plain = QUEUE FIFO(x, rate)\n"
    "stock waiting = 3\nflow arriving: -> waiting = x\nflow leaving: waiting -> = out\n"
)


@covers("QUEUE_FIFO")
@pytest.mark.spec("FN-QUEUE-1", "FN-CONSERVE-1")
@pytest.mark.parametrize("dt", DTS)
def test_a_queue_lets_its_rate_pass_and_keeps_the_rest(dt):
    df = run(QUEUE, stop=14, dt=dt)
    x = _wave(grid(0, 14, dt), dt)
    out, waiting = queue(x, 7.0, 3.0, dt)
    close(df["out"], out, atol=1e-9)
    close(df["plain"], queue(x, 7.0, 0.0, dt)[0], atol=1e-9)
    close(df["waiting"], waiting, atol=1e-9)  # the stock is what waits
    assert df["out"].max() == 7 and (df["waiting"] > -1e-9).all()
    assert (df["waiting"] > 10).any()


@covers("QUEUE_FIFO")
@pytest.mark.spec("FN-QUEUE-1", "FN-CONSERVE-1", "SEM-RUN-3")
def test_a_queue_in_an_ensemble():
    m = model(QUEUE, stop=14, dt=0.5)
    x = _wave(grid(0, 14, 0.5), 0.5)
    rates = [2.0, 7.0, 40.0]
    ens = m.run({"rate": rates})
    for i, rate in enumerate(rates):
        out, waiting = queue(x, rate, 3.0, 0.5)
        close(ens["out"][i], out, atol=1e-9)
        close(ens["waiting"][i], waiting, atol=1e-9)
        close(ens["out"][i], m.run({"rate": rate})["out"].to_numpy())


@covers("QUEUE_FIFO")
@pytest.mark.spec("FN-QUEUE-1")
def test_a_queue_at_its_edges():
    text = (
        "const z = 0\naux x = 2 + STEP(-2, 3)\n"
        "aux empty = QUEUE_FIFO(x, 5)\n"  # an empty queue passes what arrives
        "aux shut = QUEUE_FIFO(x, 0, 4)\naux less = QUEUE_FIFO(x, -3, 4)\n"
        "aux open = QUEUE_FIFO(x, INF, 4)\naux nan = QUEUE_FIFO(x, z / z, 4)\n"
        "aux varying = QUEUE_FIFO(x, time, 1)\naux back = QUEUE_FIFO(-x, 5, 0)\n"
    )
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", mn.SimulationWarning)
        df = run(text, stop=6)
    assert df["empty"].tolist() == [2, 2, 2, 0, 0, 0, 0]
    assert (df["shut"] == 0).all() and (df["less"] == 0).all()
    assert df["open"].tolist() == [6, 2, 2, 0, 0, 0, 0]  # all that waits leaves in a step
    assert np.isnan(df["nan"]).all()
    close(df["varying"], queue(df["x"].to_numpy(), np.arange(7.0), 1.0, 1.0)[0])
    assert df["back"].tolist() == [-2, -2, -2, 0, 0, 0, 0]  # an input below 0 passes


@covers("QUEUE_FIFO", "DELAY_CONVEYOR")
@pytest.mark.spec("FN-CALL-4", "SEM-LOOP-1")
def test_where_conveyors_and_queues_may_stand():
    # a conveyor gives what it took earlier: a cycle through it is no algebraic loop
    df = run("aux a = DELAY_CONVEYOR(b, 1, 1)\naux b = a + 1", stop=3)
    assert df["a"].tolist() == [1, 2, 3, 4]
    # a queue passes what arrives within the step
    with pytest.raises(mn.AlgebraicLoopError, match="a"):
        run("aux a = QUEUE_FIFO(b, 1)\naux b = a + 1", stop=3)
    for equation in ("DELAY_CONVEYOR(x, time == 3, 0)", "QUEUE_FIFO(x, rate == 2)"):
        with pytest.raises(mn.EquationError, match="comparison"):
            run(f"const rate = 2\naux x = 1\naux y = {equation}", stop=1)
    with pytest.raises(mn.EquationError, match="keeps its own state"):
        run("aux x = 1\nstock s = QUEUE_FIFO(x, 1)\nflow f: -> s = 0", stop=1)


@covers("QUEUE_FIFO", "DELAY_CONVEYOR")
def test_conveyors_and_queues_in_the_simulator():
    m = mn.parse(
        "const x = 2\naux y = DELAY_CONVEYOR(x, 2, 0, 5)\naux q = QUEUE_FIFO(x, 3, 1)\n@sim stop=8 dt=1"
    )
    sim = m.simulator()
    sim.advance(2)
    sim.set(x=9)  # the step is computed again, from what was inside before it
    sim.set(x=4)
    sim.run_to_end()
    x = np.array([2.0, 2, 4, 4, 4, 4, 4, 4, 4])
    close(sim.history["y"], conveyor(x, 2, 0.0, 5.0, 1.0)[0])
    close(sim.history["q"], queue(x, 3.0, 1.0, 1.0)[0])


@covers("DELAY_CONVEYOR", "QUEUE_FIFO", "ACTIVE_INITIAL")
def test_python_functions_build_the_same_equations():
    m = mn.Model("m", stop=10, dt=0.5)
    x = m.aux("x", 6 + 5 * mn.sin(mn.time))
    m.aux("y", mn.delay_conveyor(x, 2, 4, capacity=15))
    m.aux("free", mn.delay_conveyor(x, 2))
    m.aux("q", mn.queue_fifo(x, 7, 3))
    m.aux("a", mn.active_initial(2 * mn.time, 45))
    assert m["free"].equation == "DELAY_CONVEYOR(x, 2, 0)"
    text = (
        "aux x = 6 + 5 * SIN(time)\naux y = DELAY_CONVEYOR(x, 2, 4, 15)\naux free = DELAY_CONVEYOR(x, 2, 0)\n"
        "aux q = QUEUE_FIFO(x, 7, 3)\naux a = ACTIVE_INITIAL(2 * time, 45)"
    )
    close(m.run().to_numpy(), run(text, stop=10, dt=0.5).to_numpy())
    close(mn.parse(m.to_markdown()).run().to_numpy(), m.run().to_numpy())
    assert m.check(units=False) == [] and "DELAY_CONVEYOR" in str(m.explain())
    assert len(m.links()) > 0


# ---- ACTIVE_INITIAL ---------------------------------------------------------

CIRCLE = """
const target = 100
stock s = wanted
flow change: -> s = (wanted - s) / 4
aux wanted = ACTIVE_INITIAL(target - s / 2, 30)
"""


@covers("ACTIVE_INITIAL")
@pytest.mark.spec("FN-AINIT-1", "SEM-INIT-5")
@pytest.mark.parametrize("dt", DTS)
def test_active_initial_breaks_a_circle_of_initial_values(dt):
    df = run(CIRCLE, stop=8, dt=dt)
    s = [30.0]  # the stock starts at the second argument
    for _ in range(len(df) - 1):
        s.append(s[-1] + dt * ((100 - s[-1] / 2) - s[-1]) / 4)
    close(df["s"], s)
    # the first argument at every step, the first included
    close(df["wanted"], 100 - np.array(s) / 2)
    with pytest.raises(mn.AlgebraicLoopError):
        run(CIRCLE.replace("ACTIVE_INITIAL(target - s / 2, 30)", "target - s / 2"), stop=1)


@covers("ACTIVE_INITIAL")
@pytest.mark.spec("FN-AINIT-1", "SEM-RUN-3")
def test_active_initial_in_an_ensemble_with_dimensions_and_adaptive_methods():
    m = model(CIRCLE, stop=8, dt=0.5)
    targets = [50.0, 100.0, 400.0]
    ens = m.run({"target": targets})
    for i, target in enumerate(targets):
        one = m.run({"target": target})
        close(ens["s"][i], one["s"].to_numpy())
        assert ens["s"][i].iloc[0] == 30 and ens["wanted"][i].iloc[0] == target - 15
    text = (
        "dim r: a, b\nconst first[r] = 30, 60\nstock s[r] = wanted\nflow change[r]: -> s = (wanted - s) / 4\n"
        "aux wanted[r] = ACTIVE INITIAL(100 - s / 2, first)\n"
    )
    df = run(text, stop=8, dt=0.5)
    assert df.loc[0, ["s[a]", "s[b]", "wanted[a]", "wanted[b]"]].tolist() == [30, 60, 85, 70]
    close(df["s[a]"], m.run()["s"].to_numpy())
    smooth = m.run(method="rk45")  # nothing in it needs a fixed step
    exact = 200 / 3 + (30 - 200 / 3) * math.exp(-0.375 * 8)
    assert smooth["s"].iloc[0] == 30 and abs(smooth["s"].iloc[-1] - exact) < 1e-3


@covers("ACTIVE_INITIAL")
@pytest.mark.spec("FN-AINIT-1", "SEM-LOOP-1")
def test_active_initial_at_its_edges():
    # a circle within a step stays one: the first argument is read at every step
    with pytest.raises(mn.AlgebraicLoopError):
        run("aux a = ACTIVE_INITIAL(b, 1)\naux b = a + 1", stop=1)
    with pytest.raises(mn.EquationError, match="keeps its own state"):
        run("const c = ACTIVE_INITIAL(1, 2)\naux y = c", stop=1)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", mn.SimulationWarning)
        df = run(
            "const z = 0\nstock s = a\nflow f: -> s = 0\naux a = ACTIVE_INITIAL(time, 1 / z)\n"
            "stock n = b\nflow g: -> n = 0\naux b = ACTIVE_INITIAL(z / z, 5)",
            stop=2,
        )
    assert (df["s"] == math.inf).all() and df["a"].tolist() == [0, 1, 2]
    assert (df["n"] == 5).all() and np.isnan(df["b"]).all()
