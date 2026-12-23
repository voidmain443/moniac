# Changelog

All notable changes are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[semantic versioning](https://semver.org/) from 1.0 on.

## [Unreleased]

## [0.3.0] - 2026-12-23

Phase 2 of the roadmap: named dimensions, modules and macros, a catalog of standard
structures, more built-in functions, XMILE import and export with a bridge to PySD, a
studio for models with dimensions and modules, and practice notebooks that run in the
browser. Every part went through a security review, and what the reviews found is
fixed and listed below.

Coming from 0.2.0, a model or a program may notice six things; the entries under
Changed and Fixed have the details:

- Some numbers change where 0.2.0 was wrong: `MIN` and `MAX` give NaN when an argument
  is NaN, a run that sets the order of a `SMOOTHN` or a `DELAYN` computes with it, and
  `MODULO(10, 0)` is NaN.
- A model has limits that are checked before it runs, among them the 100,000,000 values
  that a run saves and the 20,000 hidden elements of its delays and smooths. A model
  beyond a limit is refused with an error that names it.
- Some documents that 0.2.0 took are errors when they are read or saved: an experiment
  or a game in the front matter that names what the model does not have, a NaN in a
  lookup or in a list of values, and a unit that SD-Markdown cannot hold.
- In an SD-Markdown model with a `dim` line, a bracket that touches a name is its
  subscripts, so a unit after the name needs a blank in front of it.
- A call of `Simulator.set` that is refused leaves the simulator as it was.
- A causal loop diagram made from a model shows each variable by its label in the
  language of the diagram.

### Added

- `mn.read_xmile` keeps non-negative stocks at zero or above as XMILE defines it: in
  the order in which the stock lists them, each outflow takes at most what the stock
  holds for one time step, less what the outflows before it take. The limit is written
  into the equations of the outflows, with an entry in the import report for each. The
  `<behavior>` of a model or of the file, and `<non_negative>false</non_negative>` on a
  stock or a flow, decide which are non-negative. An inflow that can be negative is not
  limited, and the report says so. `m.to_xmile()` writes the limit as it is.
- `mn.read_xmile` reads modules and macros. A `<module>` and the `<model>` that it names
  in the same file become a module of moniac, with `<connect>`, `access="input"` and
  `"output"`, and qualified names (`.x`, `m.x`); a module of another file is never
  opened, and the report says how to bring the files together. A `<macro>` with
  parameters, a result and stocks, flows and auxiliaries becomes a macro of moniac,
  under the limits of the macros of Vensim files, which the two readers share
  (`moniac.io.macros`). Option filters, recursion, default values of parameters, a
  macro's own settings and a macro in a namespace are left out with entries.
- `m.to_xmile()` writes modules, as a `<model>` for each with a `<module>` and
  `<connect>`s, and macros, as `<macro>`s. Every library model and every structure of
  `moniac.patterns` reads back from its XMILE with the same results. A name that XMILE
  has itself in the model of a module or in a macro, where an equation there uses that
  name of XMILE, and a macro with the name of a function or a word of XMILE (`MIN_`,
  `THEN`) are refused with a `ModelError`: a reader would take one for the other. So are
  two macros whose names differ only in case, blanks or underscores, as two such
  variables are. `m.to_pysd()` still refuses a model with modules or macros, and says
  why: PySD's reader of XMILE puts every model of a file into one and reads no macro.
- The importers read dimensions. `mn.read_vensim` turns subscript ranges into dimensions
  and subscripted variables into variables with `dims`: numbered ranges, constants as
  lists, equations for single elements and subranges, `SUM`, `PROD`, `VMIN`, `VMAX` and
  `ELMCOUNT`, mappings by position, `:EXCEPT:`, and a range or an element used as a
  number. `mn.read_xmile` reads `<dimensions>`, arrayed stocks, flows and auxiliaries,
  `<element>`, subscripts and the array functions `SUM`, `PROD`, `MIN`, `MAX`, `MEAN` and
  `SIZE`. What a model cannot hold is left out with an entry in the import report. A name
  of an element that the language does not accept is a `ParseError` that shows it, and so
  is a file that asks for more than 100,000 elements in a dimension or 1,000,000 in a
  variable.
- `m.to_xmile()` writes dimensions and arrayed variables, and a model with dimensions
  reads back from its XMILE with the same variables, equations and values. `m.to_pysd()`
  gives PySD a model with dimensions when the names of its dimensions and elements are
  ASCII letters, digits and underscores, and raises a `ModelError` that lists the names
  otherwise: PySD writes these names into Python code.
- `mn.read_vensim` gives a function that moniac shares with Vensim the meaning it has in
  Vensim, or reports it. `VECTOR SORT ORDER`, `VECTOR RANK` and `ALLOCATE BY PRIORITY`
  work along the last subscript of their first argument. `VECTOR SELECT` is read with an
  action written as a number: Vensim's actions 0 to 4 weight every selected value with
  its selection, and 6 to 10 do not. `DELAY CONVEYOR` and `QUEUE FIFO`, which belong to
  Vensim's conveyor and queue variables, a `VECTOR SELECT` with action 5, a computed
  action or an error action, and a call with another number of arguments than Vensim's
  leave the variable out with an entry in the import report.
- `mn.read_vensim` reads macros. A block `:MACRO: NAME(in : out)` becomes a macro of the
  model, and every call of it a call of that macro. A macro of moniac returns one value, so
  each output after the colon becomes a macro of its own, and the variable that a call
  names for it a variable that calls that macro. `Time$` and the other time settings are
  the reserved names of moniac; another `name$` and a table function of the macro become
  parameters that every call fills. A macro with subscripts, a call in the initial value of
  a stock and random numbers in a macro with outputs are left out with entries in the
  import report, and so is what calls them. A name that two things in a macro have means
  one of them by a rule of the guide, or is a `ParseError`. A file may define 1000 macros with 100
  parameters each, nested 20 deep, and what the reader writes for outputs and parameters
  is counted before it is written.
- A name from a Vensim or XMILE file is never the path of a variable of a module: a name
  with a dot becomes an identifier (`a.b` is `a_b`), also where the dot comes from
  another character under NFKC, and an equation that still holds a dotted name is left out
  with an entry in the report.
- `m.to_pysd()` names what PySD cannot run before PySD is called: besides the functions in
  moniac's namespace, the functions of XMILE that PySD 3.15 lacks (`LOG10`, `MOD`,
  `RANDOM`, `NORMAL`, `EXPRND`, `POISSON`) and `INF`. A model that uses `dt`,
  `initial_time`, `final_time`, `PI` or `PULSE` now runs in PySD: its document has PySD's
  names `time_step`, `initial_time` and `final_time`, and pi as a number.
- The structure catalog, `moniac.patterns` (`from moniac import patterns as pt`): nineteen
  structures that recur in system dynamics, each a function that adds a module and
  returns it with its ports as attributes. Growth and adjustment: `exponential_growth`,
  `exponential_decay`, `goal_seeking`, `logistic_growth`, `overshoot_and_collapse`.
  Delays and expectations: `material_delay` and `information_delay` of any order,
  `adaptive_expectations`, `trend_extrapolation`. Chains: `aging_chain` with the cohorts
  the caller names, `coflow`. Decisions: `stock_management` with a supply line,
  `capacity_expansion`. Diffusion: `bass_diffusion`, `sir`. Competition and learning:
  `learning_curve`, `market_share`. Economy: `capital_accumulation`, `debt_dynamics`. A
  parameter given as a number is a constant of the module (`retailer.delay`) that a run
  can change, every member has a unit so that `m.check()` stays empty, and Korean labels
  come with it. `pt.catalog()` lists the structures, and the documentation has a page for
  each with its causal loop diagram, stock-and-flow diagram, behaviour, equations, a
  thought experiment and sources, written by `scripts/make_catalog.py`; a test fails when
  a page or a diagram is stale. Four `pt.stock_management` stages chained through
  `orders` are the beer game and equal the same model written by hand, number for number.
- Glossary entries for co-flow (공동 흐름), trend extrapolation (추세 외삽), learning
  curve (학습 곡선), market share (시장 점유율) and debt dynamics (부채 동학).
- Modules and macros. `mn.Module` describes a part of a model with input and output ports
  once (`class StockManagement(mn.Module)`), and each use adds it under a name, so its
  variables are `retailer.orders`, also inside another module (`plant.line1.buffer`).
  `Model.module("labour", "population", birth_rate=...)` adds a library model, a model file
  or a `Model` as a module and binds its constants or auxiliaries. `Model.macro` defines a
  function with stocks of its own; every call keeps its own state. In SD-Markdown:
  `module NAME:` ... `end` with `input` and `output` lines, `module NAME from "ID" (...)`
  for a copy of a module of the document or a library model, and `macro NAME(x, tau):` ...
  `return` ... `end`, with the Korean words `모듈`, `입력`, `출력`, `매크로`, `반환`, `끝`.
  Saving keeps every module and macro. Diagrams draw a module as one box with its ports,
  and `m.diagram(expand="retailer")` shows the inside. The model IR holds `modules` and
  `macros`, and the library has `solow_population`, which composes two library models.
