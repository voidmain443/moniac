"""The structure catalog (moniac.patterns): every structure against a closed form or a
published result, its units, its names and the beer game of the design document."""

from __future__ import annotations

import dataclasses
import math

import numpy as np
import pandas as pd
import pytest

import moniac as mn
from moniac import patterns as pt

YEAR = {"time_unit": "year", "method": "rk4"}


def model(stop=40, dt=0.125, **options) -> mn.Model:
    return mn.Model("test", stop=stop, dt=dt, **{**YEAR, **options})


def close(series: pd.Series, expected, rel=1e-6, abs_=1e-9) -> None:
    assert np.allclose(series.to_numpy(), np.asarray(expected), rtol=rel, atol=abs_), (
        float(np.max(np.abs(series.to_numpy() - np.asarray(expected)))),
        series.name,
    )


# --------------------------------------------------------------------------
# one model for each structure, with a unit on everything around it
# --------------------------------------------------------------------------
def _rate(m, unit="units/year"):
    return m.aux("driver", 10 + mn.step(5, 5), unit=unit)


def _coflow(m):
    staff = m.stock("staff", 100, unit="people")
    hiring = m.flow("hiring", 10, target=staff, unit="people/year")
    tenure = m.const("tenure", 10, unit="year")
    leaving = m.flow("leaving", staff / tenure, source=staff, unit="people/year")
    return pt.coflow(m, "s", quantity=staff, inflow=hiring, outflow=leaving, inflow_attribute=1)


EXAMPLES = {
    "exponential_growth": lambda m: pt.exponential_growth(m, "s"),
    "exponential_decay": lambda m: pt.exponential_decay(m, "s"),
    "goal_seeking": lambda m: pt.goal_seeking(m, "s", goal=20),
    "logistic_growth": lambda m: pt.logistic_growth(m, "s"),
    "overshoot_and_collapse": lambda m: pt.overshoot_and_collapse(m, "s"),
    "material_delay": lambda m: pt.material_delay(m, "s", inflow=_rate(m)),
    "information_delay": lambda m: pt.information_delay(m, "s", actual=_rate(m, "units"), order=3),
    "adaptive_expectations": lambda m: pt.adaptive_expectations(m, "s", actual=_rate(m, "units")),
    "trend_extrapolation": lambda m: pt.trend_extrapolation(m, "s", actual=_rate(m, "units")),
    "aging_chain": lambda m: pt.aging_chain(
        m, "s", inflow=_rate(m, "people/year"), loss_rate=(0, 0.002, 0.05)
    ),
    "coflow": _coflow,
    "stock_management": lambda m: pt.stock_management(m, "s", demand=_rate(m, "cases/year")),
    "capacity_expansion": lambda m: pt.capacity_expansion(m, "s", demand=_rate(m)),
    "bass_diffusion": lambda m: pt.bass_diffusion(m, "s"),
    "sir": lambda m: pt.sir(m, "s"),
    "learning_curve": lambda m: pt.learning_curve(m, "s", production=_rate(m)),
    "market_share": lambda m: pt.market_share(
        m, "s", attractiveness=_rate(m, "1"), competitor_attractiveness=30
    ),
    "capital_accumulation": lambda m: pt.capital_accumulation(m, "s"),
    "debt_dynamics": lambda m: pt.debt_dynamics(m, "s", income=_rate(m, "USD/year")),
}


def test_the_catalog_lists_every_structure():
    assert pt.names() == list(EXAMPLES)
    table = pt.catalog()
    assert list(table.index) == pt.names()
    assert list(table.columns) == ["title", "group", "inputs", "outputs", "reference"]
    assert table.loc["stock_management", "inputs"] == "demand"
    assert table.loc["stock_management", "outputs"] == "orders, inventory"
    assert pt.catalog("ko").loc["goal_seeking", "title"] == "목표 추구"
    assert pt.catalog("ko").loc["goal_seeking", "group"] == "성장과 조정"
    assert mn.patterns is pt and "patterns" in dir(mn)
    for name in pt.names():
        assert callable(getattr(pt, name)) and getattr(pt, name).__doc__


@pytest.mark.parametrize("name", list(EXAMPLES))
def test_a_structure_is_a_module_with_units_and_labels(name, tmp_path):
    m = model()
    module = EXAMPLES[name](m)
    cls = pt.STRUCTURES[name]
    assert isinstance(module, cls) and isinstance(module, mn.Module)
    assert m.check() == []
    assert module.members and all(m.elements[n].unit for n in module.members)
    assert module.inputs == cls.inputs and module.outputs == cls.outputs
    assert module.record.doc
    for port in (*module.inputs, *module.outputs):
        assert getattr(module, port) == f"s.{port}"
    for member in module.members:  # a Korean label, under the module's name
        label = m.label(member, "ko")
        cohort = name == "aging_chain" and m.elements[member].kind == "stock"
        assert label.startswith("s.") and (label != member or cohort), member
        assert m.label(member, "en") == member
    # a full citation for every source, with the year
    assert cls.references and all(
        "(" in r and r.endswith((".", ")")) or "doi" in r for r in cls.references
    )
    # the file that moniac writes reads back to the same model
    table = m.run()
    assert np.isfinite(table.to_numpy()).all()
    m.save(tmp_path / "model.md")
    again = mn.load(tmp_path / "model.md")
    assert list(again.modules) == ["s"]
    assert again.check() == []
    assert np.array_equal(again.run().to_numpy(), table.to_numpy())
    # and so does its XMILE document, with the structure as a module; XMILE has no labels
    back = mn.read_xmile(m.to_xmile(), strict=True)
    unlabelled = [dataclasses.replace(e, label=None) for e in m.to_ir().elements]
    assert list(back.to_ir().elements) == unlabelled
    assert back.to_ir().modules == m.to_ir().modules
    assert np.array_equal(back.run().to_numpy(), table.to_numpy())


