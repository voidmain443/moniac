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

**SEM-TIME-7**{ #SEM-TIME-7 } The start, the stop, `dt` and the save period are numbers
that a run can count its steps and its saved times with. The start and the stop are
finite, the stop comes after the start and `dt` is above zero. A `dt` or a save period
that is infinite, and a `dt` so small that `(stop - start) / dt` is no finite number, is
an error that names the setting. Each of these errors comes before the first step,
whatever the method.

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
computed from them. In this computation `ACTIVE_INITIAL(active, initial)` is `initial`
([FN-AINIT-1](functions.md#FN-AINIT-1)); the values recorded for the start are those of
the first step ([SEM-STEP-1](#SEM-STEP-1)), where it is `active`.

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
`DELAY3I`, `DELAYN`, `INITIAL`, `NPV`, `PINK_NOISE`), or through `DELAY_FIXED` or
`DELAY_CONVEYOR`, is not an algebraic loop. `TREND`, `FORECAST`, `SAMPLE_IF_TRUE`,
`QUEUE_FIFO` and `ACTIVE_INITIAL` use their input within the step, so a cycle through
them is one.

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
([FN-FIXED-1](functions.md#FN-FIXED-1)), `SAMPLE_IF_TRUE` updates its value once per step
([FN-SAMPLE-1](functions.md#FN-SAMPLE-1)), and `DELAY_CONVEYOR` and `QUEUE_FIFO` move
their material once per step ([FN-CONVEYOR-1](functions.md#FN-CONVEYOR-1),
[FN-QUEUE-1](functions.md#FN-QUEUE-1)). Time functions see the stage's time
([FN-TIME-6](functions.md#FN-TIME-6)).

**SEM-INT-5**{ #SEM-INT-5 } The adaptive methods `rk45`, `rk23`, `dop853`, `radau`, `bdf`
and `lsoda` are those of SciPy's `solve_ivp`, with a relative tolerance of 1e-6 and an
absolute tolerance of 1e-9. The values a run records are computed from the solver's
solution at the saved times. A model that uses a random function, `DELAY_FIXED`,
`DELAY_CONVEYOR`, `QUEUE_FIFO`, `SAMPLE_IF_TRUE`, or `dt` (or `time_step`) in an equation
cannot run with them, and trying is an error that names what the model uses.

**SEM-INT-6**{ #SEM-INT-6 } When an adaptive method stops before the end, the run warns, and
the times it did not reach hold NaN.

## Values

**SEM-VAL-1**{ #SEM-VAL-1 } Values are IEEE 754 doubles, and arithmetic follows IEEE rules:
dividing by zero gives an infinity or NaN, and so do functions outside their domain,
without stopping the run. A number written in an equation is a double like every other
value, also as the argument of a function: `MODULO(1, 0)` is NaN as `1 % 0` is, and a whole
number too large for a double is an infinity.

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
close names. The run gives the numbers of the model written with these values, also for a
constant that is the order of a `SMOOTHN` or a `DELAYN`
([FN-SMOOTH-2](functions.md#FN-SMOOTH-2)), and the model itself is unchanged.

**SEM-RUN-3**{ #SEM-RUN-3 } A run that gives a constant a list or array of values is an
ensemble: one run for each value, computed together. Arrays given to one run must have the
same length. In a model without random functions, every run of an ensemble gives the same
values as the single run with its values, but for two differences: a sum or product over
many elements may differ in its last digits, as in [SEM-DIM-2](#SEM-DIM-2), and an adaptive
method agrees within its tolerance ([SEM-INT-5](#SEM-INT-5)), because the solver chooses one
series of steps for all runs. This holds for runs with different orders of a `SMOOTHN` or a
`DELAYN` too. Random functions draw for each run of an ensemble
([FN-RAND-4](functions.md#FN-RAND-4)).

**SEM-RUN-4**{ #SEM-RUN-4 } A data variable and a time-varying constant take, at each time,
the linear interpolation between the points of their series; before the first point and
after the last they hold the first and the last value. Missing values (NaN) are left out
first. Dates become decimal years.

**SEM-RUN-5**{ #SEM-RUN-5 } A run saves at most 100,000,000 values: its rows
([SEM-TIME-5](#SEM-TIME-5), [SEM-TIME-6](#SEM-TIME-6)) times its columns times the members
of its ensemble ([SEM-RUN-3](#SEM-RUN-3)). A run that would save more is an error before
its table is made. The error gives the start, the stop, `dt` and the save period, and says
to raise the save period. The limit counts what is saved: a run of many steps that saves
few rows is not limited.

## Dimensions

**SEM-DIM-1**{ #SEM-DIM-1 } A variable with dimensions has one value for every combination
of the elements of its dimensions. An operator, a pure function, a time function and a
lookup apply to such values element by element. Values are matched by the names of their
dimensions, not by their order: an operand without one of the dimensions of the result
has the same value for all of its elements.

**SEM-DIM-2**{ #SEM-DIM-2 } A model with dimensions gives exactly the numbers of the model
in which every element of every variable is written out as a variable of its own, with
the methods of a fixed step (`euler`, `rk2`, `rk4`). Only the random functions differ
([FN-DIM-4](functions.md#FN-DIM-4)), and a sum or product over many elements may differ in
its last digits, because the order in which the elements are added is not fixed. The
adaptive methods agree within the tolerance of [SEM-INT-5](#SEM-INT-5): the solver chooses
its steps by the error of all stocks together, and writing the elements out changes how
many hidden stocks there are. `aux y[r] = SMOOTH(s, 2)` with an `s` without dimensions has
one hidden stock, and written out it has one for every element of `r`.

**SEM-DIM-3**{ #SEM-DIM-3 } An equation may have only dimensions that its variable has,
and a flow only dimensions that the stocks it fills and drains have; anything else is an
error (`DimensionError`) that names the variable, raised before the model runs. A value
with fewer dimensions than its variable is the same for all elements of the others: a
flow without a dimension of its stock changes each element of that dimension by the whole
flow.

**SEM-DIM-4**{ #SEM-DIM-4 } A run has one column for each element of a variable with
dimensions, named with the elements in square brackets and separated by commas without
blanks, `population[seoul,0-14]`; the columns of a variable are together, the last
dimension changing fastest. `df.sd.get("population")` gives the columns of one variable
with the dimensions as the levels of the column index, and `to_xarray()` gives one data
variable with the dimensions after `time`.

**SEM-DIM-5**{ #SEM-DIM-5 } A run may override a constant with dimensions by a number for
all its elements, by values for some or all elements (a dictionary or a pandas Series by
element, or an array in the order of the dimensions), or one element at a time under the
name of its column, `"mortality[65+]"`. Elements that are not named keep their value.
Such a constant cannot vary in time.

**SEM-DIM-6**{ #SEM-DIM-6 } An ensemble runs a model with dimensions as it runs any other
([SEM-RUN-3](#SEM-RUN-3)): every run gives the numbers of the same run made alone. A
constant with dimensions varies over the runs through an array with the runs as its first
axis, or one element at a time through an array under the name of its column.
`Ensemble.to_xarray()` has the dimensions `time`, then `run` or the swept parameters, then
those of the variable.

**SEM-DIM-7**{ #SEM-DIM-7 } An equation computes at most 10,000,000 numbers at a time: one
for each combination of the elements of the dimensions that meet in one of its
expressions, those that `!` marks included. `SUM(x[a!, b!] * y[c!, d!])` computes a number
for each combination of `a`, `b`, `c` and `d` before it adds them up, whatever the
dimensions of its variable. An equation that would compute more is an error that names
the variable and the dimensions. moniac counts from the sizes of the dimensions when it
prepares the model for a run, before it makes any array.

**SEM-DIM-8**{ #SEM-DIM-8 } The variables with dimensions of one model hold at most
2,000,000 values in all. Such a variable holds one value for each combination of the
elements of its dimensions, whether an equation, a list or parts define it. The hidden
elements of stateful functions ([IR-EXP-1](ir.md#IR-EXP-1)) that have dimensions count as
the variables do. A model that would hold more is an error that names the variable at
which the count passes the limit. moniac counts from the sizes of the dimensions, when it
reads a document and when it prepares the model for a run, before it makes an array for a
variable from its shape or names a column for one of its values.

**SEM-DIM-9**{ #SEM-DIM-9 } A variable has at most 16 dimensions, and at most 16 dimensions
meet in one expression of an equation, those that `!` marks included. More is an error
that names the variable. moniac asks this before it counts the numbers of SEM-DIM-7 and
the values of SEM-DIM-8, and before it makes an array.

## Modules and macros

**SEM-MOD-1**{ #SEM-MOD-1 } A module changes names and nothing else. A model with modules
gives exactly the numbers of the model in which every element of every module is
written as an element of the model itself, with the methods of a fixed step, with and
without dimensions; the adaptive methods agree within the tolerance of
[SEM-INT-5](#SEM-INT-5), as in [SEM-DIM-2](#SEM-DIM-2). A run has one column for each element of a module, named by its
path, `retailer.inventory`; overrides, scenarios and ensembles name a constant of a
module by its path, and one element of it by the path with the element,
`"plant.mortality[65+]"` ([SEM-DIM-5](#SEM-DIM-5)).

**SEM-MOD-2**{ #SEM-MOD-2 } The order of computation and the algebraic loops
([SEM-LOOP-1](#SEM-LOOP-1)) are those of the model as a whole: variables of two modules
may depend on each other across the modules, as long as every cycle passes through a
stock. An algebraic loop across modules is an error whose message names each variable on
it by its path, the module first.

**SEM-MACRO-1**{ #SEM-MACRO-1 } Every call of a macro adds a copy of the macro's elements
to the model as hidden elements, with the arguments in place of the parameters, and the
value of the call is the macro's result computed from that copy. Two calls never share
state. A model that calls a macro gives exactly the numbers of the model in which the
elements of every call are written out by hand, under the adaptive methods within the
tolerance of [SEM-INT-5](#SEM-INT-5), as in [SEM-DIM-2](#SEM-DIM-2). An argument that is not a name or a
number becomes a hidden auxiliary first, computed at every step.

**SEM-MACRO-2**{ #SEM-MACRO-2 } In the copy, a stock starts at its initial value computed
from the arguments at the start of the run and changes by its flows or its `INTEG` rate
([SEM-INIT-3](#SEM-INIT-3)); a flow and an auxiliary of the macro are computed at every step
as auxiliaries are. A constant of the macro uses only numbers and other constants of the
macro; one that uses a parameter or the time is an error, and is written as an auxiliary.
Values in a macro are numbers as everywhere, and a
truth value is 1 or 0 ([SEM-VAL-1](#SEM-VAL-1), [SEM-VAL-3](#SEM-VAL-3)). A macro called
with values that have dimensions keeps a copy for every element
([FN-DIM-3](functions.md#FN-DIM-3)): its hidden elements have the dimensions of the call,
and a function in their equations, `PINK_NOISE` for example, works with these dimensions
and not with those of the variable that calls the macro.

**SEM-MACRO-3**{ #SEM-MACRO-3 } A macro may call other macros and functions with memory,
and each such call inside a copy gets its own state. A macro that calls itself, directly
or through others, is an error that names the chain of macros. So is a macro one call of
which expands to more than 1000 copies of macros, or to calls more than 20 levels deep,
with the chain in the message. Both are found from the definitions, before anything is
expanded. The calls of macros of one model copy at most 100,000 elements of macros in all,
equations of at most 300,000 nodes ([IR-EXPR-1](ir.md#IR-EXPR-1)) and text of at most
5,000,000 characters: the names of the copied elements, and the names and the numbers in
the copied equations. A model that asks for more is an error that names the limit, the number asked
for and the variable whose call passes the limit. The three numbers are counted from the
definitions and the calls, before anything is expanded. A program that defines macros
with `Model.macro` has the same limits, since they belong to the model.
