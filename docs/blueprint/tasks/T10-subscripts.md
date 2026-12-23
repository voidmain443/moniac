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
each with a reproduction. Most are on lines older than the fixes; F20, F21 and F25 are on
lines of the fixes. Seven are in version 0.2.0 as well: F06, F11, F14, F18, F19 and parts
of F13 and F15.

The second follow-up of this task took 22 of them, on the branch of the task. F03 and F04
were fixed before it (SEM-DIM-8, above), and F08 is the maintainer's decision. The list
says for each finding what was found and what happens now.

A model that changes without a word:

- F11. `to_markdown()` left out a flow that a stock names from its side (`inflows`,
  `outflows`), so a file that was read and saved read back with stocks that did not
  change. Now such a link is written as an end of the flow (`flow out: a -> b`), and the
  model that reads back has the same wiring and the same results. A flow that two stocks
  name on the same side has no form: `to_markdown()`, `to_text()` and `save()` to `.md`
  raise `ModelError`, which names the flow and the stocks and says to save the IR's JSON.
  The same holds for a lookup with `extrapolate`. LANG-LIMIT-1 says so in both editions.
- F19. A chain of comparisons `3 > 2 > 1` was 1 from the Vensim reader and 0 from the
  XMILE reader. The XMILE standard joins operators of one level to the left (section
  3.3.1), so the XMILE reader was right: it now also records a `changed` entry
  (`comparison_row`) where an equation compares a comparison without parentheses.
  Vensim's documentation of its operators gives the comparisons one level and does not
  say how a row is grouped, so the Vensim reader refuses a row with a `ParseError` that
  asks for parentheses. `docs/*/spec/differences.md` and the guide say both.
- F18. Digits other than 0 to 9 were read as numbers where a reader called `float()` or
  `int()`. Now a number has the digits 0 to 9 (LANG-LEX-6, with the grammar), checked
  before any `float()` or `int()` of text from a file. One place of the reviewer's probe
  stays as it is: the range after a unit in a Vensim file is no number of the model, and
  with such digits the bracket stays in the unit.
- F17. A variable given for a subrange was saved as Markdown that `mn.parse` refuses.
  Such a variable has a part for each element, and an element of two dimensions cannot
  stand in the head of a definition, so no form reads back: the writer raises
  `ModelError`, which names the variable, the element and its dimensions and says to
  save the IR's JSON. XMILE and JSON keep such a model.

A file of a few hundred bytes that cost hundreds of megabytes:

- F01. XMILE `DELAY`, `DELAYN` and `SMTHN` without an initial value hold their first
  argument twice, and nested they doubled the equation at every level. moniac has no
  function that takes "no initial value", so the argument is still written twice, and
  each repetition is counted before it is made: a file may ask for 20,000 repeated terms
  (`MAX_AGAIN`). The trees share the argument until then, so a refusal takes no memory.
- F02. Vensim `VECTOR SELECT` that weights its values holds its selection twice. It is
  counted in the same budget, after the call is rewritten and before anything walks the
  equation.
- F05. `to_xmile()` wrote an argument up to three times. Each operand of a chain of
  comparisons is now written once and its text used twice, and what `INTEGER`, `XIDZ`,
  `ZIDZ`, `PULSE` and a chain repeat is counted before it is written: a document repeats
  at most 1,000,000 characters (`MAX_REPEATED`), and above that `to_xmile()` raises
  `ModelError`.
- F06. YAML aliases in the front matter were written out in full. The front matter is
  plain YAML now: an anchor or an alias is a `ParseError` with its line (LANG-DOC-2), and
  the writer never writes one. No model of the library or of the tests needs them.
- F07. Ranges inside each other were counted when a range was finished. The elements of
  the ranges that are still being read count toward the limit of the file, so the
  refusal comes before the names are made, with the same memory at every depth.
- F09. XMILE: the table of a variable was written into every call of it. The points are
  now one lookup of the model (`<variable>_table`), which the calls name, with a
  `changed` entry in the report.
- F08. A saved value of a run costs 20 to 24 bytes in a table of many rows and 176 to
  207 in a table of two rows, so the 100,000,000 values of SEM-RUN-5 can take 2 GB and
  more. Open: a decision for the maintainer, and `MAX_SAVED` is as it was.

An exception that was not moniac's:

- F12. `read_vensim` raised `RecursionError` for `VECTOR SELECT` 72 levels deep around a
  sum of 170 terms. The depth is now checked of what was rewritten, both after the
  functions of Vensim get their meaning and after the subscripts are written out.
