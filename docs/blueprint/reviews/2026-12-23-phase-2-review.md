# Review of phase 2 before 0.3

Date: 23 December 2026 · reviewed commit: `6902fba` on `phase-2` · compared with: `v0.2.0`

Every merge of phase 2 had a review of its own; the task files of T10 and T11 list what
those found. This review read the merged whole, as the task overview asks before 0.3 is
released. Three independent reviewers worked on a fixed copy of the commit, each on one
area, without changing anything:

- A: the code that computes a model (`core`, `ir`, `dsl`, `patterns`, the library).
- B: files in and out (the readers of XMILE and Vensim, the writers, the bridge to PySD,
  the script that fetches the public test models).
- C: what reaches a page, a site or CI (diagrams, charts, Jupyter output, the studio, the
  command line, the helper for language models, the scripts that build the sites, the
  workflows).

A finding has a class: **S** security (code runs, a file is read or written that the user
did not name, a request leaves, a secret leaks, markup reaches a page), **N** numbers (a
model computes other numbers than its text says, without an error), **E** errors (text
from outside ends in an exception that is no `MoniacError`, or in a message as long as
the input), **C** cost (a small input takes seconds or hundreds of megabytes where no
documented limit covers it), **T** tests and documents (a test passes without what it
guards; a document says what the code does not do). Each finding has a reproduction that
was run again by the coordinator before it was recorded here.

## Area C: pages, sites and CI

Twelve findings: S 1, E 6, C 3, T 2. All but C03 are in version 0.2.0 too.

No markup of a model reached a page: 128 outputs with markup in every text of a model
(titles, descriptions, labels, units, elements of dimensions, paths of modules, names
from Vensim and XMILE files) stayed text, in SVG, HTML, Mermaid, the tables and the
studio page. The studio's server held: only `127.0.0.1`, 403 for 13 foreign or malformed
`Host` values and for every request without the token, 404 for every path outside its
eleven files, no CORS header, bodies limited. The workflows give a pull request from a
fork no secret and no right to write, no `run:` line holds text of an event, and only the
push of a `v*` tag reaches the job that publishes. The built sites hold no path of the
building machine and no key, and the wheel of the Lite site is the source, byte for byte.

"The bathtub" below is `stock water = 10`, `const rate = 5`,
`flow drain: water -> = water / rate`, `@sim stop=4 dt=1`.

| Id | Class | What | Smallest input | In 0.2.0 |
|---|---|---|---|---|
| C01 | C, E | A position in `layout:` of the front matter, or in the layout file beside a model, is used unchecked: the time and memory of every diagram grow with the number (`viz/sketch/routing.py`, `viz/sketch/store.py`) | The bathtub with `layout: {rate: [1.6e6, 0]}`: `m.diagram()` takes 6 s and 485 MB; `[1e308, -1e308]` ends in `OverflowError`; the studio's first page does the same | yes |
| C02 | S (low) | `moniac run` and `moniac studio` print the message of an error as it is, and several messages hold a line of the model as it is, so control characters of a model file reach the terminal (`cli.py`, `dsl/parser.py`, `dsl/blocks.py`) | A line `this is ESC ] 0 ; TITLE BEL no definition` in a model file | yes |
| C03 | E | A chart of one variable over nine or more elements ends in `IndexError`: the palette has eight colours (`viz/plot.py`) | `dim r: a, b, c, d, e, f, g, h, i`, a stock over `r`, then `run.sd.plot()` | no: new with dimensions |
| C04 | C | The time of `m.diagram()` grows faster than the square of the number of links (`viz/sketch/routing.py`, `viz/sketch/layout.py`) | 400 constants that one auxiliary adds (8.6 KB): 24 s and 500 MB; 200: 3.3 s | yes |
| C05 | E | A constant at the edge of the doubles ends the sliders of `m.explore()` and of the studio in `OverflowError` or `ZeroDivisionError` (`viz/explore.py`) | The bathtub with `const rate = 1e308`, or `3e-322`, or an experiment that sets `rate: 1.0e+400` | yes |
| C06 | E | The thought experiments of the front matter are used unchecked (LANG-FM-3): `TypeError`, `AttributeError`, `ValueError`, pandas' `KeyError`, a page that stays empty | `experiments: 5`; `experiments: [{id: a, watch: [nope]}]`; `experiments: [{id: 2024-01-01, params: {rate: 2}}]` | yes |
| C07 | E | A layout that is no table of positions ends a diagram in `KeyError` or `RecursionError` (`viz/sketch/store.py`) | `layout: {water: {a: 1}}`; a layout file of 100,000 `[` | yes |
| C08 | E | The message for a line that cannot be read holds the whole line (`dsl/cld.py`, and the places of C02) | `mn.cld("x" * 50000)`: a message of 50,037 characters | yes |
| C09 | C | `llm.extract` takes time with the square of the number of opening fences (`llm.py`) | 16,000 lines that each open a fenced block of `sd` (96 KB): 6.2 s | yes |
| C10 | E | `LLMAgent` passes `OverflowError` and `RecursionError` on, and a decision of NaN passes its bounds (`llm.py`) | A reply `{"decision": NaN, "reasoning": "r"}` with `bounds=(0, inf)` returns NaN | yes |
| C11 | T | The tests of the studio pass when a POST needs no token: every refusal they test is a GET (`tests/test_studio.py`) | A studio that serves every POST as if it carried the token: 14 tests pass | yes |
| C12 | T | LANG-FM-1 says every other key "changes nothing", and `layout` moves every diagram; `summary` is read as well | The SVG of the bathtub with `layout: {rate: [300, 200]}` differs | yes |

Notes of the reviewer that are no findings, and what becomes of them:

- `Studio.move` keeps a position before it draws, so one request of the page with a
  position at the edge of the doubles leaves the studio answering 500 until it is
  restarted. Fixed with C01.
- A constant named like a member of every JavaScript object (`valueOf`, `toString`,
  `constructor`) cannot be selected in the studio page. Fixed with the findings.
