# T15 · Results layer: any dataframe in, polars and xarray out, `rng`

Phase 1 · depends on: T04 · blocks: T10 · size: M

## Goal

Let users keep the dataframe library they already use. Results stay pandas by default
(decision 3 in `docs/blueprint/design-1.0.ko.md`), inputs that take a table accept pandas,
polars or pyarrow, results convert to polars and xarray without losing time, runs or
units, and random numbers follow the Scientific Python convention for `rng` (SPEC 7).

## What exists

- `m.run()` returns a pandas DataFrame with the `df.sd` accessor (`at`, `fit`, `phase`,
  `plot`, `time_label`, `to_long`, `to_polars`, `units`). Array overrides return an
  `Ensemble` (`src/moniac/core/results.py`) with `to_long` and `to_polars`.
- `m.sweep(param, values)` varies one constant.
- Table inputs (`m.data(...)`, `m.run(data=...)`, `mn.calibrate(model, data, params)`)
  expect pandas objects.
- `seed: int | None = 0` appears in `Model.run`, `mn.monte_carlo`, `mn.sample`,
  `mn.calibrate`, `mn.optimize`, `Simulator` and `DecisionGame`. `RunContext.draw()` in
  `src/moniac/core/functions.py` gives every random call site its own stream,
  `np.random.default_rng([seed, site, function_seed])`; `seed=None` currently means 0.
- Extras: `polars = ["polars>=1.0"]`; there is no xarray extra.

## Scope

1. Inputs: accept polars and pyarrow tables wherever a pandas table is accepted, through
   one helper. Use [Narwhals](https://narwhals-dev.github.io/narwhals/) if it makes the
   helper simpler, but only through an extra: the maintainer decided on 16 December 2026
   that it does not become a required dependency. Without it, fall back to the input's own
   `to_pandas()`.
2. Output type: `mn.options.dataframe = "pandas" | "polars"`, also usable as a context
   manager (`with mn.options(dataframe="polars"):`), for `m.run()` and the tables that
   analyses return. Register the `sd` namespace on polars DataFrames
   (`pl.api.register_dataframe_namespace`) so `df.sd.plot()` works there too; keep units
   where polars has no `attrs`.
3. `df.sd.to_xarray()` and `Ensemble.to_xarray()` return an `xarray.Dataset` with dims
   `time` and `run` (or the swept parameters, item 4), units in `attrs`. New extra
   `xarray = ["xarray>=2024.1"]`.
4. Grid sweeps: `m.sweep(saving_rate=[...], depreciation=[...])` runs the Cartesian product
   as one ensemble. The `Ensemble` keeps the swept parameters as coordinates:
   `ens.sel(saving_rate=0.2)` and `ens.to_xarray()` with dims `time`, `saving_rate`,
   `depreciation`. `m.sweep(param, values)` keeps working.
5. `rng` in every public function that draws random numbers: an int, a
   `numpy.random.Generator` or None. An int gives exactly the numbers today's `seed` gives;
   a Generator seeds the run once (draw one integer from it); None means fresh entropy, as
   SPEC 7 says. The default stays 0 so that runs repeat. `seed=` keeps working with a
   `DeprecationWarning` that names `rng`, until 1.0 (T40 removes it). The `seed` argument of
   random functions inside equations (`RANDOM_NORMAL(..., seed)`) is part of the model and
   stays. Note the change for `seed=None` in `CHANGELOG.md`.

## Acceptance criteria

- `mn.calibrate(m, polars_frame, ...)` gives the same estimates as with the pandas frame.
- With `mn.options.dataframe = "polars"`, a test runs the code of practice guide 1 and
  `df.sd.plot()` works.
- `Ensemble.to_xarray()` holds the same values as the ensemble arrays, with dims named
  after the swept parameters.
- `rng=7` and `seed=7` give identical runs, `seed=` warns, and a Generator works.
- Without polars, xarray or Narwhals installed, everything that does not need them works,
  and the tests that need them skip.
- T16 also edits `src/moniac/analysis/`: if both tasks are open at once, the later one
  rebases.
