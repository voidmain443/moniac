# Capacity expansion

Function: `pt.capacity_expansion` · Group: Decisions

Capacity is a stock that is expensive to change and slow to build. A firm wants enough of it to serve the demand it expects at its target utilisation. It starts construction to replace what wears out, to close the gap between desired and actual capacity, and to keep the right amount under construction.

This is stock management with capacity in the place of inventory and the construction delay in the place of the acquisition delay, and it behaves alike: after a rise in demand the plant runs above its target utilisation until the new capacity is finished, and a firm that forgets what it has under construction builds too much.

## Add it to a model

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("plant", stop=40, dt=0.125, method="rk4", time_unit="year")
demand = m.aux("demand", 100 + mn.step(20, 5), unit="units/year")
s = pt.capacity_expansion(m, "plant", demand=demand, construction_time=2, lifetime=20)
m.run()[[s.capacity, s.utilisation]].sd.plot()
```

![Behaviour of Capacity expansion](../assets/patterns/capacity_expansion_run.png)

Demand rises from 100 to 120 units a year in year 5. Utilisation jumps from 80% to 96% and is back below 82% in year 15.4; capacity grows from 125 to 150 units a year. Starts peak at 11.2 a year, against 7.5 needed in the end to replace discards.

The function and its defaults:

```text
pt.capacity_expansion(
    model, name,
    demand,
    construction_time=2,
    lifetime=20,
    adjustment_time=3,
    expectation_time=1,
    target_utilisation=0.8,
    supply_line_weight=1,
    unit="units/year",
)
```

## Structure

### Causal loop diagram

![Capacity expansion: Causal loop diagram](../assets/patterns/capacity_expansion_cld.svg)

The causal links that start or end at a variable of `plant`, and the feedback loops that these links close. Constants are left out. The diagram also shows the variables of the model that these links join to `plant`: `demand`.

### Stock-and-flow diagram

![Capacity expansion: Stock-and-flow diagram](../assets/patterns/capacity_expansion_sfd.svg)

`m.diagram(expand="plant")` opens the module; without `expand` a module is one box with its ports.

## Ports

| Port | Direction | Unit |
|---|---|---|
| `demand` | input | `units/year` |
| `capacity` | output | `units/year` |
| `utilisation` | output | `1` |

A port is a member of the module: `plant.capacity` in results and equations, and `s.capacity` on the module that the function returns. The units are those of the example.

## Equations

The members of `plant` as the example defines them, with names written as inside the module. A parameter given as a number is a constant, to change in `m.run({"plant.construction_time": ...})`.

| Member | Kind | Equation | Unit |
|---|---|---|---|
| `demand` | input | `demand` | `units/year` |
| `construction_time` | constant | `2` | `year` |
| `lifetime` | constant | `20` | `year` |
| `adjustment_time` | constant | `3` | `year` |
| `expectation_time` | constant | `1` | `year` |
| `target_utilisation` | constant | `0.8` | `1` |
| `supply_line_weight` | constant | `1` | `1` |
| `expected_demand` | auxiliary | `SMOOTH(demand, expectation_time)` | `units/year` |
| `desired_capacity` | auxiliary | `expected_demand / target_utilisation` | `units/year` |
| `capacity` | stock | `INTEG(completions - discards, desired_capacity)` | `units/year` |
| `desired_under_construction` | auxiliary | `capacity / lifetime * construction_time` | `units/year` |
| `under_construction` | stock | `INTEG(starts - completions, desired_under_construction)` | `units/year` |
| `starts` | flow | `MAX(0, capacity / lifetime + (desired_capacity - capacity) / adjustment_time + supply_line_weight * (desired_under_construction - under_construction) / adjustment_time)` | `units/year/year` |
| `completions` | flow | `under_construction / construction_time` | `units/year/year` |
| `discards` | flow | `capacity / lifetime` | `units/year/year` |
| `utilisation` | auxiliary | `demand / capacity` | `1` |

## Thought experiment

How long does the plant run hot when construction takes 1, 2 or 4 years?

```python
runs = m.run({"plant.construction_time": [1, 2, 4]})
runs.plot(s.utilisation)
```

![Thought experiment with Capacity expansion](../assets/patterns/capacity_expansion_experiment.png)

Utilisation is back below 82% after 8.5, 10.4 and 14.2 years. The construction time adds to the time the firm needs to notice the demand and to decide, so halving it does not halve the wait.

## References

- Forrester, J. W. (1968). Market growth as influenced by capital investment. Industrial Management Review, 9(2), 83–105.
- Sterman, J. D. (2000). Business dynamics: Systems thinking and modeling for a complex world. Irwin/McGraw-Hill.

API reference: [`pt.capacity_expansion`](../reference/patterns.md#moniac.patterns.capacity_expansion). Back to the [structure catalog](index.md).
