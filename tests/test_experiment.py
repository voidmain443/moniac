import pytest

import moniac as mn
from moniac.errors import SimulationError


def test_simulator_matches_batch_run_and_accepts_changes():
    m = mn.load("population")
    sim = m.simulator()
    sim.advance(until=10)
    batch = m.run(stop=10)
    assert sim["population"] == pytest.approx(batch["population"].iloc[-1])
    sim.set(birth_rate=0.0)
    sim.advance(5)
    h = sim.history
    assert h.index[-1] == 15
    assert h["births"].iloc[-1] == 0
    assert list(sim.changes["name"]) == ["birth_rate"]
    with pytest.raises(SimulationError):
        sim.set(population=5)


def test_decision_game_with_a_rule_and_from_model():
    game = mn.DecisionGame.from_model(mn.load("stock_management"))
    assert game.decision == "manual_orders"
    log = game.play(
        lambda obs, t: max(0.0, obs["customer_demand"] + (12 - obs["net_inventory"]) / 2)
    )
    assert len(log) == 40 and game.done
    assert game.score == pytest.approx(game.history["total_cost"].iloc[-1])
    with pytest.raises(SimulationError):
        game.decide(4)


def test_decision_game_matches_rule_when_copying_it():
    m = mn.load("stock_management")
    game = mn.DecisionGame.from_model(m, period=m.dt)  # decide every time step
    while not game.done:
        game.decide(game.sim.state["rule_orders"])
    auto = m.run()
    assert game.history["net_inventory"].to_numpy() == pytest.approx(
        auto["net_inventory"].to_numpy()
    )


def test_experiment_table_and_plot():
    m = mn.load("solow_growth")
    res = mn.Experiment(m).add("base").add("high", saving_rate=0.3).run()
    t = res.table(["k", "consumption"])
    assert t.loc["high", "k"] > t.loc["base", "k"]
    assert res.plot("k") is not None
