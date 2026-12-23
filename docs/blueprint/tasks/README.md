# Task specifications

Each file here is one unit of work for one Orca worker, in its own worktree and branch
(`task/T10-subscripts`, and so on). A spec is self-contained: it names the goal, what exists
today, the files to touch, the acceptance criteria and the commands that verify them. The
plan behind the tasks is `../blueprint.ko.md` (Korean), sections 14 and 15, and the 1.0
design with its decisions is `../design-1.0.ko.md` (Korean).

## Direction

moniac aims to be the standard Python library for people who study system dynamics, with
economics as its flagship field. Vensim and Stella are treated as the previous generation
of tools: their models come in through importers, but moniac's own specification (T51),
not their behaviour, defines what a model means. Decisions 1–7 of the design document
apply to every task; in short: NumPy stays the reference engine and JAX is optional, xarray
is optional, results are pandas by default, SD-Markdown stays a first-class language,
economics plus classic teaching models live in the core while field-specific research
models live in extension packages, `seed` becomes `rng` before 1.0, and `.mdl` is import
only while XMILE is the interchange format.

## Settled

- The name `moniac`, the repository `voidmain443/moniac`, the documentation at
  `voidmain443.github.io/moniac`, and PyPI releases through trusted publishing (0.1.0 is
  out).
- Licences: code, models and the notebooks in `examples/` are MIT. The prose under `docs/`,
  including the specification (T51) and the course pages (T53), is CC BY 4.0, and code
  samples in it are also available under MIT ([`docs/LICENSE.md`](../../LICENSE.md)).
  Decided on 16 December 2026.
- Narwhals does not become a required dependency. T15 may use it only through an extra
  and works without it. Decided on 16 December 2026.
- Items 10–22 of section 10 of the design document, decided on 17 December 2026: among
  them the standard Korean terms, `INF` for infinity, the specification's grammar as the
  reference for the parser, and the provisional rules that are settled against XMILE
  before 1.0.
- Item 23, decided on 22 December 2026: `mn.data.fred` reads FRED through its API with a
  key that each person gets for themselves, as ECOS and KOSIS work. moniac ships no key
  of any service.
- Item 24, decided on 22 December 2026: the release of 0.2.0 is on hold, and phase 2
  starts before it. Version 0.2.0 stays on the branch `phase-1`, which takes nothing but
  fixes for the release. Phase 2 is collected on the branch `phase-2`.
- Item 25, decided later on 22 December 2026: the whole package gets a security review,
  and 0.2.0 is released with its fixes, which ends the hold of item 24. The review covers
  how model text becomes Python, what the package shows in a notebook and serves in the
  studio, and what happens to an API key on the way to a data service. `CHANGELOG.md`
  lists what was found under Security. A check of how equations compute came with it:
  every value is now an IEEE double, as SEM-VAL-1 and SEM-VAL-3 say (the first entry
  under Fixed). The branches of phase 2 are merged after the release and make up 0.3.
- Item 26, decided on 23 December 2026: phase 2 is released as version 0.3.0, with the
  follow-up of T12 in it (non-negative stocks, modules and macros of XMILE). Before the
  release the work fixes what gives wrong numbers and what a security review finds;
  the speed of large models is left for later and stands under "Small follow-ups".

## Dependency graph

