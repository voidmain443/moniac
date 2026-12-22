# Choose an integrator and a time step

A stock is the integral of its flows, and moniac computes that integral in steps. The
integration method and the time step `dt` decide how close the steps come to the exact
answer. This guide shows how to pick both and how to check the choice.

In short:

- Start with Euler and a `dt` well below the shortest time constant, then run
  `mn.dt_test`. If it passes, keep Euler.
- If it fails and a smaller `dt` makes the model too slow, use `rk4`.
- For a smooth nonlinear model with rates that become very steep, use an adaptive solver
  such as `rk45`, and check it against a second solver.
- A model with random numbers, `DELAY_FIXED`, `DELAY_CONVEYOR`, `QUEUE_FIFO`, `SAMPLE_IF_TRUE`,
  `TIME_STEP` or short pulses
  needs a fixed step: keep Euler.

## The methods

| Method | Kind | Notes |
|---|---|---|
| `euler` | Fixed step, first order | The default, and Vensim's default. Error halves when `dt` halves. |
| `rk2` | Fixed step, second order (Heun) | Two evaluations per step. |
| `rk4` | Fixed step, fourth order | Four evaluations per step; error falls 16-fold when `dt` halves. |
| `rk45`, `rk23`, `dop853` | Adaptive, explicit | SciPy's `solve_ivp`; the solver picks its own steps. |
| `radau`, `bdf`, `lsoda` | Adaptive, for stiff models | For models that mix very fast and very slow time constants. |

The adaptive solvers keep the estimated error of each step below a relative tolerance of
10⁻⁶ and an absolute tolerance of 10⁻⁹. For them `dt` only sets how often results are
saved.

## Set the method

The method is a setting of the model, and any run can override it:

```python
import moniac as mn

m = mn.Model("adjust", stop=20, dt=1, time_unit="week", method="euler")
inventory = m.stock("inventory", 0, unit="units")
goal = m.const("goal", 100, unit="units")
adjustment_time = m.const("adjustment_time", 2, unit="week")
m.flow("adjustment", (goal - inventory) / adjustment_time, target=inventory, unit="units/week")

m.run(method="rk4", dt=0.5)      # this run only
```

In a model file the method goes on the `@sim` line (`@sim stop=20 dt=1 method=rk4`) or in
the front matter (`method: rk45`). The [SD-Markdown reference](../language.md#simulation-settings)
lists the settings.

## Choose `dt`

The step has to be short compared with the fastest process in the model: the shortest
adjustment time, delay or lifetime. For an n-th order delay each of the n stages counts, so
a third-order delay of 6 weeks has stages of 2 weeks. A common rule is a `dt` of a quarter
to a tenth of that time; the test below says whether it is enough for your model.

A step that is too long can change the behaviour, not only the numbers. In this
first-order goal-seeking structure, Euler multiplies the gap to the goal by
`1 − dt / adjustment_time` at every step. With an adjustment time of 0.8 weeks and a step
of one week that factor is −0.25, so inventory jumps past its goal and swings back, which
the model itself never does:

```python
m.run(adjustment_time=0.8)[inventory].head(4)   # 0, 125, 93.75, 101.56
```

Below `dt = adjustment_time` the gap shrinks without overshooting, between one and two
adjustment times it oscillates, and beyond two it grows without limit.

## Test the step with `dt_test` { #dt-test }

`mn.dt_test` runs the model with `dt` and again with `dt / 2` and compares the two runs at
the times of the first. For each variable it reports the largest difference divided by the
variable's largest absolute value, and `ok` is true when that stays below 1%:

```python
mn.dt_test(m)                    # dt = 1: inventory changes by 6.6%, not ok
mn.dt_test(m, dt=0.125)          # 0.6%: ok
mn.dt_test(m, method="rk4")      # rk4 at dt = 1: 0.03%, ok
```

With Euler this model passes once the step is a sixteenth of the adjustment time (an eighth
is not enough), while `rk4` passes with a step half as long as the adjustment time, at four
evaluations per step.
`dt_test` also takes `columns=` (only these variables), `params=` (test another
parameter set), `factor=` (divide `dt` by more than 2) and `tolerance=`. Run it again after
a change of parameters: a shorter adjustment time needs a shorter step.

## Adaptive solvers

When a rate becomes very steep in part of the state space, a fixed step that is fine
elsewhere can be far too long there. Keen's model of debt and the business cycle is such a
case: its Phillips curve, `phi1 / (1 - employment_rate) ** 2 - phi0`, grows without bound as
employment approaches 1. With fixed-step `rk4` at `dt = 0.05` the model reaches the
opposite conclusion from the published one, so the library model uses `rk45`. The
[explanation page](../explanation/integration-stability.md) goes through that case.

`dt_test` cannot check an adaptive solver, because halving `dt` only changes how often the
results are saved, so it refuses one with a `SimulationError`. Compare two solvers instead,
for example an explicit one and one for stiff models:

```python
keen = mn.load("keen_minsky")                 # the library model sets method: rk45
watch = ["wage_share", "employment_rate", "debt_ratio"]
{method: keen.run(method=method)[watch].iloc[-1].round(3).to_dict() for method in ("rk45", "radau")}
```

Both end at the good equilibrium the paper reports: a wage share of 0.836, employment of
0.969 and a debt ratio of 0.07.

## When to keep a fixed step

Adaptive solvers cannot run every model. These cases need a fixed step:

- Random functions draw one number per step, and `DELAY_FIXED`, `DELAY_CONVEYOR`,
  `QUEUE_FIFO`, `SAMPLE_IF_TRUE` and `TIME_STEP` are defined on the steps. An adaptive solver refuses such a model with a
  `SimulationError` that names the function.
- Time functions that switch on and off (`STEP`, `PULSE`, `PULSE_TRAIN`) are timed for the
  steps of a fixed-step run. An adaptive solver can step over a short pulse without seeing
  it, and the intermediate stages of `rk2` and `rk4` can see a switch half a step early or
  late. In a model driven by pulses, use Euler, or check that the stock received the whole
  pulse (the example below).
- A model written as a difference equation, such as the Godley–Lavoie SIM model in the
  library, has the period built in: Euler with `dt = 1` is the model itself, not an
  approximation of it.
- `m.simulator()` and `mn.DecisionGame` advance one step at a time with `euler`, `rk2` or
  `rk4`. A model set to an adaptive solver runs with `rk4` there, at the model's `dt`, so
  check that step with `mn.dt_test(model, method="rk4")` first.
- A model imported from Vensim gives Vensim's numbers with Euler at the same `dt`, which
  makes the comparison in [Import a Vensim, Stella or XMILE model](import-vensim.md) simple.

A pulse of 100 per time unit that lasts 0.25 time units should add 25 to a stock:

```python
shock = mn.Model("shock", stop=10, dt=0.25)
received = shock.stock("received", 0)
shock.flow("delivery", 100 * mn.pulse(3, 0.25), target=received)
shock.run()["received"].iloc[-1]                 # 25.0
shock.run(method="rk45")["received"].iloc[-1]    # 0.0: the solver stepped over the pulse
```
