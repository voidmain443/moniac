"""The Python modelling API: variables, expressions, NumPy and pandas interop, loops."""

import numpy as np
import pandas as pd
import pytest

import moniac as mn


def bathtub():
    m = mn.Model("bathtub", stop=60, dt=0.25, time_unit="minute")
    water = m.stock("water", 50, unit="L")
    drain_time = m.const("drain_time", 10, unit="minute")
    m.flow("inflow", 5, target=water, unit="L/minute")
    m.flow("drain", water / drain_time, source=water, unit="L/minute")
    return m


BATHTUB_TEXT = """
@sim stop=60 dt=0.25 time_unit=minute
stock water = 50 [L]
const drain_time = 10 [minute]
flow inflow: -> water = 5 [L/minute]
flow drain: water -> = water / drain_time [L/minute]
"""


# --------------------------------------------------------------------------
# building
# --------------------------------------------------------------------------


def test_python_model_matches_the_same_model_in_text():
    m = bathtub()
    df = m.run()
    ref = mn.parse(BATHTUB_TEXT).run()
    assert list(df.columns) == list(ref.columns)
    np.testing.assert_allclose(df.to_numpy(), ref.to_numpy())
    assert m.check() == []
    assert m.to_text() == mn.parse(BATHTUB_TEXT).to_text()


def test_builders_return_variables_that_know_their_definition():
    m = bathtub()
    water, drain = m["water"], m.drain
    assert isinstance(water, mn.Variable) and isinstance(water, str)
    assert (water.kind, water.unit, water.equation) == ("stock", "L", "50")
    assert drain.equation == "water / drain_time"
    assert drain.source == "water" and drain.target is None
    assert water.inflows == ["inflow"] and water.outflows == ["drain"]
    assert m.drain_time.value == 10.0
    assert repr(drain) == "<flow drain: water -> = water / drain_time [L/minute]>"
    assert [v.name for v in m] == ["water", "drain_time", "inflow", "drain"]
    assert len(m) == 4 and "water" in m and water in m and "nothing" not in m
    assert "drain_time" in dir(m)
    with pytest.raises(KeyError, match="drain_time"):
        m["drain_tim"]
    with pytest.raises(AttributeError):
        m.no_such_variable  # noqa: B018
    water2, drain2 = m["water", "drain"]
    assert (water2, drain2) == ("water", "drain")


def test_operators_write_equation_text_with_correct_precedence():
    m = mn.Model("ops")
    a, b, c = (m.const(n, 1) for n in "abc")
    cases = {
        (a + b) * c: "(a + b) * c",
        a + b * c: "a + b * c",
        -(a**2): "-a ** 2",
        (-a) ** 2: "(-a) ** 2",
        (-2) ** a: "(-2) ** a",
        a / (b - c): "a / (b - c)",
        a - (b - c): "a - (b - c)",
        2 * a % 3: "2 * a % 3",
        1 / a: "1 / a",
        a**-0.5: "a ** (-0.5)",
        abs(a - b): "ABS(a - b)",
        round(a): "ROUND(a)",
        sum([a, b, c]): "a + b + c",
        (a > 1) & (b <= 2) | ~(c == 0): "OR(AND(a > 1, b <= 2), NOT(c == 0))",
    }
    for expr, text in cases.items():
        assert str(expr) == text
    assert isinstance(a + 1, mn.Expr) and not isinstance(a + 1, mn.Variable)
    assert str(np.float64(2.5) * a) == "2.5 * a"


def test_expressions_have_no_truth_value_or_number_while_building():
    m = bathtub()
    water = m.water
    with pytest.raises(TypeError, match="mn.where"):
        if water > 10:
            pass
    with pytest.raises(TypeError, match="mn.where"):
        max(water, m.drain)
    with pytest.raises(TypeError, match="m.run"):
        float(water)
    with pytest.raises(TypeError, match="list comprehension"):
        m.aux("bad", [water, water])
    with pytest.raises(TypeError, match="text"):
        water + "drain_time"
    # comparing two variables still answers "same variable?", so lists and dicts work
    assert water == m["water"] and water != m.drain
    assert water in [m.drain, m.water] and [m.drain, water].index(water) == 1
    assert {water: 1}["water"] == 1