```mermaid
flowchart LR
  subgraph P1[Phase 1 · 0.2 foundation]
    T04[T04 package boundaries]
    T13[T13 function tests and conformance]
    T14[T14 model IR and explain]
    T15[T15 results layer and rng]
    T16[T16 method forms and with_params]
    T51[T51 specification]
    T52[T52 glossary]
    T01[T01 docs site]
    T02[T02 CI hardening]
    T06[T06 how-to and explanation pages]
  end
  subgraph P2[Phase 2 · 0.3 dimensions and modules]
    T05[T05 split viz]
    T10[T10 named dimensions]
    T11[T11 modules and macros]
    T12[T12 XMILE and Vensim import]
    T17[T17 structure catalog]
    T18[T18 more built-ins]
    T50[T50 browser practice]
  end
  subgraph P3[Phase 3 · 0.4 analysis and ecosystem]
    T19[T19 validation, modes, archetypes]
    T20[T20 cycle and growth models]
    T21[T21 SFC models and simultaneous equations]
    T22[T22 finance models]
    T23[T23 Korean models]
    T24[T24 data sources and cache]
    T25[T25 loop dominance]
    T26[T26 SALib and EMA adapters]
    T27[T27 interactive charts]
    T28[T28 extensions and mn.testing]
    T29[T29 JAX engine]
    T53[T53 open course]
    T54[T54 teaching models]
  end
  subgraph G[Track G · after phase 2]
    T30[T30 multiplayer games]
    T31[T31 oTree and behaviour estimation]
    T32[T32 LLM features and evals]
    T33[T33 guides 4-8]
  end
  T40[T40 API 1.0]
  T04 --> T05
  T04 --> T14
  T04 --> T15
  T04 --> T16
  T01 --> T06
  T01 --> T50
  T01 --> T33
  T14 --> T51
  T14 --> T10
  T15 --> T10
  T14 --> T12
  T14 --> T28
  T14 --> T29
  T10 --> T11
  T11 --> T17
  T13 --> T18
  T10 --> T18
  T10 --> T23
  T24 --> T23
  T11 --> T28
  T11 --> T33
  T17 --> T19
  T17 --> T53
  T50 --> T53
  T52 --> T53
  T30 --> T31
  T25 --> T32
  T32 --> T33
  P3 --> T40
  G --> T40
```

Phase 0 is done: T03 released 0.1.0 on 2026-12-15. Phase 1 is done: its ten tasks were
merged on 16 and 17 December 2026, followed by two rounds of fixes, and make up version
0.2.0. `CHANGELOG.md` lists what they added. Version 0.2.0 also carries the fixes of the
security review of 22 December 2026 (decision 25) and is the release that follows 0.1.0.

Phase 2 started on 22 December 2026 with T10, T12, T50 and T05, each in a worktree and
branch of its own. The four branches were merged that day, after the release of 0.2.0,
in the order T05, T12, T50, T10 and with all checks after each merge. The result was
collected on the branch `phase-2` on GitHub and went to `main` as version 0.3.0 on
23 December 2026 (item 26). The fixes of the
security review touch files that the four tasks changed as well (the diagram code, the
Vensim reader, the data functions, the compiler), so each merge kept them: the tests in
`tests/test_hardening.py`, `tests/test_data_sources.py` and
`tests/spec/test_spec_semantics.py` fail if one is lost. The new code was read with the
questions of the review before it was merged; "Phase 2 after the first merges" below says
what that changed and what is open.

T10 and T11 both change the compiler, so they run one after the other; T17 builds on
T11's modules, and T18 on T10's dimensions. The second round of phase 2 started on
22 December 2026: T11, T18 and the rest of T10, which is dimensions in the importers.
T18 and T11 were merged that day, in that order; T17 started from the merge of T11
and was merged that night. The worker of the rest of T10 merged both into its branch,
because the three tasks meet in the readers and writers of files, and that branch was
merged on 23 December 2026. The import of Vensim's macros, item 5 of T11, was built on
the branch of T11 and merged on 23 December 2026 as well, as the last task of the round;
"Phase 2 after the first merges" below has the details. In phase 3 the model tasks
(T20–T23, T54) only add model files and tests and run in parallel. Track G (T30–T33)
starts after phase 2. The analysis behind T03–T06 is `../architecture.ko.md` (Korean).

