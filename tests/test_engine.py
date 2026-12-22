import math
import warnings

import numpy as np
import pandas as pd
import pytest

import moniac as mn
from moniac.errors import SimulationError, SimulationWarning

GROWTH = "stock x = 1\nflow f: -> x = r * x\nconst r = 0.1\n@sim stop=10 dt=0.25"


@pytest.mark.parametrize(
    "method, tol", [("euler", 2e-2), ("rk2", 1e-3), ("rk4", 1e-7), ("rk45", 1e-5), ("lsoda", 1e-5)]
)
def test_exponential_growth_accuracy(method, tol):
    df = mn.parse(GROWTH).run(method=method)
    assert df["x"].iloc[-1] == pytest.approx(math.e, rel=tol)


def test_euler_matches_compound_interest():
    df = mn.parse(GROWTH).run(method="euler")
    assert df["x"].iloc[-1] == pytest.approx((1 + 0.1 * 0.25) ** 40)


def test_ensemble_matches_individual_runs():
    m = mn.parse(GROWTH)
    ens = m.run({"r": [0.05, 0.1, 0.2]})
    assert ens.n_runs == 3
    for i, r in enumerate([0.05, 0.1, 0.2]):
        single = m.run({"r": r})
        np.testing.assert_allclose(ens["x"][i].to_numpy(), single["x"].to_numpy())
    assert list(ens.params["r"]) == [0.05, 0.1, 0.2]


def test_time_varying_parameters():
    m = mn.parse(GROWTH)
    by_func = m.run({"r": lambda t: 0.0 if t < 5 else 0.1}, method="euler")
    series = pd.Series(
        [0.0, 0.0, 0.1, 0.1], index=[0, 4.999, 5, 10]
    )  # linear interpolation between points
    by_series = m.run({"r": series}, method="euler")
    assert by_func["x"].loc[5] == pytest.approx(1.0)
    assert by_func["x"].iloc[-1] == pytest.approx(by_series["x"].iloc[-1], rel=1e-3)
    ramp = m.run({"r": pd.Series([0.0, 0.2], index=[0, 10])}, method="rk4")
    assert ramp["x"].iloc[-1] == pytest.approx(
        math.e, rel=1e-6
    )  # integral of 0.02 t from 0 to 10 is 1


def test_saveper_and_overrides():
    df = mn.parse(GROWTH).run(stop=5, dt=0.125, saveper=1)
    assert df.index.tolist() == [0, 1, 2, 3, 4, 5]


def test_time_functions():
    m = mn.parse(
        """
        aux s = STEP(2, 3)
        aux p = PULSE(5, 2)
        aux r = RAMP(1, 2, 4)
        aux tr = PULSE_TRAIN(1, 1, 3, 10)
        stock acc = 0
        flow f: -> acc = 1
        @sim stop=10 dt=1
        """
    )
    df = m.run()
    assert df["s"].tolist()[:5] == [0, 0, 0, 2, 2]
    assert df["p"].loc[[4, 5, 6, 7]].tolist() == [0, 1, 1, 0]
    assert df["r"].loc[[2, 3, 4, 6]].tolist() == [0, 1, 2, 2]
    assert df["tr"].loc[[0, 1, 2, 4, 7]].tolist() == [0, 1, 0, 1, 1]


def test_stateful_functions():
    m = mn.parse(
        """
        aux x = 10 + STEP(10, 1)
        aux sm = SMOOTH(x, 2)
        aux d3 = DELAY3(x, 3)
        aux fixed = DELAY_FIXED(x, 2, 10)
        aux init = INITIAL(x + time)
        aux trend = TREND(time + 1, 1, 0)
        stock dummy = 0
        flow f: -> dummy = 0
        @sim stop=30 dt=0.0625 method=euler
        """
    )
    df = m.run()
    t = df.index.to_numpy()
    expected = np.where(t >= 1, 20 - 10 * np.exp(-(t - 1) / 2), 10)
    assert np.max(np.abs(df["sm"].to_numpy() - expected)) < 0.2
    assert df["fixed"].loc[2.9375] == 10 and df["fixed"].loc[3.0] == 20
    assert df["d3"].iloc[-1] == pytest.approx(20, abs=0.01)
    assert set(df["init"]) == {10.0}
    assert df["trend"].iloc[-1] == pytest.approx(1 / 31, rel=0.05)


def test_random_functions_are_reproducible_and_vary_by_run():
    m = mn.parse(
        "aux n = RANDOM_NORMAL(-10, 10, 0, 1, 7)\nstock s = 0\nflow f: -> s = n\n@sim stop=5 dt=1"
    )
    a, b = m.run(rng=1), m.run(rng=1)
    assert a.equals(b)
    assert not a.equals(m.run(rng=2))
    ens = m.run(replicates=20)
    finals = ens.final("s")
    assert finals.nunique() == 20


def test_nonfinite_warning():
    m = mn.parse("stock s = 1\nflow f: -> s = 1 / (time - 2)\n@sim stop=4 dt=1")
    with pytest.warns(SimulationWarning):
        m.run()


def test_adaptive_solver_rejects_step_features():
    m = mn.parse("stock s = 0\nflow f: -> s = DELAY_FIXED(1, 1, 0)\n@sim stop=3 dt=1")
    with pytest.raises(SimulationError, match="DELAY_FIXED"):
        m.run(method="rk45")


def test_a_refused_adaptive_run_does_not_load_scipy():
    """A run that would save too much is refused before the solver is imported: the first
    import of scipy in a process takes seconds, and a refusal has no use for it."""
    import subprocess
    import sys

    code = (
        "import sys\n"
        "import moniac as mn\n"
        "m = mn.parse('stock s = 0\\nflow f: -> s = 1\\n@sim stop=1e12')\n"
        "for method in ('rk45', 'lsoda'):\n"
        "    try:\n"
        "        m.run(method=method)\n"
        "    except mn.SimulationError as exc:\n"
        "        assert 'would save' in str(exc), exc\n"
        "    else:\n"
        "        raise SystemExit('the run was not refused')\n"
        "assert 'scipy.integrate' not in sys.modules\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_lookup_override_and_extrapolation():
    m = mn.parse(
        "lookup g = (0, 0), (1, 1)\naux y = g(time)\nstock s = 0\nflow f: -> s = y\n@sim stop=3 dt=1"
    )
    assert m.run()["y"].tolist() == [0, 1, 1, 1]
    assert m.run({"g": [(0, 0), (3, 6)]})["y"].tolist() == [0, 2, 4, 6]


def test_ensemble_statistics():
    m = mn.parse(GROWTH)
    ens = m.run({"r": np.linspace(0, 0.2, 11)})
    q = ens.quantiles("x")
    assert list(q.columns) == [0.05, 0.25, 0.5, 0.75, 0.95]
    assert ens.probability("x", lambda v: v > 2) == pytest.approx(7 / 11)  # r > ln 2 / 10
    assert ens.sensitivity("x")["r"] == pytest.approx(1.0)
    assert len(ens.to_long()) == 11 * 41 * len(ens.names)


def test_run_does_not_emit_numpy_warnings():
    m = mn.parse("stock s = 0\nflow f: -> s = 1\naux bad = 1 / (s - 0)\n@sim stop=2 dt=1")
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        with pytest.warns(SimulationWarning):
            m.run()


def test_every_stateful_builtin_has_an_expander():
    from moniac.core.compiler import STATEFUL_EXPANDERS
    from moniac.core.functions import BUILTINS

    stateful = {name for name, b in BUILTINS.items() if b.kind == "stateful"}
    assert stateful == set(STATEFUL_EXPANDERS)