# --------------------------------------------------------------------------
# the beer game of section 5.3 of the design
# --------------------------------------------------------------------------
STAGES = ["retailer", "wholesaler", "distributor", "factory"]

# One stage written by hand, without a module: the names carry the stage in front.
FLAT_STAGE = """
aux {p}_demand = {demand} [cases/week]
const {p}_delay = 2 [week]
const {p}_adjustment_time = 4 [week]
const {p}_desired_inventory = 12 [cases]
const {p}_expectation_time = 2 [week]
const {p}_supply_line_weight = 1 [1]
const {p}_shipment_time = 1 [week]
aux {p}_expected_demand = SMOOTH({p}_demand, {p}_expectation_time) [cases/week]
aux {p}_desired_supply_line = {p}_expected_demand * {p}_delay [cases]
stock {p}_inventory = {p}_desired_inventory [cases]
stock {p}_supply_line = {p}_desired_supply_line [cases]
flow {p}_orders: -> {p}_supply_line = MAX(0, {p}_expected_demand + ({p}_desired_inventory - {p}_inventory) / {p}_adjustment_time + {p}_supply_line_weight * ({p}_desired_supply_line - {p}_supply_line) / {p}_adjustment_time) [cases/week]
flow {p}_acquisitions: {p}_supply_line -> {p}_inventory = {p}_supply_line / {p}_delay [cases/week]
flow {p}_shipments: {p}_inventory -> = MIN({p}_demand, {p}_inventory / {p}_shipment_time) [cases/week]
"""


def beer_game(**options) -> tuple[mn.Model, list]:
    """The code of section 5.3 of docs/blueprint/design-1.0.ko.md."""
    m = mn.Model("beer_game", stop=40, time_unit="week", **options)
    incoming = m.aux("customer_demand", 4 + mn.step(4, 5), unit="cases/week")
    stages = []
    for name in STAGES:
        stage = pt.stock_management(m, name, demand=incoming, delay=2, adjustment_time=4)
        stages.append(stage)
        incoming = stage.orders
    return m, stages


def hand_written(**options) -> mn.Model:
    settings = " ".join(f"{k}={v}" for k, v in {"stop": 40, "time_unit": "week", **options}.items())
    text = f"@sim {settings}\naux customer_demand = 4 + STEP(4, 5) [cases/week]\n"
    demand = "customer_demand"
    for name in STAGES:
        text += FLAT_STAGE.format(p=name, demand=demand)
        demand = f"{name}_orders"
    return mn.parse(text)


@pytest.mark.parametrize(
    "options",
    [{}, {"dt": 0.25}, {"dt": 0.25, "method": "rk4"}, {"dt": 0.5, "method": "rk2"}],
    ids=["as written", "euler", "rk4", "rk2"],
)
def test_the_beer_game_equals_a_hand_written_four_stage_model(options):
    m, stages = beer_game(**options)
    flat = hand_written(**options)
    a, b = m.run(), flat.run()
    assert [c.replace(".", "_") for c in a.columns] == list(b.columns)
    assert np.array_equal(a.to_numpy(), b.to_numpy())
    assert m.check() == [] and flat.check() == []
    assert [s.path for s in stages] == STAGES and list(m.modules) == STAGES
    assert stages[1].demand == "wholesaler.demand"
    assert m.elements["wholesaler.demand"].equation == "retailer.orders"


class T11Stage(mn.Module):
    """The stage that tests/spec/test_spec_modules.py writes by hand for the rules of
    modules (SEM-MOD-1), with its numbers in the equations."""

    inputs = ("demand",)
    outputs = ("orders", "inventory")

    def build(self, demand):
        inventory = self.stock("inventory", 12)
        supply = self.stock("supply_line", 8)
        expected = self.aux("expected", mn.smooth(demand, 2))
        orders = self.aux(
            "orders", mn.maximum(0, expected + (12 - inventory) / 4 + (expected * 2 - supply) / 4)
        )
        self.flow("arrivals", supply / 2, source=supply, target=inventory)
        self.flow("ordering", orders, target=supply)
        self.flow("shipments", mn.minimum(demand, inventory), source=inventory)


