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

## State after the merge of 22 December 2026

Items 1–5 and 7 are merged. The merge also settled what a model with dimensions computes
and what an element may be called:

- Every value is an IEEE double, and a truth value is 1 or 0, with dimensions as without
  (SEM-VAL-1, SEM-VAL-3). The code generator for arrays is `_DimCodeGen` in
  `src/moniac/core/compiler.py`.
- The name of an element is words of visible characters with one blank between them,
  without a comma, a square bracket, a quote, a backslash or one of `! # ; : =`. Names of
  dimensions and elements are what they are after NFKC (LANG-DIM-1, IR-DIM-1). The
  functions are `label_text` and `is_label` in `src/moniac/ir/nodes.py` and `clean_label`
  in `src/moniac/core/dims.py`; the writer refuses a name that breaks the rule.
- `to_xmile()` and `to_pysd()` raise a `ModelError` for a model with dimensions.
- A 10,000-element model runs 200 steps in about 30 ms, and the library models without
  dimensions run as fast as before.

Not done, besides item 6: a variable with dimensions has no chart and no slider in the
studio, lookups and data variables cannot have dimensions, and subranges and mappings
between dimensions have no form in the IR.

## Item 6 as it stands: dimensions in the importers

Size: M. T12 moved the Vensim reader onto the IR and added the XMILE reader and writer and
the PySD bridge. All four stop at a model with dimensions, so the item now covers what is
left of T10 and of T12 ("arrays if T10 is merged").

### What exists

- `src/moniac/io/vensim.py` reads a `.mdl` file into the IR. A subscript range or a
  subscripted equation is a `ParseError` (message `vensim_subscript`). What a reader
  leaves out or changes is an entry of the import report (`model.meta["import"]`,
  `src/moniac/io/report.py`).
- `src/moniac/io/xmile.py` reports `<dimensions>` and arrayed variables as skipped.
  `src/moniac/io/xmile_write.py` writes a model without dimensions, and `to_xmile()`
  refuses one with them (message `xmile_dims`). `to_pysd()` writes through the same code
  after `xmile_for_pysd` has taken every text of people out of the model.
- The IR holds a dimension as `ir.Dimension(name, elements)` in `ir.Model.dims`, the
  dimensions of a variable in `Element.dims`, its numbers in `Element.values` (the last
  dimension fastest), an equation for a part in `Element.cases` and a subscript as
  `ir.Subscript(value, subs, reduce)`. `moniac.core.dims.check_dims` refuses what does
  not fit.
- `scripts/conformance.py` lists the subscript models of the SDXorg collection as not
  supported.

### Scope

1. Vensim: subscript ranges (`region: seoul, busan`), numbered ranges (`(a1-a5)`),
   subscripted constants (lists with `,` and `;`) and equations, equations for single
   elements, `x[a, b!]` in `SUM`, `PROD`, `VMIN` and `VMAX`, and `ELMCOUNT`. Of subranges
   and mappings between dimensions, read what can be written as parts over elements
   without a change to the IR, and report the rest as skipped.
2. XMILE: `<dimensions>`, arrayed stocks, flows and auxiliaries (one equation for all
   elements, and `<element>` for single ones), subscripts and the array functions in
   equations.
3. `to_xmile()` writes dimensions and arrayed variables, and a model with dimensions
   reads back from its XMILE with the same IR.
4. `to_pysd()` for a model with dimensions, if PySD can be given the names safely (see
   the constraints). Otherwise the error stays, and the report says why.
5. The import guide in both languages, the conformance page and the changelog.

### Constraints

- A name from a file names an element only if it passes LANG-DIM-1 after NFKC
  (`clean_label`). A name that does not is an entry of the import report or a
  `ParseError` that shows it, never another name without a word.
- A file decides how many elements a model has. A numbered range or a `size` that asks
  for more elements than a limit that the reader documents is an error before a list of
  that length exists.
- PySD writes text of the model into Python code that it runs. Find out how PySD 3.15
  writes the names of dimensions and elements into that code before it gets any, and
  give it nothing that it does not escape. Generated names with a table back to the
  model's names are a way out.

### Acceptance criteria

- The subscript models of the SDXorg collection that use what the scope names pass in
  `scripts/conformance.py`, and no model that passed before stops passing.
- `regional_migration` → XMILE → model gives the same IR and the same run.
- A `.mdl` file and an XMILE file with an element name that holds a line break, a quote,
  a backslash or a bracket, and one of each with a range of 10 ** 9 elements, end in a
  `ParseError` or an entry of the report within a second.
- With PySD installed, a model with dimensions agrees with PySD within 1e-6 relative, or
  `to_pysd()` raises its error as before.