- F13. A file at the limits of nesting ended in `RecursionError` from a caller 172 to
  244 frames deep and could not run from a caller 8 frames deeper. The limits now count
  what a level costs: measured under Python 3.11 to 3.14, a level takes 3 frames of
  Python's stack for an operator, 6 for a call and 15 for a function over a dimension,
  so a level inside a call counts as two terms of the 250 and one inside `SUM` or
  `VECTOR SELECT` as five. An equation at the limits takes 750 frames, and a file that a
  reader accepts compiles and runs from a caller 150 frames deep. From a deeper caller,
  `read_vensim`, `read_xmile`, `from_ir`, `to_markdown`, `to_xmile`, `to_json`, `save`
  and a run end in an error of moniac's (`stack_deep`).
- F14. `mn.parse` let errors of YAML through, and errors of `float()` for a setting.
  Both are `ParseError` now, with the line or the name of the setting.
- F15. IR documents: a number too long for a float and text where a unit belongs are
  `ModelError` in the reader, a lookup without points is a `ModelError` of the compiler,
  and `to_xmile()` compiles the model before it writes, so it raises the compiler's
  errors.
- F16. `to_xmile()` raised `IndexError` or `KeyError` for a file that a reader accepted
  and the compiler refuses. It raises the compiler's error now, and so does `to_pysd()`.

Time that grew with the square of the file, each now a dictionary or a set:

- F10. Vensim `:EXCEPT:`: 20,000 elements and 200 exceptions take 0.06 s, from 1.0 s.
- F20. XMILE arrays with `moniac:part`: 2000 variables take 0.07 s, from 0.67 s.
- F21. Vensim ranges that share their first element: 4000 ranges take 0.3 s, from 1.0 s.
- F22. Many dimensions, in every reader and in SD-Markdown: 4000 take 0.06 s, from
  0.36 s.
- F23. One Vensim variable with an equation for each element: 16,000 equations take
  0.2 s, from 1.8 s.
- F24. XMILE `LOOKUP(g, x)`: 250 variables of 50 calls take 0.16 s, from 0.54 s.

XML:

- F25. A wrong name of the encoding went unnoticed in four spellings. The declaration is
  read whole: one that holds `encoding` and cannot be read, a name that is not one of the
  family of the bytes, and a byte order that the name contradicts are `ParseError`.

## Six more findings: G1 to G6

They came after the brief of the second follow-up, from the worker of T11 and from the
coordinator's probes, and are fixed on the same branch.

- G1. A variable named like a function switched off Vensim's meaning of the function.
  The reader asked whether the name was a variable of the file; it asks now whether it
  is a table of the file, the only thing that a call names in place of a function
  (FN-CALL-1). `DELAY CONVEYOR`, `QUEUE FIFO`, the counts of arguments and the actions
  of `VECTOR SELECT` are reported as before, with or without such a variable.
- G2. Long names written out by element. The terms were counted and the characters were
  not. Both readers count the characters of a name after its first 32, each time that
  the name is written for one more element or a second time, and refuse a file that
  asks for more than 5,000,000 (`MAX_WRITTEN_TEXT`). A name of up to 32 characters costs
  nothing, so no file of the public test suite comes near: the most there is 4262
  characters of names in all. 2000 elements and a name of 5000 characters are refused
  in 0.15 s; 2000 and 500, which is 1 million characters, are read as before.
- G3. Python's `re` keeps memory for every repetition of a group. The repetitions of
  the patterns that run over the text of a file or of an equation are possessive:
  `_QUOTED`, `_GROUP`, `_ITEM` in `io/vensim_arrays.py`; `_LOOKUP_DEF`, `_RANGE`,
  `_PLAIN_NAME`, `_WORDS`, `_QUOTED` in `io/vensim.py`; `quoted` and `ident` in
  `io/xmile_expr.py`; `NUMBER`, `_NUMBERISH_RE`, `_SUBS_RE`, `_PATH_RE` in
  `core/expr.py`; `_PATH` in `dsl/parser.py`; `OUTPUT_RE` and the pattern of a
  connection in `dsl/blocks.py`; `LABEL` in `ir/nodes.py`. Each was compared with the
  form it had on 150,000 random texts, with `match`, `fullmatch`, `search` and
  `finditer`: no difference. A run of 600 KB takes under 10 MB in every case of the
  coordinator's script but one: a name of 300,000 words takes 35 MB, which are the words
  themselves and no memory of `re`. More than 16 subscripts on one variable are refused
  before they are built (300,000 took 370 MB and 9 s).
- G4. An equation of a Vensim file that is no equation is a `ParseError` with its line
  and the cause in its text. An identifier is a name of Python whatever the name of the
  file holds: a character that `\w` takes and a name does not becomes an underscore.
