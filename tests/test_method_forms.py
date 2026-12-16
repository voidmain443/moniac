"""Method forms: functions as methods of expressions, ``m.with_params()``, analyses as
model methods, and the protocol every analysis result follows."""

import numpy as np
import pandas as pd
import pytest

import moniac as mn
from moniac.analysis.protocol import AnalysisResult, Summary


def shop(expected_of):
    """A small stock management model whose expected demand is ``expected_of(demand)``."""
    m = mn.Model("shop", stop=30, dt=0.25)
    demand = m.aux("demand", 100 + mn.step(20, 5))
    expected = m.aux("expected_demand", expected_of(demand))
    inventory = m.stock("inventory", 400)
    m.flow("arrivals", expected, target=inventory)
    m.flow("sales", demand, source=inventory)
    return m


def tank():
    m = mn.Model("tank", stop=20, dt=0.25)
    level = m.stock("level", 10, unit="litre")
    inflow_rate = m.const("inflow_rate", 2, unit="litre/minute")
    drain_time = m.const("drain_time", 5, unit="minute")
    m.flow("inflow", inflow_rate, target=level, unit="litre/minute")
    m.flow("outflow", level / drain_time, source=level, unit="litre/minute")
    return m


# --- methods on expressions -------------------------------------------------


def test_method_and_function_give_the_same_generated_code():
    by_method = shop(lambda demand: demand.smooth(4))
    by_function = shop(lambda demand: mn.smooth(demand, 4))
    assert by_method.source() == by_function.source()
    assert by_method["expected_demand"].equation == "SMOOTH(demand, 4)"
    pd.testing.assert_frame_equal(by_method.run(), by_function.run())


@pytest.mark.parametrize(
    ("method", "function"),
    [
        (lambda x, y: x.smooth(4), lambda x, y: mn.smooth(x, 4)),
        (lambda x, y: x.smooth(y, order=3), lambda x, y: mn.smooth(x, y, order=3)),
        (lambda x, y: x.smooth(4, initial=y), lambda x, y: mn.smooth(x, 4, initial=y)),
        (lambda x, y: x.smooth(4, order=5), lambda x, y: mn.smooth(x, 4, order=5)),
        (lambda x, y: x.delay(3), lambda x, y: mn.delay(x, 3)),
        (
            lambda x, y: x.delay(3, order=3, initial=y),
            lambda x, y: mn.delay(x, 3, order=3, initial=y),
        ),
        (lambda x, y: x.delay_fixed(2, y), lambda x, y: mn.delay_fixed(x, 2, y)),
        (lambda x, y: x.trend(5), lambda x, y: mn.trend(x, 5)),
        (lambda x, y: x.trend(5, initial=0.1), lambda x, y: mn.trend(x, 5, 0.1)),
        (lambda x, y: x.forecast(5, 10), lambda x, y: mn.forecast(x, 5, 10)),
        (lambda x, y: x.initial(), lambda x, y: mn.initial(x)),
        (lambda x, y: x.npv(0.05), lambda x, y: mn.npv(x, 0.05)),
        (lambda x, y: x.npv(0.05, initial=1, factor=2), lambda x, y: mn.npv(x, 0.05, 1, 2)),
        (lambda x, y: x.sample_if(y > 1, 0), lambda x, y: mn.sample_if_true(y > 1, x, 0)),
        (lambda x, y: x.clip(0, 1), lambda x, y: mn.clip(x, 0, 1)),
        (lambda x, y: (x - y).smooth(2), lambda x, y: mn.smooth(x - y, 2)),
    ],
)
def test_every_method_builds_the_function_form(method, function):
    m = mn.Model()
    x = m.aux("x", 1)
    y = m.const("y", 2)
    assert str(method(x, y)) == str(function(x, y))
    assert isinstance(method(x, y), mn.Expr)


def test_methods_chain():
    m = mn.Model()
    price = m.aux("price", 10)
    desired = m.const("desired", 5)
    inventory = m.stock("inventory", 3)
    assert str(price.smooth(2).trend(5)) == "TREND(SMOOTH(price, 2), 5, 0)"
    assert str(price.smooth(2).trend(5)) == str(mn.trend(mn.smooth(price, 2), 5))
    assert str((desired - inventory).clip(0)) == "MAX(desired - inventory, 0)"
    assert str(price.delay(3, order=3).initial()) == "INITIAL(DELAY3(price, 3))"


def test_clip_takes_one_or_both_limits_as_in_numpy():
    m = mn.Model()
    x = m.aux("x", 1)
    assert str(x.clip(0)) == str(mn.maximum(x, 0)) == str(mn.clip(x, 0))
    assert str(x.clip(upper=4)) == str(mn.minimum(x, 4)) == str(mn.clip(x, None, 4))
    assert str(x.clip(0, 4)) == "MIN(MAX(x, 0), 4)"
    with pytest.raises(TypeError, match="lower limit"):
        x.clip()
    with pytest.raises(TypeError, match="lower limit"):
        mn.clip(3.0)
    # with numbers it computes, as numpy.clip does
    assert mn.clip(5.0, 0, 3) == 3
    np.testing.assert_array_equal(mn.clip(np.array([-1.0, 5.0]), 0), [0.0, 5.0])
    np.testing.assert_array_equal(mn.clip(np.array([-1.0, 5.0]), None, 2), [-1.0, 2.0])


