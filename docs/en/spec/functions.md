# Built-in functions

This page defines every built-in function of version 0.2. Formulas use `t` for the time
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
below shows (`MIN`, `MAX`, `AND` and `OR` take any number from the one shown); another
number is an error that names the function. A lookup takes one argument.

**FN-CALL-3**{ #FN-CALL-3 } Pure functions and lookups may appear in every equation, initial
value and computed constant. Time functions may appear in equations and initial values;
random and stateful functions and `WITH_LOOKUP` only in the equations of auxiliaries and
flows and in `INTEG` rates; `INTEG` only as a whole stock definition. Any other use is an
error.

**FN-CALL-4**{ #FN-CALL-4 } The smoothing and delay functions, `DELAY_FIXED`, `TREND`,
`FORECAST` and `NPV` take no comparison where they expect a time, an initial value, an
order, a rate or a factor; a comparison there is an error that shows the arguments in
order. Arguments have no names ([LANG-EXPR-4](language.md#LANG-EXPR-4)), so
`SMOOTH(x, time=3)` is `SMOOTH(x, time == 3)` and is refused. Comparisons remain arguments
everywhere else: as conditions, as inputs and inside arithmetic.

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
`t > t0` and 0 otherwise; without `t1` it does not stop rising. Python: `mn.ramp`.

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

## Functions with memory

**FN-STATE-1**{ #FN-STATE-1 } Each call of `SMOOTH`, `SMOOTHI`, `SMOOTH3`, `SMOOTH3I`,
`SMOOTHN`, `DELAY1`, `DELAY1I`, `DELAY3`, `DELAY3I`, `DELAYN`, `TREND`, `FORECAST`,
`INITIAL`, `NPV` and `PINK_NOISE` adds its own hidden stocks, defined below, and its value
is computed from them. Each call of `DELAY_FIXED` and `SAMPLE_IF_TRUE` keeps its own
stored values instead. Two calls never share state. An argument that is not a name or a
number becomes a hidden auxiliary, computed at every step; an argument that gives an
initial value is used at the start.

**FN-SMOOTH-1**{ #FN-SMOOTH-1 } `SMOOTHN(x, τ, init, n)` adds `n` stocks `S1 ... Sn`, each
starting at `init`, with rates `(S(i-1) - Si) / (τ / n)`, where `S0` is `x`. Its value is
`Sn`. `SMOOTH(x, τ)` is `SMOOTHN(x, τ, x, 1)`, `SMOOTHI(x, τ, init)` is
`SMOOTHN(x, τ, init, 1)`, `SMOOTH3(x, τ)` is `SMOOTHN(x, τ, x, 3)` and `SMOOTH3I(x, τ, init)`
is `SMOOTHN(x, τ, init, 3)`. Python: `mn.smooth(x, τ, initial=, order=)`.

**FN-SMOOTH-2**{ #FN-SMOOTH-2 } The order `n` of `SMOOTHN` and `DELAYN` is a whole number of
at least 1, written as a number or as the name of a constant with a number for its value;
anything else is an error.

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
value is the linear interpolation of the inputs stored at those steps; a `τ` that changes
during the run is read at every step as it is; and a `τ` of 0 or less gives the input of
the previous step.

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

**FN-RAND-5**{ #FN-RAND-5 } *Provisional.* `RANDOM_NORMAL` clips a draw outside `[lo, hi]`
to the nearer bound, so the bounds themselves have a probability.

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
the stream of the call ([FN-RAND-2](#FN-RAND-2)). The numbers therefore differ from those
of a model that writes every element out as its own variable, where each call has its
own stream.