- With the token, a body that is a list or `null` gets 500 with Python's own message.
  Fixed with the findings.
- The help of the command line and `docs/en/cli.md` name `.md, .sd, .mdl, .json`;
  `mn.load` also reads `.markdown`, `.xmile`, `.stmx`, `.itmx`. Fixed with the findings.
- `GET /` gives the token to every process of the computer, so another user of the same
  machine can drive a studio. The guide will say so.
- Left as they are, for the maintainer to weigh: the studio page can be framed
  (`Studio.show()` relies on it); the Lite site sets `exposeAppInBrowser` for its test and
  lets piplite fall back to PyPI; Pyodide, MathJax and Mermaid come from jsDelivr by exact
  version without a hash, and the documentation pages load Google Fonts; actions are named
  by tag in four workflows and by commit in `release.yml`; nothing checks that a release
  tag is on `main`, and `uv build` runs in the tree in which the suite has just run.

Not covered by the reviewer of area C: no browser ran (the studio page ran in node
against a stand-in document, so pointer and drag code is not covered); the documentation
and Lite builds were inspected as built files, not run; workflows were read, not run, and
repository settings are in no file; `gen_api_docs.py`, `spec_rules.py`,
`coverage_summary.py`, `make_studio_screenshot.py` and most of `make_gallery.py` and
`catalog_pages.py` were not read; the Korean documents; Windows.

### The fixes of area C

All twelve are fixed. The reviewer's reproductions, run on the fixed tree, say "does not
show" for each. The tests without a file name are in `tests/test_hardening.py`; `spec`
stands for `tests/spec/test_spec_language.py`. Times are those of the laptop of the review.

| Id | What happens now | Tests |
|---|---|---|
| C01 | A position is two finite numbers from -500,000 to 500,000 (LANG-FM-5; `MAX_POSITION`): a circle of ten thousand variables that the library lays out reaches 340,000. Another value is ignored, `positions=` raises a `ValueError`, and `Studio.move` refuses it before it keeps it and writes none outside the range. A link is compared with the rest at 300 points at most (`MAX_SAMPLES`) | `spec::test_what_a_position_is`, `test_the_cost_of_a_link_does_not_grow_with_its_length`, `test_studio.py::test_the_studio_keeps_only_positions` |
| C02 | A message quotes 60 characters of a model's text through `errors.shown_text`; `msg()` cuts any other text value at 400 characters; every `MoniacError`, and the command line once more, replaces control and formatting characters. An `ArithmeticError` ends the command in a message and exit code 1 | `test_no_message_passes_on_a_hostile_line`, `test_the_command_writes_no_control_character_and_no_traceback` |
| C03 | 24 lines share an axis: eight colours, solid, dashed and dotted (`style.line_look`). Of more elements the first 24 are drawn, and the legend says "the first 24 of 40". Several variables get a chart each, 24 at most, and one chart for each variable when there would be more | `test_a_chart_of_many_elements_tells_its_lines_apart` (8, 9, 24, 33, 500) |
| C04 | 400 constants that one auxiliary adds: 2.6 s and 114 MB, before 24.4 s and 500 MB. A chain of 2,000 auxiliaries: 0.3 s and 113 MB. 2,000 constants that five auxiliaries add: 2.5 s and 156 MB. Up to 1,000 variables and links together (`SEARCH_SIZE`) the search is the same as before, made with arrays; above it the variables stand in rows. The guides of Python say so | `test_a_diagram_of_many_variables_takes_seconds`, `test_a_diagram_above_the_size_of_the_search_draws_everything_in_rows` |
| C05 | `slider_range` gives None when an end of the range is not finite, larger than 1e300 or closer to 0 than 1e-300. Such a constant has no slider and its value stays in the diagram; `explore(params=...)` asks for a range. The guide of the studio says so | `test_a_slider_has_a_range_of_finite_numbers_or_there_is_none`, `test_sliders_and_studio_live_with_a_constant_without_a_slider` |
| C06 | `core/frontmatter.py` checks `experiments` (LANG-FM-3) and `game` (LANG-FM-4) when a document is read, and when a program asks for them. The error names the experiment, the key and the line | `spec::test_what_a_thought_experiment_may_hold`, `spec::test_another_thought_experiment_is_an_error_that_names_it`, `spec::test_another_decision_game_is_an_error_that_names_its_key`, `spec::test_the_error_of_an_experiment_has_the_line_of_its_key` |
| C07 | As C01; a layout file that does not read, whatever `json` raises, gives no positions | `test_studio.py::test_a_layout_that_is_no_table_of_positions_is_ignored` |
| C08 | As C02: the message for a line of 50,000 characters has 97 | as C02 |
| C09 | One pass over the lines: 16,000 opening fences take less than 0.01 s, before 6.2 s | `test_the_answer_of_a_model_is_read_in_one_pass` |
| C10 | Every reply without a finite decision is an `LLMError`, raised before the bounds | `test_cld_viz_io.py::test_a_reply_without_a_decision_is_an_llm_error` |
| C11 | `api/run` and `api/layout` are asked as POST without the token, with a wrong one and with another `Host`: 403, no run, no file. The tests fail on a studio that serves every POST | `test_studio.py::test_a_request_that_writes_needs_the_token_and_this_computer` |
| C12 | The table of LANG-FM-1 lists `layout` and `summary`, and a test compares it with the keys that the code asks for | `spec::test_a_layout_moves_the_diagram_and_no_number`, `spec::test_the_table_of_front_matter_keys_has_every_key_that_the_code_reads` |

The notes marked "fixed" above are fixed too: the page keeps what it looks up by a name of
the model in maps without members (`tests/js/studio.test.mjs`), a body that is no JSON
object gets 400 (`test_studio.py::test_a_body_that_is_no_object_is_a_bad_request`), the
command line names every kind of file, and the guide of the studio says that the token does
not keep out other users of the same computer.

