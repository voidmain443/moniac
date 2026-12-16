# Simulation

This page defines how a model runs: the times it is computed at, how it starts, the order of
its equations within a step, what each integration method computes, and what a run
returns. In the formulas, `s[k]` is the vector of stock values at step `k`, `t[k]` the time
of that step, and `f(t, s)` the vector of the stocks' rates of change computed from the
stocks `s` at time `t`.

## The time grid

**SEM-TIME-1**{ #SEM-TIME-1 } A run has a start, a stop, a time step `dt`, a save period and
a method, from the model's settings or the arguments of the run
([LANG-SET-3](language.md#LANG-SET-3)). `dt` must be greater than 0, the stop greater than
the start and both finite; otherwise running is an error.

**SEM-TIME-2**{ #SEM-TIME-2 } A run with `euler`, `rk2` or `rk4` computes the model at the
times `t[k] = start + k * dt` for `k = 0, 1, ..., N`, where `N` is `(stop - start) / dt`
rounded to the nearest whole number. Each time is computed from `k` this way, not by adding
`dt` step after step.

**SEM-TIME-3**{ #SEM-TIME-3 } *Provisional.* When `(stop - start) / dt` is not a whole
number, the last time is `start + N * dt`, which may lie before or after the stop by up to
half a step: with `stop = 10` and `dt = 0.35`, the last time is 10.15.

**SEM-TIME-4**{ #SEM-TIME-4 } In an equation, `time` is the time being computed, `dt` (or
`time_step`) the time step of the run, `initial_time` its start, `final_time` its stop and
`saveper` its save period.

**SEM-TIME-5**{ #SEM-TIME-5 } A fixed-step run saves every `m`-th step, where `m` is
`saveper / dt` rounded to the nearest whole number and at least 1, and it always saves the
last step: the saved steps are 0, `m`, `2m`, ... and `N`. A save period shorter than `dt`
saves every step. Without a save period, every step is saved.

**SEM-TIME-6**{ #SEM-TIME-6 } A run with an adaptive method saves at `start + j * p` for
`j = 0, 1, ...` up to the stop, and at the stop itself when that time is not among them.
`p` is the save period, or `dt` when the save period is shorter or not given.

## Initial values

**SEM-INIT-1**{ #SEM-INIT-1 } A constant's value is the value the run gives it, if it gives
one, and otherwise its definition. Computed constants are computed once before the run,
each after the constants it uses, so a run that changes a constant also changes the
computed constants that use it. A run that gives a computed constant a value replaces its
expression.

**SEM-INIT-2**{ #SEM-INIT-2 } A constant that a run gives as a time series or a function of
time takes its value at every step from that series ([SEM-RUN-4](#SEM-RUN-4)), and so does
every computed constant that uses it.

**SEM-INIT-3**{ #SEM-INIT-3 } At the start, moniac computes the initial value of every stock
(including the hidden stocks of stateful functions) and the value of every auxiliary, flow
and data variable once, each after the values it uses, with `time` equal to the start. An
initial value may therefore use the initial values of other stocks and auxiliaries
computed from them.

**SEM-INIT-4**{ #SEM-INIT-4 } An initial value may not call a stateful or a random function,
and a computed constant may use only what [LANG-DEF-6](language.md#LANG-DEF-6) allows;
anything else is an error.

**SEM-INIT-5**{ #SEM-INIT-5 } When initial values depend on each other in a cycle, or
computed constants do, running is an error that names the cycle.

## Within a step

**SEM-STEP-1**{ #SEM-STEP-1 } At each step `k`, moniac computes every auxiliary, flow, data
variable and hidden auxiliary from the stocks `s[k]` at the time `t[k]`, each after the
values it uses. Any order that respects these dependencies gives the same values. These are
the values a run records for `t[k]`.

**SEM-STEP-2**{ #SEM-STEP-2 } A stock's rate of change at a step is its `INTEG` rate, or the
sum of the flows that fill it minus the sum of the flows that drain it
([IR-ELEM-3](ir.md#IR-ELEM-3)), computed from that step's values.

**SEM-LOOP-1**{ #SEM-LOOP-1 } An algebraic loop is a cycle of auxiliaries and flows that use
one another within a step, with no stock on the way. Running a model with one is an error
that names the cycle; a hidden element appears in it as its owner, `name(…)`. A cycle that
passes through a stock, or through a stateful function whose result is a hidden stock
(`SMOOTH`, `SMOOTHI`, `SMOOTH3`, `SMOOTH3I`, `SMOOTHN`, `DELAY1`, `DELAY1I`, `DELAY3`,
`DELAY3I`, `DELAYN`, `INITIAL`, `NPV`, `PINK_NOISE`), or through `DELAY_FIXED`, is not an
algebraic loop. `TREND`, `FORECAST` and `SAMPLE_IF_TRUE` use their input within the step,
so a cycle through them is one.

## Integration methods

**SEM-INT-1**{ #SEM-INT-1 } `euler` advances the stocks with the rates at the start of the
step: `s[k+1] = s[k] + dt * f(t[k], s[k])`.

**SEM-INT-2**{ #SEM-INT-2 } `rk2` is Heun's method:
`k1 = f(t[k], s[k])`, `k2 = f(t[k] + dt, s[k] + dt * k1)` and
`s[k+1] = s[k] + dt / 2 * (k1 + k2)`.

**SEM-INT-3**{ #SEM-INT-3 } `rk4` is the classical Runge–Kutta method:
`k1 = f(t[k], s[k])`, `k2 = f(t[k] + dt/2, s[k] + dt/2 * k1)`,
`k3 = f(t[k] + dt/2, s[k] + dt/2 * k2)`, `k4 = f(t[k] + dt, s[k] + dt * k3)` and
`s[k+1] = s[k] + dt / 6 * (k1 + 2 k2 + 2 k3 + k4)`.

**SEM-INT-4**{ #SEM-INT-4 } Under `rk2` and `rk4`, each stage computes the equations again at
the stage's time and state; the values a run records are those of the first stage
([SEM-STEP-1](#SEM-STEP-1)). Some functions see a step as a whole: random functions draw
once per step ([FN-RAND-2](functions.md#FN-RAND-2)), `DELAY_FIXED` stores one input per step
([FN-FIXED-1](functions.md#FN-FIXED-1)) and `SAMPLE_IF_TRUE` updates its value once per step
([FN-SAMPLE-1](functions.md#FN-SAMPLE-1)). Time functions see the stage's time
([FN-TIME-5](functions.md#FN-TIME-5)).

**SEM-INT-5**{ #SEM-INT-5 } The adaptive methods `rk45`, `rk23`, `dop853`, `radau`, `bdf`
and `lsoda` are those of SciPy's `solve_ivp`, with a relative tolerance of 1e-6 and an
absolute tolerance of 1e-9. The values a run records are computed from the solver's
solution at the saved times. A model that uses a random function, `DELAY_FIXED`,
`SAMPLE_IF_TRUE`, or `dt` (or `time_step`) in an equation cannot run with them, and trying
is an error.

**SEM-INT-6**{ #SEM-INT-6 } When an adaptive method stops before the end, the run warns, and
the times it did not reach hold NaN.

## Values

**SEM-VAL-1**{ #SEM-VAL-1 } Values are IEEE 754 doubles, and arithmetic follows IEEE rules:
dividing by zero gives an infinity or NaN, and so do functions outside their domain,
without stopping the run.

Not met yet: arithmetic on number literals alone follows Python's integer rules, so
`1/0` and `0 ** -1` stop the run with an error, `(-8) ** (1/3)` and `10 ** 400` with a
Python error (`TypeError`, `OverflowError`). The same arithmetic on constants follows the
rule. The tests of this rule that cover these cases are marked as expected failures.

**SEM-VAL-2**{ #SEM-VAL-2 } When a run's saved values include an infinity or NaN, the run
warns once, naming the first variable and time where it appears, and returns its results.

**SEM-VAL-3**{ #SEM-VAL-3 } A comparison, `and`, `or`, `not`, `AND`, `OR` and `NOT` give 1
for true and 0 for false. Any number other than 0 counts as true.

**SEM-VAL-4**{ #SEM-VAL-4 } `IF_THEN_ELSE(c, a, b)` and `a if c else b` compute both `a`
and `b` and give `a` where `c` is true and `b` elsewhere. A value that only the branch not
taken makes infinite or NaN does not reach the result.

**SEM-VAL-5**{ #SEM-VAL-5 } `a // b` is the largest whole number not above `a / b`, and
`a % b` is `a - b * (a // b)`, which has the sign of `b`. `a ** b` is the IEEE power.

## Runs

**SEM-RUN-1**{ #SEM-RUN-1 } A run returns one row per saved time, indexed by time, and one
column per stock, flow, auxiliary and data variable, in the order of their definitions.
Constants appear only when the run asks for them, after the other columns; hidden elements
never.

**SEM-RUN-2**{ #SEM-RUN-2 } A run may give constants other values, lookups other points and
data variables their series. Giving a value to anything else is an error that suggests
close names.

**SEM-RUN-3**{ #SEM-RUN-3 } A run that gives a constant a list or array of values is an
ensemble: one run for each value, computed together. Arrays given to one run must have the
same length. In a model without random functions, every run of an ensemble gives the same
values as the single run with its values; random functions draw for each run of an
ensemble ([FN-RAND-4](functions.md#FN-RAND-4)).

**SEM-RUN-4**{ #SEM-RUN-4 } A data variable and a time-varying constant take, at each time,
the linear interpolation between the points of their series; before the first point and
after the last they hold the first and the last value. Missing values (NaN) are left out
first. Dates become decimal years.