def test_clip_message_in_korean():
    mn.set_lang("ko")
    with pytest.raises(TypeError, match="하한과 상한"):
        mn.Model().aux("x", 1).clip()


# --- with_params ------------------------------------------------------------


def test_with_params_returns_a_changed_copy():
    m = tank()
    text = m.to_markdown()
    faster = m.with_params(drain_time=2)
    assert faster is not m
    assert faster.name == m.name
    assert faster.params["drain_time"] == 2
    assert m.params["drain_time"] == 5
    assert m.to_markdown() == text
    assert faster.run()["level"].iloc[-1] < m.run()["level"].iloc[-1]


def test_with_params_takes_a_mapping_variables_and_expressions():
    m = tank()
    drain_time, inflow_rate = m["drain_time"], m["inflow_rate"]
    other = m.with_params({drain_time: 4}, inflow_rate=3)
    assert other.params == {"inflow_rate": 3.0, "drain_time": 4.0}
    computed = m.with_params({inflow_rate: drain_time * 2})
    assert computed["inflow_rate"].equation == "drain_time * 2"
    assert m["inflow_rate"].equation == "2.0"
    # the same values as set() on a copy
    assert other.to_markdown() == m.copy().set({drain_time: 4}, inflow_rate=3).to_markdown()


def test_with_params_rejects_unknown_names_and_leaves_the_model():
    m = tank()
    text = m.to_markdown()
    with pytest.raises(mn.ModelError):
        m.with_params(level=3)
    assert m.to_markdown() == text


def test_with_params_puts_calibration_estimates_into_a_model():
    m = tank()
    data = m.with_params(drain_time=4).run()[["level"]].iloc[::8]
    fit = m.calibrate(data, {"drain_time": (1, 10)})
    fitted = m.with_params(fit.params)
    assert fitted.params["drain_time"] == pytest.approx(4, rel=1e-6)
    assert fitted.to_markdown() == fit.model.to_markdown()
    assert m.params["drain_time"] == 5


# --- analyses as model methods ----------------------------------------------


def test_model_methods_call_the_analysis_functions():
    m = tank()
    data = m.with_params(drain_time=4).run()[["level"]].iloc[::8]
    by_method = m.calibrate(data, {"drain_time": (1, 10)}, method="nelder-mead")
    by_function = mn.calibrate(m, data, {"drain_time": (1, 10)}, method="nelder-mead")
    assert by_method.method == "nelder-mead"
    assert by_method.params == by_function.params

    best = m.optimize("final:level", {"inflow_rate": (0, 5)}, maximize=True, maxiter=5)
    same = mn.optimize(m, "final:level", {"inflow_rate": (0, 5)}, maximize=True, maxiter=5)
    assert best.params == same.params
    assert best.params["inflow_rate"] > 4

    back = m.backcast({"level": 15}, {"inflow_rate": (0, 5)})
    assert back.controls == mn.backcast(m, {"level": 15}, {"inflow_rate": (0, 5)}).controls
    assert back.achieved["gap"].abs().max() < 1e-6


def _analyses(m):
    data = m.with_params(drain_time=4).run()[["level"]].iloc[::8]
    return {
        "calibrate": lambda: m.calibrate(data, {"drain_time": (1, 10)}),
        "optimize": lambda: m.optimize("final:level", {"inflow_rate": (0, 5)}, maxiter=5),
        "backcast": lambda: m.backcast({"level": [(10, 12), (20, 15)]}, {"inflow_rate": (0, 5)}),
        "backcast_knots": lambda: m.backcast(
            {"level": 15}, {"inflow_rate": (0, 5)}, knots=[0, 10, 20]
        ),
        "monte_carlo": lambda: m.monte_carlo({"drain_time": ("uniform", 2, 8)}, n=20),
        "sweep": lambda: m.sweep("drain_time", [2, 4, 8]),
        "equilibrium": lambda: m.equilibrium(params={"inflow_rate": 3}),
        "loops": lambda: m.loops(),
        "dt_test": lambda: mn.dt_test(m, params={"drain_time": 3}),
        "extreme_conditions": lambda: mn.extreme_conditions(m),
    }


ANALYSES = [
    "calibrate",
    "optimize",
    "backcast",
    "backcast_knots",
    "monte_carlo",
    "sweep",
    "equilibrium",
    "loops",
    "dt_test",
    "extreme_conditions",
]


def test_every_analysis_is_checked():
    assert list(_analyses(tank())) == ANALYSES


@pytest.mark.parametrize("name", ANALYSES)
def test_analyses_never_change_the_model(name):
    m = tank()
    text, params = m.to_markdown(), dict(m.params)
    _analyses(m)[name]()
    assert m.to_markdown() == text
    assert m.params == params