The pages of the gallery, the catalog and the library did not change.

### What the check of the fixes found

The coordinator read the branch of the fixes and ran it against the code before, and sent
two things back. Both are fixed in the same branch.

- The first fix of C06 let an experiment change constants only, and gave `run` six
  settings. Version 0.2.0 ran more: a lookup and a data variable under `params` and
  `baseline`, and `rng` and `data` under `run`. LANG-FM-3 now says what a run takes: a
  constant, one element of a constant, a lookup as a list of points and a data variable,
  and under `run` the settings `start`, `stop`, `dt`, `saveper`, `method`, `seed`, `rng`
  and `data`. Two experiments with one `id` and an experiment named `baseline` are
  errors: the second showed its numbers under the name of the baseline
  (`spec::test_an_experiment_changes_what_a_run_takes`,
  `spec::test_an_experiment_changes_the_baseline_and_gives_data`,
  `spec::test_what_is_no_list_of_points_is_an_error`). The studio and `m.explore()` make
  sliders of whole constants only and show such an experiment through `m.experiment(id)`
  (`test_explore.py::test_an_experiment_with_a_table_makes_no_slider_of_it`).
- A dense diagram, 950 links between 45 variables, still took 16.6 s: every link was
  compared with all pieces of the links before it. A diagram now compares its links
  3,000,000,000 times at most (`MAX_COMPARISONS`), after which a link no longer looks at
  the links drawn before it: 5.0 s
  (`test_the_links_of_a_dense_diagram_are_compared_at_most_a_number_of_times`).

What was compared with the code before the fixes: the new search for loops gives the same
loops on 240,000 random graphs. For 13 library models, 150 random models and 60 causal loop
diagrams, the loops, and the links of the 163 models, are the same, and of their 534
diagrams 524 are the same to the byte. The ten others are diagrams of eight random models
of 70 and of 110 elements, five without and five with the numbers of a run. Each has a link
longer than 2,400 units, which is now compared at 300 points, and with that ceiling lifted
all 534 are the same.

No number changed. The 13 library models as they are, under `euler` and under `rk4`, the
19 structures of `moniac.patterns`, 2,400 runs of random models with dimensions, macros,
modules and random functions, 300 of them ensembles, and the 277 public test files give
the same tables as the reviewed commit, and the same errors where they give one. Every
form of a thought experiment that version 0.2.0 ran still runs. Fifty shapes of the new
forms ended in a model or in an error of moniac's through `m.experiment()`,
`m.explore()`, the studio and the saved document, and the table of an experiment with a
lookup, a data series and `rng` has the numbers of the same runs made by hand.

The fixes chose these numbers, which the maintainer has not confirmed: a position of at
most 500,000 (`MAX_POSITION`), 300 points of a link (`MAX_SAMPLES`), 1,000 variables and
links for the search of a layout (`SEARCH_SIZE`), 3,000,000,000 comparisons of links
(`MAX_COMPARISONS`), 24 lines on an axis, and 400 characters of a text value in a message.

## Area A: the engine

Twenty-two findings: N 3, E 4, C 6, T 9, S 0. Eighteen are in version 0.2.0 too, some in
part; A11, A12, A13 and A21 need what phase 2 added.

No text of a model ran code, read or wrote a file, or reached the generated source outside
the whitelist: 150 hostile equations, about 52,000 hostile strings in the 350 strings of an
IR document, 19,600 values of the wrong type, 22,500 random changes of SD-Markdown and
6,984 front matters gave an error of moniac's or a model whose source holds only what the
generator writes. `module NAME from "ID"` reaches the library only with the id of a library
model: 23 ids that point at a file were refused. Found equal to the model written out by
hand: 1,860 random models with dimensions (SEM-DIM-2), 800 with macros and the same in
nested modules (SEM-MACRO-1, SEM-MOD-1), 1,327 ensembles (SEM-RUN-3), but for A02 and a
last digit. The stateful functions, the time functions, the lookups, the conveyor, the
queue, the functions over a dimension and the allocation gave what their rules say, but
for A16. The 13 library models and the 19 structures of `moniac.patterns` read back from
both saved forms with the same numbers. The limits that were tried (SEM-DIM-7, SEM-DIM-8,
FN-STATE-2, SEM-MACRO-3, SEM-RUN-5, SEM-TIME-7) held at their numbers, and every refusal
came in under 0.5 s.