| Task | Title | Phase | Depends on | Size |
|---|---|---|---|---|
| [T03](T03-release-0-1.md) | Release 0.1.0: addresses, the PyPI page and trusted publishing | 0, done | repository decision | S |
| [T01](T01-docs-site.md) | Documentation site: notebooks, API reference, structure | 1, done | none | M |
| [T02](T02-ci-hardening.md) | CI hardening: coverage, minimum versions, links, templates | 1, done | none | S |
| [T04](T04-package-boundaries.md) | Package boundaries: one facade per package, internal interfaces, types | 1, done | none | M |
| [T06](T06-howto-explanation.md) | How-to guides and explanation pages | 1, done | T01 | M |
| [T13](T13-conformance.md) | Tests for every built-in function and a conformance suite | 1, done | none | M |
| [T14](T14-model-ir.md) | Model IR: a public intermediate representation, JSON and `m.explain()` | 1, done | T04 | L |
| [T15](T15-results-layer.md) | Results layer: any dataframe in, polars and xarray out, `rng` | 1, done | T04 | M |
| [T16](T16-method-forms.md) | Method forms, `m.with_params()` and one protocol for analysis results | 1, done | T04 | M |
| [T51](T51-specification.md) | Specification: SD-Markdown, the model IR and simulation semantics | 1, done | T14 | L |
| [T52](T52-glossary.md) | Bilingual glossary of system dynamics terms | 1, done | none | M |
| [T05](T05-split-viz.md) | Split the diagram module and the studio script without changing their output | 2, done | T04 | M |
| [T10](T10-subscripts.md) | Named dimensions (subscripts) | 2, merged, with item 6, the fixes of its review and the second follow-up | T14, T15 | L |
| [T11](T11-modules-macros.md) | Modules and macros | 2, merged, with the fixes of its review and the limits on the size of copies; item 5, the import of Vensim's macros, merged with the fixes of its review | T10 | L |
| [T12](T12-xmile-pysd.md) | XMILE import and export, better Vensim import, PySD bridge | 2, done | T14 | M |
| [T17](T17-structure-catalog.md) | Structure catalog, first batch (`moniac.patterns`) | 2, done | T11 | L |
| [T18](T18-builtins.md) | More built-in functions | 2, done | T13, T10 | L |
| [T50](T50-browser-practice.md) | Practice in the browser (JupyterLite) and Colab links | 2, done | T01 | M |
| [T19](T19-validation-modes-archetypes.md) | Validation report, behaviour modes and system archetypes | 3 | T17 | L |
| [T20](T20-cycle-growth-models.md) | Business-cycle and growth models | 3 | none | M |
| [T21](T21-sfc-models.md) | Stock-flow consistent models, a transactions-matrix check, simultaneous equations | 3 | none | L |
| [T22](T22-finance-models.md) | Finance and investment models | 3 | none | M |
| [T23](T23-korea-models.md) | Korean population, pension and household-debt models | 3 | T24, T10 | L |
| [T24](T24-data-sources.md) | More data sources and a local cache | 3 | none | M |
| [T25](T25-loop-dominance.md) | Loop dominance analysis (Loops that Matter) | 3 | none | M |
| [T26](T26-sensitivity-adapters.md) | SALib and EMA Workbench adapters | 3 | none | S |
| [T27](T27-interactive-charts.md) | Interactive charts, a standalone studio file and animated diagrams | 3 | none | M |
| [T28](T28-extensions-testing.md) | Extension points and `moniac.testing` | 3 | T14, T11 | M |
| [T29](T29-jax-engine.md) | JAX engine (experimental) | 3 | T14 | L |
| [T53](T53-open-course.md) | Open course with self-checking exercises | 3 | T17, T50, T52 | L |
| [T54](T54-teaching-models.md) | Classic teaching models beyond economics | 3 | none | M |
| [T30](T30-multiplayer-games.md) | Multiplayer games and session records | G | none | M |
| [T31](T31-otree-behaviour.md) | oTree export and decision-rule estimation | G | T30 | M |
| [T32](T32-llm-features.md) | LLM features and an evaluation suite | G | T25 | M |
| [T33](T33-guides-4-8.md) | Practice guides 4–8 | G | T01, T11, T32 | L |
| [T40](T40-api-1-0.md) | API stabilisation and the 1.0 release | 4 | all of phases 1–3 | L |

## Phase 2 after the first merges

What the merges changed in the four tasks beyond keeping the fixes of the review. Each
change has tests, and `CHANGELOG.md` describes it under `[0.3.0]`.

