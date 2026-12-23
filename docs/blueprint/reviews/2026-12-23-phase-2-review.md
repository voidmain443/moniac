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

## Areas A and B

Their reports were not finished when this file was first written. Their findings are
added here when they are.
