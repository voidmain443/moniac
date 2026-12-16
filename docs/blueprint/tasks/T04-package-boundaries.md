# T04 · Package boundaries: one facade per package, internal interfaces, types

Phase 1 · depends on: none · blocks: T05, T14, T15, T16 · size: M

## Goal

Make the dependency rule something CI checks: the inner packages (`core`, `analysis`,
`experiment`) import the outer ones (`viz`, `dsl`, `io`, `data`, ...) only from one facade
module each, and no module uses another module's private names. Every public call stays as
it is: `m.diagram()`, `m.loops()`, `m.studio()`, `m.explore()`, `runs.plot()`, `fit.plot()`.

## What exists

- Top-level imports have no cycles; `core` imports only `errors` and `i18n` at the top.
- Lazy imports inside functions point outwards: `core/model.py` and `core/results.py` →
  `analysis`, `data`, `dsl`, `experiment`, `viz`; `dsl/cld.py` → `analysis`, `viz`;
  `analysis` and `experiment` → `viz` (the `plot()` of results).
- Private names used across modules: `analysis/loops.py` uses `core.compiler._CodeGen`;
  `io/vensim.py` uses `_MULTIWORD_RE` and `_split_top_level` and sets `model._compiled = None`;
  `viz/explore.py` imports `_dimensionless`, `_display`, `_plt`, `_time_label` and
  `_with_unit` from `viz/plot.py`; `core/model.py` calls `comp._hint`.
- `src/moniac/py.typed` ships. About 68% of 511 functions annotate their return type and
  59% annotate every argument. No type checker runs in CI.
- `library/__init__.py` reads model files through `Path(__file__)`, while the studio uses
  `importlib.resources`.
- Long functions outside `viz`: `analysis.calibration.calibrate` (157 lines),
  `core.compiler._stateful` (118), `analysis.optimize.backcast` (104).
- The analysis behind this task: `docs/blueprint/architecture.ko.md` (Korean), section 2.

## Scope

1. Facades: move every method of `Model` and `Ensemble` that imports an outer package into
   `core/_facade.py` (mixins whose methods do one lazy import and one call), so
   `core/model.py` and `core/results.py` import nothing outside `core`, `errors` and `i18n`.
   Do the same for result objects in `analysis` and `experiment` (`analysis/_facade.py`,
   `experiment/_facade.py`) and for `CLD.diagram()` in `dsl`.
2. Enforce it with [import-linter](https://import-linter.readthedocs.io/): a layers contract
   (from the top: `cli`/`jupyter`/`llm`; `viz`; `dsl`/`io`/`data`/`library`;
   `analysis`/`experiment`; `core`; `errors`/`i18n`/`_version`) with `ignore_imports` only for
   the `_facade` modules, run as `lint-imports` in CI.
3. Internal interfaces in place of the private names: `CompiledModel.compile_expr()` (for
   loops), `Model.invalidate()` (for the Vensim reader), public helpers in the Vensim
   reader's own module or `dsl`, and `viz/_common.py` for what `plot.py` and `explore.py`
   share.
4. Types: annotate the public entry points (`moniac.load`, `Model`, `Ensemble`, the
   functions in `analysis` and `experiment`, `viz/plot.py`). Add pyright in basic mode to CI:
   no errors in `core`, `dsl` and `analysis`; other packages are reported but do not fail.
5. `library/__init__.py` through `importlib.resources`.
6. Split `compiler._stateful()` into a table of small expanders, one per stateful function,
   and `calibration.calibrate()` into building the objective and running the solver.
7. Copy the code rules of `architecture.ko.md` section 2.3 into `CONTRIBUTING.md`, in
   English and in the Korean part.

## Acceptance criteria

- `lint-imports` passes in CI and fails if, for example, `core/model.py` imports
  `moniac.viz`.
- A test parses every module with `ast` and finds no import of a `_`-prefixed name from
  another module (the `_facade` and `_version` modules and dunder names excepted).
- All existing tests pass with changes to imports only, and `dir(moniac)` lists the same
  public names.
- pyright (basic) reports no errors in `core`, `dsl` and `analysis`.
