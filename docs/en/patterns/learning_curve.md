# Learning curve

Function: `pt.learning_curve` · Group: Competition and learning

The more of a product a firm has made, the cheaper it makes the next unit: workers learn, processes are improved, designs are simplified. The learning curve states the regularity that each doubling of cumulative production cuts the unit cost to a fixed share, the progress ratio. Experience is a stock that production fills and nothing drains, so the cost can only fall; but each doubling takes twice the output of the one before, so the cost falls ever more slowly in time.

In a model of a market the structure closes a reinforcing loop: a lower cost allows a lower price, a lower price sells more, and more sales add experience faster.

## Add it to a model

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("factory", stop=30, dt=0.125, method="rk4", time_unit="year")
output = m.aux("output", 500, unit="units/year")
s = pt.learning_curve(m, "line", production=output, initial_cost=100, progress_ratio=0.8,
                      initial_experience=1000)
m.run()[[s.unit_cost]].sd.plot()
```

![Behaviour of Learning curve](../assets/patterns/learning_curve_run.png)

With a progress ratio of 80% and 500 units a year, the unit cost falls from 100 USD to 80 in year 2, when cumulative production has doubled from 1,000 to 2,000, to 64 in year 6 and to 41.0 USD after 30 years.

The function and its defaults:

```text
pt.learning_curve(
    model, name,
    production,
    initial_cost=100,
    progress_ratio=0.8,
    initial_experience=1000,
    unit="units",
    cost_unit="USD",
)
```

## Structure

### Causal loop diagram

![Learning curve: Causal loop diagram](../assets/patterns/learning_curve_cld.svg)

The causal links that start or end at a variable of `line`, and the feedback loops that these links close. Constants are left out. The diagram also shows the variables of the model that these links join to `line`: `output`.

### Stock-and-flow diagram

![Learning curve: Stock-and-flow diagram](../assets/patterns/learning_curve_sfd.svg)

`m.diagram(expand="line")` opens the module; without `expand` a module is one box with its ports.

## Ports

| Port | Direction | Unit |
|---|---|---|
| `production` | input | `units/year` |
| `unit_cost` | output | `USD/units` |
| `experience` | output | `units` |

A port is a member of the module: `line.unit_cost` in results and equations, and `s.unit_cost` on the module that the function returns. The units are those of the example.

## Equations

The members of `line` as the example defines them, with names written as inside the module. A parameter given as a number is a constant, to change in `m.run({"line.initial_cost": ...})`.

| Member | Kind | Equation | Unit |
|---|---|---|---|
| `production` | input | `output` | `units/year` |
| `initial_cost` | constant | `100` | `USD/units` |
| `progress_ratio` | constant | `0.8` | `1` |
| `initial_experience` | constant | `1000` | `units` |
| `experience` | stock | `INTEG(gaining, initial_experience)` | `units` |
| `gaining` | flow | `production` | `units/year` |
| `learning_exponent` | auxiliary | `LN(progress_ratio) / LN(2)` | `1` |
| `unit_cost` | auxiliary | `initial_cost * (experience / initial_experience) ** learning_exponent` | `USD/units` |

## Thought experiment

What does the unit cost after 30 years depend on more: a progress ratio of 70% instead of 80%, or twice the output?

```python
runs = m.run({"line.progress_ratio": [0.7, 0.8, 0.9]})
runs.plot(s.unit_cost)
```

![Thought experiment with Learning curve](../assets/patterns/learning_curve_experiment.png)

The progress ratio. The cost ends at 24.0, 41.0 and 65.6 USD for ratios of 70%, 80% and 90%. Twice the output adds less than one doubling of experience in 30 years, which at 80% brings the cost to 33.1 USD.

## References

- Wright, T. P. (1936). Factors affecting the cost of airplanes. Journal of the Aeronautical Sciences, 3(4), 122–128. https://doi.org/10.2514/8.155
- Arrow, K. J. (1962). The economic implications of learning by doing. Review of Economic Studies, 29(3), 155–173. https://doi.org/10.2307/2295952

API reference: [`pt.learning_curve`](../reference/patterns.md#moniac.patterns.learning_curve). Back to the [structure catalog](index.md).
