# Goal seeking

Function: `pt.goal_seeking` · Group: Growth and adjustment

The stock changes by a fixed fraction of the gap between a goal and itself. A large gap gives a fast correction and a small gap a slow one, so the stock approaches the goal quickly at first and ever more slowly later, without overshooting. This is the balancing loop in its simplest form: a room that is heated, an inventory that is topped up, a workforce that is hired towards a target. `adjustment_time` is the time in which the gap would close if the correction kept its first speed.

## Add it to a model

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("heating", stop=20, dt=0.25, method="rk4", time_unit="hour")
s = pt.goal_seeking(m, "room", goal=22, initial=10, adjustment_time=3, unit="degrees")
m.run()[[s.state, s.goal]].sd.plot()
```

![Behaviour of Goal seeking](../assets/patterns/goal_seeking_run.png)

The room starts at 10 degrees with a goal of 22. After one adjustment time (3 hours) it is at 17.6 degrees: 63% of the gap is closed. It is within 5% of the gap after 9.0 hours, three adjustment times.

The function and its defaults:

```text
pt.goal_seeking(
    model, name,
    goal,
    initial=0,
    adjustment_time=5,
    unit="units",
)
```

## Structure

### Causal loop diagram

![Goal seeking: Causal loop diagram](../assets/patterns/goal_seeking_cld.svg)

The causal links that start or end at a variable of `room`, and the feedback loops that these links close. Constants are left out.

### Stock-and-flow diagram

![Goal seeking: Stock-and-flow diagram](../assets/patterns/goal_seeking_sfd.svg)

`m.diagram(expand="room")` opens the module; without `expand` a module is one box with its ports.

## Ports

| Port | Direction | Unit |
|---|---|---|
| `goal` | input | `degrees` |
| `state` | output | `degrees` |
| `adjustment` | output | `degrees/hour` |

A port is a member of the module: `room.state` in results and equations, and `s.state` on the module that the function returns. The units are those of the example.

## Equations

The members of `room` as the example defines them, with names written as inside the module. A parameter given as a number is a constant, to change in `m.run({"room.initial": ...})`.

| Member | Kind | Equation | Unit |
|---|---|---|---|
| `goal` | input | `22` | `degrees` |
| `initial` | constant | `10` | `degrees` |
| `adjustment_time` | constant | `3` | `hour` |
| `state` | stock | `INTEG(adjustment, initial)` | `degrees` |
| `gap` | auxiliary | `goal - state` | `degrees` |
| `adjustment` | flow | `gap / adjustment_time` | `degrees/hour` |

## Thought experiment

If the heating is twice as strong (half the adjustment time), is the room warm twice as soon?

```python
runs = m.run({"room.adjustment_time": [1.5, 3, 6]})
runs.plot(s.state)
```

![Thought experiment with Goal seeking](../assets/patterns/goal_seeking_experiment.png)

Yes. The room is within 5% of the gap after 4.5, 9.0 and 18.0 hours for adjustment times of 1.5, 3 and 6 hours: always three adjustment times. The shape of the curve stays the same and only its time axis is stretched.

## References

- Sterman, J. D. (2000). Business dynamics: Systems thinking and modeling for a complex world. Irwin/McGraw-Hill.

API reference: [`pt.goal_seeking`](../reference/patterns.md#moniac.patterns.goal_seeking). Back to the [structure catalog](index.md).