def test_numpy_functions_build_expressions_and_compute_numbers():
    m = mn.Model("np")
    x, y = m.const("x", 2), m.const("y", 3)
    assert str(np.exp(x)) == "EXP(x)"
    assert str(np.log(x) + np.sqrt(y)) == "LN(x) + SQRT(y)"
    assert str(np.maximum(x, 0)) == "MAX(x, 0)"
    assert str(np.minimum(x, y)) == "MIN(x, y)"
    assert str(np.where(x > y, x, y)) == "IF_THEN_ELSE(x > y, x, y)"
    assert str(np.clip(x, 0, 1)) == "MIN(MAX(x, 0), 1)"
    assert str(np.interp(x, [0, 1], [10, 20])) == "WITH_LOOKUP(x, ((0.0, 10.0), (1.0, 20.0)))"
    assert str(np.round(x)) == "ROUND(x)"
    assert str(np.square(x)) == "x ** 2"
    assert str(mn.log(x, 2)) == "LOG(x, 2)"
    with pytest.raises(TypeError, match="cumsum"):
        np.cumsum(x)
    # plain numbers and arrays are computed at once, as NumPy does
    assert mn.exp(0.0) == 1.0
    assert mn.where(True, 1, 2) == 1
    np.testing.assert_allclose(mn.minimum(np.array([1.0, 5.0]), 3.0), [1.0, 3.0])
    assert mn.interp(0.5, [0, 1], [10, 20]) == 15.0
    # an array operand makes one expression per element
    parts = np.array([0.5, 2.0]) * x
    assert [str(p) for p in parts] == ["0.5 * x", "2.0 * x"]
    stocks = np.array([m.stock(f"s{i}", 1) for i in range(3)], dtype=object)
    assert [str(e) for e in stocks / 10] == ["s0 / 10", "s1 / 10", "s2 / 10"]
    assert str(stocks.sum()) == "s0 + s1 + s2"


def test_system_dynamics_functions_match_their_vensim_names():
    m = mn.Model("fx", stop=20, dt=0.125)
    x = m.aux("x", 1 + mn.step(1, 5))
    cases = {
        mn.smooth(x, 3): "SMOOTH(x, 3)",
        mn.smooth(x, 3, initial=0): "SMOOTHI(x, 3, 0)",
        mn.smooth(x, 3, order=3): "SMOOTH3(x, 3)",
        mn.smooth(x, 3, order=5): "SMOOTHN(x, 3, x, 5)",
        mn.delay(x, 4): "DELAY1(x, 4)",
        mn.delay(x, 4, order=3, initial=2): "DELAY3I(x, 4, 2)",
        mn.delay(x, 4, order=2): "DELAYN(x, 4, x, 2)",
        mn.delay_fixed(x, 2, 0): "DELAY_FIXED(x, 2, 0)",
        mn.trend(x, 4): "TREND(x, 4, 0)",
        mn.ramp(1, 2, 8): "RAMP(1, 2, 8)",
        mn.pulse(3, 1): "PULSE(3, 1)",
        mn.initial(x): "INITIAL(x)",
        mn.random_normal(0, 1, seed=3): "RANDOM_NORMAL(-1e309, 1e309, 0, 1, 3)",
        mn.xidz(x, 0, 7): "XIDZ(x, 0, 7)",
        mn.time * 2: "time * 2",
        mn.time_step: "TIME_STEP",
    }
    for expr, text in cases.items():
        assert str(expr) == text
    with pytest.raises(ValueError, match="order"):
        mn.smooth(x, 3, order=0)
    m.aux("smoothed", mn.smooth(x, 3, order=3))
    m.aux("late", mn.delay_fixed(x, 2, 1))
    df = m.run()
    assert df["late"].iloc[-1] == pytest.approx(2.0)
    assert 1.0 < df["smoothed"].loc[8.0] < 2.0


