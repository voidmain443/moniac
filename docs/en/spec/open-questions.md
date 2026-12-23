# Open questions for version 1.0

This page is informative. Each provisional rule of version 0.1 describes what moniac does
now, where the maintainers have not decided what it should do. This page lists them with
the alternatives; version 1.0 will settle each one, and a change will be listed in the
changes of that version.

| Rule | Now | Alternatives |
|---|---|---|
| [SEM-TIME-3](semantics.md#SEM-TIME-3): a run whose length is not a whole number of steps | The last time is the nearest whole number of steps, up to half a step past the stop | End at the last step before the stop; add a shorter last step that ends at the stop; refuse such settings |
| [FN-MATH-4](functions.md#FN-MATH-4): `MODULO` of a negative number | The sign of the divisor (floored remainder, as Python's `%`) | The sign of the dividend (as C's `fmod` and Vensim), so that `a = b·INTEGER(a/b) + MODULO(a, b)` holds for every `a` |
| [FN-MATH-5](functions.md#FN-MATH-5): `ROUND` halfway between two whole numbers | To the even one (`ROUND(2.5)` is 2) | Away from zero (`ROUND(2.5)` is 3, `ROUND(-2.5)` is −3), as most spreadsheets do |
| [FN-RAND-5](functions.md#FN-RAND-5): `RANDOM_NORMAL` and the distributions of [FN-RAND-6](functions.md#FN-RAND-6) outside their bounds | Clips the draw to the bound | Draw from the distribution truncated to the bounds, as Vensim does; the mean and the spread then differ from the arguments |
| [FN-FIXED-2](functions.md#FN-FIXED-2): `DELAY_FIXED` with a delay that is not a whole number of steps | Interpolates between the stored inputs when the delay is longer than one step; a shorter one is a delay of one step | Round the delay to whole steps, as Vensim does |
| [FN-FIXED-2](functions.md#FN-FIXED-2): `DELAY_FIXED` with a delay that changes during the run | Reads the delay at every step | Read it once at the start, as Vensim does; or refuse a delay that is not constant |
| [FN-FIXED-2](functions.md#FN-FIXED-2), [FN-DELAY-2](functions.md#FN-DELAY-2): delay and smoothing times of zero or less | `DELAY_FIXED` gives the previous step's input; the smoothing and material delays divide by the time, which gives infinite values or a runaway output | Refuse them with an error; or define a time of zero as no delay, where the output is the input |
| [FN-CONVEYOR-2](functions.md#FN-CONVEYOR-2): the transit time of `DELAY_CONVEYOR` | Read once at the start and rounded to whole steps, at least one; so a time that is no whole number of steps is rounded, a time of zero or less is one step, and a time that changes has no effect | Refuse a time that is no whole number of steps, that is zero or less or that is not a constant; or follow whatever version 1.0 settles for `DELAY_FIXED` ([FN-FIXED-2](functions.md#FN-FIXED-2)), so that the two agree for every time and not only for whole steps ([FN-CONVEYOR-4](functions.md#FN-CONVEYOR-4)) |
| [FN-NPV-1](functions.md#FN-NPV-1): the discount factor of `NPV` | A stock with the rate `-r·D`, which Euler turns into `(1 - r·dt)^k` | Compound per step, `(1 + r·dt)^-k`; or use the exact factor `exp(-r·t)`. All agree as `dt` goes to zero |
| [FN-TIME-4](functions.md#FN-TIME-4): `PULSE_TRAIN` near its end | A pulse that has started stops at `end` | `end` only stops new pulses from starting |
| [FN-TIME-6](functions.md#FN-TIME-6): time functions under `rk2` and `rk4` | Computed at each stage's time, so the amount a pulse adds depends on the method (`100·PULSE(3, 1)` adds 83.3 under `rk4` at `dt = 0.25`) | Compute them once per step at the step's time, as random functions are; or move the switch times to whole steps, so every method sees the same input |
| [FN-TIME-7](functions.md#FN-TIME-7): time functions under adaptive methods | The solver may step over a pulse (from 0 to 10 at `dt = 0.25`, `100·PULSE(3, 0.25)` adds nothing under `rk45`, and `100·PULSE(3, 1)` nothing under `lsoda`) | Stop the solver at every switch time and restart it there; limit its step to the shortest pulse; or refuse time functions with adaptive methods |