# --- one protocol for analysis results --------------------------------------


@pytest.fixture(scope="module")
def results():
    m = tank()
    data = m.with_params(drain_time=4).run()[["level"]].iloc[::8]
    return m, {
        "calibrate": m.calibrate(data, {"drain_time": (1, 10)}),
        "optimize": m.optimize("final:level", {"inflow_rate": (0, 5)}, maximize=True, maxiter=5),
        "backcast": m.backcast({"level": 15}, {"inflow_rate": (0, 5)}),
        "equilibrium": m.equilibrium(),
    }


@pytest.mark.parametrize("name", ["calibrate", "optimize", "backcast", "equilibrium"])
def test_every_result_follows_the_protocol(results, name):
    m, found = results
    result = found[name]
    assert isinstance(result, AnalysisResult)
    summary = result.summary()
    assert isinstance(summary, Summary)
    assert summary.title and summary.tables
    assert summary.title in summary._repr_html_() and "<table" in summary._repr_html_()
    assert repr(summary).startswith(summary.title)
    assert result._repr_html_() == summary._repr_html_()
    frame = result.to_frame()
    assert isinstance(frame, pd.DataFrame)
    assert frame.index.name == "name" and frame.columns[0] == "value"
    pd.testing.assert_frame_equal(summary["values"], frame)
    assert result.plot() is not None
    if name == "calibrate":
        assert result.model is not m  # the fitted copy, as in 0.1
    else:
        assert result.model is m


def test_result_tables_and_aliases(results):
    _, found = results
    fit, best, back, eq = (found[k] for k in ("calibrate", "optimize", "backcast", "equilibrium"))
    # the same thing has the same name in every result
    assert fit.run is fit.simulated
    assert back.params is back.controls
    assert fit.to_frame().loc["drain_time", "value"] == pytest.approx(fit.params["drain_time"])
    assert list(fit.to_frame().columns) == ["value", "lower", "upper"]
    assert tuple(fit.to_frame().loc["drain_time", ["lower", "upper"]]) == (1.0, 10.0)
    assert tuple(best.to_frame().loc["inflow_rate", ["lower", "upper"]]) == (0.0, 5.0)
    assert tuple(back.to_frame().loc["inflow_rate", ["lower", "upper"]]) == (0.0, 5.0)
    assert eq.to_frame().loc["level", "value"] == pytest.approx(10)
    assert list(fit.summary().tables) == ["values", "fit"]
    assert list(back.summary().tables) == ["values", "targets"]
    assert list(eq.summary().tables) == ["values", "eigenvalues"]
    assert eq.summary()["eigenvalues"]["real"].iloc[0] == pytest.approx(-0.2)
    assert best.objective == "final:level"
    assert "final:level" in best.summary().title
    assert "converged" in fit.summary().title


def test_result_plots_show_what_the_result_is_about(results):
    _, found = results
    ax = found["optimize"].plot()
    assert [line.get_label() for line in ax.get_lines()] == ["level"]
    ax = found["equilibrium"].plot()
    xs, ys = ax.get_lines()[-1].get_data()
    assert xs[0] == pytest.approx(-0.2) and ys[0] == pytest.approx(0)
    assert ax.get_title(loc="left") == found["equilibrium"].stability


def test_backcast_with_knots_gives_the_knot_table():
    m = tank()
    back = m.backcast({"level": 15}, {"inflow_rate": (0, 5)}, knots=[0, 10, 20])
    frame = back.to_frame()
    assert list(frame.index) == [0.0, 10.0, 20.0] and list(frame.columns) == ["inflow_rate"]
    assert frame is not back.controls
    assert isinstance(back.summary(), Summary)


def test_optimize_with_a_function_objective():
    m = tank()

    def final_level(df):
        return float(df["level"].iloc[-1])

    best = m.optimize(final_level, {"inflow_rate": (0, 5)}, method="Nelder-Mead")
    assert best.objective == "final_level"
    assert "final_level" in best.summary().title
    ax = best.plot()  # no variable named: the stocks
    assert [line.get_label() for line in ax.get_lines()] == ["level"]
    assert mn.optimize(m, ("final", "level"), {"inflow_rate": (0, 5)}, maxiter=2).objective == (
        "final:level"
    )


def test_summaries_in_korean(results):
    _, found = results
    mn.set_lang("ko")
    assert found["calibrate"].summary().title.startswith("보정(")
    assert found["optimize"].summary().title.startswith("최적화(")
    assert found["backcast"].summary().title.startswith("백캐스팅:")
    assert found["equilibrium"].summary().title.startswith("균형점")
    ax = found["equilibrium"].plot()
    assert ax.get_xlabel() == "실수부"


def test_summary_without_eigenvalues():
    m = mn.Model("empty", stop=1)
    m.aux("x", 1)
    eq = m.equilibrium()
    assert eq.to_frame().empty
    assert eq.summary()["eigenvalues"].empty
    assert eq.plot() is not None