| Id | Class | What | Smallest input | In 0.2.0 |
|---|---|---|---|---|
| A01 | N | A run that gives the order of `SMOOTHN` or `DELAYN` another value changes nothing: the stages are made from the model's own value when it is compiled (`core/stateful.py`). The same in an ensemble, in the simulator and in a thought experiment of the document | `const n = 1`, `aux y = DELAYN(STEP(1, 1), 4, 0, n)`: `m.run(n=3)` ends at 0.90205868 as `m.run()` does; with `const n = 3` it ends at 0.97569626 | yes |
| A02 | N | `MIN`, `MAX` and `RAMP` with an argument of NaN: a single run gives a number where an ensemble and a model with dimensions give NaN (`core/functions.py`; SEM-RUN-3, SEM-DIM-2) | `const a = 0`, `aux q = a / a`: `MAX(0, q)` is 0, `MIN(1, q)` 1 and `RAMP(1, 0, q)` 2 in `m.run()`, and NaN in `m.run(a=[0.0, 0.0])` | yes, in ensembles |
| A03 | C | A line with a run of blanks keeps `mn.parse` busy: with the cube of the run for a setting, with the square for a definition and for a long name beside a `!` (`dsl/parser.py`, `core/expr.py`) | `"FINAL TIME = 1" + " " * 2000 + "x"`: 5.5 s for 2 KB; `"aux x" + " " * 20000 + "y"`: 4.6 s | yes, the first two |
| A04 | C | The search for feedback loops walks every path, and every pair of paths side by side doubles its time (`analysis/graph.py`), in `m.loops()`, `m.diagram()` and `mn.cld(...).loops()` | 21 times `a_i -> b_i`, `a_i -> c_i`, `b_i -> a_i+1`, `c_i -> a_i+1` (846 bytes, no loop): 6.1 s | yes |
| A05 | E | A sum of 350 to 900 terms ends in `RecursionError`: from `mn.parse` when the model has a dimension, from `Model.params`, `compiled.source()`, `explain()` and `m.loops()` | `dim r: a, b` and `aux x = 1 + 1 + ...` of 600 terms | yes, without dimensions |
| A06 | E | A power too large for a double, in an equation or in the text of a unit, ends `check()`, `explain()` and `to_markdown()` in `OverflowError` (`core/units.py`) | `const x [m] = 2`, `aux y = x ** 1e999`; a unit `u^` with a power of 309 digits | yes, in `check()` and `explain()` |
| A07 | C | `mn.cld`: the time of a line with a run of blanks grows with the fourth power of the run (`dsl/cld.py`) | `"a -> b" + " " * 400 + "c"`: 5.1 s for 408 bytes | yes |
| A08 | C | A unit of thousands of factors: `check()` and `to_markdown()` take time with the square of their number (`core/units.py`) | a unit `u0*u1*...` of 4,000 factors (23 KB): `check()` 4.4 s, `to_markdown()` 8.6 s | yes, in `check()` |
| A09 | C | A decision game whose `period` is at most half a step never advances: `play()` without `rounds` has no end (`experiment/game.py`, `experiment/simulator.py`) | `game: {decision: c, period: 0}`; also 0.5 at a step of 1 | yes |
| A10 | E | The thought experiments and the game of the front matter are used unchecked. It is C06 of area C | `experiments: 5`; `game: {decision: c, nope: 1}` | yes |
| A11 | T | `PINK_NOISE` in an element of a macro that is called from a variable with more dimensions than the call: the run ends in NumPy's error (`core/stateful.py`; SEM-MACRO-1, SEM-MACRO-2) | a macro with `aux n = PINK_NOISE(0, 1, 2)` and `return x + n`, called as `aux v[s] = NOISY(1)` | no: macros are new |
| A12 | T | A random function in one part of a variable defined part by part is refused, with a message that is not true (`core/dims.py`; FN-DIM-4) | `aux x[a] = RANDOM_UNIFORM(0, 1)`, `aux x[b] = 2` | no: dimensions are new |
| A13 | T | One element of a constant inside a module cannot be given a value: `run` and `set` refuse the key that `params` lists (`core/model.py`; SEM-MOD-1). The simulator's `set` refuses the key of any element | `m.run(**{"m.c[a]": 5})` | no |
| A14 | C | At the limit of FN-STATE-2 a document of 60 bytes takes 5 s and 1.5 GB (`core/stateful.py`) | `aux y = SMOOTHN(TIME, 2, 0, 100000)` | yes, and without a limit |
| A15 | T | `DELAY_FIXED` with a delay time of NaN or minus infinity stops a single run with Python's message, where an ensemble runs (FN-FIXED-2, SEM-VAL-1) | `aux tau = -one / zero`, `aux y = DELAY_FIXED(TIME, tau, 5)` | yes |
| A16 | T | `DELAY_FIXED` with a delay between 0 and one step is a delay of one step; FN-FIXED-2 says the interpolation between two steps | `aux y = DELAY_FIXED(TIME, 0.1, -1)` at a step of 0.25: -1, 0, 0.25, 0.5, 0.75 | yes |
| A17 | N | A whole number written in a call reaches NumPy as an integer (`core/compiler.py`; FN-MATH-1, FN-MATH-4) | `MODULO(1, 0)` is 0 where `1 % 0` is NaN; `ABS(-9223372036854775808)` is negative; `EXP` of a whole number of 31 digits stops the run | yes |
| A18 | T | `RANDOM_UNIFORM` with `lo` above `hi` or a bound that is not finite, and `RANDOM_NORMAL` with a negative `sd`, stop the run with NumPy's message (SEM-VAL-1) | `aux x = RANDOM_UNIFORM(0, 4 - TIME * 3)` | yes |
| A19 | T | A name that holds `_DT` or `_F_RANDOM` makes the adaptive methods refuse the model: the check looks through the generated source as text (`core/compiler.py`; SEM-INT-5) | `const x_DT = 0.1` with `method=rk45` | yes |
| A20 | T | NaN in the points of a lookup, in a data value or in a list of values is saved as text that does not read back (LANG-LIMIT-1) | an IR document with `"points": [[0, 0], [1, "NaN"]]`: `to_markdown()` writes `(1, nan)` | yes, for lookups and data |
| A21 | T | SEM-DIM-2 and SEM-MOD-1 say "exactly ... with every method of integration": with an adaptive method the numbers differ by 1e-7, inside the tolerance of SEM-INT-5 | `aux y[r] = SMOOTH(s, 2)` under `rk45` against the model written out | no |
| A22 | E | The message of an error holds a name of the model whole, up to three times (`core/passes.py` and others) | a subscript of 20,000 letters: a message of 40,092 characters | yes |

A04 and A10 ended with the fixes of area C (Johnson's algorithm in `analysis/graph.py`,
`core/frontmatter.py`), and so did most of A22: `msg()` cuts every text value. On the
branch with those fixes the reviewer's script still shows 20 of the 22; of A22 it shows
one issue of `check()`.

Notes of the reviewer that are no findings, and what becomes of them:

- `parse_expr` splits an equation into lines at a form feed and at seven other characters
  where Python's parser does not, so one check looked at the wrong text; a later check
  refused the equation. Fixed with the findings.
- The internal function `_PINK_WHITE` is among the built-ins, and a model can call it.
  Fixed with the findings.