- G5. A unit that SD-Markdown cannot hold. The coordinator decided: what writes a whole
  model (`to_markdown()`, `to_text()`, `save()` to `.md`) refuses a unit that does not
  read back as the same unit by UNIT-4, with a `ModelError` that names the element,
  shows the unit and says to change it or to save as JSON. The writer decides by reading
  back the line it would write with the parser itself, and remembers the answer by the
  text of the unit. `definition_line`, which the `repr` of a variable calls, never
  raises and writes a unit as before, on one line and without `[`, `]` and `#`: the fix
  of 0.2.0 against new definitions is tested there now
  (`test_one_written_line_never_holds_a_second_definition`). Three tests that asserted
  that a unit with brackets is written were changed to assert the refusal, with the
  coordinator's word; their other assertions stand.
- G6. Nothing to fix here.

Open for the maintainer after these:

- Whether SD-Markdown gets a form for `#` in a unit. `#` is a base unit by UNIT-3 and
  people do write `#/year`; today such a model is saved as JSON or XMILE. It is a
  change of the language and was not made.
- `to_xmile()` and the JSON form keep the units that SD-Markdown refuses, with two
  exceptions in XMILE: a carriage return in a unit reads back as a line feed, and a unit
  with a form feed or another character that is no character of XML is refused by
  `to_xmile()` with a `ModelError`.
- A number too large for a double, such as one of 5000 digits or `1e400`, is infinity
  without a word in a Vensim file and in SD-Markdown. No rule of the specification says
  so; the value was left alone.
- An equation of SD-Markdown has no limit of length. One name with 300,000 dots in an
  equation of 600 KB is refused, after Python's own parser took 120 MB for it. This is
  the parser of equations in `core/expr.py` and no pattern.
- The limit of G2 and `MAX_MACRO_TEXT` of T11 counted the same kind of thing. They are one
  budget of 5,000,000 characters since the review of the macros
  ([T11](T11-modules-macros.md)).

## The second follow-up: 23 December 2026

What changed besides the findings:

- Limits, in the section "Limits" of the import guide and tested at the number and one
  above it: 20,000 terms that a reader writes a second time for one file; 1,000,000
  characters that `to_xmile()` repeats for one document; the 250 terms of an equation
  count a level inside a call as two and one inside a function over a dimension as five.
- Messages in English and Korean for each new error and for the two new entries of the
  import report (`gf_called`, `comparison_row`).
- Tests in `tests/test_hardening.py` for what a hostile file does, each with sizes that
  are harmless without its fix, and beside the tests of each reader for what reads
  (`tests/test_xmile.py`, `tests/test_vensim_functions.py`,
  `tests/spec/test_spec_language.py`).

Decisions that the maintainer may want to change:

- F11 and F17: `to_markdown()` raises where it wrote a model that computed other numbers
  or did not read. Eleven Vensim models of the public test suite hold a variable given
  for a subrange and four XMILE models a flow that two stocks name: they read, run and
  save as JSON and XMILE, and cannot be saved as SD-Markdown.
- F19: a row of comparisons in a Vensim file is refused. Running Vensim on
  `IF THEN ELSE(3 > 2 > 1, 1, 0)` would settle it.
- F13: the weights of the limit of 250 refuse some equations that were read before, such
  as 78 calls around a sum of 170 terms, which never ran from a test.
- F01, F02: the repeated argument is counted and not written once. Up to the limit a
  file of 400 bytes can still make an equation of 100,000 characters, which compiles in
  about a second and 150 MB.

Forms of the language that would let SD-Markdown hold what it refuses today, proposed
and not added:

- A word after the points of a lookup: `lookup g = (0, 0), (1, 1) extrapolate`.
- A list of stocks at an end of a flow, for a flow that several stocks name:
  `flow out: a, b ->`.

### Not done

- Subranges in SD-Markdown. A variable over a subrange with a part for each element has
  no form, and `to_markdown()` refuses it (F17). The readers hold subranges as
  dimensions of their own, as before.
- `MAX_SAVED` and the memory of a saved value (F08).
- A function of moniac that takes "no initial value" for `DELAY_FIXED`, `DELAYN` and
  `SMOOTHN`, which would let F01 write the argument once.
- A reader that raises `EquationError` and not `ParseError` for an equation it cannot
  compile (an unknown function, a number with other digits): both are errors of
  moniac's, and the kind is as it was before the review.

## After the merge of the second follow-up

