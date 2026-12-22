import warnings

import numpy as np
import pandas as pd
import pytest

import moniac as mn
from moniac.analysis.sensitivity import sample
from moniac.core.units import parse_unit, same_unit

POP = """
stock population = 1000 [people]
flow births: -> population = population * birth_rate [people/year]
flow deaths: population -> = population / lifetime [people/year]
const birth_rate = 0.03 [1/year]
const lifetime = 50 [year]
@sim stop=100 dt=0.25 method=rk4 time_unit=year
"""


def test_loops_and_links():
    m = mn.parse(POP)
    loops = m.loops()
    assert list(loops.index) == ["R1", "B1"]
    assert loops.loc["R1", "path"] == "population → births → population"
    links = m.links().set_index(["source", "target"])["polarity"]
    assert links[("lifetime", "deaths")] == "-"
    assert links[("deaths", "population")] == "-"


def test_links_of_random_functions_and_tables_inside_an_equation():
    """A draw does not decide the sign of a link: a random function counts as the centre
    of its distribution. A table written inside WITH_LOOKUP is read as the model reads it."""
    m = mn.parse(
        """
stock s = 1
aux effect = WITH_LOOKUP(SMOOTH(s, 2), [(0, 0), (1, 1), (2, 4)])
aux drag = WITH_LOOKUP(s, [(0, 3), (1, 2), (2, 0)])
const spread = 1
aux noise = RANDOM_UNIFORM(0, effect) + RANDOM_NORMAL(0, 10, drag, spread, 7)
flow f: -> s = (effect - drag) / 10 + 0 * noise
@sim stop=4 dt=0.25
"""
    )
    table = m.links()
    links = table.set_index(["source", "target"])["polarity"]
    assert links[("s", "effect")] == "+" and links[("s", "drag")] == "-"
    assert links[("effect", "noise")] == "+"  # the upper limit of the uniform draw
    assert links[("drag", "noise")] == "+"  # the mean of the normal draw
    assert links[("spread", "noise")] == "0"  # the spread does not move the centre
    delayed = table.set_index(["source", "target"])["delayed"]
    assert delayed[("s", "effect")] and not delayed[("s", "drag")]
    loops = m.loops()
    assert "s → effect → f → s" in set(loops["path"])
    assert m.diagram("cld") is not None


@pytest.mark.parametrize("name", mn.library.names())
def test_every_library_model_has_its_links_and_loops(name):
    m = mn.load(name)
    links = m.links()
    assert set(links["polarity"]) <= {"+", "-", "±", "0"}
    assert len(m.loops()) >= 0 and m.diagram("cld") is not None


def test_delayed_links_are_marked():
    m = mn.parse("stock s = 1\naux p = SMOOTH(s, 3)\nflow f: -> s = -0.1 * p\n@sim stop=10 dt=0.25")
    loops = m.loops()
    assert loops.iloc[0]["type"] == "balancing" and bool(loops.iloc[0]["delayed"])


def test_units_parse_and_check():
    assert same_unit("people/year", "명/년")
    assert str(parse_unit("units/year/year")) == "unit/year^2"
    bad = mn.parse(
        "stock s = 1 [people]\nflow f: -> s = 2 [people]\n@sim stop=1 dt=1 time_unit=year"
    )
    issues = bad.check()
    assert issues and "f" in str(issues[0])


def test_equilibrium_classifies_stability():
    m = mn.parse("stock x = 5\nflow f: -> x = 0.5 * (10 - x)\n@sim stop=10")
    eq = m.equilibrium()
    assert eq.stocks["x"] == pytest.approx(10)
    assert eq.eigenvalues.real.max() == pytest.approx(-0.5)


def test_sample_methods():
    d = sample({"a": ("uniform", 0, 1), "b": ("normal", 0, 1), "c": ("choice", [1, 2, 3])}, 100)
    assert d["a"].between(0, 1).all()
    hist, _ = np.histogram(d["a"], bins=10, range=(0, 1))
    assert (hist == 10).all()  # Latin hypercube: one draw per stratum
    assert set(d["c"]) <= {1, 2, 3}


def test_monte_carlo_and_sweep():
    m = mn.parse(POP)
    ens = m.monte_carlo({"birth_rate": ("uniform", 0.02, 0.04)}, n=50)
    assert ens.n_runs == 50 and len(ens.params) == 50
    sw = m.sweep("lifetime", [25, 50, 100])
    assert sw.final("population").is_monotonic_increasing


