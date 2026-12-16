# Numerical integration and stability

A simulation does not solve a model's equations exactly. It moves the stocks forward in
steps, and every step adds a small error. Usually the error only blurs the numbers. In some
models it changes the behaviour, and in Keen's model of debt and the business cycle it
reversed the conclusion. This page explains where the error comes from, when it becomes
unstable, and what moniac does about it. [Choose an integrator and a time step](../howto/integrator.md)
is the practical side of the same topic.

## Integration in steps

A stock changes at the rate of its net flow. Euler's method, the default in moniac and in
Vensim, takes the net flow at the start of a step and holds it for the whole step:

```text
stock(t + dt) = stock(t) + dt × net_flow(t)
```

The error of one step grows with the square of `dt`, and over a fixed span of time the
errors add up to an error proportional to `dt`: halving the step halves the error. The
Runge–Kutta methods evaluate the flows at several points inside the step and combine them.
`rk4` uses four evaluations, and its error falls with the fourth power of `dt`, so halving
the step cuts the error sixteen-fold. Adaptive solvers estimate the error of each step as
they go and shorten the step where the flows change fast and lengthen it where they change
slowly.

## When the error grows: stability

Accuracy is how large the error is; stability is whether it grows from step to step. Take
the simplest balancing loop, a stock that closes its gap to a goal over an adjustment time
τ. Euler multiplies the gap by `1 − dt/τ` at every step:

- With `dt` below τ the factor is between 0 and 1, and the gap shrinks as it should.
- Between τ and 2τ the factor is negative: the stock jumps past the goal and back, an
  oscillation the model does not contain.
- Beyond 2τ the factor is below −1 and the oscillation grows without limit.

Oscillating structures are harder. Goodwin's model of the business cycle has closed cycles:
in the exact solution, every cycle reaches the same peak. Euler adds a little to the
amplitude at each step, so the cycles spiral outward:

```python
import pandas as pd

import moniac as mn

goodwin = mn.load("goodwin_cycle")              # dt = 0.05, 100 years
for method in ("rk4", "euler"):
    employment = goodwin.run(method=method)["employment_rate"]
    print(method, employment.loc[:20].max().round(4), employment.loc[80:].max().round(4))
```

With `rk4` the peak employment rate is 0.9024 in the first twenty years and in the last
twenty. With Euler at the same step it rises from 0.9061 to 0.9223. The library model uses
`rk4`, and its test checks that the model's conserved quantity changes by less than 10⁻⁹.

## When the rates become steep: the Keen model

Keen (1995) added corporate debt to Goodwin's model. Its wages follow a nonlinear Phillips
curve:

```text
wage_growth = phi1 / (1 - employment_rate) ^ 2 - phi0
```

As employment approaches 1, wage growth grows without bound. With the parameters of
Grasselli and Costa Lima (2012), wages grow about 3% a year at an employment rate of 0.97,
60% a year at 0.99, and over 500% a year at 0.9965. A step that is short enough at 3% a year
is far too long at 500%.

The model has two outcomes. Starting from employment of 75%, the economy settles at a good
equilibrium: a wage share of 0.836, employment of 0.969 and a debt ratio of 0.07. Starting
from 70%, the debt ratio grows without bound while employment and the wage share collapse.
Grasselli and Costa Lima showed both, and the library model reproduces them, with an
adaptive solver:

```python
keen = mn.load("keen_minsky")                   # method: rk45
rows = {}
for label, settings in {"rk45": {}, "rk4, dt = 0.05": {"method": "rk4", "dt": 0.05}}.items():
    for start in (0.75, 0.70):
        run = keen.run(initial_employment=start, saveper=0.05, **settings)
        rows[(label, start)] = {
            "peak_wage_share": run["wage_share"].loc[:3].max(),
            "final_employment": run["employment_rate"].iloc[-1],
            "final_debt_ratio": run["debt_ratio"].iloc[-1],
        }
pd.DataFrame(rows).T
```

| Method | Initial employment | Peak wage share, first 3 years | Employment at year 300 | Debt ratio at year 300 |
|---|---|---|---|---|
| `rk45` | 0.75 | 1.16 | 0.969 | 0.07 |
| `rk45` | 0.70 | 1.20 | 0.000 | 5.4 million |
| `rk4`, `dt = 0.05` | 0.75 | 1.51 | 0.000 | 2.9 million |
| `rk4`, `dt = 0.05` | 0.70 | 1.08 | 0.969 | 0.07 |

With fixed-step `rk4` at `dt = 0.05` the conclusion is reversed: the economy that should
recover collapses, and the one that should collapse recovers. Euler does worse: even at
`dt = 0.001`, 300,000 steps, both runs collapse.

The first column shows where it goes wrong. Both economies start with high profits and an
investment boom that drives employment above 0.99 in about a year. Wages then grow
so fast that the wage share rises above 1 before the boom ends, and how high it rises
decides the rest of the run. In the `rk45` runs the peak is 1.16 for the economy that
recovers and 1.20 for the one that collapses. Fixed-step `rk4` misses both peaks, by 0.35
upwards from 75% and by 0.12 downwards from 70%, each enough to cross to the other outcome.
The error is made in a few steps of the first boom, but the model carries it for 300 years.

## The warning was there

The time step test would have caught it. Halving the step changes each of the three stocks
of the `rk4` run by 80% to 100% of its largest value:

```python
mn.dt_test(keen, method="rk4", dt=0.05, columns=["wage_share", "employment_rate", "debt_ratio"])
```

A conclusion that changes with the method or the step is a property of the numerics, not of
the model, until a finer calculation confirms it. Before reporting a result from a model with
steep or strongly nonlinear rates, either pass `dt_test` with a fixed-step method or compare
two adaptive solvers.

## What moniac does about it

After this case moniac added SciPy's adaptive solvers (`rk45`, `rk23`, `dop853`, `radau`,
`bdf` and `lsoda`), and the Keen model in the library runs with `rk45`. Its test checks the
good equilibrium reported by Grasselli and Costa Lima and the debt explosion from 70%
employment, so a change in the integrators that reverses the result again fails the test.

Euler stays the default. It is what Vensim uses, so imported models give the same numbers;
it is simple enough for students to follow by hand; and it works with every function. Random
numbers, `DELAY_FIXED` and `SAMPLE_IF_TRUE` are defined on the steps of a fixed-step run, and
an adaptive solver refuses a model that uses them. Each library model names the method its
behaviour needs, in the `method` key of its front matter.

## References

- Keen, S. (1995). Finance and economic breakdown: Modeling Minsky's "financial instability
  hypothesis". *Journal of Post Keynesian Economics*, 17(4), 607–635.
  <https://doi.org/10.1080/01603477.1995.11490053>
- Grasselli, M. R., & Costa Lima, B. (2012). An analysis of the Keen model for credit
  expansion, asset price bubbles and financial fragility. *Mathematics and Financial
  Economics*, 6(3), 191–210. <https://doi.org/10.1007/s11579-012-0071-8>
