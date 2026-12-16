# T28 · Extension points and `moniac.testing`

Phase 3 · depends on: T14, T11 · size: M

## Goal

Let people outside the core team maintain models, structures, functions, file formats and
engines in their own packages, as pandas and polars let others add accessors and
namespaces, and give them tests to check their work, as scikit-learn's `check_estimator`
does. Field-specific model collections live in such packages (decision 5 in
`docs/blueprint/design-1.0.ko.md`).

## What exists

Library models are files in `src/moniac/library/models/`, found by `mn.load(id)`.
`@mn.vectorize` makes a Python function callable in equations of one model. Nothing is
discovered from other installed packages.

## Scope

1. Entry point groups, read lazily on first use: `moniac.models` (model files),
   `moniac.patterns` (structures), `moniac.functions` (pure functions for equations;
   stateful ones are written as macros, T11), `moniac.io` (readers and writers by file
   extension) and `moniac.engines` (engines for `m.run(engine=...)`, T29).
2. Runtime registration with the same effect, for notebooks and tests:
   `mn.register_model`, `mn.register_function`, `mn.register_reader`,
   `mn.register_engine` (confirm the names in review).
3. Names: an external model id is `package:model` (`mn.load("sdepi:seir")`); a clash with a
   built-in name is an error that names both packages.
4. `moniac.testing`: `assert_runs_equal(a, b, rtol=...)`, `assert_model_valid(m)` (units,
   extreme conditions, no NaN), `check_model_file(path)` (rule 4 of this README),
   `check_function(fn)` (works on ensembles, deterministic with `rng`, declares units) and
   `check_engine(engine)` (runs T13's conformance suite against an engine).
5. A template for an extension package in `templates/extension/` and a page on writing one,
   in both languages.

## Acceptance criteria

- A test loads a model, a structure and a function from a small package in
  `tests/data/extension/`, installed in a temporary environment or with faked entry
  points.
- `check_engine` passes for the NumPy engine and fails with a readable report for a
  deliberately broken one.
