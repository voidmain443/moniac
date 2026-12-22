# Information delay

Function: `pt.information_delay` · Group: Delays and expectations

People act on what they believe a value to be, and beliefs follow the facts gradually: reports are collected, averaged and discussed before anyone trusts a change. An information delay is that belief as a stock, corrected by a fraction of its error in every unit of time (exponential smoothing). It is a balancing loop like goal seeking, with the actual value as its goal.

Unlike a material delay it conserves nothing: a belief is revised, it does not travel, and the perceived value can change without anything flowing anywhere. The same structure filters noise, which is why a longer delay gives a calmer but later picture. `order=3` passes the value through three stocks; the built-in `mn.smooth` computes the same.

## Add it to a model

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("price", stop=30, dt=0.125, method="rk4", time_unit="month")
price = m.aux("price", 100 + mn.step(50, 5), unit="USD")
s = pt.information_delay(m, "buyers", actual=price, delay_time=4, unit="USD")
m.run()[[price, s.perceived]].sd.plot()
```

![Behaviour of Information delay](../assets/patterns/information_delay_run.png)

The price jumps from 100 to 150 USD in month 5. Four months later, one delay time, buyers believe it is 132 USD (63% of the change), and they are within 1 USD of the new price in month 21.

The function and its defaults:

```text
pt.information_delay(
    model, name,
    actual,
    delay_time=4,
    order=1,
    initial=None,
    unit="units",
)
```

## Structure

### Causal loop diagram

![Information delay: Causal loop diagram](../assets/patterns/information_delay_cld.svg)

The causal links that start or end at a variable of `buyers`, and the feedback loops that these links close. Constants are left out. The diagram also shows the variables of the model that these links join to `buyers`: `price`.

### Stock-and-flow diagram

![Information delay: Stock-and-flow diagram](../assets/patterns/information_delay_sfd.svg)

`m.diagram(expand="buyers")` opens the module; without `expand` a module is one box with its ports.

## Ports

| Port | Direction | Unit |
|---|---|---|
| `actual` | input | `USD` |
| `perceived` | output | `USD` |

A port is a member of the module: `buyers.perceived` in results and equations, and `s.perceived` on the module that the function returns. The units are those of the example.

## Equations

The members of `buyers` as the example defines them, with names written as inside the module. A parameter given as a number is a constant, to change in `m.run({"buyers.delay_time": ...})`.

| Member | Kind | Equation | Unit |
|---|---|---|---|
| `actual` | input | `price` | `USD` |
| `delay_time` | constant | `4` | `month` |
| `perceived` | stock | `INTEG(change, actual)` | `USD` |
| `change` | flow | `(actual - perceived) / delay_time` | `USD/month` |

## Thought experiment

What do buyers believe four months after the jump when they form their view over 1, 4 or 8 months?

```python
runs = m.run({"buyers.delay_time": [1, 4, 8]})
runs.plot(s.perceived)
```

![Thought experiment with Information delay](../assets/patterns/information_delay_experiment.png)

149, 132 and 120 USD. With a delay of 8 months buyers have taken in only 40% of the change after four months, so a decision that rests on their view still answers the old price.

## References

- Forrester, J. W. (1961). Industrial dynamics. MIT Press.
- Sterman, J. D. (2000). Business dynamics: Systems thinking and modeling for a complex world. Irwin/McGraw-Hill.

API reference: [`pt.information_delay`](../reference/patterns.md#moniac.patterns.information_delay). Back to the [structure catalog](index.md).