- T12. A document type that its encoding hides (UTF-16) is refused like any other. One
  rule decides whether `read_xmile` and `read_vensim` were given a path or text, so text
  from somewhere else cannot ask which files exist. `to_pysd()` gives PySD a copy of the
  model without descriptions, labels and title: PySD 3.15 writes them into the Python
  file that it generates and runs, without escaping.
- T50. The data functions are the reviewed ones, with one question added: whether they
  run in a browser kernel.
- T10. A model with dimensions computes with IEEE doubles and with truth values of 1 and
  0 (SEM-VAL-1, SEM-VAL-3), as a model without them does since the review. One rule says
  what an element may be called in Python, SD-Markdown and JSON (LANG-DIM-1), and names
  of dimensions and elements are what they are after NFKC. `to_xmile()` and `to_pysd()`
  refuse a model with dimensions and say how to save it.

The second round, merged on 22 December 2026. Each task file has a section on its state
after the merge.

- T18. `LOOKUP_AREA` is 0 between equal bounds at infinity too, as its rule says. The
  reader of IR documents takes a whole number from 1 as the site of a call and refuses
  anything else: the compiler writes the site into the code it generates.
- T11. The error for an argument that must name a lookup or a data variable states the
  place of the argument, since a macro parameter of that kind need not be the first.
- Both. Korean messages take `을(를)`, `이(가)`, `은(는)` and `(으)로` after a name that
  they insert.
- T17. The causal loop diagram of a catalog page shows the module of the page; the page
  of `stock_management` drew all four stages of the beer game. A causal loop diagram
  made from a model shows labels in the language of the diagram, as the stock-and-flow
  diagram does. The glossary has the five terms that the catalog added.

Merged on 23 December 2026:

- T11: the size of what copies add, with what its merge fixed. The limits of LANG-MOD-8
  and SEM-MACRO-3 count the nodes of the equations that copies bring (300,000) and the
  characters of their text (5,000,000: paths, units, descriptions, and the names,
  subscripts and numbers of the equations), none of the counts is less than what the
  copies hold, and a copy of a module gives the checked tree other names without reading
  text again. The document of 12.6 KB that took 18 minutes and 1 GB is an error after
  0.05 s. The task file has the measurements.
- The order of `SMOOTHN` and `DELAYN`, found while that merge was probed. The order had no
  upper limit, in version 0.2.0 as well, and every stage is a hidden stock: an order of
  40,000 in a document of 53 bytes took 2.8 s and 75 MB to compile. The stateful
  functions of one model add at most 100,000 hidden elements in all (FN-STATE-2), counted
  from the order before a stage is made. An order of infinity is an `EquationError`, where
  it raised Python's `OverflowError`.
- T10, item 6, with the fixes of its security review. The Vensim and XMILE readers, the
  XMILE writer and the PySD bridge know dimensions, and 175 of the 283 test models pass.
  The review confirmed ten groups of problems. The follow-up fixed them, with the limits
  of the readers in one place of the guide and three new rules (SEM-TIME-7, SEM-RUN-5,
  SEM-DIM-7), and the task file records the fixes. One of the ten is in version 0.2.0: a
  model saved as Markdown reads back as another model when a title or a name of 72
  letters or more ends in three hyphens after a space.
- The values that the variables of a model hold, found while the merge of T10 was probed.
  A variable defined part by part was put together in arrays of its shape before its
  size was asked, and nothing counted the variables of a model together: a constant of
  32^5 values in a document of 2.2 KB took 13.7 s and 1.4 GB to read. The variables with
  dimensions of one model hold at most 2,000,000 values in all (SEM-DIM-8), counted from
  the sizes of the dimensions before an array is made. The code is of the first part of
  T10, merged on 22 December 2026, which no release has.
- The dimensions of one variable, found in the same probing. A variable over 70 dimensions
  of one element holds one value, so no limit on sizes saw it, and NumPy has no array of
  more than 64 dimensions, or of more than 32 in the oldest version that moniac supports:
  reading and running ended in NumPy's `ValueError`. A variable has at most 16
  dimensions, and an expression brings at most 16 together (SEM-DIM-9).