- SEM-RUN-3 says "the same values", and 4 of 380 random models differ between an ensemble
  and the single run in the last digit. FN-CONVEYOR-2 does not say what a delay of minus
  infinity is, and FN-CONVEYOR-3 says of a capacity of 0 or less what its own recurrence
  does not do with a start below 0. LANG-MACRO-1 and SEM-MACRO-2 read as if a constant of
  a macro might use a parameter. The rules are corrected with the findings.
- `SUM(3)` in a model without dimensions names its variable `?`. Fixed with the findings.
- At the limit of LANG-MOD-8 a document of 1.1 KB takes 3.8 s and 860 MB at its first
  run. Listed with the costs at the limits.
- YAML reads `start: 12:30:45` as 45045. Left for the next work on the language.
- A unit in 330 pairs of brackets ends `check()` in `RecursionError`. Fixed with the
  findings.

Not covered by the reviewer of area A: `core/symbolic.py`, `core/frames.py`,
`core/explain.py`, `core/seeding.py`, `core/timeutil.py`, `core/options.py`, `ir/diff.py`
and the text of `patterns/` and of the library models were not read (the last two were
run); of `experiment/` and `analysis/` only what A04, A09 and A10 needed, so sensitivity,
calibration, optimisation, equilibrium, validation and the sign of a link were neither
read nor run; `data/` not at all; three tests were read, so whether a test guards what it
says was not examined; the table of UNIT-5 was not compared with the code; the search for
slow lines put one run of a character into a line, and the worst case needed a run and a
wrong character after it; adaptive methods and `replicates=` only in a handful of models;
one Python and one NumPy; sizes above 100 KB; the Korean messages.

### The fixes of area A

Two workers fixed the twenty findings that were left, each in a branch of its own: the
numbers and the runs (A01, A02, A11 to A19, A21), and the readers, the units and the
messages (A03, A05 to A09, A20, A22). Both branches are merged. Each worker recorded what
happens now for every finding, with its tests and its measurements, in a file of its own:
[the numbers and the runs](2026-12-23-phase-2-fixes-engine-numbers.md) and
[the readers, the units and the messages](2026-12-23-phase-2-fixes-engine-readers.md).

What the coordinator decided for them: a value that
a run gives to an order is the order of that run; a NaN argument gives NaN in every form
of a run; every number of an equation is a double; a random function outside its domain
gives NaN for its run or element; the readers take time in proportion to the length of a
line, and read what they read before; a game with a period under one step is an error
when it is made; NaN in the points of a lookup, in a data value and in a list of values
is refused when a model is built, as the NaN of a constant is since 0.2.0; A16 and A21
are corrections of the rules. The limit of FN-STATE-2 becomes 20,000: a stage costs about
13 KB of memory when the model is compiled and about 40 KB with a dimension, so that
50,000 stages with a dimension took 2.2 GB and 20,000 take 0.9 GB.

### What the check of the fixes of area A found

The coordinator ran each branch against the code before it, on a fixed copy of its
source, and sent one thing back. It is fixed in the branch of the numbers.

- Of a zero and a minus zero, `MIN` and `MAX` gave the first argument in a single run and
  what NumPy gives for arrays. One random model of 600 therefore still differed from the
  same model written out: `1 / MIN(p, q)` was infinity in one form and minus infinity in
  the other. `MIN` and `VMIN` now give the minus zero and `MAX` and `VMAX` the zero, in
  every form of a run and on every processor (FN-MATH-6). The record of the numbers has
  the price: an ensemble of 1,000 members of a model of little else than `MIN` and `MAX`
  takes about 20 % longer.

The reviewer's reproductions, run on the merged source, say "does not show" for the
twenty findings but A16 and A21. Those two print their numbers as before, because their
fix is a correction of the rules (FN-FIXED-2, SEM-DIM-2 and SEM-MOD-1).

What was compared with the code before the fixes, bit for bit and with the sign of a zero
counted, is 2,735 runs: the 13 library models under three methods, the 19 structures of
`moniac.patterns`, 300 seeds of the reviewer's generators in each of their forms (with
dimensions, written out, with macros, in modules, with random functions, as ensembles)
and the 277 public test files.

- With the fixes of the readers, the units and the messages, all 2,735 are the same.
- With the fixes of the numbers, 2,579 are the same. 110 random models that were refused
  run (A12). In 41 a NaN shows, in three of them as another number behind a comparison;
  those that were read hold one `MIN` or `MAX` that hid the NaN (A02). Five differ in the
  sign of a zero and in no value, two public files among them
  (`test_non_negative_all1.xmile` and `test_non_negative_all2.xmile`).
- With both branches merged, the 2,735 runs are those of the branch of the numbers.

The readers were compared on text too. 600,000 texts went through the code before and
after: nothing differs in `mn.cld`, nor in an equation without one of the eight
characters of the first note above. 14 SD-Markdown documents have another first error,
because infinity in one part of a constant reads now. 47 equations with a form feed
differ: 34 read as the same text with a blank, 11 with a form feed inside a subscript
are refused, and 2 have another message.

Where the two branches touch (the simulator, a NaN in a model, an order in a decision
game, long names in messages, the depth of a document in JSON), the merged code does in
every case what the branch does that made the fix.

One report of a public file changes. A message holds at most 400 characters of names, so
the report of `test_line_continuation.mdl`, which has a variable with a name of 220
characters, shows that name and its name in moniac cut at 200. The entry keeps the whole
name of the file, and the model has the other.

What version 0.2.0 ran and is an error now: a value of an order that is no whole number
of at least 1 or that varies in time; `Simulator.set` of an order; a call of
`_PINK_WHITE`; more than 20,000 hidden elements; NaN in a point of a lookup, in a data
value or in a list of values; a decision game with a period under one time step, or
with a horizon of more values than a run saves; an equation in JSON over 100 levels or
250 terms; a method or a time unit that `to_text()` would write so that it reads back as
something else.

