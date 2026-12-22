# Co-flow

Function: `pt.coflow` · Group: Chains

A stock counts people, machines or loans; a model often needs to know something about them as well: their average skill, age or interest rate. A co-flow keeps the total of that attribute in a second stock beside the first. Whatever enters the stock adds its own attribute to the total, and whatever leaves takes the current average with it.

The average is the total divided by the stock. It moves towards the attribute of the inflow at the pace at which the stock is replaced, so a stock that turns over slowly remembers for a long time what it was made of. The stock and its flows stay in your model: the structure reads them through its input ports.

## Add it to a model

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("workforce", stop=40, dt=0.125, method="rk4", time_unit="year")
staff = m.stock("staff", 100, unit="people")
tenure = m.const("tenure", 10, unit="year")
hiring = m.flow("hiring", 10 + mn.step(20, 5), target=staff, unit="people/year")
leaving = m.flow("leaving", staff / tenure, source=staff, unit="people/year")
rookie = m.const("rookie_skill", 0.4, unit="tasks/day")
s = pt.coflow(m, "skill", quantity=staff, inflow=hiring, outflow=leaving,
              inflow_attribute=rookie, initial_average=1, attribute_unit="tasks/day")
m.run()[[staff, s.average]].sd.plot()
```

![Behaviour of Co-flow](../assets/patterns/coflow_run.png)

A staff of 100 does 1 task a day each. From year 5 the firm hires 30 people a year instead of 10, and a new hire does 0.4 tasks. The staff grows towards 300, and the average falls to 0.46 by year 15 and to 0.40 by year 40: it approaches 0.4, the skill of the people who now make up most of the staff.

The function and its defaults:

```text
pt.coflow(
    model, name,
    quantity,
    inflow,
    outflow,
    inflow_attribute,
    initial_average=None,
    unit="people",
    attribute_unit="skill",
)
```

## Structure

### Causal loop diagram

![Co-flow: Causal loop diagram](../assets/patterns/coflow_cld.svg)

The causal links that start or end at a variable of `skill`, and the feedback loops that these links close. Constants are left out. The diagram also shows the variables of the model that these links join to `skill`: `staff`, `hiring`, `leaving`.

### Stock-and-flow diagram

![Co-flow: Stock-and-flow diagram](../assets/patterns/coflow_sfd.svg)

`m.diagram(expand="skill")` opens the module; without `expand` a module is one box with its ports.

## Ports

| Port | Direction | Unit |
|---|---|---|
| `quantity` | input | `people` |
| `inflow` | input | `people/year` |
| `outflow` | input | `people/year` |
| `inflow_attribute` | input | `tasks/day` |
| `average` | output | `tasks/day` |

A port is a member of the module: `skill.average` in results and equations, and `s.average` on the module that the function returns. The units are those of the example.

## Equations

The members of `skill` as the example defines them, with names written as inside the module. A parameter given as a number is a constant, to change in `m.run({"skill.initial_average": ...})`.

| Member | Kind | Equation | Unit |
|---|---|---|---|
| `quantity` | input | `staff` | `people` |
| `inflow` | input | `hiring` | `people/year` |
| `outflow` | input | `leaving` | `people/year` |
| `inflow_attribute` | input | `rookie_skill` | `tasks/day` |
| `initial_average` | constant | `1` | `tasks/day` |
| `total_attribute` | stock | `INTEG(attribute_in - attribute_out, initial_average * quantity)` | `tasks/day*people` |
| `average` | auxiliary | `total_attribute / quantity` | `tasks/day` |
| `attribute_in` | flow | `inflow * inflow_attribute` | `tasks/day*people/year` |
| `attribute_out` | flow | `outflow * average` | `tasks/day*people/year` |

## Thought experiment

Training doubles the skill of a new hire to 0.8. How much of the fall of the average does that prevent?

```python
runs = m.run({"rookie_skill": [0.4, 0.8]})
runs.plot(s.average)
```

![Thought experiment with Co-flow](../assets/patterns/coflow_experiment.png)

Two thirds of it. The average ends at 0.80 instead of 0.40. The gap to the old average of 1 is the gap of the inflow, diluted by the people who were there before, so it scales with 1 minus the skill of a new hire.

## References

- Sterman, J. D. (2000). Business dynamics: Systems thinking and modeling for a complex world. Irwin/McGraw-Hill.
- Hines, J. (2005). Molecules of structure: Building blocks for system dynamics models (Version 2.02). LeapTec and Ventana Systems.

API reference: [`pt.coflow`](../reference/patterns.md#moniac.patterns.coflow). Back to the [structure catalog](index.md).