- T10, the second follow-up. A second review read the fixes of item 6 after the merge
  and confirmed 25 findings, most of them on older lines of the readers, the writers and
  the reader of IR documents: models that change without a word when they are saved,
  small files that cost hundreds of megabytes, exceptions that are not moniac's and
  passes whose time grows with the square of the file. The follow-up fixed 22 of them
  and five more that came up while it was built (G1 to G5); two were fixed before it
  (SEM-DIM-8), and the memory of a saved value (F08) is the maintainer's decision.
  SD-Markdown refuses to write what it has no form for where the model would change
  (LANG-LIMIT-1), a number has the digits 0 to 9 (LANG-LEX-6), and the front matter is
  YAML without anchors and aliases (LANG-DOC-2). The task file says for each finding
  what happens now. The read of the merge found one thing more: a definition without
  exceptions made a set of every range on its left side, 2 ms for a range of 100,000
  elements on every line of a file, and it looks at no element now.
- T11, item 5: the import of Vensim's `:MACRO:`, with the fixes of its review, merged on
  23 December 2026. The Vensim reader reads the macros of a file and the calls of them,
  and 181 of the 283 test models pass. An independent review of the first build confirmed
  seventeen findings (M01 to M17): a macro named `GAME` that was never called, a table
  or an input of a macro with the name of another macro, a call in the reader's own form
  that a file could write, and lesser ones. Five were older than the macro reader, in
  whole or in part: the check of macros took the square of the document when a large
  macro was called often, a document at the limits of SEM-MACRO-3 takes 2 s and 490 MB
  at its first run, a `#` in an equation of a Vensim file started a comment, and two
  messages held as much text as the document has. The follow-up answers them, and the
  task file has the list with what happens now. What a call in a macro means is decided
  where its name is read, text that only Python reads is a `ParseError` that says what
  Vensim writes, what the reader writes for macros counts against the limits of a file
  before it is written, and SD-Markdown refuses a dimension whose line does not read
  back (LANG-LIMIT-1). The limits of SEM-MACRO-3 are as they were, and the guide has the
  measured cost of a file at each limit, up to 5.0 s and 910 MB at a first run. The read
  of the merge found one thing more: in a macro, a function whose name has several words
  was refused as text of Python when the file wrote it in lower case
  (`if then else(...)`), and it is read now as in an equation of the model.

Open after 0.3.0, each for a branch of its own:

- The XMILE reader skips conveyor and queue stocks, the `<multiplier>` of a flow and
  arrayed graphical functions. (It reads modules, macros and non-negative stocks since
  the branch `p2-xmile-stocks-modules`: see the state after it in
  [T12](T12-xmile-pysd.md).)
- Lookups and data variables cannot have dimensions. Subranges and mappings between
  dimensions have no form in the IR. (The studio draws variables with dimensions and
  modules since the branch `p2-studio-dims-modules`: see the sections on the state after
  it in [T10](T10-subscripts.md) and [T11](T11-modules-macros.md).)
- T50: nothing was run in Google Colab, and the `Lite` workflow runs for the first time
  when it is on `main`. The guides run in the JupyterLite site that `build_docs.py` writes
  (`tests/test_lite.py`, with a browser).

Phase 2 got a security review of its own on 23 December 2026, as 0.2.0 did. Three
reviewers read the merged whole: the engine, the files in and out, and what reaches a
page, a site or CI. [The record](../reviews/2026-12-23-phase-2-review.md) lists the 51
findings and what was decided for each. One is a security finding, a low one: control
characters of a model file reached the terminal. No text of a model ran code, and no
file made moniac open another one. Twelve findings are wrong numbers without an error.
The fixes of all three areas are merged, each compared with the code before it. The
record says what the checks of each merge found and what the fixes left for later work.

The workers and the merges took decisions that the maintainer has not confirmed. The
status page of the wiki lists them.

## Small follow-ups

Too small for a specification of their own; take one beside a related task.

- The live tests of FRED and KOSIS need a key of whoever runs them, and the `network` job
  of CI reads `FRED_API_KEY` and `KOSIS_API_KEY` from repository secrets. Until the
  maintainer adds them, CI skips the two tests, and `mn.data.fred` has run against the live
  service only as far as FRED's answer to an unknown key. Read FRED's terms of use before
  adding its secret.