The fixes chose these numbers, which the maintainer has not confirmed: 20,000 hidden
elements (`MAX_HIDDEN`, FN-STATE-2), 100 levels and 250 terms of an equation in JSON
(IR-DOC-5), and parentheses 100 deep in a unit. A game and `run_to_end()` keep at most
the 100,000,000 values that a run saves (`MAX_SAVED`, SEM-RUN-5), a limit that an earlier
fix of phase 2 gave a run.

## Area B: files in and out

Seventeen findings: N 9, E 4, C 2, T 2, S 0. Three are in version 0.2.0 too (B08 in
part, B11, B14); B02, B06 and B12 are steps back from 0.2.0, which read those files as
they say; the others need the subscripts, the XMILE reader or the bridge to PySD.

No file made moniac open another file, a socket or a process: with an audit hook of
Python on, 29 texts that name a file or an address were read, run and written (XMILE
`<import>`, `<includes>`, resources, style sheets, XInclude; Vensim `GET XLS DATA`,
`GET DIRECT CONSTANTS`, `:INCLUDE:`), and nothing was opened but the path that the caller
gave. The XMILE reader refuses a document type and an entity before it parses, on every
way in. `save()` and `to_xmile(path)` wrote only the file that was named, in 148 cases
with paths in the name, the title and the front matter of a model. With PySD running, no
payload in 30 places of a model ran: names are checked, equations and numbers are written
from the tree of the expression, and the description, the labels and the title stay out
of PySD's program. The temporary folder of the bridge has the mode `0o700` and is removed,
also after an error. 39,189 Vensim, 100,000 XMILE and 100,000 JSON mutants gave no error
that is not moniac's and nothing slower than 1.5 s. The script that fetches the public
models extracted nothing outside its folder from 15 hostile archives. Against PySD on
texts of the reviewer's own, 230 columns of Vensim functions, 600 random equations and
2,250 of 2,286 spellings of functions gave the same numbers; 85 of 89 bodies of macros
computed what the same expression does in the place of the call, and the four others are
refused in both places. Every limit of the guide was read at its number and refused one
above it.

The reviewer could not open XMILE 1.0. The coordinator had the standard read, and it
decides three things: the `<multiplier>` of a flow multiplies what the stock downstream
gains (4.3), and a `<sim_specs>` inside `<model>` overrides that of the file (2.3), so
both halves of B13 hold; `NOT` binds as the unary minus does, before `*` (3.3.1), so in
B17 moniac's reader is right and PySD's is not; and a name is looked up in the model
first (3.2.2.3), while a variable may not have the name of a built-in function (2.1), so
in B04 the reader is right and the writer must not write such a file.

| Id | Class | What | Smallest input | In 0.2.0 |
|---|---|---|---|---|
| B01 | N | Vensim: in a definition that is read part by part (`:EXCEPT:`, a subrange on the left, a range used as a number, a mapping), a marked subscript `r!` of a range that the left side has takes the one element of the part (`io/vensim_arrays.py`) | `x[r] :EXCEPT: [r2] = SUM(m[r!, c!])` with `m = 1, 2; 3, 4; 5, 6`: 3 and 11 where the file says 21 | no: subscripts are new |
| B02 | N | Vensim: a `{` that never closes drops the rest of the file, its time settings included, without an entry (`io/vensim.py`) | `a = 5 ~ Month ~ see {the note \|`: the model has `a` alone and runs to 100 | no: 0.2.0 reads the whole file |
| B03 | C | Vensim: below every limit of the guide, a file of 0.2 KB that the reader writes out to 40,000 parts takes 7 s and 1.5 GB at its first run; at the limits the projection is 3.5 to 13 GB (`io/arrays.py`) | `r: (e1-e200)`, `c: (f1-f200)`, `x[r, c] = IF THEN ELSE(r = c, 1, v[r])` | no |
| B04 | N | `to_xmile()` and `read_xmile()`: a variable with the name of a built-in of XMILE takes the built-in's place (`io/xmile_write.py`) | a Vensim file with `dt = 30` and `c = TIME STEP * 3`: `c` is 1.5, and 90 after the trip | no: new |
| B05 | N | XMILE: `MEAN` and `SIZE` around another array function count the elements of both (`io/xmile.py`) | `MEAN(x[*] * SUM(y[*]))` with two and three elements: 30 where the file says 90 | no |
| B06 | N | Vensim: `"FINAL TIME"` written in quotes is not read as the setting (`io/vensim.py`) | `"FINAL TIME" = 4`: the run goes to 100, and `b = FINAL TIME` is 4 | no: 0.2.0 stops at 4 |
| B07 | E | XMILE: an `<element>` with the name of its dimension as its subscript, beside other elements, raises `KeyError` (`io/xmile.py`) | `<element subscript="region">` beside `<element subscript="north">` | no |
| B08 | E | Messages that hold the input whole, in 29 of 93 places; `strict=True` joins every skipped entry | `mn.read_xmile(text="<" + "n" * 20000 + "/>")`; 2,000 modules: a message of 207,843 characters for a file of 43,075 | three of them |
| B09 | N | XMILE: a variable named like a setting whose equation names another setting is dropped as a repeat of its own setting (`io/xmile.py`) | `<aux name="SAVEPER"><eqn>FINAL_TIME</eqn></aux>`: `u = SAVEPER * 10` is 10 where the file says 40 | no |
| B10 | C | Vensim: reading takes time with the square of the file where variables are defined for single elements (`io/vensim_arrays.py`) | 2,000 ranges with a variable each (132 KB): 0.46 s; 4,000: 1.74 s | no |
| B11 | N | `MODULO` of two whole numbers written in the call gives 0 for a divisor of 0, and `10 % 0` becomes 0 on its way through XMILE. It is A17 | `MODULO(10, 0)` | yes |
| B12 | T | The guide says that an unknown function passes the import and stops the first run with an error that names it; one of several words stops the import with a syntax error that does not | `x = VECTOR REORDER(q, q)` | no: 0.2.0 does what the guide says |
| B13 | N | XMILE: the `<multiplier>` of a flow and the `<sim_specs>` of the model itself are passed over without an entry (`io/xmile.py`) | a flow of 1 with `<multiplier>3</multiplier>`: the stock holds 4 after four steps, and 12 by the standard | no |
| B14 | E | `mn.load` of an `.md` or a `.json` file that is not UTF-8 raises `UnicodeDecodeError` (`dsl/parser.py`, `core/lowering.py`) | a file in Windows-1252 with a name `café` | yes |
| B15 | T | Vensim: a random function in an equation for one element passes the import, and no run is possible. It is A12 | `x[r1] = RANDOM UNIFORM(2, 3, 1) + 5` | no |
| B16 | E | `to_pysd()` passes on the errors of PySD's parser for models that moniac runs, one kind with a message of 295,629 characters for a model of 478 (`io/pysd.py`) | `aux x = -(-a)`; `MIN(a, b, c)`; a lookup named `ramp` | no: new |
| B17 | N, in the PySD model only | `to_pysd()` returns a model with other numbers for `NOT` inside arithmetic, for `VMAX` and `VMIN` along one dimension and for a lookup named `int` or `init`; the numbers of `m.run()` are right | `aux x = (not a > b) * c`: 5 in moniac, 1 in the PySD model | no: new |

