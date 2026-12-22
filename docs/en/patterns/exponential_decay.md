# Exponential decay

Function: `pt.exponential_decay` · Group: Growth and adjustment

The outflow of the stock is the stock divided by a time constant. As the stock empties the outflow shrinks with it, so the stock never quite reaches zero: one balancing loop whose goal is an empty stock. A drug leaving the blood, machines wearing out and customers who cancel at a constant rate behave like this. The time constant is the average time a unit stays in the stock, and the stock halves every `ln 2 * time_constant`.

## Add it to a model

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("dose", stop=36, dt=0.25, method="rk4", time_unit="hour")
s = pt.exponential_decay(m, "drug", initial=200, time_constant=6, unit="mg")
m.run()[[s.quantity]].sd.plot()
```

![Behaviour of Exponential decay](../assets/patterns/exponential_decay_run.png)

With a time constant of 6 hours the half-life is 4.2 hours. After one time constant 74 mg of the 200 mg are left (37%), and after 36 hours 0.5 mg.

The function and its defaults:

```text
pt.exponential_decay(
    model, name,
    initial=100,
    time_constant=10,
    unit="units",
)
```

## Structure

### Causal loop diagram

![Exponential decay: Causal loop diagram](../assets/patterns/exponential_decay_cld.svg)

The causal links that start or end at a variable of `drug`, and the feedback loops that these links close. Constants are left out.

### Stock-and-flow diagram

![Exponential decay: Stock-and-flow diagram](../assets/patterns/exponential_decay_sfd.svg)

`m.diagram(expand="drug")` opens the module; without `expand` a module is one box with its ports.

## Ports

| Port | Direction | Unit |
|---|---|---|
| `quantity` | output | `mg` |
| `decay` | output | `mg/hour` |

A port is a member of the module: `drug.quantity` in results and equations, and `s.quantity` on the module that the function returns. The units are those of the example. The structure has no input port: it is driven by its parameters.

## Equations

The members of `drug` as the example defines them, with names written as inside the module. A parameter given as a number is a constant, to change in `m.run({"drug.initial": ...})`.

| Member | Kind | Equation | Unit |
|---|---|---|---|
| `initial` | constant | `200` | `mg` |
| `time_constant` | constant | `6` | `hour` |
| `quantity` | stock | `INTEG(- decay, initial)` | `mg` |
| `decay` | flow | `quantity / time_constant` | `mg/hour` |
| `half_life` | auxiliary | `LN(2) * time_constant` | `hour` |

## Thought experiment

How much of the drug is left after 12 hours when it leaves the body twice as fast, and when it leaves half as fast?

```python
runs = m.run({"drug.time_constant": [3, 6, 12]})
runs.plot(s.quantity)
```

![Thought experiment with Exponential decay](../assets/patterns/exponential_decay_experiment.png)

4 mg, 27 mg and 74 mg for time constants of 3, 6 and 12 hours. Twelve hours are four, two and one time constants, and each time constant leaves 37% of what was there.

## References

- Sterman, J. D. (2000). Business dynamics: Systems thinking and modeling for a complex world. Irwin/McGraw-Hill.

API reference: [`pt.exponential_decay`](../reference/patterns.md#moniac.patterns.exponential_decay). Back to the [structure catalog](index.md).