- More built-in functions, each with its rule in the specification, in SD-Markdown (with
  Vensim's names with blanks) and in Python: the conveyor `DELAY_CONVEYOR` and the queue
  `QUEUE_FIFO`, which give their outflow and lose nothing; `ACTIVE_INITIAL`, which breaks
  a circle of initial values; `LOOKUP_FORWARD`, `LOOKUP_BACKWARD`, `LOOKUP_INVERT` and
  `LOOKUP_AREA`; `GET_DATA_AT_TIME`; the random functions `RANDOM_EXPONENTIAL`,
  `RANDOM_POISSON`, `RANDOM_GAMMA`, `RANDOM_BETA`, `RANDOM_BINOMIAL`, `RANDOM_WEIBULL` and
  `RANDOM_TRIANGULAR`, which give NaN for a parameter outside its range; and, over
  dimensions, `VECTOR_SELECT`, `VECTOR_SORT_ORDER`, `VECTOR_RANK` and
  `ALLOCATE_BY_PRIORITY`. `read_xmile` reads `EXPRND` and `POISSON`, and `to_xmile` writes
  them. `mn.FUNCTION_GROUPS` has the new groups `lookup` and `array`.
- Named dimensions (subscripts). `mn.Dim` and `Model.dim()` name a dimension and its
  elements, and `dims=` gives a stock, flow, auxiliary or constant one value for each
  element; values come as a number, a dictionary, a pandas Series or DataFrame, or an
  array, and a dictionary of expressions defines a variable part by part. Operations match
  values by the name of their dimensions, and expressions have `.sel()`, `.isel()`,
  `.sum()`, `.mean()`, `.min()`, `.max()` and `.prod()`. In SD-Markdown: `dim region:
  seoul, busan` (`차원`), subscripts such as `population[region, age]`, lists of values
  and `SUM(population[region!])`, with the new functions `SUM`, `PROD`, `VMIN`, `VMAX` and
  `ELMCOUNT`. The NumPy engine runs every element as one array, also in ensembles.
- Results keep the dimensions: columns such as `population[seoul,0-14]`,
  `df.sd.get("population")`, `to_xarray()` with the dimensions of the model, one line for
  each element in `df.sd.plot`, and run overrides for all elements, some or one
  (`m.run({"mortality[65+]": 0.05})`). Units, loops, `equilibrium()`, `explain()`, the
  simulator, calibration and Monte Carlo work with them. `mn.DimensionError` names the
  variable, and the line in SD-Markdown, where a dimension or an element does not fit.
- The name of an element of a dimension is a name, or text in quotes: words with one
  blank between them, of letters, marks, numbers, punctuation and symbols, without a
  comma, a square bracket, a quote, a backslash or one of `! # ; : =`. It is what it is
  after NFKC, as the name of a variable is, and so is the name of a dimension. A model
  file therefore reads back as it was written, two elements that look the same are the
  same, and a subscript in quotes names the element that its text shows: an escape of
  Python such as `"\x73eoul"` is an error. The Python API, SD-Markdown and the JSON form
  of the IR apply the same rule (`LANG-DIM-1`), and `to_markdown()` refuses a name that a
  program put into a model against it.
- An auxiliary or a flow takes a dictionary from element to number as well as to
  expression, and an empty dictionary is an error where the variable is defined.
- The library model `regional_migration`: migration between two regions, written once
  for both with a dimension.
- XMILE, the exchange format of Stella and other tools: `mn.read_xmile` (and `mn.load`)
  reads `.xmile`, `.stmx` and `.itmx` files, and `m.to_xmile()` writes XMILE 1.0.
  A string with a tag is the text of a model and any other string is the path of a
  file, whatever files exist; `text=` is always text, as in `mn.read_vensim`. A file
  with a document type or an entity declaration is refused, in UTF-16 as well.
- An import report: both readers record what they left out, changed or ignored in
  `m.meta["import"]`, with the line or the place in the document, and `strict=True` turns
  anything left out into an error.
- `m.to_pysd()` gives a model to PySD through XMILE, with the new extra `interop`. PySD
  translates the document into a program, so it gets the variables, equations and units
  of the model and none of the text that people wrote: no description, label or title.
- The conformance report runs the XMILE files of the test models as well.
- The practice guides run in the browser with nothing installed. The documentation site
  has a JupyterLite site under `lite/`, built by `scripts/build_docs.py` with a wheel of
  moniac from the repository, the notebooks of both languages and the data they read;
  sliders and the decision game work there. Every notebook page, the overview of the
  guides and the READMEs link each notebook as "Run in the browser" and "Open in Colab".
- The first code cell of every practice notebook installs moniac in Google Colab and in
  JupyterLite and does nothing on a computer where moniac is installed. On Colab it also
  downloads the data the guide reads and, in the Korean notebooks, a Korean font.
- In a kernel that runs in the browser (`sys.platform == "emscripten"`), the data
  connectors, `m.studio()` and the Claude client of `moniac.llm` raise a `MoniacError`
  that says what to use instead, in English or Korean.
- Fonts in `moniac/viz/fonts/` are registered with matplotlib and used for Korean text
  where no Korean font is installed. The wheel of the JupyterLite site carries Nanum
  Gothic there (SIL Open Font License 1.1); the wheel on PyPI carries no font.
- `tests/test_lite.py` runs every practice notebook in the built JupyterLite site with a
  browser (opt-in with `MONIAC_LITE_TESTS=1`; the `Lite` workflow runs it on `main` and
  weekly). `scripts/check_links.py` checks that an address in the JupyterLite site or in
  Colab names a notebook that exists.
- The studio shows models with dimensions. A variable with dimensions has one chart with
  a line for each element, in a colour that the element keeps in every chart of the page,
  with a legend, labels at the ends of the lines and the value of each element at the
  time of the player. A chart draws at most eight lines; the reader chooses the elements,
  and for a variable of several dimensions the dimension its lines run along and where
  the others stand. A run of more than 200 columns sends the page only the columns it
  draws. A constant with dimensions has a slider for each element, as rows in the diagram
  and as a list in the panel, and its key (`capacity[provinces]`) goes to the run as
  `m.run()` takes it. A constant of more than 10,000 elements has none, and neither has
  one whose value is an equation of other constants, as without dimensions. The address
  takes an element (`?sel=population[capital]`).
- The studio runs a thought experiment by its id with everything it changes, as
  `m.experiment(id)` does: elements of constants, lookups, data variables, the settings of
  the run and its own baseline, which the page then compares with. The banner lists the
  changes and marks those without a slider. A request names the experiment, and the
  server takes its changes from the model: a request still sets only constants and their
  elements. A constant that is an equation keeps the values that the experiment leaves it
  with while the reader moves other sliders.
- The studio shows modules. A frame with the module's name surrounds its variables at
  every depth; its button closes the module to a box with its ports, as
  `m.diagram(expand=...)` draws it, and opens it again (`?closed=labour` in the address).
  Dragging the name of a module or a closed box moves all its variables. A model with
  modules starts with each module laid out as one block. The layout file is unchanged:
  positions of variables, and a file saved before still loads.

### Changed

- A causal loop diagram made from a model (`m.diagram("cld")`, `mn.CLD.from_model(m)`)
  shows each variable by its label in the language of the diagram, as the stock-and-flow
  diagram does: `채택자` instead of `adopters` after `mn.set_lang("ko")` or with
  `lang="ko"`, in the sketch and in the Mermaid form. `CLD.label(name, lang)` gives that
  text. `variables`, `table()`, `loops()` and positions keep the names, and a diagram
  written as text (`mn.cld(...)`) is unchanged.
- The site of a call in an IR document is a whole number from 1. `mn.ir.Model.from_json`
  refuses anything else there; it took any value.
- A seed of a random function that is no finite number counts as 0; it was an error
  during the run.
- The specification, the SD-Markdown language and the IR are version 0.2: rules
  `LANG-DIM`, `IR-DIM`, `SEM-DIM`, `FN-DIM` and `UNIT-8`, the `dims`, `values` and `cases`
  fields and the `subscript` node. A reader of IR 0.2 reads 0.1 documents unchanged.
- In an SD-Markdown model that has a `dim` line, a bracket that touches the defined name
  is its subscripts, so a unit after the name needs a blank in front of it. Models without
  dimensions read as before.
- The diagram code is the package `moniac.viz.sketch` instead of one module of 1,590
  lines, and the studio page is JavaScript modules instead of one script, still
  without a build step. The diagrams and the studio are unchanged: the SVG output is the
  same byte for byte, and `moniac.viz.sketch` exports the same names. The page's pure
  functions are tested with `node --test`, and a test opens the page in headless Chrome;
  each is skipped where its program is not installed.
- The Vensim reader builds the model IR. It reads `DELAY N` and `SMOOTH N`, `==`, `GAME`,
  names and comments with odd quotes, and time settings given by a constant of the model.
  A time setting that an equation computes is now an error; it was ignored before.
- A run has limits that are checked before it starts. It saves at most 100,000,000 values
  (rows times columns times members of the ensemble, SEM-RUN-5); the error says to raise
  `saveper`, and a run of many steps that saves few rows is not limited. An equation
  computes at most 10,000,000 numbers at a time (SEM-DIM-7). A `dt` or a save period that
  a run cannot count with, such as infinity or 1e-320, is a `SimulationError` that names
  the setting, where it was Python's `OverflowError` (SEM-TIME-7).
- A dimension finds its elements in a dictionary: `Dim.elements` is still a tuple, and a
  model with a dimension of 200,000 elements is made in a second.
- A unit that SD-Markdown cannot hold is refused when a model is saved. Version 0.2.0
  wrote a unit without its `[`, `]` and `#`, so `#/year` was saved as `/year`, another
  unit, and a unit with a parenthesis that does not close was saved as text that
  `mn.parse` refused. `to_markdown()`, `to_text()` and `save()` to a `.md` file now raise
  `ModelError` for a unit that would not read back as the same unit (UNIT-4); the error
  names the element, shows the unit and says to change it or to save the model as JSON.
  A line break or a run of blanks in a unit is still written as one blank, and the line
  of one element (`definition_line`, the `repr` of a variable) is written as before
  (LANG-LIMIT-1).
- A document may now be refused when it is read for what stands under `experiments` or
  `game` (LANG-FM-3, LANG-FM-4): a name under `params`, `baseline` or `watch` that the
  model does not have, a value that is no number (or, for a lookup, no list of points), a
  constant or an unknown key under `run`, a second experiment with the same `id`, the
  `id` `baseline`, or an unknown key under `game`. Version 0.2.0 read such a document, and the error came when
  the experiment ran, or never.
- Files in and out, after the review of phase 2. What a file or a model may no longer do:
  - A Vensim file may make at most 20,000 parts of one variable and write out at most
    50,000 names, numbers, signs and calls for single elements, so that a file at a limit
    is read and runs in a few seconds and under 1 GB. Lists of numbers have limits of
    their own: 100,000 for a variable and 2,000,000 for a file. The largest public test
    model writes out 13,332. A file with thousands of delays may pass these limits and
    stop at the first run, at the limit of FN-STATE-2 below.
  - `m.to_xmile()` raises `ModelError` where the document would read back with other
    numbers: a variable named like a built-in of XMILE that an equation uses too (`pi`
    beside `PI`, `dt`, `starttime`, `time_`) or like a time setting (`time__step`), names
    that differ only in blanks and underscores, an equation nested deeper than a reader
    takes, and a function over a dimension inside another one that uses the dimension of
    the outer one.
  - `m.to_pysd()` raises `ModelError` for a `VMIN` or `VMAX` that leaves a dimension, for
    a variable that PySD would take for a time setting, for an equation that is too deep
    or too long for a model in JSON (IR-DOC-5), and for every error that PySD raises
    while it reads the document, with PySD's error as the cause.
  - A function of a Vensim file that gets a text in quotes, `MESSAGE('done', 1)`, stops
    the import with its name. Version 0.2.0 stopped at the first run.
  - An equation may be nested 80 levels in both readers. Parentheses that change nothing
    do not count.
  - `strict=True` shows the first three entries of the report and the number of the
    others, where it listed them all.
- Numbers and runs, after the review of phase 2. A model or a program may notice this:
  - `MIN` and `MAX` are NaN when an argument is NaN, whatever the order of the arguments
    (FN-MATH-6). A single run gave the other argument when the NaN stood behind it, so a
    guard such as `MAX(0, x)` hid a NaN of `x`; an ensemble and a model with dimensions
    showed it. `mn.minimum` and `mn.maximum` follow, and `RAMP` with an end of NaN.
  - Of a zero and a minus zero, `MIN` and `VMIN` give the minus zero and `MAX` and `VMAX`
    the zero, on every computer (FN-MATH-6). A single run gave the first argument, and an
    ensemble or a model with dimensions what the processor gave, so `1 / MIN(x, -x)` with
    `x = 0` was an infinity of either sign. The bounds of the random functions,
    `VECTOR_SELECT` and `mn.clip` do the same. No number of the library or the patterns
    changes. In two conformance models, `test_non_negative_all1` and
    `test_non_negative_all2`, one zero of a flow was a minus zero.
  - `DELAY_FIXED` with a time that differs by run or element gives the stored value where
    the time is a whole number of steps, as a single run does (FN-FIXED-2). Next to an
    infinite value it gave NaN, and it gave a zero for a minus zero.
  - A run that gives another value to the order of a `SMOOTHN` or a `DELAYN` gives other
    numbers than before, because the value counts now (see Fixed). A value that is no
    whole number of at least 1, or that varies in time, is an error, also from an analysis
    that draws or searches such a constant between two bounds; it was ignored.
    `Simulator.set` refuses an order.
  - The stateful functions of one model add at most 20,000 hidden elements in all
    (FN-STATE-2). Version 0.2.0 has no such limit, so a model with more ran there and is
    refused now. A model at the limit compiles and runs two steps in 0.8 s with 0.4 GB,
    and in 1.8 s with 0.93 GB when the call has a dimension; the largest number in the
    library, the patterns and the conformance models is 28.
  - `RANDOM_UNIFORM` with `lo` above `hi` or without a finite range, and `RANDOM_NORMAL`
    with an `sd` below 0, give NaN with the usual warning, where the run ended in an error
    (FN-RAND-8). The numbers of all other draws are the same.
  - `_PINK_WHITE`, a function inside `PINK_NOISE`, is an unknown function to a model.
  - SEM-DIM-2, SEM-MOD-1 and SEM-MACRO-1 promise equal numbers for the methods of a fixed
    step, and agreement within the tolerance for the adaptive ones, which is what a run
    always gave. FN-FIXED-2 says that a `DELAY_FIXED` under one step is a delay of one
    step; the numbers are unchanged.
- After the review of the readers, the units and the messages, some things that version
  0.2.0 took are errors:
  - NaN in a point of a lookup, in the number of a data variable or in the list of values
    of a constant or a stock is a `ModelError` that names the element, from the Python API
    and from a model in JSON (LANG-LEX-7, IR-DOC-4). Such a model ran, and was saved as
    text that does not read back. `m.lookup` with a NaN raised a `ValueError`. The values
    given to a run may be NaN as before.
  - A decision game whose `period` is shorter than one time step of the model is a
    `ModelError` when the game is made (LANG-FM-4): give a period of at least `dt`. A
    period from half a step to one step was rounded up to a step, and a shorter one never
    moved the time. A game whose horizon asks for more than the 100,000,000 values that a
    run saves is a `SimulationError` when it is made (SEM-RUN-5).
  - An equation of a model in JSON is nested at most 100 levels deep and has at most 250
    terms on the way to one value (IR-DOC-5). `mn.from_ir` and `mn.load` refuse a deeper
    one, and so does `m.save("model.json")`; split the equation into several variables,
    or save as Markdown.
  - `to_text()`, `to_markdown()` and `save()` to a `.md` file refuse a method or a time
    unit that would read back as something else (LANG-LIMIT-1).
  - A unit in more than 100 pairs of parentheses is a base unit of its own (UNIT-3).

### Fixed

- In the studio a double click on a slider of the diagram puts back the default value; the
  page lost the click because the diagram holds the pointer. A constant with dimensions
  and one value (`const k[r] = 5`) no longer has a single slider that set every element.
  The server answers `/favicon.ico`, and the page has an icon.
- The XMILE reader looked for the `<behavior>` of the model among all its children for
  every stock and flow. In the old layout of Stella files, where the variables are the
  children of `<model>`, 2,000 stocks with a flow each took 4 s to read, and twice as
  many 16 s; they take 0.1 and 0.2 s now.
- Modules and macros, after a security review. The ways in which the review made a small
  file exhaust the process end in an error before the memory is taken: a module cannot
  hold a copy of itself, the `from` lines of a document add at most 100,000 elements and
  modules with paths of at most 5,000,000 characters, modules nest at most 20 deep, the
  path of a module has at most 200 characters, and the macro calls of a model copy at most
  100,000 elements. The limits count what comes with a copy too: the equations of what the
  `from` lines of a document add have at most 300,000 nodes, and the 5,000,000 characters
  are those of all its text, which is the paths, the units and descriptions, the names of
  ports, and the names, subscripts and numbers in the equations. The macro calls of a
  model copy equations of at most 300,000 nodes, and names and numbers of at most
  5,000,000 characters. None of these counts is less than what the copies hold. A document
  of 12.6 KB that took 18 minutes and 1 GB is an error after 0.05 s. A copy of a module
  costs time in proportion to what it copies: it gives the checked equations other names
  where it read their text again, twice. A later block of a module made with `from` sees
  the members that the copy brought, and defining one of them again is "defined twice"
  where it silently replaced the member. A lookup with the name of a function that a macro
  or a library module calls is an error where it took the call. Checking 2000 macros takes
  0.03 s where it took 4.5 s, and reading 20,000 members of a module 0.8 s where it took
  13 s. A model IR in JSON is checked when it is read: operators, the number of operands
  of a comparison, points, and the names in equations and at the ends of flows; whatever
  the file holds, the error is `ModelError`. A module path and a variable with its flat
  name (`plant.line1`, `plant__line1`) are refused in JSON as in text.
  `m.diagram(expand=5)` gives the error of a wrong argument.
- The order of `SMOOTHN` and `DELAYN` has a limit. It had none, and every stage is a hidden
  stock: a document of 53 bytes with an order of 40,000 took 2.8 s and 75 MB to compile,
  and time and memory grew with the order. The smooths, delays and other stateful
  functions of one model now add at most 20,000 hidden elements in all (FN-STATE-2),
  counted from the order before a stage is made, so the call that passes the number is a
  `ModelError` at once. At the limit a model compiles and runs two steps in 0.8 s with
  0.4 GB, and in 1.8 s with 0.93 GB when the call has a dimension. An order of infinity
  (`1e999`) is an `EquationError`, where it raised Python's `OverflowError`. Version 0.2.0
  has both faults.
- The variables of one model hold a limited number of values. A variable with dimensions
  holds a value for each combination of the elements of its dimensions, and nothing
  counted these values over a model, or for a variable whose parts are numbers. A constant
  of 32^5 values given part by part, in a document of 2.2 KB, took 13.7 s and 1.4 GB to
  read; twenty dimensions of ten elements raised NumPy's `ValueError`; twenty auxiliaries
  of 64,000 values took 330 MB for a run of two steps, and the cost grew with their
  number. The variables with dimensions of one model now hold at most 2,000,000 values in
  all, the hidden elements of smooths and delays included (SEM-DIM-8). The count comes
  from the sizes of the dimensions, when a document is read and when a model is prepared
  for a run, before an array is made, and the error is a `DimensionError` that names the
  variable. `m.to_xmile()` asks the same before it writes the parts of a variable out for
  single elements. A copy of a module counts every value of an array that parts define
  (LANG-MOD-8). A model at the limit reads and compiles in 0.3 s and runs two steps in
  about a second with 770 MB.
- A variable has at most 16 dimensions, and an expression brings at most 16 together
  (SEM-DIM-9). A variable over 70 dimensions of one element holds one value, so no limit
  on sizes saw it, and NumPy has no array of more than 64 dimensions, or of more than 32
  in the oldest version that moniac supports: `mn.parse` raised NumPy's `ValueError` for
  a variable defined part by part, and a run did for a constant, from SD-Markdown, from
  both readers, from an IR document and from the Python API. The error is now a
  `DimensionError`, and from a reader a `ParseError` that names the line. The number of
  dimensions is asked before sizes are multiplied, so a message never holds a number too
  long for Python to print: 4400 dimensions of ten elements had ended in Python's own
  `ValueError` for a whole number of more than 4300 digits.
- A sum of hundreds of terms and calls nested hundreds deep give `EquationError`, under
  every supported Python, where they raised `RecursionError` or `SyntaxError`. A sum of 300
  terms reads and runs as before.
- A diagram is the same under every supported Python. A loop marker could stand in another
  place under Python 3.11 than under Python 3.12 and later, whose built-in `sum` rounds
  floats in another way; the layout now sums with `math.fsum`.
- An equation that holds half of a surrogate pair raises `EquationError`, as any other
  text that is no equation does. It raised Python's `UnicodeEncodeError` before.
- A model saved as Markdown reads back as the model that was saved. A title or a name of
  72 letters or more that ends in ` ---` was folded onto a line of its own, which ended
  the front matter: the settings fell back to their defaults, and text of the title could
  add definitions. The writer keeps every value of the front matter on the line of its
  key, and the reader ends the front matter only at a line that starts with `---` or
  `...` (LANG-DOC-2). Version 0.2.0 has this fault.
- The readers of Vensim and XMILE files, after a security review. Whatever a file holds,
  reading it ends in a `ParseError` that names what is wrong or in a model that computes
  what the file says, in a time that grows with the file. The limits stand in one place of
  the guide and are the same in both readers: 100,000 elements in a dimension and 200,000
  in all dimensions of a file, 11 digits in a numbered range, ranges
  100 deep, and equations nested 80 levels or with 250 terms in a row; what a Vensim file
  may make the reader write out stands under "Changed". A file of 205 bytes
  took 3.5 s and 177 MB, and one of 1,182 bytes 4.9 s and 1,089 MB; both are refused at
  once. Passes that took time with the square of the file take time with the file: 400,000
  blanks in a unit, 32,000 names that ask for one identifier, 128,000 points of a table and
  a dimension of 200,000 elements are each read in seconds where they took minutes.
- Both readers read these as the file says, where they read something else without a
  word. A name in quotes is that name only where an equation writes it in quotes, so
  `"x-y" = 100` no longer changes `x-y`. A table named like a function gets another name
  and the call stays the function. A reserved name such as `Time` keeps its meaning when
  an element has it, with an entry in the report. A subscript is an element or a range of
  the file and never arithmetic on a number. `(a01-a03)` keeps its zeros. An exception of
  `:EXCEPT:` that does not fit its subscripts, a name that no variable of an XMILE file
  has, a number such as `1_0`, and `<ypts sep="">` are errors. The attributes
  `moniac:part` are used only where each element's own equation says the same. The data
  section of an XMILE file is in the report. `TIME STEP = 0` is no longer read as 1.
- `mn.read_vensim` refuses text that means nothing in Vensim, where moniac's own parser of
  equations took it without a word: `#` outside quotes started a comment, so
  `y = 5 # + Time` was 5, and `1 if x else 2`, `MAX(1, 2,)`, `**`, `//`, `%`, `==`, `!=`,
  `1_000`, `and`, `or` and `not` were read as Python reads them. The `ParseError` names
  the line and what Vensim writes. A table named `GAME` keeps its calls, `:OR:` is the
  operator also where a variable is named `or`, and a line number after a comment with a
  macro's mark in it is right.
- `to_markdown()`, `to_text()` and `save()` to a `.md` file raise `ModelError` for a
  dimension whose line does not read back: an element such as `sou(th` made a document
  that `mn.parse` refused (LANG-LIMIT-1).
- Checking the macros of a model takes time with its size, where every call of a macro
  read the called macro whole: 12 s for a file of 224 KB. Messages show a piece of what a
  file holds: a syntax error the text around it instead of the whole equation, a list of
  names the first five and the number of the rest.
- XMILE is decoded by moniac, from UTF-8, UTF-16 or UTF-32 with or without a byte-order
  mark, and the parser gets that text. A document type in UTF-32 passed the check and its
  entities were expanded; it is refused in every encoding, and by the parser itself. A
  file in another encoding is a `ParseError` where Python's `LookupError` or `ValueError`
  came back.
- `m.to_xmile()` raises `ModelError` for a character that no XML document may hold, where
  it wrote a file that no tool could read. `m.to_pysd()` raises `ModelError` for a
  dimension with an underscore in its name and for a variable named like a part of PySD's
  own program, where PySD's `KeyError` or `AttributeError` came back.
- The readers and writers of model files, after a second review of the importers:
  - A model saved as SD-Markdown reads back as the same model, or the save is refused.
    A flow that a stock names from its side (`inflows`, `outflows`) was left out and is
    written as an end of the flow, `flow out: a -> b`. A flow that two stocks name on the
    same side, a lookup with `extrapolate` and a variable defined for an element of two
    dimensions have no form in the language: `to_markdown()`, `to_text()` and `save()` to
    a `.md` file raise `ModelError`, which names the element and says to save the model
    as JSON, where they wrote a model with other numbers or text that did not read
    (LANG-LIMIT-1).
  - Comparisons in a row mean what the file means. `a > b > c` in an XMILE file is
    `(a > b) > c`, as the standard says, with an entry in the import report. In a Vensim
    file it is a `ParseError` that asks for parentheses, where it was read as moniac's
    chain: Vensim's documentation does not say how it groups them.
  - A number has the digits 0 to 9, in SD-Markdown and in both readers. A digit of
    another script was read as a number (LANG-LEX-6).
  - The front matter is plain YAML: an anchor or an alias is a `ParseError`, where twelve
    lines of aliases became a list of 4096 values. An error of YAML and a time setting
    that is no number are `ParseError` with the line or the setting, where they left
    `mn.parse` as errors of YAML and of `float()` (LANG-DOC-2).
  - What a reader writes a second time is counted before it is written. XMILE's `DELAY`,
    `DELAYN` and `SMTHN` without an initial value and Vensim's `VECTOR SELECT` hold an
    argument twice, and nested they doubled the equation at every level: a file may ask
    for 20,000 repeated terms. `m.to_xmile()` repeats at most 1,000,000 characters for
    `INTEGER`, `XIDZ`, `ZIDZ`, `PULSE` and a chain of comparisons, and raises
    `ModelError` above that. Ranges inside each other are counted while they are read.
  - The table of an XMILE variable that other equations call is one lookup of the model,
    `<variable>_table`, where every call held all its points.
  - An equation at the limits of the readers compiles and runs from a program that is
    itself 150 calls deep, in every supported Python: of the 250 terms of an equation, a
    level inside a call counts as two and one inside a function over a dimension as
    five. From a deeper caller, reading, writing and running end in an error of
    moniac's, never in `RecursionError`.
  - `m.to_xmile()` and `m.to_pysd()` raise the compiler's error for a model that does
    not compile, where they raised `IndexError` or `KeyError`. A document of the IR with
    a number too long for a float, or a lookup without points, is a `ModelError`.
  - A file twice as long takes about twice as long to read in six places that took four
    times: exceptions of a Vensim range, ranges that share an element, a variable with an
    equation for each element, many dimensions, XMILE arrays written by moniac, and
    `LOOKUP(g, x)`.
  - The declaration of an XML file is read whole: an `encoding` that cannot be read, or
    that names another encoding or byte order than the bytes have, is a `ParseError`.
  - A variable of a Vensim file with the name of a function no longer changes what a
    call of that name means. With a variable `DELAY CONVEYOR` in the file,
    `DELAY CONVEYOR(x, 2, 0)` was read as moniac's function, which means something else;
    the counts of arguments and the actions of `VECTOR SELECT` were skipped in the same
    way. Only a table function of the file is called in place of a function.
  - Long names that a reader writes out are counted. A sum over a subrange is written
    out by element, and a name may be as long as the file: 2000 elements and a name of
    5000 characters, 10 KB, were an equation of 10 million characters. A file may ask
    for 5,000,000 characters of names beyond the first 32 of each, in both readers.
  - A long run of characters costs no memory for each of them. Python's `re` keeps
    memory for every repetition of a group: a name of 600 KB in quotes took 350 MB and a
    number of 600,000 digits 140 MB, in SD-Markdown and in both readers. An equation of
    a Vensim file with more than 16 subscripts on one variable is refused before they
    are built.
  - An equation of a Vensim file that is no equation, such as `y = 1 +`, is a
    `ParseError` with its line, where it was an `EquationError` without one. A name with
    a character that looks like a letter or a digit and is none for Python, such as the
    Tamil number `௰`, gets an identifier, where the file ended in an error that showed
    a name it does not have.

- Diagrams, charts, sliders and front matter, after the review of phase 2:
  - A position of a variable is two finite numbers from -500,000 to 500,000 (LANG-FM-5).
    Another value in `layout:` or in a layout file is ignored, `positions=` raises a
    `ValueError` for it, and the studio refuses it before it keeps it. The cost of
    drawing a link no longer grows with its length: a position of 1.6e6 took 485 MB.
  - A diagram of 400 constants that one auxiliary adds takes 2.6 s and 114 MB, where it
    took 24 s and 500 MB. With more than 1,000 variables and links together the
    variables stand in rows and links take plain curves. A diagram with a link longer
    than 2,400 units may bend one of them another way than before. A dense causal loop
    diagram, 950 links between 45 variables, takes 5 s: after 3 billion comparisons
    the remaining links keep clear of names and no longer of the links before them.
  - `mn.plot` and `sd.plot` draw a variable with more than eight elements, which ended in
    an `IndexError`: up to 24 lines differ in colour and line style, and of more elements
    the first 24 are drawn and the legend says how many there are.
  - The thought experiments and the game of a model are checked when a document is read
    (LANG-FM-3, LANG-FM-4). A name that the model does not have, a value that is no finite
    number or an unknown setting is a `ParseError` that names the experiment, the key and
    the line. `run` of an experiment takes `seed`.
  - A constant whose slider would leave the range of the doubles, such as `1e308`, has no
    slider; `m.explore()` and the studio ended in an `OverflowError`.
  - A message shows at most 60 characters of a line of a model and none that does not
    print, so that a model file cannot send commands to a terminal. The `moniac` command
    ends in a message and not in a traceback when a number is too large.
  - `llm.extract` reads an answer in one pass, and `LLMAgent` raises an `LLMError` for
    every reply without a finite decision; NaN passed its bounds.
  - In the studio a constant may be called `valueOf` or `constructor`, and a request whose
    body is no JSON object is answered with 400.
- Files in and out, after the review of phase 2. These gave other numbers than the file or
  the model says, without a word:
  - In an equation for single elements, `SUM(m[r!, c!])` of a Vensim file ran over one
    element of `r` where the left side has `r` too.
  - A comment `{` that nothing closes dropped the equations behind it, and `"FINAL TIME"`
    in quotes was no time setting. A setting that is defined twice with two values is in
    the report.
  - `MEAN` and `SIZE` of XMILE counted the elements of a `SUM` inside them. A flow with a
    `<multiplier>`, a second `<eqn>` and a variable `SAVEPER` with another value than the
    setting's are in the report, and the `<sim_specs>` of a model go before those of the
    file.
  - `m.to_xmile()` wrote a call of a lookup named like a function of XMILE (`sum`,
    `lookup`) so that it read back as the function.
  - `m.to_pysd()`: `(not a > b) * c`, a sum of two comparisons, `SMOOTHN` and `SMOOTHI`
    with a whole number as their initial value, and a lookup named `int`, `init`, `min` or
    `max` had other numbers in PySD. Two signs in a row, `MIN` and `MAX` of more than two
    values, and `VMIN` and `VMAX` in a variable with dimensions run in PySD now.
- Files in and out, errors and time:
  - `mn.load` raises `ParseError` with the name of the file for a `.md`, `.sd` or `.json`
    file that is not in UTF-8, where it was a `UnicodeDecodeError`, and takes a byte-order
    mark.
  - An `<element>` for a whole dimension beside one for an element of it no longer ends in
    a `KeyError`: the variable is left out, with an entry in the report.
  - An unknown function of a Vensim file with several words in its name
    (`ALLOCATE AVAILABLE`) passes the import, and the first run names it, as the guide
    says. Such a name has at most six words. The order of `SMOOTH N` from a variable of a
    macro is an entry in the report.
  - Many subscript ranges with a variable each are read in time that grows with the
    file, also where thousands of ranges have the same elements. `mn.from_ir()` builds a
    model with thousands of dimensions in time that grows with their number.
  - The conformance page shows text of a model file as text, and the script downloads and
    unpacks at most a fixed number of bytes.
- Numbers and runs, after the review of phase 2.
  - A run gives the order of a `SMOOTHN` or a `DELAYN` its value (FN-SMOOTH-2, SEM-RUN-2).
    `m.run(n=3)`, `m.with_params(n=3)`, `m.simulator(params={"n": 3})`, thought
    experiments and every analysis kept the order of the model without a word, and so did
    `m.set(n=3)` after a run. Every member of an ensemble such as `m.run(n=[1, 3])` has
    its own order. The error of a wrong order names the constant and the function, and the
    sliders of `m.explore()` and of the studio show it.
  - `PINK_NOISE` in an element of a macro runs when the variable has more dimensions than
    the call (SEM-MACRO-2); it ended in NumPy's error.
  - A random function and `PINK_NOISE` work in one part of a variable defined part by part
    (FN-DIM-4), also from a Vensim file with `x[r1] = RANDOM UNIFORM(...)`. The run ended
    with a message about dimensions that was not true.
  - `run`, `set` and `with_params` take the key of one element of a constant in a module,
    `"m.c[a]"`, as `m.params` lists it (SEM-MOD-1), and `Simulator.set` takes the key of an
    element.
  - `DELAY_FIXED` with a delay time of NaN gives NaN and with minus infinity the input of
    the step before (FN-FIXED-2); a single run ended in Python's error.
  - A whole number written in a call is a double (SEM-VAL-1): `MODULO(10, 0)` is NaN as
    `10 % 0` is, also through `to_xmile()`, `ABS(-9223372036854775808)` is above 0, and
    `SQRT` and the like take a whole number of 31 digits.
  - `AND(x)` and `OR(x)` with one argument give 1 or 0 in an ensemble and with dimensions,
    as in a single run (SEM-VAL-3); they gave `x`.
  - A constant named `x_DT` or `a_F_RANDOM` no longer keeps a model from the adaptive
    methods (SEM-INT-5).
  - A thought experiment, a run and `Simulator.set` that give thousands of elements of
    constants a value by name (`"capacity[provinces]"`) take time that grows with their
    number.
  - The studio sends a run of thousands of columns in time that grows with their number.
    It asked the run for one column at a time, which took the square: 23 s for 4,000
    columns, and 0.05 s now. A request for a column that the run does not have, such as
    a name with a blank in it, is answered as a request the server refuses.
  - A call of `Simulator.set` that is refused leaves the simulator as it was. It kept the
    keys before the one that was refused: `sim["rate"]` and `sim.changes` said that the
    constant had changed, while the run went on with the old value until the next call
    of `set`.
  - A diagram gives each chain of stocks its own flows, where every chain looked through
    all of them: the diagram of 2,000 stocks that each have an inflow took 1.0 s and
    takes 0.4 s.
- Readers, units and messages, after a review of the whole engine:
  - A line of a model is read in time in proportion to its length. A run of blanks took up
    to the cube of its length in `mn.parse` and the fourth power in `mn.cld`: 5 s for a
    line of 2 KB. What is read is the same.
  - `m.check()` and `to_markdown()` read a unit once through. A unit of 4,000 factors
    took 4 s and 9 s.
  - A long sum ends no call in Python's `RecursionError` any more: `mn.parse` of a model
    with dimensions, `params`, `check()`, `explain()`, `loops()`, `links()`, `mn.diff` and
    `m.compiled.source()` work or raise the `EquationError` of a run, and `loops()` works
    wherever the model runs.
  - A power that is no finite number, in an equation (`x ** 1e999`) or in a unit, no longer
    ends `check()`, `explain()` or `to_markdown()` in an `OverflowError` (UNIT-3).
  - Every round of a decision game moves the time, so `play()` ends (LANG-FM-4).
  - Infinity in one part of a constant with dimensions (`const c[a] = INF`) was an unknown
    name `inf`.
  - Errors and the issues of `check()` hold at most some hundred characters, whatever the
    length of a name, a unit or a label.
  - A form feed in an equation given as text by a program hid a part of a subscript from
    the check of the equation; the check of the model's tree refused it later.
  - The method and the time unit of a model in JSON cannot write other settings into
    `to_text()`: the method `euler stop=7` set the stop time.
  - The error of `SUM(3)` in a model without dimensions names the variable.

## [0.2.0] - 2026-12-22

The foundation for 1.0: a public model representation, a first specification of what a
model means, tests for every built-in function, polars and xarray output, `rng`
arguments, method forms and a bilingual glossary. The release also carries the fixes of a
security review of the whole package ([Security](#security)); they concern 0.1.0 as well,
so please upgrade.

Coming from 0.1.0, six things behave differently:

- `mn.data.fred` needs your own FRED API key (free), as `ecos` and `kosis` need theirs:
  [Get API keys for the data services](https://voidmain443.github.io/moniac/howto/data-keys/)
  says where to get each key and how to set it.
- A key that a service does not accept raises `mn.data.DataSourceError` for all three
  services; ECOS and KOSIS raised `ValueError` before.
- `mn.read_vensim` reads a string of one line as the path of a file, whatever files exist.
  Pass the text of a model as `mn.read_vensim(text=...)`.
- `seed=None` means fresh random numbers; before, it meant 0.
- `INF` is a reserved name: a model with a variable `INF` must rename it.
- Equations compute as the specification says, which changes some results: a sum of
  conditions counts them (`(a > 1) + (b > 1)` is 2 when both hold; it was 1), and a
  division by zero through a function or a variable that is one number
  (`1 / MAX(0, x)`, `1 / STEP(1, 5)`) gives an infinity and a warning where it stopped
  the run. See the first entry under Fixed.

### Added

- Stricter CI: the tests must cover 83% of the code and 50% of every module, with the
  coverage table in the job summary; the tests also run with the lowest versions that
  `pyproject.toml` allows; `scripts/check_links.py` checks every relative link and image
  in the documentation (web addresses weekly). The `%%sd` and `%%cld` magics, the game
  widget and the data connectors have offline tests, the connectors with recorded
  responses. A pre-commit configuration runs ruff, and issue and pull-request templates
  ask for what a review needs.
- Every built-in function has tests against a closed form or a hand calculation, at two
  time steps and in an ensemble, in `tests/functions/`; a test fails when a public
  function has none.
- The model IR (`moniac.ir`): every model, written in Python, in SD-Markdown or in
  Vensim, becomes frozen elements with expression trees, which the compiler checks and
  runs in separate passes. `m.to_ir()`, `mn.from_ir`, `m.save("model.json")` with
  `mn.read_json` (and `mn.load`) for stable JSON with a JSON Schema, `m.explain()` for
  the plan (hidden stocks of stateful functions, evaluation order, units, method) and
  `mn.diff(a, b)` for the added, removed and changed elements. SD-Markdown files keep
  the order of definitions and every digit of a number, so they read back to the same
  IR. A random function in an initial value or a constant now raises an
  `EquationError`.
- `scripts/conformance.py` runs the SDXorg test models and writes the conformance report
  (`docs/en/conformance.md`); a weekly workflow fails when a model that passed before no
  longer passes.
- A glossary of 141 system dynamics terms, each with an English and a Korean term, a
  definition in both languages and the synonyms to avoid. `mn.glossary("stock")` shows one
  term, the [glossary pages](docs/en/glossary.md) list them all, the LLM prompts take their
  terms from it, and a test keeps the Korean messages, documents and notebooks on the
  standard terms.
- Method forms: variables and expressions have the methods `smooth`, `delay`,
  `delay_fixed`, `trend`, `forecast`, `initial`, `npv`, `sample_if` and `clip`, which build
  the same equations as the functions and chain (`price.smooth(2).trend(5)`);
  `m.with_params(...)` returns a copy with new constant values and leaves `m` unchanged;
  `m.calibrate`, `m.optimize` and `m.backcast` call the analysis functions. Every analysis
  result has `summary()`, `to_frame()`, `plot()` and `model`
  (`moniac.analysis.protocol.AnalysisResult`); `CalibrationResult.run` is another name for
  `simulated` and `BackcastResult.params` for `controls`. `mn.clip` accepts `None` for one
  of its limits, as `numpy.clip` does.
- How-to guides and explanation pages in English and Korean. The how-to guides cover
  calibrating a model to statistics, choosing an integrator and a time step, importing a
  Vensim model, running a decision game in class, using the studio, and common errors.
  The explanation pages cover why models are text, numerical integration and stability
  (the Keen model case), and how moniac finds feedback loops and their polarity.
- Results in other table libraries. `mn.options.dataframe = "polars"` (or
  `with mn.options(dataframe="polars"):`) makes `m.run()`, the tables of an `Ensemble` and
  the tables that analyses and experiments return polars DataFrames; polars tables get the
  same `df.sd` helpers and keep their units. pandas stays the default. Every input that
  takes a table (`m.data`, `m.lookup`, `m.run(data=...)`, `mn.calibrate`, `mn.fit_table`,
  the charts) also takes polars and pyarrow tables, whose `time` column (or else first
  column) gives the times. `df.sd.to_xarray()` and `Ensemble.to_xarray()` return an
  `xarray.Dataset` with the units in `attrs`; the new `xarray` extra installs xarray, and
  `all` includes it.
- Grid sweeps: `m.sweep(saving_rate=[...], depreciation=[...])` runs every combination as
  one ensemble, which keeps the swept constants in `Ensemble.grid`; `Ensemble.sel()` picks
  runs by their parameter values and `to_xarray()` has one dimension per swept constant.
  `m.sweep(param, values)` works as before.
- `rng` in every function that draws random numbers (`Model.run`, `mn.monte_carlo`,
  `mn.sample`, `mn.calibrate`, `mn.optimize`, `Simulator`, `DecisionGame`), following SPEC 7:
  an int gives the numbers that the same `seed` gave, a `numpy.random.Generator` gives
  each run one draw, and None gives fresh numbers. The default stays 0, and
  `df.attrs["rng"]` holds the int a run used.
- The moniac specification, version 0.1 ([`docs/en/spec/`](docs/en/spec/index.md), with a
  Korean translation): SD-Markdown with its grammar (`sd-markdown.lark`), the model IR
  with its JSON Schema, the simulation (time grid, initial values, integration methods,
  every built-in function) and units, as numbered rules. Tests name the rules they check
  (`@pytest.mark.spec("SEM-INIT-1")`), and `scripts/spec_rules.py` lists any rule without
  a test. Every SD-Markdown example in the documentation parses with the grammar.
- A [wiki](https://github.com/voidmain443/moniac/wiki) in English and Korean with the
  project's direction, architecture, decisions and next steps; Windows instructions and the
  full release procedure in `CONTRIBUTING.md`; and `CLAUDE.md`, the project's rules for
  Claude Code.

### Fixed

- Every value that an equation computes is an IEEE double, as the rules SEM-VAL-1 and
  SEM-VAL-3 of the specification say. Before, in 0.1.0 as well, a number written in a
  model, what a function handed back and a truth value computed by the rules of Python
  and NumPy wherever no stock or constant stood beside them:
    - A sum of conditions counted wrong: `(a > 1) + (b > 1)` gave 1 with both true, also
      through variables (`aux big = a > 1`), and `-(a > 1)` or `(a > 1) - (b > 1)` stopped
      the run.
    - `EXP(a > 1)`, like the other mathematical functions, computed a truth value in half
      precision: 2.71875 for *e*.
    - A whole number wrapped around past 2 ** 63 without a word (`ABS(-3) ** 50` gave
      6.05e18 for 7.18e23) and took no negative power (`ABS(2) ** -1` stopped the run).
    - A division by zero stopped the run where the rule gives an infinity and a warning:
      `1 / MAX(0, x)`, `1 / STEP(1, 5)`, `1 / IF_THEN_ELSE(c, 1, 0)`, and `1 / a` for
      `aux a = 0`.
    - `a ** a ** a` for `aux a = 9` computed a whole number of hundreds of millions of
      digits and did not come back.

  Computed constants (`m.params`), `m.links()`, `m.loops()`, `Simulator.set` and
  `m.equilibrium()` compute the same way; for a model that divides by a constant of zero
  they stopped with a `ZeroDivisionError`. `QUANTUM` keeps an infinity or NaN in a single
  run as it did in an ensemble. The generated code (`m.source()`) shows the conversions as
  `_as_float(...)`. A run takes a few percent longer.
- `m.links()`, `m.loops()` and `m.diagram("cld")` work for a model that draws random
  numbers (`RANDOM_UNIFORM`, `RANDOM_NORMAL`) or holds a table inside an equation
  (`WITH_LOOKUP(x, (...))`). Before, they stopped with an error, for the library model
  `retirement_wealth` among others. A random function counts as the centre of its
  distribution when the links are found, so `volatility -> annual_return` has no sign and
  `expected_return -> annual_return` is positive.
- A model whose front matter holds a number for a title (`title: 2024`), or something
  other than a table for `labels` or `layout`, draws, writes and runs; before, drawing or
  saving it stopped with a `TypeError` or an `AttributeError`.
- `Simulator.done` and `DecisionGame.done` return a Python `bool`, so the button of
  `DecisionGame.widget()` keeps working after the first decision.
- `PULSE_TRAIN` with a repeat interval of zero or less gives one pulse, like `PULSE`;
  before, it gave none.
- `POWER` of two whole numbers with a negative exponent (`POWER(2, -1)`) no longer stops
  the run with an error.
- `SAMPLE_IF_TRUE` holds the same sample with `rk2` and `rk4` as with Euler. It keeps its
  value outside the stocks and updates it once per step, as `DELAY_FIXED` keeps its
  history; before, a hidden stock with the rate `(x - s) / DT` held a mix of the stage
  values under `rk2` and `rk4`. Euler runs give the same numbers as before.
- `Simulator` and `DecisionGame` warn when they replace an adaptive method (`rk45`,
  `lsoda` and the others, which cannot pause between steps) with `rk4` at the model's
  `dt`, and suggest a smaller `dt` or a fixed-step method; before, they switched without a
  word, and the Keen model blew up. An unknown method now raises a `SimulationError`.
- `mn.calibrate` and `m.calibrate` leave out data points before the run's start or after its
  stop, with a warning that gives their number, and raise a `ModelError` when no point is
  left. Before, a point after the stop time was compared with the run's final value.
- A comparison where a smoothing or delay function, `TREND`, `FORECAST` or `NPV` takes a
  time, an initial value, an order or a rate raises an `EquationError` that shows the
  arguments in order. Equations have no keyword arguments, so `SMOOTH(x, time=3)` read as
  `SMOOTH(x, time = 3)` and ran without an error. Comparisons stay legal as conditions
  and inputs and in arithmetic.
- Infinite constants work everywhere: `m.const("cap", math.inf)` runs, `m.set` takes
  infinity, and SD-Markdown and JSON keep it (`const cap = 1e309`, the form Python
  writes). Before, the constant became the equation `inf`, an unknown name. A NaN constant
  now raises a `ModelError` where it is defined, because a model file cannot write it.
- `mn.load("model.mdl")` and `mn.read_vensim` name the model after the file, as `.md`
  files are named; before, every imported model was called `vensim_model`.
- The help of `Model.run` lists every integration method and says what `dt` means for the
  adaptive ones, and the help of `moniac run` and `moniac studio` names `.json` model
  files, which `mn.load` reads.
- `%%sd NAME --plot a, b` accepts spaces in the list of variables, and a bad argument of
  `%%sd` or `%%cld` stops the cell with a usage message in English or Korean instead of a
  `SystemExit`.
- The functions that read a table (`Model.data`, `Model.lookup`, `Model.run(data=...)`,
  `Simulator`, `mn.calibrate` and `m.calibrate`, `mn.fit_table` and `df.sd.fit`, the plot
  functions and `m.diagram(run=..., baseline=...)`) are annotated with
  `moniac.core.frames.TableLike`, which names pandas, polars and pyarrow tables, so a type
  checker accepts a polars table where moniac does. The alias imports neither polars nor
  pyarrow.
- The glossary test scans every Korean page under `docs/ko/`, the how-to, explanation and
  reference pages in subfolders included (not the guides that `scripts/build_docs.py`
  generates); before, it read only the top folder. The pages in the subfolders use the
  standard terms already.
- The pull-request template points to `src/moniac/glossary.yaml` and the glossary pages for
  the standard Korean terms, instead of a few terms listed by hand.
- Arithmetic on number literals alone follows IEEE double arithmetic, as the rest of a
  run does (SEM-VAL-1): `1 / 0` and `0 ** -1` are infinite, `(-8) ** (1 / 3)` is NaN and
  `10 ** 400` is infinite, in equations, initial values, computed constants and
  `m.params`. Before, they stopped the run with a Python error (`ZeroDivisionError`,
  `TypeError`, `OverflowError`). The same holds for `PI`, `dt`, `INITIAL_TIME`,
  `FINAL_TIME` and `SAVEPER`, so `1 / (dt - dt)` is infinite too, and a whole number too
  large for a double (a 1 with 400 zeros) in an equation reads as infinity.
- A computed constant may call a lookup (`const c = g(2)`), as LANG-DEF-6 says, in a run
  and in `m.params`; before, the run stopped with an `UnboundLocalError` and `m.params`
  with a `NameError`.
- A time function in a computed constant (`const c = STEP(1, 2)`) raises an
  `EquationError` that names the function and the constant, as FN-CALL-3 says; before,
  the run stopped with a `NameError`. Initial values may still use time functions.
- A lookup whose Vensim range is followed by a comma and a blank
  (`[(0,0)-(2,2)], (0, 1), ...`) reads its points, as LANG-DEF-8 says; before, the line
  was not read as a lookup.
- An equation that starts with `:NOT:` (`aux y = :NOT: a`) reads as `not a`, as
  LANG-EXPR-2 says; before, it failed with "unexpected indent".
- A unit with a negative power written directly after `^` or `**` (`year^-1`) is the
  inverse of the unit, as UNIT-1 says; before, `year^-1` became a base unit of its own and
  the unit check reported a mismatch with `1/year`.
- `mn.from_ir`, `mn.ir.Model.from_json`, `mn.read_json` and `mn.load` of a `.json` file
  raise a `ModelError` when two elements share a name, as IR-ELEM-2 says; before, the
  last one silently replaced the first.
- `m.to_text()` writes a time unit with a blank in quotes (`@sim time_unit="person year"`),
  so it reads back whole; before, the text read back as the unit `person`.
- Rule FN-MATH-1 promised the exactly rounded result of every mathematical function,
  which the platforms' math libraries do not give: on Linux, `ARCCOS(0.5)` comes out one
  unit in the last place away from Python's `math.acos(0.5)`. The rule now promises the
  exactly rounded result for `ABS`, `SQRT`, `SIGN`, `INTEGER`, `MIN` and `MAX`, and a
  result within a few units in the last place for the logarithms, `EXP`, `POWER` and the
  trigonometric functions; the test compares them so.
- The tests pass on Windows: paths are compared with `/` on every platform, and every text
  file is read and written as UTF-8, not in the locale's encoding. Ruff's rule PLW1514 and
  a test of the source tree check that every call names its encoding.
- `scripts/check_links.py` reports a link whose file name differs from the file's only in
  case (`Other.md` for `other.md`) on Windows too, where it read the name as spelled on
  disk.

### Changed

- The documentation under `docs/` is now licensed under CC BY 4.0, and the code samples in
  it are also available under MIT; code, models and notebooks stay MIT
  ([docs/LICENSE.md](docs/LICENSE.md)).
- The roadmap page lays out the plan to 1.0: a model IR, named dimensions, modules, a
  specification, a glossary, practice in the browser and an open course.
- The documentation sites are grouped into Learn, How-to, Reference and Explanation. The
  practice notebooks are pages with their saved outputs, the API reference has an index
  by task and one page per part of the API rendered from the docstrings (mkdocstrings),
  the `moniac` command has a reference page, the language selector stays on the same
  page, and one sitemap lists both languages. `scripts/build_docs.py` builds it all.
- The packages follow fixed layers, checked by import-linter in CI: methods such as
  `Model.diagram()` and `Model.loops()` now live in small `_facade` modules, `Model.run()`
  and the other public entry points carry type annotations (pyright reports no errors in
  `core`, `dsl` and `analysis`), the library models are read through
  `importlib.resources`, and `CONTRIBUTING.md` lists the layers and the code rules.
  `Model.invalidate()` is new: it makes the next run compile the model again, after an
  element was changed in place.
- Korean messages, documents and notebooks use the glossary's terms: 모형, 정상 상태,
  타임스텝, 표 함수, 자료 변수, 파이프라인 지연 and 저량-유량도.
- `seed=None` now means fresh random numbers, as `rng=None` does; before, it meant 0.
- `mn.data.fred` reads FRED through its API and needs an API key, as `ecos` and `kosis` do:
  FRED identifies every request by a key, and each person uses their own. The key is free;
  set `FRED_API_KEY` or pass `api_key=`. Before, the function read the download address of
  the FRED site without a key, which turned programs away on some days. `start` and `end`
  now go to FRED, so a long series is no longer downloaded whole; a year or a month
  (`"1990"`, `"1990-06"`) still stands for the whole period. The README and the guides
  carry the notice and the link to the terms of use that FRED asks of programs that use
  its API. moniac ships no key of any service and reads none from a file.
- The data functions say what went wrong and what to do, in English and Korean. Without a
  key, or with one that cannot be a key (a line break, a blank or other text pasted with
  it), `fred`, `ecos` and `kosis` raise a `ValueError` that names the environment variable
  and the page that gives a key, and send nothing. A key that the service does not accept
  raises `DataSourceError`, for ECOS and KOSIS too, which raised `ValueError`. Other
  failures say which it was: the service turned the request down (with its own
  explanation), too many requests came in a short time, the service did not answer after
  three attempts, it sent the request on to another address, or it answered with a page
  that is no data. `DataSourceError.status` holds the HTTP status of the answer (`None`
  when there was none), so a program can tell a refused request from a network that is
  down. `mn.data.kosis` takes the key as `apiKey=` too, the name KOSIS gives it. The new
  guide [Get API keys for the data services](docs/en/howto/data-keys.md) has the steps for
  each service, the ways to set a key on each system, the table of errors and what moniac
  does with a key.
- The tests that call the live data services are one per service (World Bank, ECOS with its
  public test key, FRED and KOSIS when a key is set). A service that is down or turns
  programs away makes its test warn and skip, so an outage no longer fails the weekly run.
  `scripts/check_links.py --external` likewise warns about a host that takes a request and
  does not answer in time, as `kosis.kr` and the FRED site do to scripts on some days.
- `mn.dt_test` refuses an adaptive method (`rk45`, `lsoda` and the others) with a
  `SimulationError` that suggests a fixed-step method or a comparison of two solvers.
  Halving `dt` only changes the times an adaptive run reports, so the test reported no
  change whatever the error; `Model.run` takes no solver tolerances to tighten instead.
- The SD-Markdown parser accepts exactly what the grammar of the specification accepts
  (decision 16 of the 1.0 design). A whole number may have leading zeros in any equation
  (`aux y = 007 + 1`), and lookup points, settings and data values may use the minus
  sign `−`. Refused now, with an error that names the line in English and Korean:
  hexadecimal, octal and binary numbers and doubled underscores (`0x10`, `1__0`); a unit
  both before the `=` and at the end; text after the settings of `@sim` that is not
  `key=value`; an unknown method in `@sim` or `@method`; `inf` or `nan` as a setting; a
  `data` value that is not a number; a Vensim range that is not made of numbers, or one
  outside a lookup or a `WITH_LOOKUP` table; a list of points outside them; and a Vensim
  function name with blanks that is not called (`IF THEN ELSE + 1`). `mn.parse` and
  `mn.load` read every equation of a model file, so an equation with a syntax error raises
  an `EquationError` whose message starts with its line, which `error.line` holds; before,
  the error came at the first run, without the line. Vensim `.mdl` files are read as
  before: `mn.read_vensim` drops a lookup's range together with the reference points that
  Vensim's graph editor may keep inside its brackets (`[(0,0)-(2,10),(-1,10)]`).
- Infinity is written `INF` (`-INF` for minus infinity), as in XMILE: equations may use
  it (`MIN(cap, INF)`), `const cap = INF` gives a constant its value, and `m.to_text()`,
  `m.to_markdown()`, a Python expression with `math.inf` and the code of `m.source()`
  write it so; before, they wrote `1e309`. `INF` takes whatever unit its place needs, as
  a number does. It is now a reserved name, written in capitals as `PI` is: a model that
  defines a variable `INF` must rename it, while `inf` and `Inf` stay ordinary names. A
  number too large for a double still reads as infinity (`1e309`), which lookup points and
  data values keep writing; NaN constants stay refused. Rule LANG-LEX-7 is no longer
  provisional.
- Korean messages that are sentences end in the formal 합니다체 throughout: instructions say
  "aux로 선언하십시오" where some said "선언하세요", and the studio's hint no longer ends its
  sentences in 한다체. Labels and other noun phrases are unchanged.
- The Korean text of the Solow model (`solow_growth`) uses the glossary's term 정상 상태
  (steady state) where it said 균형: `k_star` is labelled 정상 상태 자본, and the model's
  page adds that economics calls this state 균제상태.
- `scripts/check_links.py` checks an address on the project's own documentation site (under
  the `site_url` of `mkdocs.yml` or `mkdocs.ko.yml`) against the docs source, as it does a
  relative link: the page and the heading must exist. It does not fetch such addresses, so
  a link to a page that is not published yet no longer fails the weekly external check.

### Deprecated

- The `seed` argument of `Model.run`, `mn.monte_carlo`, `mn.sample`, `mn.calibrate`,
  `mn.optimize`, `Simulator` and `DecisionGame`: use `rng`. `seed=` still works and warns
  with a `DeprecationWarning` until 1.0. The `seed` argument of random functions inside
  equations (`RANDOM_NORMAL(..., seed)`) is part of the model and stays.

### Security

A review of the whole package on 22 December 2026 looked at three things: how model text
becomes Python, what the package shows in a notebook and serves in the studio, and what
happens to API keys on the way to a data service. The whitelist for equations, the
contents of the published files and the studio's server held; what follows was found and
fixed. All of it is in 0.1.0 as well.

- An API key stays out of tracebacks, and not only out of messages. In 0.1.0 a failed
  request to ECOS or KOSIS showed `***` in its message, while the error underneath it
  still held the address with the key, and so did the local variables that pytest
  (`-l`, and its default report), IPython's `%xmode Verbose` and error trackers print.
  Now an error of `fred`, `ecos` or `kosis` leaves with one frame of moniac that holds no
  key, without the error of the standard library chained to it, and the key is masked in
  whatever way a service writes it back (in the other case, or escaped as in an address,
  JSON or HTML). A key passed as `api_key=` is still a variable of your own code, so an
  environment variable is the safer place for it.
- A request that carries a key is not followed to another host or from HTTPS to HTTP.
  Before, a redirect took the key along in the address.
- A key with a line break, a blank or letters outside ASCII is refused before anything is
  sent, and is not shown. An answer is read up to 256 MB.
- A label of a variable could put HTML into a notebook. `Diagram.to_markdown()` and the
  Markdown form that Jupyter shows wrap the Mermaid text of a diagram in a code block, and
  a label with a line break and a line of backticks (in `labels:` of a model file, or in
  the IR) closed that block. Labels are now written on one line with Mermaid's codes for
  the characters that matter, and a code block is closed by a longer fence than anything
  inside it. The table of loops under a causal loop diagram escapes its cells too.
- The reply of a language model is shown as text. `GenerationResult` in a notebook showed
  the reply and the list of problems as Markdown, in which HTML runs; both are now in
  code blocks.
- Saving the layout in the studio does not write through a link. A folder with a model
  from someone else could hold a link named `<model>.layout.json` that points at another
  of your files, and "Save layout" overwrote that file. The layout is now written to a new
  file that then takes the name; a link or anything else that is no ordinary file is left
  alone, and the studio says so. The file holds positions only.
- `mn.read_vensim` no longer looks whether a file exists to decide if a string is a path
  or text, so the text of a model cannot name a file to read (rule: nothing builds a file
  path from model text). A string of several lines is text, a string of one line is a
  path, and `text=` reads text of any shape.
- `mn.library.read`, `path` and `load` take one of the names of the library and nothing
  else; `"../../README"` reached a file outside it.
- `m.to_markdown()`, `m.to_text()` and `m.save()` write a unit, a note and a title on one
  line, and a description cannot open an `sd` block. A line break in one of them (from a
  JSON file or a program) became a line of the model, which read back with definitions
  the model never had.
- Two elements of a model IR whose names differ only in form (`a` and a full-width `ａ`)
  are refused as one name defined twice; the second replaced the first without a word.
- The studio refuses a `Host` header with anything but a number for the port, and a token
  outside ASCII is a wrong token (403) and no longer an error of the server.
- The page of `Diagram.html()` loads Mermaid in one exact release
  (`mermaid@11.17.2` on jsDelivr), not the newest release of version 11.
- An equation can no longer hold up a run with a whole number too large to compute
  (`MAX(9, 9) ** MAX(9, 9) ** 9`): every value is a double, so the result is an infinity
  (see Fixed).
- The release workflow names every action by the commit of one release, and only the push
  of a tag publishes to PyPI.

Known and not changed in this release: a model can still ask for more work than a
computer finishes (a run of 10 ** 12 steps, a delay of order 10 ** 9), so run models from
people you do not know with a time limit; and some malformed files end in a plain Python
error (`TypeError`, `RecursionError`) where a `MoniacError` belongs.

## [0.1.0] - 2026-12-15

First public preview.

### Added

- Python API in the style of NumPy and pandas: `Model.stock`, `flow`, `aux`, `const`,
  `lookup` and `data` return variables, and operators, comparisons and NumPy ufuncs on
  variables build the equations (`Expr`, `Condition`). Every Vensim function has a
  Python name: NumPy's where NumPy has one (`mn.where`, `mn.minimum`, `mn.exp`), the
  Vensim name in lower case otherwise (`mn.smooth`, `mn.delay`, `mn.step`), with
  `order=` and `initial=` for the variants. A variable is also a string equal to its
  name, so it indexes results and keys parameters; `m["k"]` and `m.k` give the
  variables of a model read from a file; loops and functions build structure; and
  `mn.vectorize` lets equations call Python functions.
- Results for the PyData stack: `run(**params)` keyword overrides; an `Ensemble` works
  as a NumPy array (`np.asarray(ens)`, `ens.shape`) and iterates over its runs with
  `runs()`; `to_polars()` on results and ensembles (extra `polars`) and
  `df.sd.to_long()`. `for t in model.simulator()` steps through a run, `sim[x]` reads
  any variable, constants included, and `sim[x] = value` changes a constant.
- SD-Markdown: models as Markdown documents with YAML front matter and `sd` code
  blocks; Vensim-style `INTEG` lines and control settings; Korean keywords.
- Engine: safe expression compiler (AST whitelist) generating vectorised NumPy code;
  Euler, RK2 and RK4; adaptive SciPy solvers (RK45, RK23, DOP853, Radau, BDF, LSODA);
  ensembles from parameter lists and replicates; stateful functions (SMOOTH, DELAY,
  DELAY_FIXED, TREND, FORECAST, NPV, SAMPLE_IF_TRUE) and random functions.
- Analysis: unit checking, feedback-loop detection with polarity, equilibria with
  eigenvalues and oscillation periods, sweeps, Monte Carlo and Latin hypercube
  sampling, calibration (least squares, differential evolution, Nelder–Mead) with fit
  statistics and Theil's inequality decomposition, policy optimisation, backcasting.
- Experiments: thought experiments declared in front matter, `Experiment` scenario
  sets, step-by-step `Simulator`, `DecisionGame` with Jupyter widgets.
- Library: population, bathtub, Bass diffusion, Solow, Goodwin, Keen–Minsky,
  Godley–Lavoie SIM, stock management (beer game stage), commodity cycle, retirement
  wealth, market reflexivity; each with English and Korean text and tested results.
- Data: FRED, World Bank, Bank of Korea ECOS and KOSIS connectors.
- Interop: Vensim `.mdl` import; Mermaid stock-and-flow and causal-loop diagrams
  (`style="mermaid"`); `%%sd` and `%%cld` Jupyter magics.
- Diagrams in system dynamics notation: `Model.diagram()` and `CLD.diagram()` return SVG
  with stocks as boxes, flows as pipes with valves and clouds, curved links marked with
  their polarity and delay, and R/B loop markers; the layout is automatic and avoids
  overlaps. `run=` puts a small graph of every variable into the diagram and `baseline=`
  adds the default run in grey.
- Studio: `Model.studio()` and the `moniac studio` command serve a model on 127.0.0.1
  with sliders in the diagram, live graphs, a time player that fills the stocks and runs
  the flows, a panel with each variable's chart, equation and causes, feedback loop
  highlighting, kept runs, thought experiments from the model file, a language switch,
  and layouts that can be dragged and saved next to the model file.
- `moniac` command: `moniac studio`, `moniac list` and `moniac run`; an example model file,
  `examples/household_debt.md`, to open with it.
- Charts: small multiples when units differ, reference lines, phase plots, scenario
  comparisons, fan charts for Monte Carlo ensembles and fit charts against data.
- Slider explorer: `m.explore()` puts a model's constants on sliders in Jupyter, re-runs
  the model on each move and draws the run over the default one; library models add a menu
  of their thought experiments.
- LLM: `llm.generate` drafts models with Claude and repairs them until they parse,
  run and pass the unit check; `llm.LLMAgent` plays decision games.
- Charts and tables in Korean: Hangul text gets an installed Korean font as a fallback,
  and common unit names are shown in Korean (`year` → 년) when the language is `ko`, and
  in English (`만원` → 10k KRW) when it is `en`.
- Practice guides: three Jupyter notebooks in English and Korean (stocks and feedback;
  patterns, thought experiments and games; data, calibration and policy), run in CI and
  generated from one bilingual source (`scripts/make_notebooks.py`). They are saved with
  their outputs, so the charts show on GitHub.
- Gallery pages in English and Korean with every kind of chart and diagram and the code
  that draws it, generated by `scripts/make_gallery.py`; a test fails when they are stale.
  `scripts/make_studio_screenshot.py` takes the studio picture and the animation on the
  README (`studio.png`, `studio.gif`) with headless Chrome.
- A logo (`docs/*/assets/logo.svg`) for the READMEs and the documentation sites.
- `Model.path`: the file a model was read from. The studio saves layouts next to it.
- The package ships `py.typed`, and `dir(moniac)` and type checkers see the helpers that
  load on first use (`mn.calibrate`, `mn.plot_ensemble`, ...).
- Documentation sites in English and Korean (`mkdocs.yml`, `mkdocs.ko.yml`, built with
  Zensical) and a generator for the library pages (`scripts/gen_library_docs.py`).
- A Python guide in English and Korean (`docs/*/python.md`) that walks through a study
  from Python: models, runs, results, ensembles, loops and diagrams, equilibria,
  experiments, calibration, policy search, validation, simulators, games, Jupyter and
  the command line. Its examples run in the tests.
- An API reference (`docs/*/reference.md`) generated from the docstrings by
  `scripts/gen_api_docs.py`; a test fails when it is stale. Every public function,
  class and method now has a docstring, and `moniac.llm` and `moniac.library` declare
  `__all__`.
- Project addresses on PyPI (documentation, repository, issues, changelog). The PyPI
  page shows the README with absolute links and images, rewritten at build time by
  `hatch-fancy-pypi-readme`; GitHub keeps the relative ones. The documentation sites
  know their address (`site_url`), which fills the sitemaps and canonical links.
- CI, documentation and release workflows; the release publishes to PyPI through
  trusted publishing after installing the built wheel outside the source tree, can
  publish to TestPyPI first when run by hand, and creates the GitHub release. Dependabot
  keeps the workflow actions up to date.

### Security

- A model file's front matter can no longer choose where the studio writes its layout:
  the place comes from `Model.path` alone, and a model name becomes a plain file name.
- Error messages from the ECOS and KOSIS connectors show `***` instead of the API key.
- The studio page runs only its own script (Content-Security-Policy, settings in
  `<meta>` tags instead of an inline script), checks the size of each request, guards
  its layout with a lock and refuses unknown page languages.
- Generated model code runs with an empty `__builtins__`, on top of the expression
  whitelist.

### Changed

- English is the default language whatever the system locale. `mn.set_lang("ko")`, the
  `MONIAC_LANG=ko` environment variable or `--lang ko` switch messages, labels and the
  studio to Korean.
- Library models and `examples/household_debt.md` put English before Korean in their front
  matter, headings and prose, and the example uses English units.
- `DataSourceError`, `LLMError` and `StudioError` are now `MoniacError`s as well.
- `mn.load("missing.md")` raises `FileNotFoundError` instead of looking for a library
  model, and the `moniac` command prints one line instead of a traceback, with exit
  status 1.
- A `source:` key in a model's front matter belongs to the author and is written back
  by `to_markdown()`.
- The documentation's language links are relative, so the sites work at any address,
  including a GitHub Pages project path.
- Development blueprint and orchestration task specifications in `docs/blueprint/`.
