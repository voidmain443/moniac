# Run a decision game in class

In a decision game a person, not an equation, sets one constant of the model every period.
This guide runs the stock management game, one stage of the beer game, with a class:
students play in Jupyter, send in their logs, and the class compares the results with
decision rules. Sterman (1989) ran the original experiment and found that most players
forget the orders they have already placed, which makes inventory swing.

## Before class

Students need Jupyter with the extras for widgets, on their own computers or on a shared
JupyterHub:

```bash
pip install "moniac[jupyter]" jupyterlab
```

The library model `stock_management` already describes a game in its front matter:

| Setting | Value |
|---|---|
| Decision | `manual_orders`, the cases ordered this week |
| Observed | net inventory (negative means a backlog), the supply line of cases on order, customer demand, arrivals |
| Rounds | one a week for 40 weeks |
| Score | `total_cost`: 0.5 USD per case in stock and 1 USD per case in backlog, every week; lower is better |

Orders arrive exactly four weeks after they are placed, and the target inventory is 12
cases. Customer demand starts at 4 cases a week; do not tell the class that it doubles in
week 5.

Play it once yourself with a few rules to know the range of scores. A rule is a function of
the observation and the time that returns the order:

```python
import moniac as mn

model = mn.load("stock_management")


def chase(obs, t):
    """Close half of the inventory gap every week, ignoring the supply line."""
    return max(0, obs["customer_demand"] + (12 - obs["net_inventory"]) / 2)


game = mn.DecisionGame.from_model(model)
game.observation()       # what the player sees in round 1
game.play(chase)
game.score               # about 434
```

The model's own rule, which gives the supply line a weight of 0.3, costs about 231; with
the full weight of 1 the cost falls to about 204 (`model.experiment("full_pipeline")`).
Ordering 4 cases every week whatever happens costs more than 2,000.

## Build a variant

`DecisionGame.from_model` reads the `game:` section of a model file. Keyword arguments
change it for one class, and `mn.DecisionGame(...)` builds a game from any model:

```python
harder = mn.DecisionGame.from_model(model, params={"acquisition_delay": 6}, horizon=52)
own = mn.DecisionGame(
    model,
    decision="manual_orders",
    switch="use_manual_orders",           # set to 1 so the player's order replaces the rule
    observe=["net_inventory", "customer_demand"],   # hide the supply line
    period=1,
    score=lambda history: history["total_cost"].iloc[-1],
)
```

The decision must be a constant of the model. `switch` names a constant that the game sets
to 1, so the model's own decision rule steps aside while a person plays.

## Play in class

Each student runs one cell in a notebook:

```python
import moniac as mn

game = mn.DecisionGame.from_model(mn.load("stock_management"))
game.widget()
```

The widget shows what the player observes, a chart of the game so far, a box for the order
and a button that plays one week. At the end it shows the score. `mn.set_lang("ko")` before
the cell labels it in Korean. Without widgets, `game.decide(8)` plays one round with an
order of 8 and returns the next observation.

## Collect the results

`game.log` has one row per round: the round, the time, what the player saw and the
decision. At the end each student saves it with a name and the score, and uploads the file
to a shared folder:

```python
game.log.assign(player="kim", score=game.score).to_csv("kim.csv", index=False)
```

Here three rules stand in for three students, so the code runs as written:

```python
from pathlib import Path

import pandas as pd


def steady(obs, t):
    return 4


def pipeline(obs, t):
    """Count the supply line: the target supply line is four weeks of demand."""
    gap = 12 - obs["net_inventory"] + 4 * obs["customer_demand"] - obs["supply_line"]
    return max(0, obs["customer_demand"] + gap / 2)


results = Path("results")
results.mkdir(exist_ok=True)
for player, rule in {"steady": steady, "chase": chase, "pipeline": pipeline}.items():
    game = mn.DecisionGame.from_model(model)
    game.play(rule)
    game.log.assign(player=player, score=game.score).to_csv(results / f"{player}.csv", index=False)
```

The teacher reads every file into one table:

```python
logs = pd.concat([pd.read_csv(path) for path in sorted(results.glob("*.csv"))], ignore_index=True)
logs.groupby("player")["score"].first().sort_values()       # the ranking
logs.pivot(index="round", columns="player", values="manual_orders").plot()   # orders by week
```

## Discuss the results

Show the class the full run behind a student's game. Replaying the logged orders gives
every variable at every step, including the ones the player did not see:

```python
orders = logs[logs["player"] == "chase"].set_index("round")["manual_orders"]
replay = mn.DecisionGame.from_model(model)
replay.play(lambda obs, t: orders[round(t) + 1])      # round 1 is at time 0
replay.history[["net_inventory", "supply_line", "orders"]].plot()
```

Then run the thought experiment in the model file: counting the supply line in full keeps
inventory at its target and costs less than the model's own rule. The players who
over-ordered usually show the pattern Sterman described, a supply line they ignored until
the orders arrived. Opening the model in the [studio](studio.md) lets the class move the
supply line weight and watch the oscillation shrink.

Games for several players at once, such as a whole beer game supply chain, are planned.

## Reference

Sterman, J. D. (1989). Modeling managerial behavior: Misperceptions of feedback in a dynamic
decision making experiment. *Management Science*, 35(3), 321–339.
<https://doi.org/10.1287/mnsc.35.3.321>
