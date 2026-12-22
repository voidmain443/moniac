"""Library models: each one runs cleanly, and the paper replications hold."""

import math
import warnings

import numpy as np
import pytest

import moniac as mn
from moniac import library

NAMES = library.names()


def test_catalog_lists_every_model():
    cat = library.catalog()
    assert set(cat.index) == set(NAMES)
    assert len(NAMES) >= 11
    assert (cat["reference"] != "").all()


def test_model_files_are_read_as_package_resources():
    name = NAMES[0]
    assert library.read(name) == library.path(name).read_text(encoding="utf-8")
    assert library.path(name).parent == library.MODELS_DIR
    assert mn.load(name).path == library.path(name).resolve()
    with pytest.raises(KeyError, match="Did you mean"):
        library.path(name[:-1] + "x")


@pytest.mark.parametrize("name", NAMES)
def test_model_runs_without_warnings_and_units_check(name):
    m = mn.load(name)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        df = m.run()
    assert np.isfinite(df.to_numpy()).all()
    assert m.check() == []
    for lang in ("ko", "en"):
        assert m.meta["title"][lang] and m.meta["description"][lang]
        assert all(m.label(n, lang) != n for n in m.stocks), f"missing {lang} labels"


@pytest.mark.parametrize("name", NAMES)
def test_thought_experiments_run(name):
    m = mn.load(name)
    assert m.experiments, "every library model ships at least one thought experiment"
    for spec in m.experiments:
        res = m.experiment(spec["id"])
        assert res.question
        table = res.table()
        assert list(table.index) == ["baseline", spec["id"]]
        # a watched variable with dimensions gives a column for each element
        assert {str(c).split("[")[0] for c in table.columns} == set(spec["watch"])


def test_population_is_exponential():
    df = mn.load("population").run()
    assert df["population"].iloc[-1] == pytest.approx(1000 * math.e, rel=1e-8)


def test_bass_matches_closed_form():
    df = mn.load("bass_diffusion").run()
    p, q, m = 0.03, 0.38, 1e6
    t = df.index.to_numpy()
    expected = m * (1 - np.exp(-(p + q) * t)) / (1 + q / p * np.exp(-(p + q) * t))
    assert np.max(np.abs(df["adopters"].to_numpy() - expected)) < 1.0
    peak = t[np.argmax(df["adoption"].to_numpy())]
    assert peak == pytest.approx(math.log(q / p) / (p + q), abs=0.07)


def test_solow_steady_state_and_golden_rule():
    m = mn.load("solow_growth")
    eq = m.equilibrium()
    k_star = (0.2 / 0.06) ** (1 / 0.7)
    assert eq.stocks["k"] == pytest.approx(k_star, rel=1e-6)
    assert eq.eigenvalues.real.max() < 0
    opt = mn.optimize(
        m,
        "final:consumption",
        {"saving_rate": (0.05, 0.9)},
        maximize=True,
        run_kwargs={"stop": 400},
    )
    assert opt.params["saving_rate"] == pytest.approx(0.3, abs=0.01)


def test_goodwin_conserves_its_first_integral_and_cycles():
    m = mn.load("goodwin_cycle")
    df = m.run()
    nu, a_, b_, d_, g_, rho = 3, 0.02, 0.01, 0.03, 0.4, 0.5
    a, c = 1 / nu - a_ - b_ - d_, g_ + a_
    w, lam = df["wage_share"].to_numpy(), df["employment_rate"].to_numpy()
    h = w / nu - a * np.log(w) + rho * lam - c * np.log(lam)
    assert np.ptp(h) < 1e-9
    eq = m.equilibrium()
    assert eq.stocks["employment_rate"] == pytest.approx(0.84)
    assert eq.stocks["wage_share"] == pytest.approx(0.82)
    assert eq.period == pytest.approx(2 * math.pi / math.sqrt(0.82 * 0.5 * 0.84 / 3), rel=1e-3)
    assert "center" in eq.stability


def test_keen_good_and_bad_equilibria():
    """Grasselli & Costa Lima (2012): (0.75, 0.75, 0.1) converges, (0.75, 0.70, 0.1) explodes."""
    m = mn.load("keen_minsky")
    good = m.run()
    assert good["wage_share"].iloc[-1] == pytest.approx(0.8361, abs=2e-3)
    assert good["employment_rate"].iloc[-1] == pytest.approx(0.9686, abs=2e-3)
    assert good["debt_ratio"].iloc[-1] == pytest.approx(0.0702, abs=5e-3)
    bad = m.run({"initial_employment": 0.70})
    assert bad["debt_ratio"].iloc[-1] > 1e3
    assert bad["employment_rate"].iloc[-1] < 1e-3
    eq = m.equilibrium(guess={"wage_share": 0.83, "employment_rate": 0.97, "debt_ratio": 0.07})
    assert eq.stocks.round(3).to_dict() == {
        "wage_share": 0.836,
        "employment_rate": 0.969,
        "debt_ratio": 0.07,
    }


