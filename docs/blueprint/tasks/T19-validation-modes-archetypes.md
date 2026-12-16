# T19 · Validation report, behaviour modes and system archetypes

Phase 3 · depends on: T17 · size: L

## Goal

Support the teaching and practice of model validation and of the link between structure
and behaviour: one call that runs the standard validation tests and writes a report, a
classifier that names the behaviour mode of a time series, and the system archetypes as
runnable models.

## What exists

- Separate checks: `m.check()` (units), `mn.extreme_conditions`, `mn.dt_test`, fit
  statistics with the Theil decomposition (`mn.fit_stats`), sampling and Monte Carlo
  (`mn.sample`, `m.monte_carlo`), equilibrium with eigenvalues (`m.equilibrium()`), loops
  (`m.loops()`).
- Practice guide 3 runs the checks one by one; textbook chapter 14 covers validation.
- T17: the structure catalog, including overshoot and collapse.

## Scope

1. `m.validate(data=None, params=None, rng=0)` runs structure and unit checks, extreme
   conditions, integration error (`dt_test`), behaviour reproduction against `data` (fit
   statistics) and, when `params` gives ranges, the sensitivity of the main outputs. It
   returns a `ValidationReport` that follows T16's protocol and exports Markdown and HTML.
   Each test says passed, warning or failed, with its evidence. Base the list on the SD
   validation literature (Forrester and Senge 1980; Barlas 1996) and cite it in the docs.
2. Behaviour modes: `df.sd.mode(column)` returns one of exponential growth, goal seeking
   (exponential decay towards a goal), S-shaped growth, oscillation (damped, sustained or
   growing), overshoot and collapse, overshoot and oscillation, or equilibrium, with a
   confidence and the features it used (signs of the first and second differences, peak
   counts, ratio of successive peaks).
3. System archetypes in `moniac.patterns.archetypes`: limits to growth, shifting the
   burden, tragedy of the commons, success to the successful, fixes that fail, escalation,
   eroding goals. Each has a causal loop diagram, a small runnable model, its reference
   behaviour and a thought experiment. Sources: Senge (1990) and Wolstenholme (2003); check
   each citation before you use it.

## Acceptance criteria

- `df.sd.mode()` is right for population (exponential growth), bathtub draining (goal
  seeking), logistic growth (S-shaped), Goodwin (sustained oscillation), stock management
  (damped oscillation) and T17's overshoot-and-collapse structure, and at least 95% right
  on a generated test set with noise.
- `m.validate()` runs on every library model without error.
- Each archetype model reproduces its reference behaviour in a test.