def test_lookups_are_callable_handles():
    m = mn.Model("lk", stop=4)
    x = m.aux("x", mn.time)
    effect = m.lookup("effect", x=[0, 4], y=[0, 1])
    assert isinstance(effect, mn.Lookup) and effect == "effect"
    assert str(effect(x)) == "effect(x)"
    assert effect(2) == 0.5
    m.aux("y", 10 * effect(x))
    assert m.run()["y"].iloc[-1] == pytest.approx(10.0)
    with pytest.raises(TypeError, match="table function"):
        effect + 1
    with pytest.raises(TypeError, match="table function"):
        m.aux("z", effect)
    series = m.lookup("from_series", pd.Series([1.0, 3.0], index=[0.0, 2.0]))
    assert series.points == ((0.0, 1.0), (2.0, 3.0))
    # a lookup can be replaced for one run through params
    assert m.run(params={effect: [(0, 0), (4, 2)]})["y"].iloc[-1] == pytest.approx(20.0)


def test_loops_and_functions_build_structure():
    m = mn.Model("aging", stop=40, time_unit="year")
    residence = m.const("residence_time", 10, unit="year")
    cohorts = [m.stock(f"cohort_{i}", 100, unit="people") for i in range(4)]
    m.flow("births", 40, target=cohorts[0], unit="people/year")
    for i, (younger, older) in enumerate(zip(cohorts, cohorts[1:])):
        m.flow(f"aging_{i}", younger / residence, source=younger, target=older, unit="people/year")
    m.flow("deaths", cohorts[-1] / residence, source=cohorts[-1], unit="people/year")
    total = m.aux("population", sum(cohorts), unit="people")
    assert total.equation == "cohort_0 + cohort_1 + cohort_2 + cohort_3"
    assert m.check() == []
    assert cohorts[1].inflows == ["aging_0"] and cohorts[1].outflows == ["aging_1"]
    df = m.run()
    assert df["population"].iloc[0] == pytest.approx(400.0)
    assert df[cohorts].sum(axis=1).iloc[-1] == pytest.approx(df["population"].iloc[-1])


def test_vectorize_runs_python_functions_inside_equations():
    @mn.vectorize
    def income_tax(income):
        if income <= 1200:
            return 0.06 * income
        return 72 + 0.15 * (income - 1200)

    m = mn.Model("tax", stop=5)
    income = m.const("income", 2000)
    tax = m.aux("tax", income_tax(income))
    assert tax.equation == "income_tax(income)"
    assert income_tax(1000) == pytest.approx(60.0)
    assert m.functions == {"income_tax": income_tax}
    assert m.run()["tax"].iloc[-1] == pytest.approx(192.0)
    ens = m.run(income=[1000, 2000])
    np.testing.assert_allclose(ens.final("tax"), [60.0, 192.0])
    assert m.copy().run()["tax"].iloc[-1] == pytest.approx(192.0)
    with pytest.raises(mn.ModelError, match="income_tax"):
        m.save("never-written.md")
    with pytest.raises(ValueError, match="built-in"):
        mn.vectorize(lambda v: v, name="exp")

    @mn.vectorize
    def one_arg(v):
        return v

    m.aux("wrong", mn.Expr(one_arg(income)._node, {"one_arg": one_arg}) + 0)
    m.elements["wrong"].equation = "one_arg(income, income)"
    with pytest.raises(mn.EquationError, match="one_arg"):
        m.run()


# --------------------------------------------------------------------------
# running and results
# --------------------------------------------------------------------------


