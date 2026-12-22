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

### What the security review of item 6 found

A review of the branch on 22 December 2026, before the merge, found no code execution and
no access to files or to the network. It confirmed ten groups of problems, each with a
reproduction. Six are in the code of item 6. Four were there before and are reached by a
hostile file; the second is in version 0.2.0. The fixes are a follow-up on the branch,
started that day and finished on 23 December; "The fixes of the review" below records
them. The merge follows.

1. New. A file of a few hundred bytes takes seconds and hundreds of megabytes: the limits
   of the guide are asked of one thing at a time. Two large subranges of one range take
   15 s for 50,000 elements, ten ranges of 100,000 elements take 329 MB, and
   `SUM(x[d0!, d1!] * y[d2!, d3!])` over dimensions of 60 elements builds 12,960,000
   numbers at the run, from a file of 241 bytes.
2. Old. A model saved as Markdown reads back as another model. A title or a name of 72
   letters or more that ends in ` ---` is folded by the YAML writer onto a line of its
   own, and the reader ends the front matter at any line that is `---` after stripping:
   the settings fall back to their defaults, and a title built for it adds definitions
   and settings.
3. New. A subscript in quotes that holds a parenthesis: `x['()0']` reads `x[south]`
   without a word, and others raise `ValueError` or `IndexError`.
4. Old, from the first round of phase 2. An XMILE document type in UTF-32 passes the check
   that refuses one: entities are declared and expanded (400 KB become 6,000,000 letters),
   and nothing is fetched from outside. Declared encodings such as `shift_jis` end in
   `ValueError`, `LookupError` or `UnicodeError`.
5. New. The attributes `moniac:part` and `moniac:eqn` replace what the elements of an
   XMILE file say, under `strict=True` too and without an entry of the report.
6. New. An element named `Time`, `FINAL TIME`, `TIME STEP`, `SAVEPER` or `PI` replaces
   that reserved name in every equation.
7. Old. Names that change what an equation means: `"x-y"` replaces `x-y` in plain text
   and `"2"` the number 2, a lookup `"ABS+"` or an XMILE `<gf name="ABS">` takes the calls
   of `ABS`, and an undefined XMILE name `"a-b"` reads the variable `a_b`.
8. New. `RecursionError` for 1,100 ranges inside each other and for a `SUM` over a
   subrange of 340 elements, which is an honest file.
9. Old. Errors that are not moniac's: `RecursionError` for nested parentheses, unary
   minus and `IF` in an XMILE equation, `ValueError` for an integer of 4,301 digits and
   for `<ypts sep="">`, `SyntaxError` at the run for `NOT` 300 times, and `OverflowError`
   at the run for a save step of infinity or a time step of `1e-320`. A run of 10 ** 12
   steps takes memory until the system stops the process.
10. Old. Time that grows with the square of the file in six places of the readers, and in
    three of the code of dimensions: a dimension of 40,000 elements takes 13.6 s to read,
    and 20,000 parts of one variable 5.7 s.

The decisions for the fixes:

- Reading a file ends in an error of moniac's that names what is wrong, or in a model
  that computes what the file says, in a time that grows with the size of the file and
  of what is built. The limits of the guide hold for a file as a whole, with the same
  numbers in both readers.
- The writer of Markdown breaks no value of the front matter over lines, and the reader
  ends the front matter only at a line that is `---` or `...` with nothing before it.
- The XMILE reader decodes the bytes itself, from a short list of encodings, checks the
  decoded text and gives the XML parser that text.
- A subscript is an element or a range that the file has, or an error. A part from the
  attributes is taken only when it says what the elements say. A reserved name keeps its
  meaning. A name in quotes is replaced only where an equation writes it in quotes, and
  a name that a reader makes is never the name of a function. Each such case is an
  entry of the import report, and an error under `strict=True`.
- Two limits of the engine, which plain model text reaches too: the numbers that one
  expression builds at a time, checked from the shapes when the model is compiled, and
  the values that a run saves, checked before the run starts.

What the review did not reach: `to_pysd()` with PySD running on hostile names, the HTML of
the import report and `m.diagram()` with labels that hold markup, round trips of labels
with control characters, and modules and macros with subscripts.

### The fixes of the review

The follow-up fixed the ten groups on the branch on 23 December 2026. The limits stand in
one place, the section "Limits" of `docs/en/howto/import-vensim.md` and of its Korean
edition, and in `moniac/io/arrays.py`; both readers count with the same numbers.

1. `io/arrays.py` has a budget for a file: 100,000 elements in a dimension, 200,000 in
   all dimensions, 100,000 parts of a variable over all its definitions, 2,000,000 terms
   and numbers written out, 11 digits in a numbered range. Each is asked before the list
   is built. A numbered range is read by a parser that is linear, and the sets of the
   ranges are made once. The engine has the rule SEM-DIM-7: an equation computes at most
   10,000,000 numbers at a time, counted from the shapes at compile.
