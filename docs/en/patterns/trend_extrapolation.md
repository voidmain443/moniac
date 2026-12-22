# Trend extrapolation

Function: `pt.trend_extrapolation` · Group: Delays and expectations

A planner who expects growth to continue needs a growth rate, and has only the past to read it from. This structure compares a perceived present value (the actual value, smoothed over `perception_time`) with a reference, the same value smoothed again over `historical_horizon`. The fractional gap between the two, divided by the horizon, is the growth rate they indicate, and the perceived trend follows it over `trend_time`. The forecast extends the perceived value by the trend.

For a variable that grows at a constant rate the trend settles at exactly that rate; after a change of pace it lags, and a forecast made from it overshoots a turning point. The built-in `mn.trend` and `mn.forecast` are shorter forms of the same idea.

## Add it to a model

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("sales", stop=40, dt=0.125, method="rk4", time_unit="year")
sales = pt.exponential_growth(m, "sales", initial=100, growth_rate=0.05, unit="units")
s = pt.trend_extrapolation(m, "planner", actual=sales.quantity, unit="units")
m.run()[[s.trend]].sd.plot()
```

![Behaviour of Trend extrapolation](../assets/patterns/trend_extrapolation_run.png)

Sales grow by 5% a year, and the planner starts with no trend in mind. The perceived trend is 2.0% after 4 years, passes 4.5% in year 10.6 and ends at 5.00%.

The function and its defaults:

```text
pt.trend_extrapolation(
    model, name,
    actual,
    perception_time=1,
    historical_horizon=4,
    trend_time=1,
    forecast_horizon=1,
    initial_trend=0,
    unit="units",
)
```

## Structure

### Causal loop diagram

![Trend extrapolation: Causal loop diagram](../assets/patterns/trend_extrapolation_cld.svg)

The causal links that start or end at a variable of `planner`, and the feedback loops that these links close. Constants are left out. The diagram also shows the variables of the model that these links join to `planner`: `sales.quantity`.

### Stock-and-flow diagram

![Trend extrapolation: Stock-and-flow diagram](../assets/patterns/trend_extrapolation_sfd.svg)

`m.diagram(expand="planner")` opens the module; without `expand` a module is one box with its ports.

## Ports

| Port | Direction | Unit |
|---|---|---|
| `actual` | input | `units` |
| `trend` | output | `1/year` |
| `forecast` | output | `units` |

A port is a member of the module: `planner.trend` in results and equations, and `s.trend` on the module that the function returns. The units are those of the example.

## Equations

The members of `planner` as the example defines them, with names written as inside the module. A parameter given as a number is a constant, to change in `m.run({"planner.perception_time": ...})`.

| Member | Kind | Equation | Unit |
|---|---|---|---|
| `actual` | input | `sales.quantity` | `units` |
| `perception_time` | constant | `1` | `year` |
| `historical_horizon` | constant | `4` | `year` |
| `trend_time` | constant | `1` | `year` |
| `forecast_horizon` | constant | `1` | `year` |
| `initial_trend` | constant | `0` | `1/year` |
| `perceived` | stock | `INTEG(perceiving, actual / (1 + perception_time * initial_trend))` | `units` |
| `reference` | stock | `INTEG(reference_change, perceived / (1 + historical_horizon * initial_trend))` | `units` |
| `trend` | stock | `INTEG(trend_change, initial_trend)` | `1/year` |
| `perceiving` | flow | `(actual - perceived) / perception_time` | `units/year` |
| `reference_change` | flow | `(perceived - reference) / historical_horizon` | `units/year` |
| `indicated_trend` | auxiliary | `(perceived - reference) / (reference * historical_horizon)` | `1/year` |
| `trend_change` | flow | `(indicated_trend - trend) / trend_time` | `1/year/year` |
| `forecast` | auxiliary | `perceived * (1 + trend * (perception_time + forecast_horizon))` | `units` |

## Thought experiment

Does a planner who looks back over a longer period find the trend sooner or later?

```python
runs = m.run({"planner.historical_horizon": [2, 4, 8]})
runs.plot(s.trend)
```

![Thought experiment with Trend extrapolation](../assets/patterns/trend_extrapolation_experiment.png)

Later. The perceived trend passes 4.5% in year 7.0, 10.6 and 17.1 for horizons of 2, 4 and 8 years. A long horizon averages over more of the past, which protects against noise and costs time.

## References

- Sterman, J. D. (1987). Expectation formation in behavioral simulation models. Behavioral Science, 32(3), 190–211. https://doi.org/10.1002/bs.3830320304

API reference: [`pt.trend_extrapolation`](../reference/patterns.md#moniac.patterns.trend_extrapolation). Back to the [structure catalog](index.md).