def test_the_beer_game_equals_the_chain_of_the_module_rules():
    m, stages = beer_game(dt=0.25)
    chain = mn.Model("chain", stop=40, dt=0.25, time_unit="week")
    demand = chain.aux("customer", 4 + mn.step(4, 5))
    for name in STAGES:
        demand = T11Stage(chain, name, demand=demand).orders
    a, b = m.run(), chain.run()
    for stage in stages:
        for ours, theirs in [
            ("inventory", "inventory"),
            ("supply_line", "supply_line"),
            ("orders", "orders"),
            ("expected_demand", "expected"),
            ("acquisitions", "arrivals"),
            ("shipments", "shipments"),
        ]:
            mine, other = a[f"{stage.path}.{ours}"], b[f"{stage.path}.{theirs}"]
            assert np.array_equal(mine.to_numpy(), other.to_numpy()), (stage.path, ours)
    # the bullwhip effect: every stage swings more than the one before it
    peaks = [a[s.orders].max() for s in stages]
    assert peaks == sorted(peaks) and peaks[-1] > 1.1 * peaks[0] > 8


def test_a_parameter_is_a_constant_that_a_run_overrides():
    m, stages = beer_game(dt=0.25)
    assert m.elements["retailer.delay"].kind == "const"
    assert m.params["factory.adjustment_time"] == 4
    slow = m.run({"retailer.delay": 6})
    assert slow["retailer.supply_line"].iloc[0] == 24  # the desired supply line, 4 * 6
    assert slow["retailer.inventory"].min() < m.run()["retailer.inventory"].min()


def test_a_parameter_given_as_an_expression_is_an_auxiliary():
    m = model()
    policy = m.aux("policy_rate", 0.02 + mn.step(0.03, 10), unit="1/year")
    g = pt.exponential_growth(m, "g", growth_rate=policy, initial="50 * 2")
    assert m.elements["g.growth_rate"].kind == "aux"
    assert m.elements["g.growth_rate"].equation == "policy_rate"
    assert m.elements["g.initial"].kind == "aux"
    table = m.run()
    assert table[g.quantity].iloc[0] == 100
    assert table["g.doubling_time"].iloc[0] == pytest.approx(math.log(2) / 0.02)
    assert table["g.doubling_time"].iloc[-1] == pytest.approx(math.log(2) / 0.05)
    assert m.check() == []


def test_a_structure_inside_a_module_and_two_of_a_kind():
    m = model()
    plant = mn.Module(m, "plant")
    line = pt.goal_seeking(plant, "line", goal=10, unit="cases")
    other = pt.goal_seeking(m, "line", goal=line.state, unit="cases")
    assert line.path == "plant.line" and line.state == "plant.line.state"
    assert list(plant.modules) == ["line"]
    table = m.run()
    assert table[line.state].iloc[-1] == pytest.approx(10, rel=1e-3)
    assert table[other.state].iloc[-1] < table[line.state].iloc[-1]
    assert m.check() == []


# --------------------------------------------------------------------------
# names and values that a structure refuses
# --------------------------------------------------------------------------
@pytest.mark.parametrize("name", ["a.b", "a__b", "1a", "class", "time", "a b", "a;b", ""])
def test_the_name_of_a_structure_is_the_name_of_a_module(name):
    with pytest.raises(mn.MoniacError):
        pt.exponential_growth(model(), name)


def test_a_name_that_is_taken_is_refused():
    m = model()
    pt.exponential_growth(m, "g")
    with pytest.raises(mn.ModelError, match="defined twice"):
        pt.exponential_decay(m, "g")
    m.const("x", 1)
    with pytest.raises(mn.ModelError):
        pt.exponential_decay(m, "x")


@pytest.mark.parametrize("cohort", ["a.b", "a__b", "1a", "__class__", "a b", "x; import os"])
def test_the_name_of_a_cohort_is_checked_as_a_member_is(cohort):
    m = model()
    with pytest.raises(mn.MoniacError):
        pt.aging_chain(m, "chain", inflow=1, cohorts=["young", cohort], residence_time=5)
    assert not any("import" in n for n in m.elements)


def test_cohorts_and_their_values_must_match():
    with pytest.raises(mn.ModelError, match="3 values for 2 cohorts"):
        pt.aging_chain(model(), "c", inflow=1, cohorts=["a", "b"], residence_time=[1, 2, 3])
    for cohorts in ((), "young", None, 3):
        with pytest.raises(mn.ModelError, match="names of its cohorts"):
            pt.aging_chain(model(), "c", inflow=1, cohorts=cohorts)
    for cohorts in (["a", "a"], ["a", "total"], ["inflow", "b"], ["a", "aging_a"], ["outflow"]):
        with pytest.raises(mn.ModelError, match="two members called"):  # a name used twice
            pt.aging_chain(model(), "c", inflow=1, cohorts=cohorts, residence_time=1)
    mn.set_lang("ko")
    with pytest.raises(mn.ModelError, match="코호트는 2개입니다"):
        pt.aging_chain(model(), "c", inflow=1, cohorts=["a", "b"], loss_rate=[1])


@pytest.mark.parametrize("order", [0, -1, 2.5, "3", True, None, 101, 10**9, math.inf, math.nan])
def test_the_order_of_a_delay_is_a_small_whole_number(order):
    for add, port in ((pt.material_delay, "inflow"), (pt.information_delay, "actual")):
        with pytest.raises(mn.ModelError, match="whole number from 1 to 100"):
            add(model(), "d", order=order, **{port: 1})