def test_calibration_recovers_parameters():
    m = mn.parse(POP)
    truth = m.run({"birth_rate": 0.035, "lifetime": 60})
    data = truth[["population"]].iloc[::20]
    for method in ("least_squares", "differential_evolution"):
        res = mn.calibrate(m, data, {"birth_rate": (0.01, 0.06)}, method=method, maxiter=50)
        assert res.params["birth_rate"] - 1 / 50 == pytest.approx(0.035 - 1 / 60, abs=1e-4)
        assert res.stats.loc["population", "R2"] > 0.999


def test_calibration_with_dates():
    m = mn.parse(POP.replace("@sim stop=100", "@sim start=2000 stop=2030"))
    truth = m.run({"birth_rate": 0.04})
    idx = pd.to_datetime([f"{y}-01-01" for y in range(2000, 2031, 5)])
    data = pd.Series(
        truth["population"].loc[list(range(2000, 2031, 5))].to_numpy(), index=idx, name="population"
    )
    res = mn.calibrate(m, data, {"birth_rate": (0.01, 0.06)})
    assert res.params["birth_rate"] == pytest.approx(0.04, abs=1e-3)


def test_calibration_leaves_out_data_outside_the_run():
    m = mn.parse(POP.replace("stop=100", "stop=50"))
    truth = mn.parse(POP).run({"birth_rate": 0.035})
    data = truth[["population"]].iloc[::20]  # every 5 years to 100: 11 points after 50
    with pytest.warns(mn.SimulationWarning, match=r"10 data point\(s\) .* 0–50"):
        res = m.calibrate(data, {"birth_rate": (0.01, 0.06)})
    assert res.params["birth_rate"] == pytest.approx(0.035, abs=1e-6)
    assert res.observed.index.max() == 50 and res.stats.loc["population", "n"] == 11
    with warnings.catch_warnings():  # the whole span: no warning
        warnings.simplefilter("error")
        mn.calibrate(m, data, {"birth_rate": (0.01, 0.06)}, run_kwargs={"stop": 100})
    mn.set_lang("ko")
    with pytest.warns(mn.SimulationWarning, match="자료 10개가 실행 기간"):
        mn.calibrate(m, data, {"birth_rate": (0.01, 0.06)})


def test_calibration_without_data_in_the_run():
    m = mn.parse(POP)
    data = pd.DataFrame({"population": [1.0, 2.0]}, index=[150.0, 200.0])
    with pytest.raises(mn.ModelError, match=r"0–100: the data run from 150 to 200"):
        mn.calibrate(m, data, {"birth_rate": (0.01, 0.06)})


def test_backcast_constant_and_path():
    m = mn.parse(POP)
    b = mn.backcast(m, {"population": (100, 2000)}, {"birth_rate": (0.0, 0.1)})
    assert b.controls["birth_rate"] == pytest.approx(0.02 + np.log(2) / 100, rel=1e-4)
    path = mn.backcast(
        m, {"population": [(50, 1500), (100, 1600)]}, {"birth_rate": (0.0, 0.1)}, knots=[0, 50, 100]
    )
    assert path.achieved["gap"].abs().max() < 1e-3
    assert isinstance(path.controls, pd.DataFrame)


def test_fit_stats_theil_shares_sum_to_one():
    rng = np.random.default_rng(0)
    a = np.linspace(0, 10, 50)
    s = a * 1.1 + 0.5 + rng.normal(0, 0.3, 50)
    st = mn.fit_stats(s, a)
    assert st["UM"] + st["US"] + st["UC"] == pytest.approx(1.0)


def test_dt_test_and_extreme_conditions():
    m = mn.parse(POP)
    assert m.run(method="euler") is not None
    assert mn.dt_test(m, method="euler")["ok"].all()
    report = mn.extreme_conditions(m, cases={"no births": {"birth_rate": 0}})
    assert report.empty


def test_dt_test_refuses_adaptive_methods():
    keen = mn.load("keen_minsky")  # method: rk45
    with pytest.raises(mn.SimulationError, match=r"adaptive method 'rk45'.*method='rk4'"):
        mn.dt_test(keen)
    with pytest.raises(mn.SimulationError, match="'lsoda'"):
        mn.dt_test(mn.parse(POP), method="LSODA")
    mn.set_lang("ko")
    with pytest.raises(mn.SimulationError, match=r"적응형 적분기\(radau\)"):
        mn.dt_test(keen, method="radau")
    report = mn.dt_test(keen, method="rk4", dt=0.05, columns=["employment_rate"])
    assert not report["ok"].any()  # rk4 at dt = 0.05 is not good enough for this model