On the branch with the fixes of area C the reviewer's script still shows all 17; of B08
it shows the message of `strict=True` alone.

Notes of the reviewer that are no findings, and what becomes of them:

- `to_xmile()` writes two things that `read_xmile()` refuses: `IF` nested 40 to 79 deep
  and the call of a lookup named like a function that the reader knows. The limit of 80
  levels refuses 80 and reads 79. `DELAY_N` and `SMOOTH_N` with an underscore are unknown
  functions, where `DELAY N` is read. A control defined twice takes the last value
  without an entry, and a scalar variable of XMILE with two `<eqn>` the first. Fixed
  with the findings.
- A constant of a macro as the order of `DELAY N` inside the macro passes the import and
  stops the first run. The report will say so.
- `scripts/conformance.py` writes the text of an error into the page with only `|` and
  line breaks escaped, and its download has no cap; the workflow has no time limit.
  Fixed with the findings. It fetches the pinned commit without a checksum, and the
  actions are named by tag: left with the same questions of area C.
- `to_text()` writes the method of an IR document as it is, so a method `euler stop=7`
  reads back as a setting that the document does not have; an IR document with a call
  nested 249 to 300 deep passes `from_ir` and cannot be run or written. Both go to the
  fixes of area A (the readers).
- Not established for want of Vensim itself: `a^b^c` and `-a^b`, where moniac and PySD
  agree, and `DELAY N` with a changing delay time, where moniac follows FN-DELAY-1 and
  differs slightly from PySD.

Not covered by the reviewer of area B: the tests were read in two places only, and none
was run without its fix; the first run at the limits of B03 was projected, not run; seven
of the nine rows of the guide's table of names that mean two things in a macro and five
entries of the report for macros were not tried; the limits of the model itself; the
bridge to PySD with dimensions was tried on 67 models written by hand, not on random
equations; the numbers of mutants of public files; `fetch()` of the conformance script
(no network); the Korean guide. "What the file says" for a Vensim file is PySD 3.15 and
Vensim's documentation, not Vensim itself.

### The fixes of area B

A third worker fixed B01 to B10, B12, B13, B14, B16 and B17 in a branch of its own, which
is merged; B11 and B15 are fixed with A17 and A12. The worker recorded what happens now
for every finding, with its tests and its measurements, in
[a file of its own](2026-12-23-phase-2-fixes-files.md).

What the coordinator decided: a marked subscript is
the dimension that its own function removes, in every part; nothing after a brace that
never closes vanishes; the limits on what the reader writes out bound the first run as
the other limits of the guide do, about 5 s and 1 GB; `to_xmile()` refuses a model in
which a variable and a built-in that the document names cannot be told apart; a control
in quotes is the control; an unknown function of several words does what one of one word
does; a flow with a `<multiplier>` gets an entry `skipped`, and the settings of the
model itself override those of the file; a file that is not UTF-8 is a `ParseError`, and
a byte order mark is accepted; the writer puts parentheses where a reader of XMILE may
read otherwise, and whatever PySD raises becomes a `ModelError`.

### What the check of the fixes of area B found

The coordinator ran the branch against the code before it, on a fixed copy of its source,
and sent three things back. All are fixed in the same branch.

- Two kinds of lines of a Vensim file took the square of their length, which neither the
  code before nor version 0.2.0 does. A name of 64,000 letters before a text in quotes
  took 3.4 s, before 0.06 s, and 16,000 words before a parenthesis took 7.65 s, before
  0.04 s. The reader now looks for a function with a text only where a word begins, and
  the name of a function that moniac does not have has at most six words; the longest of
  Vensim has four. Looking for the same fault, the worker found it in the names that
  `to_xmile()` and `to_pysd()` make for the parts of a variable, where 3,000 parts took
  3 s, and fixed it there.
- The changelog named two sets of limits for a Vensim file: the 100,000 parts and
  2,000,000 terms of an earlier fix beside 20,000 and 50,000. It names each limit once.
- The Korean message for a flow with a `<multiplier>` was hard to read. It is reworded.

The reviewer's reproductions, run on the merged source, say "does not show" for all 17.

What was compared with the code before the fixes:

- The 2,735 runs of area A: every number is the same. Nine public models have another
  error: four pass the import and name the unknown function at the first run (B12), and
  five have another message, four of them one that names the function that takes a text.
- The 278 public model files, read with and without `strict=True`: of the 556 readings,
  with the entries of the report, the settings and the model as JSON, 534 are the same,
  14 have another error text, and 8 were an error and are read. These are the four files
  with an unknown function of several words.
- 26 shapes of a line of a Vensim file and 18 of an XMILE file, each read at eight sizes
  from 500 to 64,000 letters, words or calls: each takes time in proportion to its
  length.