def test_a_parameter_is_a_number_or_an_expression():
    with pytest.raises(mn.ModelError, match="'growth_rate' of the structure 'g'"):
        pt.exponential_growth(model(), "g", growth_rate=True)
    with pytest.raises(mn.ModelError):
        pt.exponential_growth(model(), "g", growth_rate=math.nan)
    with pytest.raises(mn.MoniacError):  # text is an equation, read by the whitelist
        pt.exponential_growth(model(), "g", growth_rate="__import__('os').getcwd()")
    with pytest.raises(mn.MoniacError):
        pt.goal_seeking(model(), "g", goal="open('x')").model.run()
    with pytest.raises(mn.ModelError, match="needs a value for its input 'goal'"):
        pt.GoalSeeking(model(), "g")
    with pytest.raises(TypeError):
        pt.goal_seeking(model(), "g", goal=1, colour="red")
    mn.set_lang("ko")
    with pytest.raises(mn.ModelError, match="수나 모형의 식을 주어야 합니다"):
        pt.exponential_growth(model(), "g", growth_rate=False)
    with pytest.raises(mn.ModelError, match="1부터 100까지의 정수를 주어야 합니다"):
        pt.material_delay(model(), "d", inflow=1, order=0)


# --------------------------------------------------------------------------
# growth and adjustment: closed forms
# --------------------------------------------------------------------------
def test_exponential_growth_and_decay_follow_the_exponential():
    # dx/dt = r x has the solution x0 exp(r t); the doubling time is ln 2 / r
    m = model()
    g = pt.exponential_growth(m, "g", initial=100, growth_rate=0.05)
    d = pt.exponential_decay(m, "d", initial=80, time_constant=8)
    table = m.run()
    t = table.index.to_numpy()
    close(table[g.quantity], 100 * np.exp(0.05 * t))
    close(table[g.growth], 5 * np.exp(0.05 * t))
    close(table[d.quantity], 80 * np.exp(-t / 8))
    assert table["g.doubling_time"].iloc[0] == pytest.approx(math.log(2) / 0.05)
    assert table["d.half_life"].iloc[0] == pytest.approx(8 * math.log(2))
    doubled = table[g.quantity][table[g.quantity] >= 200].index[0]
    assert doubled == pytest.approx(math.log(2) / 0.05, abs=m.dt)
    halved = table[d.quantity][table[d.quantity] <= 40].index[0]
    assert halved == pytest.approx(8 * math.log(2), abs=m.dt)


def test_goal_seeking_closes_the_gap_exponentially():
    # dx/dt = (goal - x) / tau: x = goal + (x0 - goal) exp(-t / tau)
    m = model()
    s = pt.goal_seeking(m, "s", goal=20, initial=5, adjustment_time=4)
    table = m.run()
    t = table.index.to_numpy()
    close(table[s.state], 20 - 15 * np.exp(-t / 4))
    close(table["s.gap"], 15 * np.exp(-t / 4))
    # after one adjustment time 1 - 1/e = 63 % of the gap is closed
    assert (table[s.state].loc[4.0] - 5) / 15 == pytest.approx(1 - math.exp(-1), rel=1e-6)


def test_logistic_growth_follows_the_logistic_curve():
    # Verhulst (1838): P = K / (1 + (K / P0 - 1) exp(-r t)), fastest at K / 2
    m = model()
    s = pt.logistic_growth(m, "s", initial=10, growth_rate=0.5, carrying_capacity=1000)
    table = m.run()
    t = table.index.to_numpy()
    close(table[s.population], 1000 / (1 + 99 * np.exp(-0.5 * t)), rel=1e-5)
    peak = table[s.net_growth].idxmax()
    assert peak == pytest.approx(math.log(99) / 0.5, abs=m.dt)
    assert table[s.net_growth].max() == pytest.approx(0.5 * 1000 / 4, rel=1e-3)


def test_overshoot_and_collapse_has_the_steady_state_of_brander_and_taylor():
    # Brander and Taylor (1998), equations 7 and 8 with their steady state (their
    # proposition 2): dS/dt = r S (1 - S/K) - a L S and dL/dt = L (b - d + f a S)
    # rest at S* = (d - b) / (f a) and L* = r (1 - S*/K) / a. The structure writes
    # a = harvest_per_person / K, f a = birth_rate / K and d - b = 1 / lifetime.
    b, life, K, r, c = 0.1, 25.0, 12000.0, 0.01, 1.0
    resource = (1 / life) / (b / K)
    people = r * (1 - resource / K) / (c / K)
    assert (resource, people) == (pytest.approx(4800), pytest.approx(72))
    m = model(stop=200, dt=0.25)
    s = pt.overshoot_and_collapse(m, "s", initial=people, initial_resource=resource)
    table = m.run()
    close(table[s.population], people, rel=1e-9)
    close(table[s.resource], resource, rel=1e-9)
    # from a small population the path overshoots the steady state, and collapses below it
    m = model(stop=300, dt=0.25)
    s = pt.overshoot_and_collapse(m, "s")
    table = m.run()
    peak = table[s.population].idxmax()
    assert table[s.population].max() > 4 * people
    assert table[s.resource].loc[peak] == pytest.approx(resource, rel=0.01)  # births = deaths
    assert table[s.population].loc[peak:].min() < people / 4


