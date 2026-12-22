# Aging chain

Function: `pt.aging_chain` · Group: Chains

An aging chain splits a stock into cohorts that are passed through in order: age groups, school years, the ranks of a firm, the stages of a project. What leaves one cohort enters the next, after staying `residence_time` on average, and a cohort may also lose a fraction of itself (`loss_rate`, such as deaths).

A change at the entrance reaches the cohorts one after the other, each with the delay of all cohorts before it, so the composition of the total changes long before the total does. The cohorts are stocks of the module under the names you give, as many as you name. Each cohort empties at a rate proportional to its content, which mixes ages inside it; more and narrower cohorts follow a birth cohort more sharply.

## Add it to a model

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("population", stop=120, dt=0.25, method="rk4", time_unit="year")
births = m.aux("births", 700 - mn.step(300, 10), unit="people/year")
s = pt.aging_chain(m, "people", inflow=births, cohorts=["young", "adult", "old"],
                   residence_time=[15, 50, 15])
m.run()[["people.young", "people.adult", "people.old"]].sd.plot()
```

![Behaviour of Aging chain](../assets/patterns/aging_chain_run.png)

Births fall from 700 to 400 a year in year 10. The young have made half of their fall by year 20, the adults by year 61 and the old by year 77. The chain starts in equilibrium, so no cohort grows: they shrink one after the other. In the meantime the share of the old in the total rises from 18.8% to 21.0% at its highest, in year 53.

The function and its defaults:

```text
pt.aging_chain(
    model, name,
    inflow,
    cohorts=("young", "adult", "old"),
    residence_time=(15, 50, 15),
    loss_rate=None,
    initial=None,
    unit="people",
)
```

## Structure

### Causal loop diagram

![Aging chain: Causal loop diagram](../assets/patterns/aging_chain_cld.svg)

The causal links that start or end at a variable of `people`, and the feedback loops that these links close. Constants are left out. The diagram also shows the variables of the model that these links join to `people`: `births`.

### Stock-and-flow diagram

![Aging chain: Stock-and-flow diagram](../assets/patterns/aging_chain_sfd.svg)

`m.diagram(expand="people")` opens the module; without `expand` a module is one box with its ports.

## Ports

| Port | Direction | Unit |
|---|---|---|
| `inflow` | input | `people/year` |
| `total` | output | `people` |
| `outflow` | output | `people/year` |

A port is a member of the module: `people.total` in results and equations, and `s.total` on the module that the function returns. The units are those of the example.

## Equations

The members of `people` as the example defines them, with names written as inside the module. A parameter given as a number is a constant, to change in `m.run({"people.residence_time_young": ...})`.

| Member | Kind | Equation | Unit |
|---|---|---|---|
| `inflow` | input | `births` | `people/year` |
| `residence_time_young` | constant | `15` | `year` |
| `young` | stock | `INTEG(entering - aging_young, inflow * residence_time_young)` | `people` |
| `residence_time_adult` | constant | `50` | `year` |
| `adult` | stock | `INTEG(aging_young - aging_adult, young / residence_time_young * residence_time_adult)` | `people` |
| `residence_time_old` | constant | `15` | `year` |
| `old` | stock | `INTEG(aging_adult - outflow, adult / residence_time_adult * residence_time_old)` | `people` |
| `entering` | flow | `inflow` | `people/year` |
| `aging_young` | flow | `young / residence_time_young` | `people/year` |
| `aging_adult` | flow | `adult / residence_time_adult` | `people/year` |
| `outflow` | flow | `old / residence_time_old` | `people/year` |
| `total` | auxiliary | `young + adult + old` | `people` |

## Thought experiment

If people stay 25 years in the last cohort instead of 15, how many more old people are there in the end?

```python
runs = m.run({"people.residence_time_old": [15, 25]})
runs.plot("people.old")
```

![Thought experiment with Aging chain](../assets/patterns/aging_chain_experiment.png)

12,146 instead of 7,004 at the end of the run, and 10,000 instead of 6,000 once the chain has settled: in equilibrium a cohort holds its inflow, here 400 people a year, times its residence time. The run with 25 years starts with 17,500, because the chain starts in equilibrium with the residence times it is given.

## References

- Sterman, J. D. (2000). Business dynamics: Systems thinking and modeling for a complex world. Irwin/McGraw-Hill.

API reference: [`pt.aging_chain`](../reference/patterns.md#moniac.patterns.aging_chain). Back to the [structure catalog](index.md).
