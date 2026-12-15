# Task specifications

Each file here is one unit of work for one Orca worker, in its own worktree and branch
(`task/T10-subscripts`, and so on). A spec is self-contained: it names the goal, what exists
today, the files to touch, the acceptance criteria and the commands that verify them. The
plan behind the tasks is `../blueprint.ko.md` (Korean), sections 14 and 15.

## Before dispatching

The maintainer decides these first, because several tasks write them into files:

1. Package name (`moniac` is the working name and is free on PyPI as of 2026-12-15).
2. Licence: MIT for code and models; CC BY 4.0 for `docs/` is proposed.
3. GitHub organisation and repository name; T03 then writes `[project.urls]` in
   `pyproject.toml`, `site_url` in `mkdocs.yml` and `mkdocs.ko.yml` and the absolute README
   links for PyPI, and the maintainer registers the PyPI trusted publisher.

## Dependency graph

```mermaid
flowchart LR
  T03[T03 release 0.1.0]
  T04[T04 package boundaries] --> T05[T05 split viz]
  T01[T01 docs site] --> T06[T06 how-to and explanation pages]
  T01 --> T33
  T02[T02 CI hardening]
  T10[T10 subscripts] --> T11[T11 modules and macros] --> T33[T33 guides 4-8]
  T10 --> T23
  T12[T12 XMILE and PySD]
  T20[T20 cycle and growth models]
  T21[T21 SFC models]
  T22[T22 finance models]
  T24[T24 data sources and cache] --> T23[T23 Korean models]
  T25[T25 loop dominance] --> T32[T32 LLM features and evals] --> T33
  T26[T26 SALib and EMA adapters]
  T27[T27 interactive charts]
  T30[T30 multiplayer games] --> T31[T31 oTree and behaviour estimation]
  T33 --> T40[T40 API 1.0]
  T31 --> T40
```

Release first: T03 needs only the maintainer's decisions and ends with 0.1.0 on PyPI.
Then the foundation wave, which touches different files: T01, T02 and T04 in parallel, T06
after T01 and T05 after T04 (T04 moves helpers that T05 splits). The feature wave can run in
parallel after that: T10, T12, T20, T21, T22, T24, T25, T26, T27, T30. T10 and T11 both
change the compiler, so T11 waits for T10. T23 waits for T24 (data) and, for age cohorts,
preferably T10. The analysis behind T03-T06 is `../architecture.ko.md` (Korean).

| Task | Title | Phase | Depends on | Size |
|---|---|---|---|---|
| [T01](T01-docs-site.md) | Documentation site: notebooks, API reference, structure | 0 | none | M |
| [T02](T02-ci-hardening.md) | CI hardening: coverage, minimum versions, links, templates | 0 | none | S |
| [T03](T03-release-0-1.md) | Release 0.1.0: addresses, the PyPI page and trusted publishing | 0 | repository decision | S |
| [T04](T04-package-boundaries.md) | Package boundaries: one facade per package, internal interfaces, types | 0 | none | M |
| [T05](T05-split-viz.md) | Split the diagram module and the studio script without changing their output | 0 | T04 | M |
| [T06](T06-howto-explanation.md) | How-to guides and explanation pages | 0 | T01 | M |
| [T10](T10-subscripts.md) | Subscripts (arrays) | 1 | none | L |
| [T11](T11-modules-macros.md) | Modules and macros | 1 | T10 | L |
| [T12](T12-xmile-pysd.md) | XMILE import and export, PySD bridge | 1 | none | M |
| [T20](T20-cycle-growth-models.md) | Business-cycle and growth models | 2 | none | M |
| [T21](T21-sfc-models.md) | Stock-flow consistent models and a transactions-matrix check | 2 | none | M |
| [T22](T22-finance-models.md) | Finance and investment models | 2 | none | M |
| [T23](T23-korea-models.md) | Korean population, pension and household-debt models | 2 | T24 (T10 preferred) | L |
| [T24](T24-data-sources.md) | More data sources and a local cache | 2 | none | M |
| [T25](T25-loop-dominance.md) | Loop dominance analysis (Loops that Matter) | 2 | none | M |
| [T26](T26-sensitivity-adapters.md) | SALib and EMA Workbench adapters | 2 | none | S |
| [T27](T27-interactive-charts.md) | Interactive charts, a standalone studio file and animated diagrams | 2 | none | M |
| [T30](T30-multiplayer-games.md) | Multiplayer games and session records | 3 | none | M |
| [T31](T31-otree-behaviour.md) | oTree export and decision-rule estimation | 3 | T30 | M |
| [T32](T32-llm-features.md) | LLM features and an evaluation suite | 3 | T25 | M |
| [T33](T33-guides-4-8.md) | Practice guides 4–8 | 3 | T01, T11, T32 | L |
| [T40](T40-api-1-0.md) | API stabilisation and the 1.0 release | 4 | all of phases 1–3 | M |

## Rules for every task

Setup and checks (Python 3.11 or newer, [uv](https://docs.astral.sh/uv/)):

```bash
uv run --extra dev --extra jupyter pytest           # all tests
uvx ruff check . && uvx ruff format --check .       # lint and format
MONIAC_NOTEBOOK_TESTS=1 uv run --extra dev --extra jupyter pytest tests/test_notebooks.py
MONIAC_NETWORK_TESTS=1 uv run --extra dev pytest -m network   # only if you touch data sources
uvx zensical build --strict -f mkdocs.yml && uvx zensical build --strict -f mkdocs.ko.yml
```

A task is done when:

1. All of the commands above that apply pass, and the new behaviour has tests.
2. Every user-facing text exists in English and Korean: messages in `src/moniac/i18n.py`,
   pages under `docs/en/` and `docs/ko/` with the same file names, notebooks under
   `examples/en/` and `examples/ko/` with the same file names.
3. Korean prose is in the plain written style (한다체) and uses the standard terms:
   저량, 유량, 보조변수, 상수, 강화 루프, 균형 루프, 인과지도, 저량-유량도, 사고실험.
   `README.ko.md` shows the house style.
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
