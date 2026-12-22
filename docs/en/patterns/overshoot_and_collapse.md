# Overshoot and collapse

Function: `pt.overshoot_and_collapse` · Group: Growth and adjustment

A population lives on a resource that grows back, such as a forest. People are born faster when the resource is plentiful, and each person harvests from it. Growth of the population is a reinforcing loop; the shrinking resource closes a balancing loop around it, but only after the damage is done, because the resource is a stock that takes long to grow back.

In logistic growth the limit is fixed and the stock stops below it. Here the population itself wears the limit down, so it grows past what the resource can carry and then falls with it.

## Add it to a model

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("island", stop=300, dt=0.25, method="rk4", time_unit="year")
s = pt.overshoot_and_collapse(m, "island")
m.run()[[s.population, s.resource]].sd.plot()
```

![Behaviour of Overshoot and collapse](../assets/patterns/overshoot_and_collapse_run.png)

Forty people on an island with 12,000 trees grow to 360 in year 63. By then 4,798 trees are left, births fall below deaths, and the population drops to 9 by year 300. The resource can carry 72 people for good: the peak is 5.0 times that.

The function and its defaults:

```text
pt.overshoot_and_collapse(
    model, name,
    initial=40,
    birth_rate=0.1,
    lifetime=25,
    resource_capacity=12000,
    regeneration_rate=0.01,
    harvest_per_person=1,
    initial_resource=None,
    unit="people",
    resource_unit="trees",
)
```

## Structure

### Causal loop diagram

![Overshoot and collapse: Causal loop diagram](../assets/patterns/overshoot_and_collapse_cld.svg)

The causal links that start or end at a variable of `island`, and the feedback loops that these links close. Constants are left out.

### Stock-and-flow diagram

![Overshoot and collapse: Stock-and-flow diagram](../assets/patterns/overshoot_and_collapse_sfd.svg)

`m.diagram(expand="island")` opens the module; without `expand` a module is one box with its ports.

## Ports

| Port | Direction | Unit |
|---|---|---|
| `population` | output | `people` |
| `resource` | output | `trees` |

A port is a member of the module: `island.population` in results and equations, and `s.population` on the module that the function returns. The units are those of the example. The structure has no input port: it is driven by its parameters.

## Equations

The members of `island` as the example defines them, with names written as inside the module. A parameter given as a number is a constant, to change in `m.run({"island.initial": ...})`.

| Member | Kind | Equation | Unit |
|---|---|---|---|
| `initial` | constant | `40` | `people` |
| `birth_rate` | constant | `0.1` | `1/year` |
| `lifetime` | constant | `25` | `year` |
| `resource_capacity` | constant | `12000` | `trees` |
| `regeneration_rate` | constant | `0.01` | `1/year` |
| `harvest_per_person` | constant | `1` | `trees/(people*year)` |
| `population` | stock | `INTEG(births - deaths, initial)` | `people` |
| `resource` | stock | `INTEG(regeneration - harvest, resource_capacity)` | `trees` |
| `availability` | auxiliary | `resource / resource_capacity` | `1` |
| `births` | flow | `population * birth_rate * availability` | `people/year` |
| `deaths` | flow | `population / lifetime` | `people/year` |
| `regeneration` | flow | `regeneration_rate * resource * (1 - availability)` | `trees/year` |
| `harvest` | flow | `population * harvest_per_person * availability` | `trees/year` |

## Thought experiment

Does a resource that grows back four times as fast prevent the collapse?

```python
runs = m.run({"island.regeneration_rate": [0.01, 0.04]})
runs.plot(s.population)
```

![Thought experiment with Overshoot and collapse](../assets/patterns/overshoot_and_collapse_experiment.png)

It softens it. With a regeneration rate of 0.04 the population peaks at 506 and falls to 210, 58% below the peak, against a fall of 98% at 0.01. The overshoot remains, because the delay between harvesting and scarcity remains.

## References

- Brander, J. A., & Taylor, M. S. (1998). The simple economics of Easter Island: A Ricardo-Malthus model of renewable resource use. American Economic Review, 88(1), 119–138.
- Meadows, D. H., Meadows, D. L., Randers, J., & Behrens, W. W., III (1972). The limits to growth. Universe Books.

API reference: [`pt.overshoot_and_collapse`](../reference/patterns.md#moniac.patterns.overshoot_and_collapse). Back to the [structure catalog](index.md).