def test_overshoot_and_collapse_without_regrowth_keeps_its_invariant():
    # With regeneration_rate = 0 the two equations are those of Kermack and McKendrick
    # (1927): dP/dR = -b/c + d K / (c R), so P + (b/c) R - (d K / c) ln R is constant.
    b, life, K, c = 0.1, 25.0, 12000.0, 1.0
    m = model(stop=400, dt=0.125)
    s = pt.overshoot_and_collapse(m, "s", regeneration_rate=0)
    table = m.run()
    people, resource = table[s.population], table[s.resource]
    invariant = people + (b / c) * resource - (K / (life * c)) * np.log(resource)
    close(invariant, invariant.iloc[0], rel=1e-7)
    assert people.max() > 8 * people.iloc[0] and people.iloc[-1] < 1  # growth, then collapse


# --------------------------------------------------------------------------
# delays and expectations
# --------------------------------------------------------------------------
def erlang(t, n: int, delay: float):
    """The share of a step that an n-th order delay has let through after ``t``: the
    distribution function of the Erlang distribution with n stages and mean ``delay``."""
    x = n * np.asarray(t) / delay
    return 1 - np.exp(-x) * sum(x**k / math.factorial(k) for k in range(n))


@pytest.mark.parametrize("order", [1, 2, 3, 6])
def test_material_delay_answers_a_step_with_the_erlang_curve(order):
    m = model()
    s = pt.material_delay(m, "s", inflow=15, delay_time=4, order=order, initial=10)
    builtin = m.aux("builtin", mn.delay(15, 4, order=order, initial=10))
    table = m.run()
    t = table.index.to_numpy()
    close(table[s.outflow], 10 + 5 * erlang(t, order, 4), rel=1e-5)
    close(table[builtin], table[s.outflow], rel=1e-12)  # DELAY1, DELAY3 and DELAYN
    # nothing is lost: what is in transit is what came in and has not left
    close(table[s.in_transit], 40 + 5 * t - 5 * (t - 4 * _mean_erlang(t, order, 4) / 4), rel=1e-5)
    assert len([n for n in s.members if n.startswith("s.stage_") and n[8:].isdigit()]) == order
    assert table[s.in_transit].iloc[-1] == pytest.approx(15 * 4, rel=1e-3)


def _mean_erlang(t, n: int, delay: float):
    """The integral of ``1 - erlang`` from 0 to t: what a unit step still holds back."""
    x = n * np.asarray(t) / delay
    held = sum(
        1 - np.exp(-x) * sum(x**j / math.factorial(j) for j in range(k + 1)) for k in range(n)
    )
    return delay / n * held


def test_material_delay_starts_in_equilibrium_with_its_inflow():
    m = model()
    s = pt.material_delay(m, "s", inflow=12, delay_time=6, order=3)
    table = m.run()
    close(table[s.outflow], 12)
    close(table[s.in_transit], 72)
    close(table["s.stage_2"], 24)


@pytest.mark.parametrize("order", [1, 3])
def test_information_delay_is_exponential_smoothing(order):
    # first order: y = x - (x - y0) exp(-t / T); order n is the Erlang curve
    m = model()
    s = pt.information_delay(m, "s", actual=15, delay_time=4, order=order, initial=10)
    builtin = m.aux("builtin", mn.smooth(15, 4, order=order, initial=10))
    table = m.run()
    t = table.index.to_numpy()
    close(table[s.perceived], 10 + 5 * erlang(t, order, 4), rel=1e-5)
    close(table[builtin], table[s.perceived], rel=1e-12)
    if order == 1:
        close(table[s.perceived], 15 - 5 * np.exp(-t / 4))


def test_adaptive_expectations_lag_a_trend_by_slope_times_adjustment_time():
    # x = 100 + 2 t and de/dt = (x - e) / T give e = x - 2 T (1 - exp(-t / T)): the
    # expectation never catches a variable that keeps growing (Cagan, 1956).
    m = model()
    actual = m.aux("actual", 100 + mn.ramp(2, 0), unit="units")
    s = pt.adaptive_expectations(m, "s", actual=actual, adjustment_time=4)
    table = m.run()
    t = table.index.to_numpy()
    close(table[s.expected], 100 + 2 * t - 8 * (1 - np.exp(-t / 4)))
    assert table["s.error"].iloc[-1] == pytest.approx(2 * 4, rel=1e-4)
    # and it finds a level that has changed for good
    m = model()
    s = pt.adaptive_expectations(m, "s", actual=50, adjustment_time=4, initial=20)
    close(m.run()[s.expected], 50 - 30 * np.exp(-m.run().index.to_numpy() / 4))