def test_variables_work_wherever_names_do():
    m = mn.load("solow_growth")
    s = m.saving_rate
    base = m.run()
    assert m.run(saving_rate=0.3)["k"].iloc[-1] == pytest.approx(m.run({s: 0.3})["k"].iloc[-1])
    assert base[m.k].iloc[-1] == base["k"].iloc[-1]
    assert list(base[[m.k, m.y]].columns) == ["k", "y"]
    ens = m.sweep(s, [0.2, 0.3])
    assert ens[m.k].shape[1] == 2
    assert mn.sweep(m, s, [0.2, 0.3]).n_runs == 2
    mc = m.monte_carlo({s: ("uniform", 0.2, 0.3)}, n=4)
    assert list(mc.params.columns) == ["saving_rate"]
    with pytest.raises(mn.ModelError, match="'stop'"):
        m.run(stp=10)
    m.set({s: 0.25})
    assert m.params["saving_rate"] == 0.25
    m.set(saving_rate=m.depreciation * 5)
    assert m.saving_rate.equation == "depreciation * 5"
    assert m.params["saving_rate"] == pytest.approx(5 * m.params["depreciation"])


def test_models_from_files_can_be_extended_in_python():
    m = mn.load("solow_growth")
    savings = m.aux("savings", m.saving_rate * m.y, unit=m.y.unit)
    df = m.run()
    np.testing.assert_allclose(df[savings], 0.2 * df["y"])


def test_ensembles_work_with_numpy_loops_and_polars():
    m = mn.load("solow_growth")
    ens = m.run(saving_rate=np.linspace(0.1, 0.4, 4))
    arr = np.asarray(ens)
    assert arr.shape == ens.shape == (len(ens.times), len(ens.names), 4)
    assert list(ens) == ens.names
    finals = [float(df["k"].iloc[-1]) for _, df in ens.runs()]
    np.testing.assert_allclose(finals, ens.final("k"))
    params = [p for p, _ in ens.runs()]
    assert [p.name for p in params] == [0, 1, 2, 3]
    assert params[1]["saving_rate"] == pytest.approx(0.2)
    pl = pytest.importorskip("polars")
    long = ens.to_polars()
    assert isinstance(long, pl.DataFrame)
    assert long.columns == ["run", "time", "variable", "value", "saving_rate"]
    assert long.height == arr.size
    df = m.run()
    wide = df.sd.to_polars()
    assert wide.columns[0] == "time" and wide.height == len(df)
    tidy = df.sd.to_long()
    assert list(tidy.columns) == ["time", "variable", "value"]
    assert len(tidy) == df.size


def test_simulator_steps_through_a_for_loop():
    m = mn.load("solow_growth")
    sim = m.simulator()
    times = []
    for t in sim:
        times.append(t)
        if t == 50:
            sim[m.saving_rate] = 0.3
    assert times[0] == 0.0 and times[-1] == m.stop
    assert len(times) == int((m.stop - m.start) / m.dt) + 1
    assert sim.changes["name"].tolist() == ["saving_rate"]
    assert sim[m.k] == pytest.approx(sim.history["k"].iloc[-1])
    yearly = list(m.simulator().steps(every=25))
    assert yearly == [0.0, 25.0, 50.0, 75.0, 100.0, 125.0, 150.0]


def test_simulator_reads_constants_and_takes_time_series():
    m = mn.load("solow_growth")
    s = m["saving_rate"]
    sim = m.simulator()
    assert sim[s] == pytest.approx(m.params["saving_rate"])
    for _ in sim:
        if sim["k"] > 3 and sim[s] < 0.3:  # a rule that reads the constant it changes
            sim[s] = 0.3
    assert sim.changes["value"].tolist() == [0.3]
    assert sim[s] == 0.3
    path = pd.Series([0.2, 0.3], index=[0, 100])
    stepped = m.simulator()
    stepped[s] = path
    assert stepped[s] == pytest.approx(0.2)
    stepped.advance(until=50)
    assert stepped[s] == pytest.approx(0.25)
    with pytest.raises(KeyError, match="saving_rate"):
        stepped["savings_rate"]
