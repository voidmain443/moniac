"""Sliders for thought experiments (Model.explore)."""

import pytest

import moniac as mn
from moniac.viz.explore import slider_range

DEBT = """
stock debt = 100 [USD]
flow borrowing: -> debt = new_loans [USD/year]
flow interest: -> debt = debt * interest_rate [USD/year]
flow repayment: debt -> = debt / maturity [USD/year]
const new_loans = 20 [USD/year]
const interest_rate = 0.05 [1/year]
const maturity = 10 [year]
@sim stop=50 dt=0.25 time_unit=year
"""


@pytest.fixture
def debt():
    return mn.parse(DEBT)


def test_slider_range_rules():
    assert slider_range(0.05, "1/year") == (0.004, 0.15, 0.002)
    assert slider_range(10, "year") == (1.0, 30.0, 0.5)
    # a share stops at 1, and experiment values widen the range
    assert slider_range(0.2, "1") == (0.02, 0.6, 0.01)
    assert slider_range(0.75, "1")[1] == 1.0
    assert slider_range(0, None, also=[3])[:2] == (0.0, 3.0)


def test_sliders_for_every_constant_and_rerun_matches_run(debt):
    ex = debt.explore()
    assert list(ex.ranges) == ["new_loans", "interest_rate", "maturity"]
    assert ex.watch == ["debt"]
    ex.set(interest_rate=0.12)
    expected = debt.run({"interest_rate": 0.12})["debt"].iloc[-1]
    assert ex.result["debt"].iloc[-1] == pytest.approx(expected)
    lines = ex.figure.axes[0].lines
    assert len(lines) == 2  # default run in grey, current run in colour
    assert lines[0].get_ydata()[-1] == pytest.approx(ex.baseline["debt"].iloc[-1])


def test_reset_and_bad_names(debt):
    ex = debt.explore(["interest_rate"], watch=["debt", "interest"])
    assert len([a for a in ex.figure.axes if a.get_visible()]) == 2
    ex.set(interest_rate=0.09).reset()
    assert ex.values == ex.defaults
    with pytest.raises(mn.ModelError):
        debt.explore(["debt"])
    with pytest.raises(mn.ModelError):
        debt.explore(watch=["nothing"])
    with pytest.raises(mn.ModelError):
        ex.set(debt=5)


def test_thought_experiments_set_sliders_and_watch():
    solow = mn.load("solow_growth")
    ex = solow.explore()
    ex.experiment("golden_rule")
    assert ex.values["saving_rate"] == 0.3
    assert ex.watch == ["consumption", "output_growth"]
    assert ex.question
    with pytest.raises(mn.ModelError):
        ex.experiment("no_such_experiment")
    ex.experiment(None)
    assert ex.experiment_id is None and ex.values == ex.defaults


def test_constants_used_by_experiments_always_get_a_slider():
    model = mn.load("commodity_cycle")
    assert len(model.constants) > 12
    ex = model.explore()
    assert len(ex.ranges) == 12
    assert "supply_line_weight" in ex.ranges
    assert ex.ranges["supply_line_weight"][0] == 0.0  # the experiment sets it to 0


def test_an_experiment_with_a_table_makes_no_slider_of_it():
    from moniac.viz.studio import Studio

    m = mn.parse(
        "---\nexperiments:\n  - {id: e, params: {rate: 9, table: [[0, 0], [1, 3]]},"
        " baseline: {table: [[0, 2]]}}\n---\n"
        "stock water = 10\nconst rate = 5\nlookup table = (0, 0), (1, 1)\n"
        "flow drain: water -> = water / rate * table(water / 10)\n@sim stop=4\n"
    )
    ex = m.explore()
    assert list(ex.ranges) == ["rate"] and ex.ranges["rate"][1] >= 9
    ex.experiment("e")  # the run has the table of the experiment
    assert ex.result.equals(m.run({"rate": 9, "table": [(0, 0), (1, 3)]}))
    assert ex.experiment(None).result.equals(m.run())
    state = Studio(m).state()
    assert list(state["constants"]) == ["rate"] and state["constants"]["rate"]["max"] >= 9
    assert state["experiments"][0]["params"] == {"rate": 9.0}


def test_widget_sliders_and_menu_drive_the_runs():
    pytest.importorskip("ipywidgets")
    ex = mn.load("solow_growth").explore(["saving_rate", "depreciation"])
    box = ex.widget
    assert [type(c).__name__ for c in box.children] == ["HBox", "HTML", "GridBox", "Output"]
    ex._sliders["saving_rate"].value = 0.3
    assert ex.values["saving_rate"] == 0.3
    ex._menu.value = "over_saving"
    assert ex._sliders["saving_rate"].value == 0.5
    ex._menu.value = None
    assert ex._sliders["saving_rate"].value == pytest.approx(ex.defaults["saving_rate"])


def test_korean_labels_and_keyword_names():
    mn.set_lang("ko")
    try:
        m = mn.parse(
            "저량 부채 = 100 [만원]\n"
            "유량 이자: -> 부채 = 부채 * 금리 [만원/년]\n"
            "상수 금리 = 0.05 [1/년]\n"
            "@sim stop=10 time_unit=년\n"
        )
        ex = m.explore()
        ex.set(금리=0.1)
        legend = [t.get_text() for t in ex.figure.axes[0].get_legend().get_texts()]
        assert legend == ["기본값", "현재 값"]
    finally:
        mn.set_lang("en")