def test_trend_extrapolation_finds_the_growth_rate_of_exponential_growth():
    # Sterman (1987): for an input that grows at the fractional rate g the perceived
    # value is x / (1 + g TP) and the reference is that divided by (1 + g TH), so the
    # indicated trend (PPC - RC) / (RC TH) is exactly g.
    g = 0.05
    m = model(stop=60)
    source = pt.exponential_growth(m, "x", initial=100, growth_rate=g)
    steady = pt.trend_extrapolation(m, "steady", actual=source.quantity, initial_trend=g)
    cold = pt.trend_extrapolation(m, "cold", actual=source.quantity)
    table = m.run()
    close(table[steady.trend], g, rel=1e-6)
    close(table["steady.perceived"], table[source.quantity] / (1 + g * 1), rel=1e-6)
    close(table["steady.reference"], table[source.quantity] / (1 + g) / (1 + g * 4), rel=1e-6)
    assert table[cold.trend].iloc[0] == 0
    assert table[cold.trend].iloc[-1] == pytest.approx(g, rel=1e-3)
    assert table[cold.trend].is_monotonic_increasing
    # the forecast extends the perceived value over the perception delay and the horizon
    ahead = table[source.quantity] * math.exp(g * 1)
    assert table[steady.forecast].iloc[-1] == pytest.approx(ahead.iloc[-1], rel=5e-3)


# --------------------------------------------------------------------------
# chains
# --------------------------------------------------------------------------
def test_aging_chain_starts_and_stays_in_its_equilibrium():
    # in equilibrium a cohort holds its inflow divided by its outflow fractions:
    # X = inflow / (1 / T + loss), and passes X / T on to the next cohort
    m = model()
    s = pt.aging_chain(
        m,
        "s",
        inflow=100,
        cohorts=["young", "adult", "old"],
        residence_time=[15, 50, 15],
        loss_rate=[0.001, 0.002, 0.05],
    )
    table = m.run()
    young = 100 / (1 / 15 + 0.001)
    adult = (young / 15) / (1 / 50 + 0.002)
    old = (adult / 50) / (1 / 15 + 0.05)
    close(table["s.young"], young, rel=1e-9)
    close(table["s.adult"], adult, rel=1e-9)
    close(table["s.old"], old, rel=1e-9)
    close(table[s.total], young + adult + old, rel=1e-9)
    close(table[s.outflow], old / 15, rel=1e-9)
    assert s.inputs == ("inflow",) and "s.loss_old" in s.members


def test_aging_chain_fills_cohort_after_cohort():
    # without losses the chain is a material delay with stages of different length:
    # the first cohort is inflow T1 (1 - exp(-t / T1)), and with equal residence times
    # the outflow is the Erlang curve
    m = model()
    s = pt.aging_chain(m, "s", inflow=30, cohorts=["a", "b", "c"], residence_time=2, initial=0)
    table = m.run()
    t = table.index.to_numpy()
    close(table["s.a"], 60 * (1 - np.exp(-t / 2)), rel=1e-5)
    close(table[s.outflow], 30 * erlang(t, 3, 6), rel=1e-5, abs_=1e-4)
    assert table[s.total].iloc[-1] == pytest.approx(30 * 6, rel=1e-3)
    assert "s.loss_a" not in s.members and "s.loss_rate_a" not in s.members
    one = pt.aging_chain(m, "one", inflow=30, cohorts=["only"], residence_time=2)
    assert one.members == [
        "one.inflow",
        "one.residence_time_only",
        "one.only",
        "one.entering",
        "one.outflow",
        "one.total",
    ]


def test_coflow_moves_the_average_at_the_pace_of_replacement():
    # A stock of 100 with an inflow and an outflow of 10 is replaced once in 10 years.
    # The average A of the attribute obeys dA/dt = (a_in - A) inflow / stock, so
    # A = a_in + (A0 - a_in) exp(-t / 10).
    m = model()
    staff = m.stock("staff", 100, unit="people")
    hiring = m.flow("hiring", 10, target=staff, unit="people/year")
    leaving = m.flow("leaving", staff / 10, source=staff)
    s = pt.coflow(
        m,
        "skill",
        quantity=staff,
        inflow=hiring,
        outflow=leaving,
        inflow_attribute=1,
        initial_average=5,
        attribute_unit="tasks/hour",
    )
    table = m.run()
    t = table.index.to_numpy()
    close(table[s.average], 1 + 4 * np.exp(-t / 10))
    close(table["skill.total_attribute"], 100 * (1 + 4 * np.exp(-t / 10)))
    assert m.elements["skill.total_attribute"].unit == "tasks/hour*people"
    # a stock that grows dilutes the average faster: dA/dt = (a_in - A) inflow / stock
    m = model(stop=10)
    staff = m.stock("staff", 100)
    hiring = m.flow("hiring", 30, target=staff)
    s = pt.coflow(
        m, "age", quantity=staff, inflow=hiring, outflow=0, inflow_attribute=0, initial_average=8
    )
    table = m.run()
    close(table[s.average], 8 * 100 / (100 + 30 * table.index.to_numpy()))


# --------------------------------------------------------------------------
# decisions
# --------------------------------------------------------------------------
def test_stock_management_returns_to_its_goals_after_a_step():
    m = mn.Model("stage", stop=120, dt=0.125, time_unit="week", method="rk4")
    demand = m.aux("demand", 4 + mn.step(4, 5), unit="cases/week")
    s = pt.stock_management(m, "s", demand=demand, delay=2, adjustment_time=4)
    table = m.run()
    before = table.loc[:4.9]
    close(before[s.inventory], 12)
    close(before["s.supply_line"], 8)  # demand times delay
    close(before[s.orders], 4)
    last = table.iloc[-1]
    assert last[s.inventory] == pytest.approx(12, abs=1e-6)
    assert last["s.supply_line"] == pytest.approx(8 * 2, abs=1e-6)
    assert last[s.orders] == pytest.approx(8, abs=1e-6)
    assert table[s.orders].max() > 8  # orders amplify the step in demand
    assert m.check() == []