The branch was merged into the working branch on 23 December 2026. Every check passed on
it before the merge, under Python 3.11 to 3.14 and with the lowest versions of the
dependencies: 3879 or 3880 tests, 198 rules with 369 tests that name them, the 216 tests
of the PySD bridge with PySD installed, and the conformance numbers as before (175
passed, 15 differs, 85 not supported). The reproductions of the second review and of G1
to G5 were run against the merged source.

The read of the merge found one thing more. The fix of F10 made a set of every range on
the left side of a definition for its exceptions, also where the definition has none: an
equation over a range of 100,000 elements took 2 ms more for that, and a file may have
one on every line (400 of them took 1.1 s where they take 0.2 s). A definition without
exceptions looks at no element now, and the set of a range is made once
(`test_a_definition_without_exceptions_looks_at_no_element_of_its_range`). The guide
named a superscript two as a character that becomes an underscore; NFKC makes it the
digit 2, so that example is gone.

## State after the studio for dimensions, 23 December 2026

The branch `p2-studio-dims-modules` gave the studio variables and constants with
dimensions; the guide (`docs/en/howto/studio.md`) says how a reader uses them.

- A variable with dimensions has one chart with a line for each element that the page
  shows, in the colour of the element: the eight colours of `moniac.viz.style.PALETTE`, in
  the order of the dimension. An element keeps its colour while it is shown, and one that
  the reader adds takes the colour that is free. The chart has a legend of the elements, a
  legend of the styles of the runs (current solid, compared dashed, kept dotted), labels
  at the ends of the lines where they do not collide, and a table of the value of each
  element at the player's time. A variable of several dimensions draws along one of
  them, chosen in the panel, at one element of each of the others. The page computes
  no sums or other reductions.
- A constant with dimensions has a slider for each element: a row in the diagram for each
  line that the charts draw, and a list in the panel, 40 at a time with a box to find an
  element. The key of an element (`capacity[provinces]`) is a key of `state.constants`
  and of a request, and goes to `m.run()` as it is. A constant with one value for every
  element (`const k[r] = 5`) was a single constant of the page before; it has a slider
  for each element now.
- Limits, for the maintainer to confirm: at most 8 lines in a chart and 8 rows in the
  diagram (`MAX_LINES`, one for each colour); sliders and the list of a dimension's
  elements for at most 10,000 elements (`MAX_ELEMENTS`); a run of more than 200 columns
  (`ALL_SERIES`) sends only the columns without dimensions and those that the request
  names in `series`, at most 8 of each variable. 400 columns of 601 points took 0.09 s
  and 2.1 MB to send. A model of 500 elements (2,000 columns) starts in 0.04 s and runs a
  request in 0.04 s, 95 KB. The engine's own limits bound a run.

Not done: lookups and data variables with dimensions, subranges and mappings, as before.

### What the check of the branch found

The branch was measured at doubling sizes for each thing that a model may have thousands
of, and its runs were compared with `m.experiment()`. The faults were corrected after the
merge, each with a test that fails on the merged code.

- An experiment that sets one element of a constant whose value is an equation
  (`const c[r] = a * k[r]`) and then a constant of that equation ran with other numbers
  than `m.experiment()`: the page sent the two as sliders, in the order of the page. A
  constant that is an equation has no slider now, with or without dimensions, and the
  server gives it the values that the experiment leaves it with, in the order of the
  experiment (`changed_constants` of `core/model.py`).
- A request for a column with a blank in its name (`pop[ c1 ]`) ended in an error of the
  server in a large model, and a small model accepted any spelling. A request names a
  column as the run does, or it is refused.
- The server kept the own baseline of every experiment that was asked for. It keeps one.
- The start read the values of all constants for each constant with dimensions, and the
  thought experiments read the model again for each of their keys, at the start and at
  every state of the page. A model of 2,000 constants with a dimension each took 9.7 s to
  open and takes 0.05 s. One experiment that sets 2,000 elements took 10 s to open and
  4 s for each state, and takes 0.1 s and 0.06 s.
- To send a run the server asked the frame for one column at a time, and pandas copies
  what a frame says about its columns (`attrs`) each time, in 0.2.0 too. A run of 4,000
  columns took 23 s to send and takes 0.05 s; a model of 6,400 variables without
  dimensions took 23 s to open for the same reason.
- `Simulator.set` read the model again for each key that names a constant with
  dimensions: 4,000 keys took 20 s and take 0.06 s (`ConstantChanges`). A call that was
  refused at a later key kept the keys before it, in 0.2.0 too: the simulator said that
  the constant had changed while the run went on with the old value. A call sets all
  that it names or nothing now.

For the maintainer to confirm: a constant that is an equation has no slider; a request
names a column exactly as the run does; the server keeps one own baseline.
