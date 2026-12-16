# T16 · Method forms, `m.with_params()` and one protocol for analysis results

Phase 1 · depends on: T04 · size: M

## Goal

Make the API read like pandas. Stateful functions become methods of variables
(`demand.smooth(4)`, as `s.rolling(4).mean()` in pandas), analyses become methods of the
model (`m.calibrate(...)` beside `mn.calibrate(m, ...)`), parameters change without
mutating the model, and every analysis result answers the same calls. Section 5 of
`docs/blueprint/design-1.0.ko.md` shows the intended code.

## What exists

- `Variable` (a `str` subclass) and `Expr` in `src/moniac/core/symbolic.py` and
  `src/moniac/core/expr.py`. Function forms: `smooth(x, time, *, order=1, initial=None)`,
  `delay(x, time, *, order=1, initial=None)`, `delay_fixed(x, time, initial)`,
  `trend(x, time, initial=0)`, `forecast(x, time, horizon)`, `initial(x)`,
  `npv(stream, rate, initial=0, factor=1)`, `sample_if_true(condition, x, initial)`,
  `clip(x, lower, upper)`.
- `m.set(...)` changes constants in place and returns the model; `m.copy()` copies it.
- `Model` has `sweep`, `monte_carlo`, `loops` and `equilibrium` as methods; calibration,
  optimisation and backcasting are functions only (`mn.calibrate`, `mn.optimize`,
  `mn.backcast`).
- Result classes in `src/moniac/analysis/`: `CalibrationResult` (`plot`),
  `OptimizeResult`, `BackcastResult` (`plot`), `EquilibriumResult`. Their attribute names
  differ for similar things (`simulated` and `run`, `params` and `controls`).

## Scope

1. Methods on `Variable` and `Expr` that build the same expression as the function form,
   with the same argument names after the first: `smooth`, `delay`, `delay_fixed`, `trend`,
   `forecast`, `initial`, `npv`, `sample_if(condition, initial)` and
   `clip(lower=None, upper=None)` as in NumPy.
2. `m.with_params(mapping=None, /, **values)` returns a modified copy and leaves the model
   unchanged. `m.set()` stays and its docstring points to `with_params`.
3. `m.calibrate(data, params, ...)`, `m.optimize(objective, params, ...)` and
   `m.backcast(targets, controls, ...)` call the existing functions.
4. A protocol for every analysis result: `summary()` (a short table with `_repr_html_`),
   `to_frame()`, `plot()` where a figure makes sense, and `model` (the model the analysis
   used). Keep the existing attributes; where two classes name the same thing differently,
   add an alias and document it.
5. Analyses never change the model they receive.

## Acceptance criteria

- `demand.smooth(4)` and `mn.smooth(demand, 4)` give the same generated code
  (`m.source()`).
- A test runs calibrate, optimize, backcast, monte_carlo, sweep, equilibrium, loops,
  dt_test and extreme_conditions and finds the model's SD-Markdown text unchanged after
  each.
- The new methods appear in the API reference and in a section on method chains in the
  Python guide, in both languages.