def test_neglecting_the_supply_line_makes_the_inventory_oscillate():
    # Sterman (1989): the subjects of the beer game gave the supply line a weight far
    # below 1, and their orders overshoot; with the full weight the stage does not
    # order again what is already on its way.
    def run(weight):
        m = mn.Model("stage", stop=80, dt=0.125, time_unit="week", method="rk4")
        demand = m.aux("demand", 4 + mn.step(4, 5), unit="cases/week")
        s = pt.stock_management(
            m, "s", demand=demand, delay=6, adjustment_time=1.5, supply_line_weight=weight
        )
        return m.run()[s.inventory]

    full, none = run(1), run(0)
    assert full.max() <= 12 + 1e-9  # no overshoot: the inventory comes back from below
    assert none.max() > 13.5  # the forgotten orders arrive and overfill the inventory
    crossings = lambda x: int((np.diff(np.sign(x.to_numpy() - 12)) != 0).sum())  # noqa: E731
    assert crossings(none.loc[6:]) >= 3 and crossings(full.loc[6:]) == 0
    assert (none.max() - none.min()) > 1.3 * (full.max() - full.min())


def test_capacity_expansion_rests_where_demand_meets_the_target_utilisation():
    # steady state: capacity = demand / target utilisation, what is under construction
    # replaces the discards over the construction time: capacity / lifetime * time
    m = model(stop=200)
    demand = m.aux("demand", 100 + mn.step(20, 5), unit="units/year")
    s = pt.capacity_expansion(
        m, "s", demand=demand, construction_time=2, lifetime=20, target_utilisation=0.8
    )
    table = m.run()
    before = table.loc[:4.9]
    close(before[s.capacity], 125)
    close(before["s.under_construction"], 125 / 20 * 2)
    close(before[s.utilisation], 0.8)
    last = table.iloc[-1]
    assert last[s.capacity] == pytest.approx(150, rel=1e-6)
    assert last["s.under_construction"] == pytest.approx(150 / 20 * 2, rel=1e-6)
    assert last["s.starts"] == pytest.approx(150 / 20, rel=1e-6)
    assert last[s.utilisation] == pytest.approx(0.8, rel=1e-6)
    assert table[s.utilisation].max() == pytest.approx(120 / 125, rel=1e-3)  # right after the step


# --------------------------------------------------------------------------
# diffusion
# --------------------------------------------------------------------------
def test_bass_diffusion_follows_the_closed_form_of_bass():
    # Bass (1969): F(t) = (1 - exp(-(p + q) t)) / (1 + (q / p) exp(-(p + q) t)),
    # and sales peak at ln(q / p) / (p + q)
    p, q, size = 0.03, 0.38, 1000
    m = model(stop=20, dt=0.0625)
    s = pt.bass_diffusion(m, "s", market_size=size, innovation=p, imitation=q)
    table = m.run()
    t = table.index.to_numpy()
    e = np.exp(-(p + q) * t)
    close(table[s.adopters], size * (1 - e) / (1 + q / p * e), rel=1e-6)
    assert table[s.adoption].idxmax() == pytest.approx(math.log(q / p) / (p + q), abs=m.dt)
    close(table["s.potential_adopters"] + table[s.adopters], size, rel=1e-12)
    # the library model has the same equations
    library = mn.load("bass_diffusion")
    share = library.run()["adopters"] / library.params["market_size"]
    close(table[s.adopters] / size, share.to_numpy(), rel=1e-9)


def test_sir_ends_at_the_final_size_of_kermack_and_mckendrick():
    # Kermack and McKendrick (1927): S + I - (N / R0) ln S is constant, so the share
    # s that is never infected solves ln(s N / S0) = -R0 (1 - s).
    population, r0 = 1000.0, 3.0
    m = mn.Model("epidemic", stop=300, dt=0.125, time_unit="day", method="rk4")
    s = pt.sir(m, "s", population=population, contact_rate=6, infectivity=0.05, duration=10)
    table = m.run()
    assert table["s.reproduction_number"].iloc[0] == pytest.approx(r0)
    lo, hi = 1e-9, 1 / r0  # the root below the threshold 1 / R0
    for _ in range(200):
        mid = (lo + hi) / 2
        if math.log(mid * population / (population - 1)) + r0 * (1 - mid) > 0:
            hi = mid
        else:
            lo = mid
    assert table[s.susceptible].iloc[-1] == pytest.approx(lo * population, rel=1e-5)
    invariant = (
        table[s.susceptible] + table[s.infectious] - population / r0 * np.log(table[s.susceptible])
    )
    close(invariant, invariant.iloc[0], rel=1e-8)
    close(table[s.susceptible] + table[s.infectious] + table[s.recovered], population, rel=1e-12)
    # the infectious peak when the susceptible are N / R0
    at_peak = table[s.susceptible].loc[table[s.infectious].idxmax()]
    assert at_peak == pytest.approx(population / r0, rel=0.02)
    # below the threshold there is no epidemic
    assert m.run({"s.contact_rate": 1.5})[s.infectious].max() == 1


