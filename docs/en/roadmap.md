# Roadmap

moniac is in alpha. It aims to become the standard Python library for people who learn,
teach and research system dynamics, with economics as its flagship field. Models from
Vensim and Stella can be imported, but moniac's own specification defines what a model
means, and a public conformance suite checks it.

The dates below are targets and move with the number of contributors. The development
blueprint and the 1.0 design, in Korean, are in `docs/blueprint/` in the repository, and
`docs/blueprint/tasks/` holds one self-contained specification per work item, in English.

| Phase | Version and target | Contents | Done when |
|---|---|---|---|
| 0 | 0.1.0, released December 2026 | Public repository, CI, PyPI release, this site | Done |
| 1 | 0.2, early 2027 | A public model representation (IR) with `m.explain()`, tests for every built-in function and a conformance suite, polars and xarray output, `rng` arguments, method forms such as `demand.smooth(4)`, a first specification, a bilingual glossary | Every function has a test; Python → IR → SD-Markdown → IR gives the same model |
| 2 | 0.3, mid 2027 | Named dimensions (subscripts), modules and macros, a catalog of standard structures, more built-in functions, XMILE import and export, practice notebooks that run in the browser | Textbook chapters 8–10 are covered; the beer game is built from four modules |
| 3 | 0.4, late 2027 | Loop dominance, a validation report and behaviour modes, system archetypes, extension packages, an experimental JAX engine, an open course, teaching models from several fields, more economic models and data sources | An external package can register models; four course units are online |
| 4 | 1.0, end of 2027 | Stable API, specification 1.0, conda-forge, pyOpenSci review, a JOSS paper | A backward-compatibility policy and specification 1.0 are published |

Multiplayer games, oTree export, more LLM features and practice guides 4–8 follow on a
separate track after phase 2.

## Models planned

| Field | Model | Source |
|---|---|---|
| Business cycles | Multiplier-accelerator | Samuelson (1939) |
| Business cycles | Nonlinear trade cycle | Kaldor (1940) |
| Stabilisation policy | Proportional, integral and derivative policy | Phillips (1954) |
| Growth | Harrod-Domar | Harrod (1939), Domar (1946) |
| Long waves | Capital-sector long wave | Sterman (1985) |
| Money and finance | Monetary Minsky model | Keen (2013) |
| Stock-flow consistent | PC and BMW models | Godley and Lavoie (2007) |
| Firms | Increasing returns and growing too fast | Sterman et al. (2007) |
| Asset markets | Heterogeneous beliefs and chaos | Brock and Hommes (1998) |
| Asset markets | Bulls, bears and market sheep | Day and Huang (1990) |
| Climate and economy | Reduced DICE | Nordhaus (2017) |
| Limits to growth | Reduced World3 | Meadows et al. (1972), Herrington (2021) |
| Korea | Low fertility, population structure and the national pension | Statistics Korea and National Pension Service projections |
| Korea | Household debt and house prices | Bank of Korea ECOS, Korea Real Estate Board |

Phillips (1954) will be the flagship example: the same Bill Phillips built the MONIAC that
gives this package its name, and the paper explains stabilisation policy as feedback.

## Teaching models planned

Classic models that system dynamics courses use across fields.

| Field | Model | Source |
|---|---|---|
| Epidemiology | SIR epidemic | Kermack and McKendrick (1927) |
| Ecology | Predator and prey | Lotka (1925), Volterra (1926) |
| Resources | Fishery and the commons | Gordon (1954), Schaefer (1954), Moxnes (1998) |
| Management | Project rework cycle | Cooper (1980), Lyneis and Ford (2007) |
| Management | Market growth | Forrester (1968) |

## How to help

- Replicate a paper: one model file plus a test that reproduces a published figure or a
  closed-form result. `CONTRIBUTING.md` in the repository explains the format.
- Review or translate text between Korean and English.
- Write exercises for the practice guides and the course.
- Compare moniac's results with another tool or a hand calculation and report any
  difference.
- Report a model run whose result you cannot explain. These reports often find real bugs.
