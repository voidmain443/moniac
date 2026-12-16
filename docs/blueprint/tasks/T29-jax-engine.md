# T29 · JAX engine (experimental)

Phase 3 · depends on: T14 · size: L

## Goal

Run the same model IR with JAX: compiled with `jit`, batched with `vmap` and
differentiable with `grad`, for large subscripted models, calibration with many runs and
Bayesian estimation. The NumPy engine stays the reference. JAX is an optional extra and
stays experimental until it passes the conformance suite (decision 1 in
`docs/blueprint/design-1.0.ko.md`).

## What exists

- T14: the expanded IR and the NumPy code generator that reads it.
- Fixed-step integrators (`euler`, `rk2`, `rk4`) in `src/moniac/core/integrator.py`;
  adaptive ones through SciPy.
- Ensembles are vectorised over a leading axis. Timings on the maintainer's Mac: 1,000 runs
  of the commodity cycle model (35 variables, 960 steps) take 46 ms with NumPy.

## Scope

1. `moniac.engines.jax`: IR → `jax.numpy` code, the time loop as `jax.lax.scan`, 64-bit
   floats, fixed-step methods only.
2. `m.run(engine="jax")`. A model the engine cannot run (adaptive methods, random
   functions, `DELAY_FIXED` at first) falls back to NumPy with a `SimulationWarning` that
   gives the reason, as polars falls back to its in-memory engine.
3. A differentiable run: a pure function of the constants that returns chosen outputs,
   for `jax.grad` and `jax.vmap`; use it in `mn.calibrate(..., method="gradient")`.
4. A new extra `jax`; tests skip without it, and one CI job on Ubuntu runs them.
5. Benchmarks in the PR: compile and run time against NumPy for 1,000 runs of
   `commodity_cycle` and, if T10 is merged, for a model with 10,000 elements.

## Acceptance criteria

- Results equal NumPy's within 1e-9 relative for every library model the engine accepts.
- Gradients match central finite differences within 1e-5 relative for three models.
- The conformance suite (T13, or `check_engine` if T28 is merged) passes for the models
  the engine accepts.