# --------------------------------------------------------------------------
# competition and learning
# --------------------------------------------------------------------------
def test_learning_curve_cuts_the_cost_by_the_progress_ratio_at_every_doubling():
    # Wright (1936): the cost of a unit falls to a fixed share (here 80 %) each time
    # the cumulative output doubles: c = c0 (E / E0) ** log2(0.8)
    m = model(stop=70, dt=0.125)
    s = pt.learning_curve(
        m, "s", production=100, initial_cost=50, progress_ratio=0.8, initial_experience=1000
    )
    table = m.run()
    t = table.index.to_numpy()
    close(table[s.experience], 1000 + 100 * t)
    close(table[s.unit_cost], 50 * ((1000 + 100 * t) / 1000) ** math.log2(0.8))
    for doublings, time in enumerate([0.0, 10.0, 30.0, 70.0]):  # 1000, 2000, 4000, 8000
        assert table[s.unit_cost].loc[time] == pytest.approx(50 * 0.8**doublings, rel=1e-9)


def test_market_share_approaches_the_share_of_attractiveness():
    # Bell, Keeney and Little (1975): share = a / (a + others); the stock closes the
    # gap to it as goal seeking does
    m = model()
    s = pt.market_share(
        m, "s", attractiveness=1, competitor_attractiveness=3, adjustment_time=2, initial=0.5
    )
    table = m.run()
    t = table.index.to_numpy()
    close(table["s.indicated_share"], 0.25)
    close(table[s.market_share], 0.25 + 0.25 * np.exp(-t / 2))
    # without `initial` the share starts where the attractiveness puts it
    m = model()
    ours = m.aux("ours", 2 + mn.step(2, 10), unit="1")
    s = pt.market_share(m, "s", attractiveness=ours, competitor_attractiveness=2)
    table = m.run()
    close(table[s.market_share].loc[:9.9], 0.5)
    assert table[s.market_share].iloc[-1] == pytest.approx(4 / 6, rel=1e-5)


# --------------------------------------------------------------------------
# economy
# --------------------------------------------------------------------------
def test_capital_accumulation_follows_the_closed_form_of_the_solow_model():
    # Solow (1956) with Cobb-Douglas output and constant labour: dK/dt = s A (K/Kr)^a
    # - d K is a Bernoulli equation. With x = (K / Kr) ** (1 - a):
    # x = x* + (x0 - x*) exp(-(1 - a) d t), x* = s A / (d Kr).
    s_, d, a, A, Kr, K0 = 0.2, 0.05, 0.3, 30.0, 100.0, 40.0
    m = model(stop=200, dt=0.25)
    s = pt.capital_accumulation(
        m,
        "s",
        initial=K0,
        saving_rate=s_,
        depreciation_rate=d,
        capital_share=a,
        productivity=A,
        reference_capital=Kr,
    )
    table = m.run()
    t = table.index.to_numpy()
    rest = s_ * A / (d * Kr)
    x = rest + ((K0 / Kr) ** (1 - a) - rest) * np.exp(-(1 - a) * d * t)
    close(table[s.capital], Kr * x ** (1 / (1 - a)), rel=1e-7)
    assert table[s.capital].iloc[-1] == pytest.approx(Kr * rest ** (1 / (1 - a)), rel=1e-3)
    close(table["s.consumption"], (1 - s_) * table[s.output], rel=1e-12)
    # the golden rule: consumption at rest is highest when the saving rate is the
    # capital share
    rest_consumption = {
        rate: m.run({"s.saving_rate": rate}, stop=600)["s.consumption"].iloc[-1]
        for rate in (0.2, 0.3, 0.4)
    }
    assert max(rest_consumption, key=rest_consumption.get) == 0.3


def test_debt_dynamics_follow_the_closed_form_of_domar():
    # Domar (1944): with income growing at g, a deficit of the share b of income and
    # the interest rate r, the ratio d = D / Y obeys dd/dt = b + (r - g) d, so
    # d = d* + (d0 - d*) exp((r - g) t) with d* = b / (g - r)
    g, r, b, d0 = 0.05, 0.02, 0.03, 0.5
    m = model(stop=200, dt=0.25)
    income = pt.exponential_growth(m, "income", initial=1000, growth_rate=g, unit="USD/year")
    s = pt.debt_dynamics(
        m, "s", income=income.quantity, deficit_ratio=b, interest_rate=r, initial_ratio=d0
    )
    table = m.run()
    t = table.index.to_numpy()
    rest = b / (g - r)
    close(table[s.debt_ratio], rest + (d0 - rest) * np.exp((r - g) * t), rel=1e-6)
    assert table[s.debt].iloc[0] == 500
    assert table[s.debt_ratio].iloc[-1] == pytest.approx(1.0, rel=1e-2)
    assert m.elements["s.debt_ratio"].unit == "year"
    # with the interest rate above the growth rate the ratio has no limit
    high = m.run({"s.interest_rate": 0.07})[s.debt_ratio]
    close(high, -1.5 + 2.0 * np.exp(0.02 * t), rel=1e-6)
    assert high.iloc[-1] > 100
