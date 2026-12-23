# Built-in functions

This page defines every built-in function. Formulas use `t` for the time
being computed, `dt` for the time step and `start` for the start of the run. Functions with
memory are defined by the hidden stocks they add to the model; those stocks are integrated
with the model's method like any other stock.

## Calls

**FN-CALL-1**{ #FN-CALL-1 } A call `f(...)` calls the lookup named `f`, if the model has
one; otherwise the built-in function whose name is `f` in any case; otherwise the macro
named `f` ([LANG-MACRO-2](language.md#LANG-MACRO-2)); otherwise a Python function that the
model was given under the name `f`. Calling anything else is an error:
an unknown name suggests close ones, and calling a variable that is not a lookup says so.

**FN-CALL-2**{ #FN-CALL-2 } Each built-in function takes the number of arguments its entry
below shows (`MIN`, `MAX`, `AND` and `OR` take any number from the one shown, and an argument in
square brackets may be left out); another number is an error that names the function. A
lookup takes one argument.

**FN-CALL-3**{ #FN-CALL-3 } Pure functions, lookups, the functions of a lookup
([FN-LOOKUP-5](#FN-LOOKUP-5) to [FN-LOOKUP-7](#FN-LOOKUP-7)) and the functions over
dimensions may appear in every equation, initial value and computed constant. Time
functions and `GET_DATA_AT_TIME` may appear in equations and initial values;
random and stateful functions and `WITH_LOOKUP` only in the equations of auxiliaries and
flows and in `INTEG` rates; `INTEG` only as a whole stock definition. Any other use is an
error. The stateful functions are those of [FN-STATE-1](#FN-STATE-1).

**FN-CALL-4**{ #FN-CALL-4 } The smoothing and delay functions, `DELAY_FIXED`,
`DELAY_CONVEYOR`, `QUEUE_FIFO`, `TREND`, `FORECAST` and `NPV` take no comparison where
they expect a time, an initial value, an order, a rate, a capacity or a factor; a
comparison there is an error that shows the arguments in order. Arguments have no names ([LANG-EXPR-4](language.md#LANG-EXPR-4)), so
`SMOOTH(x, time=3)` is `SMOOTH(x, time == 3)` and is refused. Comparisons remain arguments
everywhere else: as conditions, as inputs and inside arithmetic.

**FN-CALL-5**{ #FN-CALL-5 } The first argument of `LOOKUP_FORWARD`, `LOOKUP_BACKWARD`,
`LOOKUP_INVERT` and `LOOKUP_AREA` is the name of a lookup, and the first argument of
`GET_DATA_AT_TIME` is the name of a data variable. Anything else there is an error that
names the function and shows the argument. These are the only places where the name of a
lookup stands without an input.

## Pure functions

**FN-MATH-1**{ #FN-MATH-1 } These functions compute their definition in IEEE doubles;
outside its domain the result is NaN or an infinity ([SEM-VAL-1](semantics.md#SEM-VAL-1)).
`ABS`, `SQRT`, `SIGN`, `INTEGER`, `MIN` and `MAX` give the exact result rounded to the
nearest double. The logarithms, `EXP`, `POWER` and the trigonometric functions give a
result within a few units in the last place of that, as the platform's math library
computes it, so their last digit may differ from one platform to another.

| Function | Result | Python API |
|---|---|---|
| `ABS(x)` | `\|x\|` | `abs(x)` |
| `EXP(x)` | `e^x` | `mn.exp` |
| `LN(x)` | natural logarithm | `mn.log(x)` |
| `LOG(x, b)` | `LN(x) / LN(b)` | `mn.log(x, b)` |
| `LOG10(x)` | logarithm to base 10 | `mn.log10` |
| `SQRT(x)` | square root | `mn.sqrt` |
| `SIN`, `COS`, `TAN`, `ARCSIN`, `ARCCOS`, `ARCTAN`, `TANH` | trigonometric functions, in radians | `mn.sin` and the like |
| `SIGN(x)` | −1, 0 or 1 | `mn.sign` |
| `INTEGER(x)` | `x` with its fraction removed, toward zero | `mn.trunc` |
| `POWER(a, b)` | `a ** b` in double precision | `a ** b` |
| `MIN(a, b, ...)`, `MAX(a, b, ...)` | the smallest or largest argument | `mn.minimum`, `mn.maximum` |

**FN-MATH-2**{ #FN-MATH-2 } `XIDZ(a, b, x)` is `x` where `b` is 0 and `a / b` elsewhere;
`ZIDZ(a, b)` is `XIDZ(a, b, 0)`. Python: `mn.xidz`, `mn.zidz`.

**FN-MATH-3**{ #FN-MATH-3 } `QUANTUM(x, q)` is `q * INTEGER(x / q)` when `q` is greater than
0, and `x` otherwise. Python: `mn.quantum`.

**FN-MATH-4**{ #FN-MATH-4 } *Provisional.* `MODULO(a, b)` is `a % b`
([SEM-VAL-5](semantics.md#SEM-VAL-5)): its sign is that of `b`, so `MODULO(-9.1, 3)` is
2.9. Python: `a % b`.

**FN-MATH-5**{ #FN-MATH-5 } *Provisional.* `ROUND(x)` rounds to the nearest whole number,
and a value halfway between two goes to the even one: `ROUND(2.5)` is 2 and `ROUND(3.5)`
is 4. Python: `mn.round`.

**FN-MATH-6**{ #FN-MATH-6 } `MIN` and `MAX` are NaN when an argument is NaN, whatever the
number and the order of the arguments, in a single run as in an ensemble and with
dimensions; `VMIN` and `VMAX` ([FN-DIM-1](#FN-DIM-1)) do the same with a value that is NaN.
A guard such as `MAX(0, x)` therefore shows a NaN of `x` and does not turn it into 0. Of a
zero and a minus zero, `MIN` and `VMIN` give the minus zero and `MAX` and `VMAX` the zero,
again in any order and form, as `minimum` and `maximum` of IEEE 754-2019 do. The sign shows
in a division: with `x = 0`, `1 / MIN(x, -x)` is minus infinity.

**FN-LOGIC-1**{ #FN-LOGIC-1 } `IF_THEN_ELSE(c, a, b)` is defined by
[SEM-VAL-4](semantics.md#SEM-VAL-4); `AND(a, ...)` is true when all its arguments are,
`OR(a, ...)` when any is, and `NOT(a)` when `a` is not ([SEM-VAL-3](semantics.md#SEM-VAL-3)).
Python: `mn.where`, `&`, `|`, `~`.

## Time functions

**FN-TIME-1**{ #FN-TIME-1 } `STEP(h, t0)` is `h` when `t + dt/2 > t0` and 0 otherwise. A
start between two steps therefore goes to the nearer step. Python: `mn.step`.

**FN-TIME-2**{ #FN-TIME-2 } `PULSE(t0, w)` is 1 when `t + dt/2 > t0` and
`t + dt/2 < t0 + max(w, dt)`, and 0 otherwise: a pulse lasts at least one step. Python:
`mn.pulse`.

**FN-TIME-3**{ #FN-TIME-3 } `PULSE_TRAIN(t0, w, every, end)` with `every` greater than 0 is
1 when `t + dt/2 > t0` and `(t + dt/2 - t0) % every < max(w, dt)`, before `end`
([FN-TIME-4](#FN-TIME-4)), and 0 otherwise. With `every` at most 0 it is `PULSE(t0, w)`,
whatever `end` is. Python: `mn.pulse_train`.

**FN-TIME-4**{ #FN-TIME-4 } *Provisional.* `PULSE_TRAIN` with `every` greater than 0 is 0
when `t >= end`: a pulse that starts before `end` stops at `end`.

**FN-TIME-5**{ #FN-TIME-5 } `RAMP(slope, t0, t1)` is `slope * (min(t, t1) - t0)` when
`t > t0` and 0 otherwise; without `t1` it does not stop rising. A `slope` or a `t1` of NaN
gives NaN from the first time after `t0` on; no time is after a `t0` of NaN, which gives 0.
Python: `mn.ramp`.

**FN-TIME-6**{ #FN-TIME-6 } *Provisional.* Under `rk2` and `rk4`, time functions are
computed at the times of the stages, so a pulse's effect on a stock depends on the
method: `100 * PULSE(3, 1)` flowing into a stock at `dt = 0.25` adds 100 under `euler` and
`rk2`, and 83.3 under `rk4`.

**FN-TIME-7**{ #FN-TIME-7 } *Provisional.* Under an adaptive method, `dt/2` in the time
functions is replaced by 1e-9 times the length of the run (at least 1e-9), so they switch
at their times. The solver computes the rates only at the times it chooses and may step
over a pulse entirely, depending on the pulse and on the length of the run: from 0 to 10
with `dt = 0.25`, `100 * PULSE(3, 0.25)` flowing into a stock adds nothing under `rk45`
instead of 25, and `100 * PULSE(3, 1)` adds 100 under `rk45` and nothing under `lsoda`.

## Lookups

**FN-LOOKUP-1**{ #FN-LOOKUP-1 } A lookup sorts its points by `x`. Its value at `x` is the
linear interpolation between the two neighbouring points; below the first point it is the
first `y`, above the last point the last `y`. A lookup of one point is that point's `y`
everywhere.

**FN-LOOKUP-2**{ #FN-LOOKUP-2 } A lookup with `extrapolate` (IR and Python API only)
extends its first and last segments instead of holding the end values.

**FN-LOOKUP-3**{ #FN-LOOKUP-3 } `WITH_LOOKUP(x, table)` is the lookup of the table's points
at `x`. Python: `mn.interp(x, xs, ys)`.

**FN-LOOKUP-4**{ #FN-LOOKUP-4 } A run may give a lookup other points; the run then uses
them instead of the model's ([SEM-RUN-2](semantics.md#SEM-RUN-2)).

**FN-LOOKUP-5**{ #FN-LOOKUP-5 } `LOOKUP_FORWARD(table, x)` is the `y` of the first point of
the lookup `table` at or after `x`, and the last `y` when `x` is after the last point.
`LOOKUP_BACKWARD(table, x)` is the `y` of the last point at or before `x`, and the first
`y` when `x` is before the first point. Neither interpolates: between two points the first
gives the `y` of the later one and the second the `y` of the earlier one, and at a point
both give its `y`. An `x` of infinity is past the last point, an `x` of minus infinity
before the first, and an `x` of NaN gives NaN. Python: `mn.lookup_forward(table, x)`,
`mn.lookup_backward(table, x)`.

**FN-LOOKUP-6**{ #FN-LOOKUP-6 } `LOOKUP_INVERT(table, y)` is the smallest `x` at which the
points of the lookup and the straight lines between them give `y`. Where a flat stretch
gives `y`, it is the `x` at which the stretch starts. A `y` above the highest point gives
the `x` of the first of the highest points, and a `y` below the lowest point the `x` of
the first of the lowest points; infinity and minus infinity are such values. A `y` of NaN
gives NaN. The function reads the points alone: `extrapolate`
([FN-LOOKUP-2](#FN-LOOKUP-2)) does not change it. Python: `mn.lookup_invert(table, y)`.

**FN-LOOKUP-7**{ #FN-LOOKUP-7 } `LOOKUP_AREA(table, a, b)` is the integral from `a` to `b`
of the lookup as [FN-LOOKUP-1](#FN-LOOKUP-1) and [FN-LOOKUP-2](#FN-LOOKUP-2) define it:
the area under the straight lines between the points, and under the held or extended
ends outside them. It is 0 when `a` equals `b`, and minus the area from `b` to `a` when
`b` is less than `a`. With a bound at infinity the area is infinite where the lookup ends
at a height other than 0 and finite where it ends at 0; a bound of NaN gives NaN. Python:
`mn.lookup_area(table, a, b)`.

## Data

**FN-DATA-1**{ #FN-DATA-1 } `GET_DATA_AT_TIME(data, t)` is the value of the data variable
`data` at the time `t`, where the variable itself is its value at the time of the step: the
linear interpolation between the two neighbouring times of its series, the first value
before the first time and the last value after the last, which covers `t` of infinity and
minus infinity. A `t` of NaN gives NaN. For a data variable that a run gives as a Python
function of time, it is that function at `t`; for one given as a number, that number.
Python: `mn.get_data_at_time(data, t)`.

## Functions with memory

**FN-STATE-1**{ #FN-STATE-1 } Each call of `SMOOTH`, `SMOOTHI`, `SMOOTH3`, `SMOOTH3I`,
`SMOOTHN`, `DELAY1`, `DELAY1I`, `DELAY3`, `DELAY3I`, `DELAYN`, `TREND`, `FORECAST`,
`INITIAL`, `NPV` and `PINK_NOISE` adds its own hidden stocks, defined below, and its value
is computed from them. Each call of `DELAY_FIXED`, `SAMPLE_IF_TRUE`, `DELAY_CONVEYOR` and
`QUEUE_FIFO` keeps its own stored values instead, and `ACTIVE_INITIAL` keeps nothing: it
stands with these functions because of where it may appear
([FN-CALL-3](#FN-CALL-3)). Two calls never share state. An argument that is not a name or a
number becomes a hidden auxiliary, computed at every step; an argument that gives an
initial value is used at the start.

**FN-STATE-2**{ #FN-STATE-2 } The calls of these functions add at most 20,000 hidden
elements to one model in all. The number is counted in the expanded IR
([IR-EXP-1](ir.md#IR-EXP-1)): every hidden stock and hidden auxiliary that a call adds. A
`SMOOTHN` of order `n` adds `n` and a `DELAYN` `2n`, a stock and what it passes on for
each stage, besides the hidden auxiliaries of the arguments. The call that would pass the
number is an error that names its variable, the function and the limit. The stages of a
`SMOOTHN` and of a `DELAYN` are counted from the order, so the error comes before the call
adds an element. The elements that the calls of macros copy have their own limit
([SEM-MACRO-3](semantics.md#SEM-MACRO-3)).

**FN-SMOOTH-1**{ #FN-SMOOTH-1 } `SMOOTHN(x, τ, init, n)` adds `n` stocks `S1 ... Sn`, each
starting at `init`, with rates `(S(i-1) - Si) / (τ / n)`, where `S0` is `x`. Its value is
`Sn`. `SMOOTH(x, τ)` is `SMOOTHN(x, τ, x, 1)`, `SMOOTHI(x, τ, init)` is
`SMOOTHN(x, τ, init, 1)`, `SMOOTH3(x, τ)` is `SMOOTHN(x, τ, x, 3)` and `SMOOTH3I(x, τ, init)`
is `SMOOTHN(x, τ, init, 3)`. Python: `mn.smooth(x, τ, initial=, order=)`.

**FN-SMOOTH-2**{ #FN-SMOOTH-2 } The order `n` of `SMOOTHN` and `DELAYN` is a whole number of
at least 1, written as a number or as the name of a constant with a number for its value;
anything else is an error. A constant with dimensions gives an order when all its elements
have the same value. A run that gives the constant another value
([SEM-RUN-2](semantics.md#SEM-RUN-2)) has that value for its order and gives the numbers of
the model written with it; the value must meet the same conditions, the limit of
[FN-STATE-2](#FN-STATE-2) included, and the error names the constant and the function. An
order is a number of hidden stocks and so a part of the structure: it cannot vary in time,
and it cannot change while a simulation is under way.

**FN-DELAY-1**{ #FN-DELAY-1 } `DELAYN(x, τ, init, n)` adds `n` stocks `L1 ... Ln`, each
starting at `init * τ / n` with `τ` at the start. Stage `i` passes on `Oi = Li / (τ / n)`,
and its rate is `O(i-1) - Oi`, where `O0` is `x`. Its value is `On`. What flows in and has
not come out is the sum of the stocks, so a material delay loses nothing.
`DELAY1(x, τ)` is `DELAYN(x, τ, x, 1)`, `DELAY1I(x, τ, init)` is `DELAYN(x, τ, init, 1)`,
`DELAY3(x, τ)` is `DELAYN(x, τ, x, 3)` and `DELAY3I(x, τ, init)` is
`DELAYN(x, τ, init, 3)`. Python: `mn.delay(x, τ, initial=, order=)`.

**FN-DELAY-2**{ #FN-DELAY-2 } *Provisional.* The smoothing and delay functions divide by
`τ / n` as written: a time of 0 gives infinite or NaN values with a warning, and a negative
time makes the value move away from the input without a warning.

**FN-FIXED-1**{ #FN-FIXED-1 } `DELAY_FIXED(x, τ, init)` stores the input `x` once per step
(under `rk2` and `rk4`, from the first stage). Its value at `t` is `init` while
`t - τ` is before the start, and otherwise the input at `t - τ`. It reads `τ` at every
step. Python: `mn.delay_fixed`.

**FN-FIXED-2**{ #FN-FIXED-2 } *Provisional.* When `t - τ` falls between two steps, the
value is the linear interpolation of the inputs stored at those steps, and a `τ` that
changes during the run is read at every step as it is. The function does not read the input
of the step itself, so that a cycle through it is not an algebraic loop
([SEM-LOOP-1](semantics.md#SEM-LOOP-1)). The shortest delay is therefore one step: a `τ`
above 0 and under one step, and a `τ` of 0 or less, minus infinity included, give the input
of the previous step. With `dt = 0.25` and `x = TIME`, `DELAY_FIXED(x, 0.1, -1)` gives -1,
0, 0.25, 0.5, 0.75. A `τ` of infinity gives `init` at every step, and a `τ` of NaN gives
NaN. At the first step, before which no input is stored, the value is `init` whatever `τ`
is.

**FN-CONVEYOR-1**{ #FN-CONVEYOR-1 } `DELAY_CONVEYOR(x, τ, init[, capacity])` is a belt that
material rides for a fixed time: its value is the outflow, what leaves the belt per unit
of time. With `n` the length of the belt in steps ([FN-CONVEYOR-2](#FN-CONVEYOR-2)), the
outflow at step `k` is `init` for `k < n` and otherwise what the belt took in per unit of
time at step `k - n`. Without a capacity the belt takes in `x`. The belt takes in once
per step (under `rk2` and `rk4`, from the first stage), so every stage of a step sees
the same outflow, and a cycle through the function is not an algebraic loop
([SEM-LOOP-1](semantics.md#SEM-LOOP-1)). An `x` below 0, infinite or NaN rides the belt as
it is. Python: `mn.delay_conveyor(x, time, initial=0, capacity=None)`.

The function gives the outflow, not what is on the belt. The amount on the belt and in
front of it is a stock that the modeller writes, with the inflow `x` and the function as
its outflow; it starts at `init * τ`, and the time that material waits follows from it:

```
stock in_transit = start_rate * transit_time
flow arriving: -> in_transit = orders
flow leaving: in_transit -> = DELAY_CONVEYOR(orders, transit_time, start_rate)
aux time_in_transit = ZIDZ(in_transit, leaving)
```

**FN-CONVEYOR-2**{ #FN-CONVEYOR-2 } *Provisional.* The length of the belt is read once, at
the start: `τ / dt` rounded to the nearest whole number, halfway cases to the even one,
and at least 1. A `τ` that is no whole number of steps is therefore rounded, a `τ` of 0 or
less gives one step, and a `τ` that changes during the run has no effect after the start.
A length of more than 10,000,000 steps, an infinite `τ` above 0 and a `τ` of NaN are errors
that name `DELAY_CONVEYOR`, raised before the belt is laid. In an ensemble, and with
dimensions, every run and element has a belt of its own length.

**FN-CONVEYOR-3**{ #FN-CONVEYOR-3 } With a `capacity`, the amount on the belt, in the unit
of `x` times time, does not rise above it. The belt starts with `init * n * dt` on it and
nothing waiting in front of it. At each step, with `out` the outflow of the step, the
room is `max((capacity - belt) / dt + out, 0)`, the belt takes in
`taken = min(x + waiting / dt, room)`, and then `belt` grows by `dt * (taken - out)` and
`waiting` by `dt * (x - taken)`. What does not fit waits and is taken in first, before
later input, as soon as there is room. A belt that starts above its capacity takes in
only what brings it up to the capacity once the outflow has left. With a capacity of 0 or
less, and an `init` and an input that are not below 0, the belt takes in nothing, so the
outflow is 0 once the starting amount has left; an `init` below 0 starts the belt below 0,
and there is room on it up to the capacity as on any other belt. An infinite
capacity is no capacity; a capacity of NaN gives a NaN outflow from step `n` on. The
capacity is read at every step.

**FN-CONVEYOR-4**{ #FN-CONVEYOR-4 } Without a capacity and with a `τ` that is a whole
number of steps, `DELAY_CONVEYOR(x, τ, init)` gives what `DELAY_FIXED(x, τ, init)` gives
([FN-FIXED-1](#FN-FIXED-1)).

**FN-QUEUE-1**{ #FN-QUEUE-1 } `QUEUE_FIFO(x, rate[, init])` is a queue that lets at most
`rate` pass per unit of time: its value is the outflow. The queue starts with `init`
waiting, 0 when left out. At each step the outflow is
`min(max(rate, 0), waiting / dt + x)`, and then `waiting` grows by `dt * (x - outflow)`.
An empty queue therefore passes on what arrives within the step, up to the rate, and a
cycle through the function is an algebraic loop. The queue is updated once per step (under
`rk2` and `rk4`, from the first stage; the later stages compute the outflow from the
amount waiting at the start of the step). The rate is read at every step: a rate of 0
or less lets nothing pass, an infinite rate lets everything that waits pass within one
step, and a rate of NaN gives NaN. An `x` below 0 lowers what waits. Python:
`mn.queue_fifo(x, rate, initial=0)`.

The function gives the outflow, not what waits. The amount waiting is a stock that the
modeller writes, with the inflow `x` and the function as its outflow, starting at `init`;
the waiting time follows from it:

```
stock waiting = 20
flow arriving: -> waiting = calls
flow served: waiting -> = QUEUE_FIFO(calls, capacity, 20)
aux waiting_time = ZIDZ(waiting, served)
```

**FN-CONSERVE-1**{ #FN-CONSERVE-1 } `DELAY_CONVEYOR`, with and without a capacity, and
`QUEUE_FIFO` lose and add nothing: under `euler`, the stock that `x` fills and the
function drains, started at `init * n * dt` for a conveyor and at `init` for a queue,
equals what is on the belt and in front of it, or what waits in the queue, at every
step, in one run and in every run of an ensemble.

**FN-AINIT-1**{ #FN-AINIT-1 } `ACTIVE_INITIAL(active, initial)` is `initial` while the
initial values are computed ([SEM-INIT-3](semantics.md#SEM-INIT-3)) and `active` in every
step, the first included: the value recorded for the start is `active`. A variable defined
with it depends on `initial` alone at the start, which breaks a cycle of initial values
([SEM-INIT-5](semantics.md#SEM-INIT-5)); within a step it depends on `active`, so a cycle
through `active` that passes no stock is still an algebraic loop. Both arguments are
computed as written, NaN and infinity included. Python:
`mn.active_initial(active, initial)`.

**FN-TREND-1**{ #FN-TREND-1 } `TREND(x, τ, g0)` adds a stock `S` starting at
`x / (1 + g0 * τ)`, with the rate `(x - S) / τ`. Its value is `ZIDZ(x - S, S * τ)`, the
fractional growth rate of `x` per unit of time. Python: `mn.trend`.

**FN-FORECAST-1**{ #FN-FORECAST-1 } `FORECAST(x, τ, h)` adds a stock `S` starting at `x`,
with the rate `(x - S) / τ`. Its value is `x * (1 + ZIDZ(x - S, S * τ) * h)`: the input
extrapolated `h` units of time ahead at its trend. Python: `mn.forecast`.

**FN-INITIAL-1**{ #FN-INITIAL-1 } `INITIAL(x)` adds a stock starting at `x`, with the rate 0.
Its value is the value of `x` at the start. Python: `mn.initial`.

**FN-NPV-1**{ #FN-NPV-1 } *Provisional.* `NPV(stream, r, init, factor)` adds a discount
factor `D` starting at 1, with the rate `-r * D`, and a stock `N` starting at `init`, with
the rate `stream * D * factor`. Its value is `N`. Under `euler`, the discount factor at
step `k` is `(1 - r * dt)^k`. Python: `mn.npv`.

**FN-SAMPLE-1**{ #FN-SAMPLE-1 } `SAMPLE_IF_TRUE(c, x, init)` holds a value: at the start it
is `x` if `c` is true and `init` otherwise; at every later step it becomes `x` if `c` is
true and keeps its value otherwise. It is updated once per step, from the first stage,
under every integration method; the later stages of `rk2` and `rk4` see `x` where `c` is
true and otherwise the value held at the step they start from. Python:
`mn.sample_if_true`.

## Random numbers

**FN-RAND-1**{ #FN-RAND-1 } `RANDOM_UNIFORM(lo, hi, seed)` draws uniformly from `[lo, hi)`.
`RANDOM_NORMAL(lo, hi, mean, sd, seed)` draws from the normal distribution with mean
`mean` and standard deviation `sd`. The `seed` argument is optional and 0 when left out.
Python: `mn.random_uniform`, `mn.random_normal`.

**FN-RAND-2**{ #FN-RAND-2 } Each call of a random function in the model draws one number per
step. Every use of the call within the step sees the same number, and so does every stage
of `rk2` and `rk4`. Each call draws from its own stream; a different `seed` argument gives
another stream.

**FN-RAND-3**{ #FN-RAND-3 } A run's `rng` decides its random numbers: an integer gives the
same numbers every time the run is repeated, a NumPy `Generator` gives the run one integer
drawn from it, and `None` gives new numbers every run. The integer that was used is in the
result (`df.attrs["rng"]`). Running with `rng=0` is the default.

The streams come from NumPy: call `i` of the model (counted from 1 in the order of the
expanded IR, [IR-EXP-1](ir.md#IR-EXP-1)) draws from
`numpy.random.default_rng([|rng|, i, |seed|])`. The same numbers are guaranteed for the
same model, `rng`, moniac version and NumPy version.

**FN-RAND-4**{ #FN-RAND-4 } In an ensemble of `n` runs, and with `replicates=n`, each call
draws `n` numbers per step from its stream, one for each run. The runs therefore draw
different numbers, and a run of an ensemble does not repeat the single run with the same
values.

**FN-RAND-5**{ #FN-RAND-5 } *Provisional.* `RANDOM_NORMAL` and the functions of
[FN-RAND-6](#FN-RAND-6) clip a draw outside `[lo, hi]` to the nearer bound, so the bounds
themselves have a probability. The value is `min(max(draw, lo), hi)`: `hi` when `lo` is
above `hi`, and NaN when a bound is NaN.

**FN-RAND-6**{ #FN-RAND-6 } These functions draw `shift + stretch * X`, where `X` comes from
the distribution in the table, and hold the result inside `[lo, hi]`
([FN-RAND-5](#FN-RAND-5)); `-INF` and `INF` are bounds that hold nothing. The arguments
follow Vensim's order, and the optional `seed` is the last, as in
[FN-RAND-1](#FN-RAND-1); a seed that is no finite number counts as 0.
[FN-RAND-2](#FN-RAND-2) to [FN-RAND-4](#FN-RAND-4) hold for them. A `stretch` of 0 gives
`shift`, and a `stretch` below 0 mirrors the distribution.

| Function | `X` | Parameters in range | Python API |
|---|---|---|---|
| `RANDOM_EXPONENTIAL(lo, hi, shift, stretch[, seed])` | exponential with mean 1 | | `mn.random_exponential(mean)` |
| `RANDOM_POISSON(lo, hi, mean, shift, stretch[, seed])` | Poisson with mean `mean` | `0 <= mean <= 1e18` | `mn.random_poisson(mean)` |
| `RANDOM_GAMMA(lo, hi, order, shift, stretch[, seed])` | gamma with shape `order` and scale 1 | `order > 0` and finite | `mn.random_gamma(shape, scale)` |
| `RANDOM_BETA(lo, hi, alpha, beta, shift, stretch[, seed])` | beta with the shapes `alpha` and `beta` | both `> 0` and finite | `mn.random_beta(a, b)` |
| `RANDOM_BINOMIAL(lo, hi, p, n, shift, stretch[, seed])` | the number of successes in `n` trials, each with the probability `p`; `n` is rounded to the nearest whole number | `0 <= p <= 1` and `0 <= n <= 1e18` | `mn.random_binomial(n, p)` |
| `RANDOM_WEIBULL(lo, hi, shape, shift, stretch[, seed])` | Weibull with shape `shape` and scale 1 | `shape > 0` and finite | `mn.random_weibull(shape, scale)` |
| `RANDOM_TRIANGULAR(lo, hi, start, peak, end[, seed])` | triangular over `[start, end]` with its mode at `peak`; it has no shift and no stretch | `start <= peak <= end`, `start` and `end` finite | `mn.random_triangular(left, mode, right)` |

A Poisson mean of 0, a binomial `n` of 0 and a triangle with `start` equal to `end` are in
range and give 0, 0 and `start`. The Python functions take the bounds as `low=` and
`high=` and the seed as `seed=`.

**FN-RAND-7**{ #FN-RAND-7 } A parameter of a function of [FN-RAND-6](#FN-RAND-6) outside the
range of the table, NaN included, gives NaN at that step: for the run, and the element of
a variable with dimensions, that has such a parameter, and for no other. It is never an
error. A `shift`, a `stretch` or a bound of NaN gives NaN in the same way.

**FN-RAND-8**{ #FN-RAND-8 } `RANDOM_UNIFORM` gives NaN when `lo` is above `hi`, and when a
bound or the distance `hi - lo` is NaN or infinite; `RANDOM_NORMAL` gives NaN when `sd` is
below 0 or NaN. As in [FN-RAND-7](#FN-RAND-7) this holds for the run and the element that
has such an argument, at that step, and for no other: the others draw the numbers that they
draw without it. It is never an error. `RANDOM_UNIFORM(a, a)` is `a`, and an `sd` of 0 gives
`mean`, held inside the bounds.

**FN-NOISE-1**{ #FN-NOISE-1 } `PINK_NOISE(mean, sd, τ, seed)` adds a stock `P` starting at
`mean`, with the rate `(W - P) / τ`, where `W` is drawn once per step as
`mean + sd * sqrt((2 - a) / a) * Z`, with `a = dt / τ` and `Z` standard normal
([FN-RAND-2](#FN-RAND-2)). Its value is `P`. Under `euler`, `P` keeps the mean `mean` and
tends to the standard deviation `sd` whatever `dt` is. Python: `mn.pink_noise`.

## Functions over dimensions

**FN-DIM-1**{ #FN-DIM-1 } `SUM(x)`, `PROD(x)`, `VMIN(x)` and `VMAX(x)` give the sum, the
product, the smallest and the largest value of `x` over the dimensions marked with `!`
in `x` ([LANG-DIM-6](language.md#LANG-DIM-6)), and keep the other dimensions of `x`:
`SUM(population[region!, age])` has the dimension `age`. A mark belongs to the innermost
of these functions around it, and to all of its argument: a variable in the argument that
has a marked dimension is added up over it whether or not the mark is written on it. A
call without a mark is an error. Python: `x.sum("region")`, `x.prod()`, `x.min()`,
`x.max()`, and `x.mean()` for the sum divided by the number of elements.

**FN-DIM-2**{ #FN-DIM-2 } `ELMCOUNT(d)` is the number of elements of the dimension `d`.
Its argument is the name of a dimension; anything else is an error.

**FN-DIM-3**{ #FN-DIM-3 } A function with memory ([FN-STATE-1](#FN-STATE-1)) called with
values that have dimensions keeps state for every element: its hidden stocks, stored
values and hidden auxiliaries have the dimensions of the call, and each element gives
the numbers the function gives for that element alone. A `!` inside the arguments of such
a function does not reach a `SUM` around the call: sum first, in an auxiliary, or sum
the result of the function.

**FN-DIM-4**{ #FN-DIM-4 } A random function in an equation with dimensions draws an
independent number for every element of the equation's variable at every step, all from
the stream of the call ([FN-RAND-2](#FN-RAND-2)). In the equation of one part of a variable
([LANG-DIM-5](language.md#LANG-DIM-5)) it draws one for every element of the part. The
numbers therefore differ from those
of a model that writes every element out as its own variable, where each call has its
own stream.

**FN-DIM-5**{ #FN-DIM-5 } `VECTOR_SELECT(selection, x, missing, action[, error])` combines
the values of `x` at the elements where `selection` is not 0, over the dimensions marked
with `!` as for `SUM` ([FN-DIM-1](#FN-DIM-1)), and keeps the other dimensions. `action`
is a number written in the call: 0 gives the sum, 1 the product, 2 the smallest, 3 the
largest and 4 the mean of the selected values; any other action, and one that is not a
written number, is an error. Where nothing is selected the value is `missing`, which may
have only dimensions that remain. A selection of NaN selects, as NaN is not 0, and a
selected NaN makes the result NaN. The fifth argument is Vensim's choice of what to do
about several or no selected values; it is accepted and not used. A call without a mark
is an error. Python: `mn.vector_select(selection, x, dim, missing=0, action="sum")`.

**FN-DIM-6**{ #FN-DIM-6 } `VECTOR_SORT_ORDER(x, direction)` and `VECTOR_RANK(x, direction)`
work along one dimension and keep it: the dimension marked with `!` in `x`, or the only
dimension of `x`; more than one mark, or no mark on an `x` with several dimensions, is an
error. The values are sorted ascending where `direction` is greater than 0 and descending
otherwise; equal values keep the order of their elements, and NaN comes last in both
directions. Element `i` of `VECTOR_SORT_ORDER` is the position, counted from 0, of the
element that comes `i`-th in the sorted order; element `i` of `VECTOR_RANK` is the rank
of element `i`, counted from 1. A `direction` of NaN gives NaN. The mark of these
functions is theirs alone and does not reach a `SUM` around the call. Python:
`mn.vector_sort_order(x, dim, ascending=True)`, `mn.vector_rank(x, dim, ascending=True)`.

**FN-ALLOC-1**{ #FN-ALLOC-1 } `ALLOCATE_BY_PRIORITY(request, priority, width, supply)`
divides `supply` among the requesters along one dimension, found as in
[FN-DIM-6](#FN-DIM-6) from `request`. At a level `v`, requester `i` asks for
`request[i] * clip((priority[i] + width / 2 - v) / width, 0, 1)`: all of its request
below `priority[i] - width / 2`, nothing above `priority[i] + width / 2`. The result is
what each requester asks for at the level where these amounts add up to the supply,
after the supply was held between 0 and the sum of the requests. Requesters whose
priorities differ by `width` or more are served one after the other, and closer ones
share. Vensim's form with five arguments,
`ALLOCATE_BY_PRIORITY(request, priority, size, width, supply)`, is accepted; `size` is
not used. Python: `mn.allocate_by_priority(request, priority, width, supply, dim)`.

**FN-ALLOC-2**{ #FN-ALLOC-2 } A `width` of 0 serves the requesters strictly in the order of
their priorities, and requesters of one priority share in proportion to their requests.
A `width` below 0, infinite or NaN, a `supply` of NaN, and a request below 0, a request
or a priority that is no finite number give NaN for all requesters of the group. A
supply below 0 gives everyone 0, and a supply above the sum of the requests, infinity
included, gives everyone its request. `width` and `supply` are the same for all
requesters: one that has the dimension of the requesters is an error.