- What `to_xmile()` writes: sums, products and rows of signs of up to 250 terms, and
  calls, signs and conditions as deep as the reader takes them, read back with the same
  value, and one term or one level more is a `ModelError` of the writer. A model of
  16,000 elements is written in 0.5 s.
- Calls, conditions and operators nested in an XMILE equation, read from a caller that is
  300 calls deep too: 80 levels are a model, and 81 to 2,000 are a `ParseError`.
  Parentheses that change nothing do not count.
- At the limits of the reader, the files that the coordinator tried take at most 0.6 s to
  read and 1.8 s for the first run. The record of the branch has the worker's shapes: at
  most 0.5 s and 2.8 s.

Two things came with the merge of the engine's fixes, and the record of the branch has
both. A file with thousands of delays passes the limits of the reader and stops at the
first run, at the limit of hidden elements: `DELAY3` adds seven for each part, so 2,857
parts run, and more are a `ModelError` that names the variable, the function and the
limit. And `to_xmile()` writes the 80 levels that `read_xmile()` takes, where a document
in JSON may have 100, so the test of IR-DOC-5 asks for the error at 100 levels and for
the same number after reading back at 80.

The coordinator changed one test after the merge. The test of the names that a writer
makes asked for 3,000 parts, where the code before the fix was 4 to 7 % over the bound
of the test; it asks for 5,000, where that code takes 1.7 times the bound.

Checking sentences for the wiki against the merged code found one fault that the merge
brought, fixed on the working branch. The document for PySD asked for the limit of
IR-DOC-5 at its end, after the pass that the branch added for the truth values of PySD,
which calls itself for each level of an equation. A sum of 330 terms and more ended
`to_pysd()` in `RecursionError`, where the code before the merge raised a `ModelError`,
and so did the longest sum of a document for a caller 250 frames deep. The limit is
asked first now, and a deep caller gets the `ModelError` that `to_xmile()` gives it. The
calls that write, check, run and draw a model were then tried with nine shapes of an
equation, up to 1,500 terms and 190 levels, from the top of a script and from 300 frames
deeper: each raises an error of moniac's or none.

CI then failed in one of its 14 jobs, on macOS under Python 3.13: the time test of B10
read a file four times as long in 7.7 times the time, where it allows 7. The fix of B10
had left a scan inside a scan whose step is small. For every variable the reader went
through all the ranges that have its elements, so 24,000 ranges of one element with a
variable each took 6.5 s; they take 0.9 s. Looking for the same fault, the coordinator
found it in `from_ir`, which copied the dimensions of the model for each dimension that
it added: 32,000 dimensions took 1.8 s and take 0.06 s. Both are fixed on the working
branch, with a test that compares a size with four times that size, since the scan hid
behind the rest of the work at twice the size. The reader before and after the fix read
24,000 random files in which several ranges have the same elements, with and without
`strict=True`: the dimensions of every variable, the entries of the report, the numbers
of a run, the saved text and every error are the same. Thirteen shapes of a model with
thousands of ranges, dimensions and variables then took time in proportion to their
number, to read from Vensim, XMILE, SD-Markdown and the IR, and five of them to compile
and to run as well.

Reading more shapes then found the fault a third time, where a key names one element of
a constant (`capacity[provinces]`). The check of a thought experiment and the
preparation of a run asked the model for its dimensions for each such key, and the model
gives a copy each time. With 16,000 constants that each have a dimension of their own,
32,000 keys took 2 s to check when the document was read and 2 s in each run; they take
0.06 s and 0.2 s. A document with an experiment for each of 16,000 constants takes 3.9 s
to read, a little more than twice the time of one with 8,000. The fix has a test of its
own, and what an experiment, a run and a game give for right and wrong keys is the same
as before. Nine shapes of a front matter that repeats one thing up to 8,000 times are
read in time in proportion to their length: the constants of an experiment and of its
baseline, the variables it watches, the experiments, the labels, the references, the
domains, the data of a run and the variables that a game observes.

One cost of this kind is left for later work, because no file reaches it. A variable
built with the Python API without `dims=` lists every dimension and every lookup of the
model to get the dimensions of its equation, so 4,000 such variables take 0.7 s with
one dimension and 7 s when each has a dimension of its own. The task overview names it
among the small follow-ups.

What version 0.2.0 read and is an error now: a Vensim file that makes more than 20,000
parts of one variable, or that writes out more than 50,000 names, numbers, signs and
calls for single elements. A function that gets a text in quotes stopped the first run
there and stops the import now.

The fixes chose these numbers, which the maintainer has not confirmed: 20,000 parts of a
variable (`MAX_PARTS`) and 50,000 written out (`MAX_WRITTEN`), where the limits before
were 100,000 and 2,000,000; lists of numbers keep those two (`MAX_LISTED`,
`MAX_NUMBERS`). The others are six words in the name of a function
(`MAX_FUNCTION_WORDS`) and three entries of the report in the message of `strict=True`.

Left as it is, for later work:

- A model in SD-Markdown may hold a sum of about 320 terms, where JSON, XMILE and the
  document for PySD take 250; JSON takes 100 levels and XMILE 80. One limit for every
  form would be simpler to state. `to_pysd()` refuses a sum of more than 250 terms with
  the words of the limit of JSON.
- `INTEGER` of an infinity comes back from XMILE as NaN, and PySD stops with
  `ZeroDivisionError` where moniac has an infinity.
- The time that PySD 3.15 takes to read a document more than doubles with each `SMOOTH`,
  `SMOOTH3`, `DELAY1` or `DELAY3` inside another one: twelve levels take 5.5 s and
  0.4 GB, and fifteen more than 2 GB. The guide says so. `to_pysd()` could give each
  such call a variable of its own, as it does for `VMIN` and `VMAX`.
- `m.save()` writes SD-Markdown for every suffix but `.json`, so `m.save("m.xmile")`
  is a Markdown file with that name. XMILE comes from `m.to_xmile()`.
