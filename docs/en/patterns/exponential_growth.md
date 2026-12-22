# Exponential growth

Function: `pt.exponential_growth` · Group: Growth and adjustment

The inflow of the stock is a fixed fraction of the stock itself. More in the stock means a larger inflow, and a larger inflow means still more in the stock: one reinforcing loop, and nothing that holds it back. Savings that earn interest, a population with a constant birth rate and prices under steady inflation all grow this way. The stock doubles in a fixed time, `ln 2 / growth_rate`, however large it has become.

## Add it to a model

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("savings", stop=40, dt=0.25, method="rk4", time_unit="year")
s = pt.exponential_growth(m, "savings", initial=100, growth_rate=0.07, unit="USD")
m.run()[[s.quantity]].sd.plot()
```

![Behaviour of Exponential growth](../assets/patterns/exponential_growth_run.png)

At 7% a year, 100 USD become 1,644 USD in 40 years. The doubling time is 9.9 years, so the amount doubles four times in the run.

The function and its defaults:

```text
pt.exponential_growth(
    model, name,
    initial=100,
    growth_rate=0.05,
    unit="units",
)
```

## Structure

### Causal loop diagram

![Exponential growth: Causal loop diagram](../assets/patterns/exponential_growth_cld.svg)

The causal links that start or end at a variable of `savings`, and the feedback loops that these links close. Constants are left out.

### Stock-and-flow diagram

![Exponential growth: Stock-and-flow diagram](../assets/patterns/exponential_growth_sfd.svg)

`m.diagram(expand="savings")` opens the module; without `expand` a module is one box with its ports.

## Ports

| Port | Direction | Unit |
|---|---|---|
| `quantity` | output | `USD` |
| `growth` | output | `USD/year` |

A port is a member of the module: `savings.quantity` in results and equations, and `s.quantity` on the module that the function returns. The units are those of the example. The structure has no input port: it is driven by its parameters.

## Equations

The members of `savings` as the example defines them, with names written as inside the module. A parameter given as a number is a constant, to change in `m.run({"savings.initial": ...})`.

| Member | Kind | Equation | Unit |
|---|---|---|---|
| `initial` | constant | `100` | `USD` |
| `growth_rate` | constant | `0.07` | `1/year` |
| `quantity` | stock | `INTEG(growth, initial)` | `USD` |
| `growth` | flow | `quantity * growth_rate` | `USD/year` |
| `doubling_time` | auxiliary | `LN(2) / growth_rate` | `year` |

## Thought experiment

If the growth rate is half as high, is the amount after 40 years half as large?

```python
runs = m.run({"savings.growth_rate": [0.035, 0.07]})
runs.plot(s.quantity)
```

![Thought experiment with Exponential growth](../assets/patterns/exponential_growth_experiment.png)

No. At 3.5% the amount is 406 USD, a quarter of the 1,644 USD at 7%: half the rate doubles the doubling time, so the stock doubles twice instead of four times.

## References

- Sterman, J. D. (2000). Business dynamics: Systems thinking and modeling for a complex world. Irwin/McGraw-Hill.

API reference: [`pt.exponential_growth`](../reference/patterns.md#moniac.patterns.exponential_growth). Back to the [structure catalog](index.md).