2. The writer keeps every value of the front matter on the line of its key (LANG-DOC-2).
3. A subscript is a code of the reader's own table or an error; nothing reaches `int()`.
4. `io/xmile.py` decodes UTF-8, UTF-16 and UTF-32 itself, checks the text and gives the
   parser the text; the tree builder refuses a document type too.
5. A part from `moniac:part` is taken only when each element's own `<eqn>` is that part
   for the element; otherwise the entry `moniac_part`.
6. A reserved name keeps its meaning, with the entry `element_reserved`.
7. A name in quotes is replaced only where it is written in quotes. Only a table function
   is renamed away from the name of a function, because only a table takes a call
   (FN-CALL-1); another variable may be named `step` or `delay`, as the test models and
   the round trips of XMILE need. A name that no variable of an XMILE file has is an
   error.
8. Ranges nest at most 100 deep, in whatever order the file has them, and a function over
   a subrange is written out as a tree of rows of 16.
9. An equation of a file is nested at most 80 levels and joins at most 250 terms in a
   row; the error is a `ParseError` that names the variable. The rules SEM-TIME-7 and
   SEM-RUN-5 check the settings and the saved values (100,000,000) before a run.
10. The nine passes are linear. `Dim.elements` is a tuple with a dictionary behind it.

The items that looked wrong: an exception of `:EXCEPT:` that does not fit is an error,
`(a01-a03)` keeps its zeros, `TIME STEP = 0` is read as 0 and the run reports it, numbers
of XMILE have the digits 0 to 9, and `<data>` is an entry of the report.

What the review had not reached, checked with the code running: the HTML of a model and
its diagrams escape markup from both readers, and the import report has no HTML of its
own; JSON keeps every character, and `to_xmile()` now refuses a character that XML cannot
hold; modules and macros with subscripts end in a model or in an error of moniac's; PySD
3.15 fails with `KeyError` for a dimension with an underscore and with `AttributeError`
for a variable named `component`, and `to_pysd()` now raises `ModelError` for both.

## State after the merge of 23 December 2026

Item 6 is merged with the fixes of its review, so every item of the task is merged. The
conformance run passes 175 of the 283 test models. The helpers of the branch's tests
that bound time multiply their bounds by the pace of the machine, as the other hardening
tests do: a machine of CI under coverage is about five times slower than the laptop where
the bounds were set.

The merge was probed with the questions of the review, and one more limit came of it,
the rule SEM-DIM-8. A variable with dimensions holds one value for each combination of
the elements of its dimensions. Nothing counted these values over a model, and the parts
of a variable were put together in arrays of its shape before its size was asked:

- A constant of 32^5 values whose parts are numbers, in a document of 2.2 KB, took 13.7 s
  and 1.4 GB to read, and was read. Twenty dimensions of ten elements raised NumPy's
  `ValueError`.
- A run names a column for each value of a variable and lists a constant by element, at
  about 380 bytes a value: twenty auxiliaries of 64,000 values took 330 MB for a run of
  two steps, and the cost grew with the number of variables.
- `to_xmile()` wrote the parts of a variable out for single elements, for as many elements
  as an IR document named.

The variables with dimensions of one model now hold at most 2,000,000 values in all, the
hidden elements of stateful functions included. `check_values` in
`src/moniac/core/dims.py` asks from the sizes of the dimensions: the parser before it puts
the parts of a variable together, `check_dims` before it checks that the parts cover the
elements, the compiler once more with the hidden elements, and `to_xmile()` before it
writes. A copy of a module counts every value of an array that parts define (LANG-MOD-8).
A model at the limit reads and compiles in 0.3 s with 220 MB, and a run of two steps takes
about a second and 770 MB. The number is the maintainer's to confirm.

The same probing found that the dimensions of one variable had no limit. A variable over
70 dimensions of one element holds one value, so no limit on sizes saw it, and NumPy has
no array of more than 64 dimensions, or of more than 32 in the oldest version that moniac
supports: `mn.parse` raised NumPy's `ValueError` for a variable defined part by part, and
a run did for a constant, from SD-Markdown, from both readers, from an IR document and
from the Python API. The rule SEM-DIM-9 gives a variable at most 16 dimensions and lets
an expression bring at most 16 together. `check_dim_count` in `src/moniac/core/dims.py`
asks before sizes are multiplied, so no message holds a number too long for Python to
print, which 4400 dimensions of ten elements had reached. The public test models use at
most four dimensions for a variable. Sixteen is the maintainer's to confirm.

Not done: a variable with dimensions has no chart and no slider in the studio, lookups
and data variables cannot have dimensions, and the readers skip what the conformance
page lists as not supported.

