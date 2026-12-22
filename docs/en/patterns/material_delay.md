# Material delay

Function: `pt.material_delay` · Group: Delays and expectations

Goods that are shipped, people in training and buildings under construction spend time on the way. A material delay holds what flows in inside a chain of stocks and lets it out later; nothing is lost and nothing is added, so what is in transit is the inflow times the delay time once the flows have settled.

Each stock empties with the time constant `delay_time / order`. With one stock the first units of a step arrive at once and the rest trickle in. With more stocks the arrivals gather around the delay time, and a very high order approaches a conveyor belt (`mn.delay_conveyor`). The order is a number of stocks that you choose, `stage_1` to `stage_n`, and the built-in `mn.delay` computes the same outflow without showing the stocks.

## Add it to a model

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("shipping", stop=24, dt=0.125, method="rk4", time_unit="week")
orders = m.aux("orders", 10 + mn.step(10, 2), unit="cases/week")
s = pt.material_delay(m, "transit", inflow=orders, delay_time=4, order=3, unit="cases")
m.run()[[orders, s.outflow]].sd.plot()
```

![Behaviour of Material delay](../assets/patterns/material_delay_run.png)

Orders double from 10 to 20 cases a week in week 2. The outflow has made half of the step in week 5.6 and 95% of it in week 10.4. The goods in transit grow from 40 to 80 cases: 20 cases a week times 4 weeks.

The function and its defaults:

```text
pt.material_delay(
    model, name,
    inflow,
    delay_time=4,
    order=3,
    initial=None,
    unit="units",
)
```

## Structure

### Causal loop diagram

![Material delay: Causal loop diagram](../assets/patterns/material_delay_cld.svg)

The causal links that start or end at a variable of `transit`, and the feedback loops that these links close. Constants are left out. The diagram also shows the variables of the model that these links join to `transit`: `orders`.

### Stock-and-flow diagram

![Material delay: Stock-and-flow diagram](../assets/patterns/material_delay_sfd.svg)

`m.diagram(expand="transit")` opens the module; without `expand` a module is one box with its ports.

## Ports

| Port | Direction | Unit |
|---|---|---|
| `inflow` | input | `cases/week` |
| `outflow` | output | `cases/week` |
| `in_transit` | output | `cases` |

A port is a member of the module: `transit.outflow` in results and equations, and `s.outflow` on the module that the function returns. The units are those of the example.

## Equations

The members of `transit` as the example defines them, with names written as inside the module. A parameter given as a number is a constant, to change in `m.run({"transit.delay_time": ...})`.

| Member | Kind | Equation | Unit |
|---|---|---|---|
| `inflow` | input | `orders` | `cases/week` |
| `delay_time` | constant | `4` | `week` |
| `stage_time` | auxiliary | `delay_time / 3` | `week` |
| `stage_1` | stock | `INTEG(entering - transfer_1, inflow * stage_time)` | `cases` |
| `stage_2` | stock | `INTEG(transfer_1 - transfer_2, inflow * stage_time)` | `cases` |
| `stage_3` | stock | `INTEG(transfer_2 - outflow, inflow * stage_time)` | `cases` |
| `entering` | flow | `inflow` | `cases/week` |
| `transfer_1` | flow | `stage_1 / stage_time` | `cases/week` |
| `transfer_2` | flow | `stage_2 / stage_time` | `cases/week` |
| `outflow` | flow | `stage_3 / stage_time` | `cases/week` |
| `in_transit` | auxiliary | `stage_1 + stage_2 + stage_3` | `cases` |

## Thought experiment

How much is on the way when the delay is 2, 4 or 8 weeks?

```python
runs = m.run({"transit.delay_time": [2, 4, 8]})
runs.plot(s.in_transit)
```

![Thought experiment with Material delay](../assets/patterns/material_delay_experiment.png)

40, 80 and 160 cases at the end of the run: the inflow of 20 cases a week times the delay time. A longer delay does not change how much arrives in the end, only how much is tied up on the way and how long the change takes to show.

## References

- Forrester, J. W. (1961). Industrial dynamics. MIT Press.
- Sterman, J. D. (2000). Business dynamics: Systems thinking and modeling for a complex world. Irwin/McGraw-Hill.

API reference: [`pt.material_delay`](../reference/patterns.md#moniac.patterns.material_delay). Back to the [structure catalog](index.md).
