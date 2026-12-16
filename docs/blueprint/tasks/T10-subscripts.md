# T10 · Named dimensions (subscripts)

Phase 2 · depends on: T14, T15 · blocks: T11, T18, T23, T33 · size: L

## Goal

Let one definition stand for a family of variables over named dimensions (regions, age
groups, sectors), with the semantics of xarray: dimensions have names, operations align by
name, and reductions say which dimension they remove. This covers textbook section 10.4
and is needed for cohort models (T23), multi-region economies and the array functions of
T18. Section 5.2 of `docs/blueprint/design-1.0.ko.md` shows the intended code.

## What exists

- T14's IR gives every element a `dims` field, empty so far; the passes and the NumPy code
  generator handle one value per run.
- Values are already vectors over runs: an ensemble has shape `(n_runs,)`.
- `m.run()` returns a DataFrame with one column per variable; T15 adds `to_xarray()`.
- `src/moniac/io/vensim.py` skips subscripted equations.

## Scope

1. Python API:
   ```py
   region = mn.Dim("region", ["seoul", "busan", "rest"])
   age = mn.Dim("age", ["0-14", "15-64", "65+"])
   pop = m.stock("population", init, dims=(region, age), unit="people")
   deaths = m.flow("deaths", pop * mortality, source=pop, unit="people/year")
   working = m.aux("working_age", pop.sel(age="15-64"))
   national = m.aux("national", pop.sum(("region", "age")))
   ```
   A value for a dimensioned constant or initial value may be a scalar (broadcast), a
   pandas Series or DataFrame whose index levels carry the dimension names, a dict, or an
   array in the order of `dims`. Operations broadcast by dimension name (`mortality` over
   `age` times `pop` over `(region, age)` gives `(region, age)`). `.sel()`, `.isel()`,
   `.sum(dim)`, `.mean(dim)`, `.min(dim)`, `.max(dim)` and `.prod(dim)` select or reduce.
   A mapping from element to expression defines element-wise equations. Mappings between
   two dimensions (subranges) are optional for this task.
2. SD-Markdown, with Korean keyword 차원 for `dim`:
   ```sd
   dim region: seoul, busan, rest
   stock population[region, age] = 100 [people]
   aux national = SUM(population[region!, age!]) [people]
   ```
   The writer saves every dimensioned model that Python can build.
3. IR and engine: dims recorded in the IR; the NumPy engine adds axes after the run axis;
   stateful functions keep the dimensions of their input; functions `SUM`, `PROD`, `VMIN`,
   `VMAX` and `ELMCOUNT`.
4. Results: `m.run()` stays a pandas DataFrame, with columns such as
   `population[seoul,0-14]` (the naming PySD uses). `df.sd.get("population")` returns a
   DataFrame with column levels named after the dimensions, `df.sd.to_xarray()` keeps the
   dimensions, and `df.sd.plot("population")` draws every element. Overrides in `m.run()`
   accept a Series or a dict per element.
5. Units, loops (one loop per variable family, not per element), `equilibrium()` and
   `m.explain()` work on dimensioned models.
6. Vensim import of subscript ranges and subscripted equations.
7. Docs in both languages (the Python guide and the language reference) and a library
   example: a two-region migration model.

## Acceptance criteria

- A two-region population model gives exactly the same trajectories as two copies of the
  scalar model.
- Ensembles work: internal shape `(n_runs, *dims)`, and `Ensemble.to_xarray()` has the
  dims `time`, the run or swept parameters, and the model's dims.
- Unknown dimensions or elements and mismatched dimensions give clear errors with the
  variable name, and the line number in SD-Markdown.
- The existing library models are not slower by more than 10%. Report the run time of a
  model with 10,000 elements in the PR, as input for T29.
