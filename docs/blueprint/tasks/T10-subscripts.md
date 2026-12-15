# T10 · Subscripts (arrays)

Phase 1 · depends on: none · blocks: T11, T23, T33 · size: L

## Goal

Let one definition stand for a family of variables over a dimension (regions, age groups,
sectors), as Vensim subscripts do. This covers textbook section 10.4 and is needed for
cohort models (T23) and multi-region economies.

## What exists

- `src/moniac/dsl/parser.py` turns each line into an element (`stock`, `flow`, `aux`,
  `const`, `lookup`, `data`); `src/moniac/core/elements.py` holds them.
- `src/moniac/core/compiler.py` orders equations and generates NumPy code through an AST
  whitelist. Values are already vectors: an ensemble of runs has shape `(n_runs,)`.
- `src/moniac/core/results.py` returns a DataFrame with one column per variable.
- `src/moniac/io/vensim.py` skips subscripted equations.

## Scope

1. Syntax (one definition per line, as everywhere else). Proposed, adjust if you find
   something cleaner and document it:
   ```sd
   dim region: north, south
   stock population[region] = 100 [people]
   const birth_rate[region] = 0.03, 0.02 [1/year]
   flow births[region]: -> population = population * birth_rate [people/year]
   aux total = SUM(population[region!]) [people]
   ```
   Korean keyword for `dim`: 차원.
2. Compiler: an extra trailing axis for the dimension; element-wise equations; per-element
   overrides (`birth_rate[north] = 0.04`); functions `SUM`, `PROD`, `VMIN`, `VMAX`, and
   `ELMCOUNT`. Mapping between two dimensions is optional for this task.
3. Results: columns named `population[north]`; `df.sd.plot("population")` draws all
   elements; parameter overrides accept a list or a dict per element.
4. Units, loops (one loop per variable family, not per element) and `equilibrium()` work
   on subscripted models.
5. Vensim import of subscript ranges and subscripted equations.
6. Language reference (`docs/{en,ko}/language.md`) and a library example (a two-region
   migration model).

## Acceptance criteria

- A two-region population model gives exactly the same trajectories as two copies of the
  scalar model.
- Ensembles still work: shape `(n_runs, n_elements)` internally, a long DataFrame outside.
- Clear errors, with line numbers, for unknown dimensions or elements and for
  mismatched dimensions.
- No slowdown above 10% on the existing library models (time `m.run()` before and after).