## What the review of the fixes found

A second reviewer read the fixes (`de89efc..54caae9`) after the merge and probed them. It
found no code execution, no access to files or to the network, nothing that got a
document type or an entity through, and no regression: the conformance numbers and 291
files compared with the code before the fixes are the same. It confirmed 25 findings,
each with a reproduction, and all of them show on the merged code. Most are on lines
older than the fixes; F20, F21 and F25 are on lines of the fixes. F03 and F04 are the
values of a model and are fixed (SEM-DIM-8, above). The rest is the second follow-up of
this task, in progress on the branch of the task since 23 December 2026. Seven are in
version 0.2.0 as well: F06, F11, F14, F18, F19 and parts of F13 and F15.

A model that changes without a word:

- F11. `to_markdown()` leaves out a flow that a stock names from its side (`inflows`,
  `outflows`). The XMILE reader makes such stocks for a flow that several stocks name, so
  a file that is read and saved reads back with stocks that do not change; four public
  test models do (`test_non_negative_*`). LANG-LIMIT-1 says today that SD-Markdown loses
  these links.
- F19. A chain of comparisons `3 > 2 > 1` is 1 from the Vensim reader, which reads it as
  SD-Markdown defines a chain (LANG-EXPR-3), and 0 from the XMILE reader, which reads it
  left to right.
- F18. Digits other than 0 to 9 are read as numbers where a reader calls `float()` or
  `int()`: in Vensim constants, lists, settings, lookups and numbered ranges, in
  SD-Markdown constants, lists, `@sim`, the front matter and lookups, and in the
  `save_interval` of XMILE.
- F17. A variable given for a subrange is saved as Markdown that `mn.parse` refuses; 11
  public Vensim models are.

A file of a few hundred bytes that costs hundreds of megabytes, because something is
written again for each level of nesting or for each call:

- F01. XMILE `DELAY`, `DELAYN` and `SMTHN` write their first argument twice: 17 levels in
  422 bytes take 2.6 s and 386 MB.
- F02. Vensim `VECTOR SELECT` writes its selection twice: 16 levels in 638 bytes take
  4.0 s and 508 MB.
- F05. `to_xmile()` writes an argument up to three times, for `INTEGER`, `ZIDZ`, `XIDZ`,
  `PULSE` and a chain of comparisons: 14 levels in 221 bytes become 108,000,000
  characters and take 682 MB.
- F06. YAML aliases in the front matter are written out in full: 18 lines in 417 bytes
  become a JSON form of 92,000,000 characters.
- F07. Ranges inside each other are counted when a range is finished: 32 levels in 1 KB
  take 3.9 s and 673 MB before the `ParseError`.
- F09. XMILE: the table of a variable is written into every call of it: 1000 points and
  800 calls in 6.5 KB take 3.5 s and 232 MB.
- F08. A saved value of a run costs 20 to 24 bytes in a table of many rows and 176 to
  207 in a table of two rows, so the 100,000,000 values of SEM-RUN-5 can take 2 GB and
  more. This one is a decision for the maintainer and not part of the follow-up.

An exception that is not moniac's:

- F12. `read_vensim` raises `RecursionError` for `VECTOR SELECT` 72 levels deep around a
  sum of 170 terms, which is under the limit of nesting.
- F13. A file at the limits of nesting ends in `RecursionError` when the caller is 172
  to 244 frames deep, and it reads but cannot run from a caller 8 frames deeper.
- F14. `mn.parse` lets errors of YAML through, and `ValueError`, `TypeError` and
  `OverflowError` from the number of a setting in the front matter.
- F15. IR documents: `OverflowError` for a setting of 400 digits, `ValueError` at compile
  for a lookup without points, and `KeyError`, `IndexError` and `AttributeError` in
  `to_xmile()`.
- F16. `to_xmile()` raises `IndexError` or `KeyError` for a file that a reader accepted
  and the compiler refuses: a call with the wrong number of arguments, a flow into a
  stock that is not there.

Time that grows with the square of the file:

- F10. Vensim `:EXCEPT:` checks every element against every exception: 40,000 elements
  and 400 exceptions in 3 KB take 3.9 s.
- F20. XMILE arrays with `moniac:part`: 4000 variables take 2.7 s.
- F21. Vensim ranges that share their first element: 16,000 ranges take 14.3 s.
- F22. Many dimensions, in every reader and in SD-Markdown: 8000 dimensions take 1.5 s.
- F23. One Vensim variable with an equation for each element: 16,000 equations take
  1.8 s.
- F24. XMILE `LOOKUP(g, x)`: 1000 variables of 50 calls take 7.2 s.

XML:

- F25. A wrong name of the encoding goes unnoticed in four spellings. No effect was
  found, since the reader decodes the bytes itself.
