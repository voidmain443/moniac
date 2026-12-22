# Adaptive expectations

Function: `pt.adaptive_expectations` · Group: Delays and expectations

Under adaptive expectations people expect what they have seen, and revise the expectation by a fraction of each error. The equations are those of a first-order information delay; the name says what the stock stands for: expected inflation, expected demand, expected price.

Two properties matter in models. After a change that lasts, the expectation arrives at the new value. While the variable keeps rising, the expectation stays below it by the rise per unit of time multiplied by `adjustment_time`, so it is wrong in the same direction for as long as the trend lasts.

## Add it to a model

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("inflation", stop=40, dt=0.125, method="rk4", time_unit="year")
rise = m.const("rise", 0.5, unit="points/year")
inflation = m.aux("inflation", 2 + rise * mn.ramp(1, 5, 21), unit="points")
s = pt.adaptive_expectations(m, "public", actual=inflation, adjustment_time=3, unit="points")
m.run()[[inflation, s.expected]].sd.plot()
```

![Behaviour of Adaptive expectations](../assets/patterns/adaptive_expectations_run.png)

Inflation rises by 0.5 points a year from year 5 to year 21, from 2% to 10%. The expectation follows 1.5 points behind (0.5 times 3 years) and reaches 10% only after inflation has stopped rising: it is within 0.1 points in year 29.

The function and its defaults:

```text
pt.adaptive_expectations(
    model, name,
    actual,
    adjustment_time=4,
    initial=None,
    unit="units",
)
```

## Structure

### Causal loop diagram

![Adaptive expectations: Causal loop diagram](../assets/patterns/adaptive_expectations_cld.svg)

The causal links that start or end at a variable of `public`, and the feedback loops that these links close. Constants are left out. The diagram also shows the variables of the model that these links join to `public`: `inflation`.

### Stock-and-flow diagram

![Adaptive expectations: Stock-and-flow diagram](../assets/patterns/adaptive_expectations_sfd.svg)

`m.diagram(expand="public")` opens the module; without `expand` a module is one box with its ports.

## Ports

| Port | Direction | Unit |
|---|---|---|
| `actual` | input | `points` |
| `expected` | output | `points` |

A port is a member of the module: `public.expected` in results and equations, and `s.expected` on the module that the function returns. The units are those of the example.

## Equations

The members of `public` as the example defines them, with names written as inside the module. A parameter given as a number is a constant, to change in `m.run({"public.adjustment_time": ...})`.

| Member | Kind | Equation | Unit |
|---|---|---|---|
| `actual` | input | `inflation` | `points` |
| `adjustment_time` | constant | `3` | `year` |
| `expected` | stock | `INTEG(revision, actual)` | `points` |
| `error` | auxiliary | `actual - expected` | `points` |
| `revision` | flow | `error / adjustment_time` | `points/year` |

## Thought experiment

How far behind is the expectation while inflation rises, for adjustment times of 1, 3 and 6 years?

```python
runs = m.run({"public.adjustment_time": [1, 3, 6]})
runs.plot("public.error")
```

![Thought experiment with Adaptive expectations](../assets/patterns/adaptive_expectations_experiment.png)

By 0.5, 1.5 and 2.8 points in year 21. The error is the slope times the adjustment time once the trend has lasted a few adjustment times; at 6 years it is still growing towards 3 points when the rise ends.

## References

- Cagan, P. (1956). The monetary dynamics of hyperinflation. In M. Friedman (Ed.), Studies in the quantity theory of money (pp. 25–117). University of Chicago Press.
- Nerlove, M. (1958). Adaptive expectations and cobweb phenomena. Quarterly Journal of Economics, 72(2), 227–240. https://doi.org/10.2307/1880597

API reference: [`pt.adaptive_expectations`](../reference/patterns.md#moniac.patterns.adaptive_expectations). Back to the [structure catalog](index.md).
