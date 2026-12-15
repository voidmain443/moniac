# T26 · SALib and EMA Workbench adapters

Phase 2 · depends on: none · size: S

## Goal

Connect moniac models to the standard Python tools for global sensitivity analysis
(SALib 1.6) and exploratory modelling (EMA Workbench 3.1) instead of re-implementing them.

## What exists

`src/moniac/analysis/sensitivity.py` has Latin hypercube sampling (`sample`) and rank
correlations; ensembles run vectorised (`m.run({"p": [..]})`, `monte_carlo`).

## Scope

1. A new extra `sensitivity = ["SALib>=1.5", "ema-workbench>=3.0"]`.
2. `mn.sobol(model, bounds, outputs, n=..., at=...)`: SALib Saltelli sampling, one
   vectorised ensemble run, Sobol first-order and total indices as a DataFrame with
   confidence intervals. `outputs` are variable names, evaluated at time `at` (default
   the final time) or reduced by a function.
3. `mn.morris(...)` in the same style.
4. `m.to_ema(outcomes=[...])` returns an object EMA Workbench can run as a model.
5. Docs in both languages with one worked example.

## Acceptance criteria

- On a model whose output is linear in two independent uniform parameters, the
  first-order indices match the analytical values within the confidence interval.
- The EMA example runs 100 scenarios and returns outcomes for each.
- Tests skip cleanly when the extra is not installed.
