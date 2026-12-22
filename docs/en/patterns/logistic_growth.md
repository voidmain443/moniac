# Logistic growth

Function: `pt.logistic_growth` · Group: Growth and adjustment

The stock grows by a fraction of itself, and that fraction falls in a straight line as the stock fills its carrying capacity. Two loops share the stock. While it is small the reinforcing loop of growth dominates and the stock grows almost exponentially; near the capacity the balancing loop of crowding takes over and growth stops. The result is S-shaped growth. The net growth is largest when the stock is half the capacity, which is where the dominant loop changes.

## Add it to a model

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("pond", stop=30, dt=0.125, method="rk4", time_unit="year")
s = pt.logistic_growth(m, "fish", initial=10, growth_rate=0.5, carrying_capacity=1000, unit="fish")
m.run()[[s.population, s.net_growth]].sd.plot()
```

![Behaviour of Logistic growth](../assets/patterns/logistic_growth_run.png)

Ten fish in a pond that carries 1,000 pass 500 in year 9.2, when the net growth peaks at 125 fish a year, and reach 990 in year 18.5.

The function and its defaults:

```text
pt.logistic_growth(
    model, name,
    initial=10,
    growth_rate=0.5,
    carrying_capacity=1000,
    unit="people",
)
```

## Structure

### Causal loop diagram

![Logistic growth: Causal loop diagram](../assets/patterns/logistic_growth_cld.svg)

The causal links that start or end at a variable of `fish`, and the feedback loops that these links close. Constants are left out.

### Stock-and-flow diagram

![Logistic growth: Stock-and-flow diagram](../assets/patterns/logistic_growth_sfd.svg)

`m.diagram(expand="fish")` opens the module; without `expand` a module is one box with its ports.

## Ports

| Port | Direction | Unit |
|---|---|---|
| `population` | output | `fish` |
| `net_growth` | output | `fish/year` |

A port is a member of the module: `fish.population` in results and equations, and `s.population` on the module that the function returns. The units are those of the example. The structure has no input port: it is driven by its parameters.

## Equations

The members of `fish` as the example defines them, with names written as inside the module. A parameter given as a number is a constant, to change in `m.run({"fish.initial": ...})`.

| Member | Kind | Equation | Unit |
|---|---|---|---|
| `initial` | constant | `10` | `fish` |
| `growth_rate` | constant | `0.5` | `1/year` |
| `carrying_capacity` | constant | `1000` | `fish` |
| `population` | stock | `INTEG(net_growth, initial)` | `fish` |
| `net_growth` | flow | `growth_rate * population * (1 - population / carrying_capacity)` | `fish/year` |

## Thought experiment

If the pond is stocked with ten times as many fish, is it full ten times sooner?

```python
runs = m.run({"fish.initial": [10, 100]})
runs.plot(s.population)
```

![Thought experiment with Logistic growth](../assets/patterns/logistic_growth_experiment.png)

No. With 100 fish the pond reaches 990 in year 13.6 instead of year 18.5. The larger start only skips the first 4.9 years of almost exponential growth; the slow last stretch near the capacity is the same.

## References

- Verhulst, P.-F. (1838). Notice sur la loi que la population suit dans son accroissement. Correspondance mathématique et physique, 10, 113–121.
- Sterman, J. D. (2000). Business dynamics: Systems thinking and modeling for a complex world. Irwin/McGraw-Hill.

API reference: [`pt.logistic_growth`](../reference/patterns.md#moniac.patterns.logistic_growth). Back to the [structure catalog](index.md).