- Add `src/moniac/ir` to the packages whose type errors fail CI; it has none today.
- import-linter 2.18 warns that `ignore_imports` in `pyproject.toml` is now called
  `ignored_imports`. Rename it and raise the lowest version in the `dev` extra to the
  first one that knows the new name.
- The GitHub release notes are generated from pull requests, and the first releases had
  none, so they show only a link to the comparison. Use the version's section of
  `CHANGELOG.md` instead.
- The weekly conformance workflow (`conformance.yml`) runs once it is on `main`; check its
  first run.
- `DecisionGame.widget()` draws an empty axes above its chart (seen in T50).
- matplotlib reads a pair of `$` in a label or a unit as mathematics, and text that is no
  valid mathematics (`$x^$`) ends a chart in matplotlib's `ValueError`.
- A model file has no limit of size. Very deep brackets, an equation of megabytes and a
  `DELAYN` of the order 10 ** 9 are errors of moniac since the review of phase 2, but
  the parser reads a whole equation before it refuses it: a sum of 6 MB takes 5 s and
  1 GB.
- `ALLOCATE_BY_PRIORITY` needs memory that grows with the square of the number of
  requesters (129 MB for 2,000). A search over the sorted priorities would need far less.
- `DELAY_CONVEYOR` in an ensemble whose runs have belts of different lengths is about
  30 times slower than `DELAY_FIXED` (0.9 s against 0.03 s for 1,000 runs of 1,000
  steps).
- About 40 messages of the engine exist in English only, among them "initialisation
  failed" and "method ... cannot run a model with ...".
- The functions of T18 have no method forms (`x.delay_conveyor(...)`), and the prompt of
  `mn.llm` names neither them nor modules and macros.
- CI installs no PySD, so the tests that compare a model with PySD
  (`tests/test_pysd_bridge.py`) run only on a computer that has it. A job with the
  `interop` extra would run them.
- `m.run(include_constants=True)` adds the constants to the table one column at a time,
  and pandas warns of a fragmented frame for a model with hundreds of them.
- `m.save()` writes SD-Markdown for every suffix but `.json`, so `m.save("m.xmile")` is a
  Markdown file with that name. XMILE comes from `m.to_xmile()`.
- The Vensim reader refuses a dimension whose elements come from a file
  (`GET DIRECT SUBSCRIPT`) with a message about the name of an element, where it should
  name the function.
- The forms of a model have no single limit for the depth and the length of an equation:
  SD-Markdown takes a sum of about 320 terms, and JSON, XMILE and the document for PySD
  take 250; JSON takes 100 levels and XMILE about 80. `to_pysd()` could give each
  `SMOOTH` or `DELAY1` inside another one a variable of its own, since PySD's time to
  read them more than doubles with each level.
- A variable built with the Python API without `dims=` gets the dimensions of its
  equation in time that grows with the model, because each one lists every dimension and
  every lookup of the model: 4,000 such variables take 0.7 s with one dimension, and 7 s
  when each has a dimension of its own. A model from a file names the dimensions of every
  variable.
- Large models in the studio, measured on 23 December 2026 and left for later; no
  number is wrong. The first state lays out each module as a block of its own (3.6 s for
  1,600 modules of four variables), and a diagram of fewer than 1,000 variables and links
  searches for free places (1.7 s for 100 such modules). `Studio.move` looks at every
  variable for each closed module that a request moves. The page names every column that
  it draws in each request, for a model of tens of thousands of variables with dimensions
  too. `mn.equilibrium` copies the dimensions of the model for each guess of a stock with
  dimensions, and a label of thousands of characters is shortened in time that grows with
  the square of its length (`render._short`, `fitText` of the page).
