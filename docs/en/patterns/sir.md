# SIR epidemic

Function: `pt.sir` · Group: Diffusion

In a closed population everyone is susceptible, infectious or recovered and immune. Infection moves people from the first stock to the second: each susceptible person meets `contact_rate` people per unit of time, a share of them infectious, and a contact infects with the probability `infectivity`. Recovery moves them on after `duration`. More infectious people infect more, a reinforcing loop, while the shrinking number of susceptible people and recovery are balancing loops.

Which one dominates is decided by the reproduction number, `contact_rate * infectivity * duration`: the number of people one case infects in a population that is wholly susceptible. Above 1 an epidemic grows, peaks when the susceptible share has fallen to 1 over that number, and ends with some people never infected.

## Add it to a model

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("epidemic", stop=300, dt=0.125, method="rk4", time_unit="day")
s = pt.sir(m, "flu", population=1000, contact_rate=6, infectivity=0.05, duration=10)
m.run()[[s.susceptible, s.infectious, s.recovered]].sd.plot()
```

![Behaviour of SIR epidemic](../assets/patterns/sir_run.png)

With a reproduction number of 3, one case among 1,000 people leads to a peak of 301 infectious on day 38, when 333 are still susceptible (a third). In the end 59 people were never infected.

The function and its defaults:

```text
pt.sir(
    model, name,
    population=1000,
    initial_infectious=1,
    contact_rate=6,
    infectivity=0.05,
    duration=10,
    unit="people",
)
```

## Structure

### Causal loop diagram

![SIR epidemic: Causal loop diagram](../assets/patterns/sir_cld.svg)

The causal links that start or end at a variable of `flu`, and the feedback loops that these links close. Constants are left out.

### Stock-and-flow diagram

![SIR epidemic: Stock-and-flow diagram](../assets/patterns/sir_sfd.svg)

`m.diagram(expand="flu")` opens the module; without `expand` a module is one box with its ports.

## Ports

| Port | Direction | Unit |
|---|---|---|
| `susceptible` | output | `people` |
| `infectious` | output | `people` |
| `recovered` | output | `people` |

A port is a member of the module: `flu.susceptible` in results and equations, and `s.susceptible` on the module that the function returns. The units are those of the example. The structure has no input port: it is driven by its parameters.

## Equations

The members of `flu` as the example defines them, with names written as inside the module. A parameter given as a number is a constant, to change in `m.run({"flu.population": ...})`.

| Member | Kind | Equation | Unit |
|---|---|---|---|
| `population` | constant | `1000` | `people` |
| `initial_infectious` | constant | `1` | `people` |
| `contact_rate` | constant | `6` | `1/day` |
| `infectivity` | constant | `0.05` | `1` |
| `duration` | constant | `10` | `day` |
| `susceptible` | stock | `INTEG(- infection, population - initial_infectious)` | `people` |
| `infectious` | stock | `INTEG(infection - recovery, initial_infectious)` | `people` |
| `recovered` | stock | `INTEG(recovery, 0)` | `people` |
| `infection` | flow | `contact_rate * infectivity * susceptible * infectious / population` | `people/day` |
| `recovery` | flow | `infectious / duration` | `people/day` |
| `reproduction_number` | auxiliary | `contact_rate * infectivity * duration` | `1` |

## Thought experiment

If people halve their contacts, is the peak half as high?

```python
runs = m.run({"flu.contact_rate": [3, 6]})
runs.plot(s.infectious)
```

![Thought experiment with SIR epidemic](../assets/patterns/sir_experiment.png)

It is far lower than half: 64 infectious at the peak instead of 301, on day 114 instead of day 38, and 416 people are never infected instead of 59. Halving the contacts brings the reproduction number from 3 to 1.5, close to the threshold of 1, where the reinforcing loop barely outruns recovery.

## References

- Kermack, W. O., & McKendrick, A. G. (1927). A contribution to the mathematical theory of epidemics. Proceedings of the Royal Society of London. Series A, 115(772), 700–721. https://doi.org/10.1098/rspa.1927.0118

API reference: [`pt.sir`](../reference/patterns.md#moniac.patterns.sir). Back to the [structure catalog](index.md).