def test_sim_reproduces_godley_lavoie():
    df = mn.load("godley_lavoie_sim").run()
    assert df["income"].iloc[0] == pytest.approx(20 / 0.52)
    assert df["income"].iloc[-1] == pytest.approx(100, abs=0.01)
    np.testing.assert_allclose(df["household_money"], df["money_supply"], atol=1e-9)
    fiscal = mn.load("godley_lavoie_sim").run({"spending_change": 5}, stop=120)
    assert fiscal["income"].iloc[-1] == pytest.approx(125, abs=0.01)


def test_stock_management_supply_line_weight():
    m = mn.load("stock_management")
    human = m.run()
    rational = m.run({"supply_line_weight": 1})
    assert human["net_inventory"].max() > 20
    assert rational["net_inventory"].max() == pytest.approx(12, abs=0.01)
    assert rational["total_cost"].iloc[-1] < human["total_cost"].iloc[-1]


def test_commodity_cycle_grows_when_pipeline_is_ignored():
    m = mn.load("commodity_cycle")
    full = m.run()
    blind = m.run({"supply_line_weight": 0})
    assert full["price"].iloc[-1] == pytest.approx(1, abs=0.02)
    assert blind["price"].min() < full["price"].min() - 0.2
    assert blind["capacity"].max() > full["capacity"].max() + 20


def test_retirement_sequence_of_returns():
    m = mn.load("retirement_wealth")
    early = m.run({"crash_age": 45})["wealth"]
    late = m.run({"crash_age": 61})["wealth"]
    none = m.run({"crash_age": 500})["wealth"]
    assert early.iloc[-1] > none.iloc[-1] > late.iloc[-1]
    assert late[late <= 1].index[0] == 89
    assert m.run({"crash_age": 61, "annual_spending": 6000})["wealth"].iloc[-1] > 0


def test_reflexivity_threshold():
    m = mn.load("market_reflexivity")
    calm = m.run()
    wild = m.run({"trend_weight": 1.6})
    value = calm["fundamental_value"]
    assert calm["price"].iloc[-1] == pytest.approx(value.iloc[-1], rel=0.05)
    ratio = wild["price"] / wild["fundamental_value"]
    assert ratio.max() > 2 and ratio.iloc[len(ratio) // 2 :].min() < 0.8


def test_library_text_round_trips():
    for name in NAMES:
        m = mn.load(name)
        again = mn.parse(m.to_markdown())
        assert set(again.elements) == set(m.elements)


def test_regional_migration_settles_at_the_square_root_shares():
    m = mn.load("regional_migration")
    assert m.dims["region"].elements == ("capital", "provinces")
    df = m.run()
    # births equal deaths and migration only moves people: the total stays
    assert df["total_population"].to_numpy() == pytest.approx(50, rel=1e-12)
    # population in proportion to sqrt(amenity * capacity)
    want = math.sqrt(1.5) / (math.sqrt(1.5) + 1)
    assert df["population_share[capital]"].iloc[-1] == pytest.approx(want, abs=1e-4)
    eq = m.equilibrium()  # any total is at rest (births equal deaths); the shares are fixed
    assert eq.values["population_share[capital]"] == pytest.approx(want, rel=1e-8)
    # mobility changes the speed, not the destination
    fast = m.run(params={"mobility": 0.1})
    assert fast["population_share[capital]"].iloc[80] > df["population_share[capital]"].iloc[80]
    assert fast["population_share[capital]"].iloc[-1] == pytest.approx(want, abs=1e-6)
    # equal amenity and capacity: half each
    even = m.run(params={"amenity": 1})
    assert even["population_share[capital]"].iloc[-1] == pytest.approx(0.5, abs=1e-3)
    # the same model with each region written out gives the same numbers
    copies = mn.parse(
        """
        stock pc = 20
        stock pp = 30
        flow oc: pc -> = pc * 0.05
        flow op: pp -> = pp * 0.05
        flow ic: -> pc = (oc + op) * ac / (ac + ap)
        flow ip: -> pp = (oc + op) * ap / (ac + ap)
        aux ac = 1.5 * 30 / pc
        aux ap = 1 * 30 / pp
        @sim start=0 stop=100 dt=0.25 method=rk4
        """
    ).run()
    assert df["population[capital]"].to_numpy() == pytest.approx(copies["pc"].to_numpy(), rel=1e-12)