- XMILE files of megabytes, measured on 23 December 2026 by the review of hostile files
  and left for later; no number is wrong, and memory grows with the file. `to_xmile()`
  takes about four times as long for twice as many modules whose models share a local
  name (5.0 s for 4,000 modules, a document of 1 MB) and about three times as long for
  twice as many inputs of one module (12 s for 32,000 inputs and as many other
  variables, 4 MB). The reader looks through a list for each outflow of one
  non-negative stock before the limit of 50,000 refuses the file (3.2 s for 32,000
  outflows, 2 MB) and for each flow that two stocks share (1.8 s to read 16,000 flows,
  1.4 MB, and 4 s more until the first run refuses the model). The first run of a
  module with 32,000 connected inputs takes 4.2 s (`core/passes.py`).
- A non-negative stock of an XMILE file that starts below zero. XMILE 1.0 says nothing
  about it (sections 4.2 and 4.8.4), and moniac applies the limit as it stands: the
  stock holds less than nothing, so a two-way outflow runs backwards in the first step
  and takes from the stock that it fills. A stock at -10 with an outflow of 4 into a
  stock at 100 gives 0 and 90. The report has the entry `non_negative_outflow` and
  nothing about the start, and `strict=True` reads the file. An entry of its own, or a
  limit of zero for such a stock, waits for a decision.

## Rules for every task

Setup and checks (Python 3.11 or newer, [uv](https://docs.astral.sh/uv/)):

```bash
uv run --extra dev --extra jupyter pytest           # all tests
uvx ruff check . && uvx ruff format --check .       # lint and format
python scripts/check_links.py                       # links in the documentation
MONIAC_NOTEBOOK_TESTS=1 uv run --extra dev --extra jupyter pytest tests/test_notebooks.py
MONIAC_NETWORK_TESTS=1 uv run --extra dev pytest -m network   # only if you touch data sources
uv run --extra docs python scripts/build_docs.py    # both sites, strict, with notebook pages
uv run --extra dev lint-imports                     # package layers
uv run --extra dev pyright src/moniac/core src/moniac/dsl src/moniac/analysis src/moniac/ir
uv run --extra dev python scripts/spec_rules.py     # every specification rule has a test
uv run --extra dev python scripts/conformance.py    # if you touch the engine or the Vensim reader
```

In PowerShell, set an environment variable on its own line before the command:
`$env:MONIAC_NOTEBOOK_TESTS = "1"`.

A new documentation page goes into `nav` of both `mkdocs.yml` and `mkdocs.ko.yml`, under
Learn, How-to, Reference or Explanation; `scripts/build_docs.py` fails when a page is
missing from the nav.

A task is done when:

1. All of the commands above that apply pass, and the new behaviour has tests.
2. Every user-facing text exists in English and Korean: messages in `src/moniac/i18n.py`,
   pages under `docs/en/` and `docs/ko/` with the same file names, notebooks under
   `examples/en/` and `examples/ko/` with the same file names.
3. Korean prose is in the plain written style (한다체) and uses the standard terms:
   저량, 유량, 보조변수, 상수, 강화 루프, 균형 루프, 인과지도, 저량-유량도, 사고실험.
   `src/moniac/glossary.yaml` is the list of standard terms in both languages, and
   `tests/test_glossary.py` fails on a word it marks as one to avoid. `README.ko.md` shows
   the house style.
4. A new library model is one Markdown file in `src/moniac/library/models/` with `title`,
   `description`, `labels` and `pattern` in both languages, `references` (a list of full
   citations with DOI where one exists), at least one thought experiment, and a unit on
   every definition so that `m.check() == []`. The parametrised tests in
   `tests/test_library.py` pick it up automatically; add a replication test that checks a
   published figure or a closed-form result. Then run `python scripts/gen_library_docs.py`.
5. Model text is untrusted input. New expression features go through the AST whitelist in
   `src/moniac/core/compiler.py`; nothing evaluates raw model text.
6. No new required dependency. An optional one goes under a new or existing extra in
   `pyproject.toml`, is imported lazily, and its tests skip when it is missing.
7. `CHANGELOG.md` has a line under `[Unreleased]`.
8. Never call a paid API (Claude, data services with quotas) in automated tests. Use the
   fake clients in `tests/test_cld_viz_io.py` as the pattern.

Report back with: what changed and why, the test and lint output, anything left undone,
and decisions the maintainer should take.
