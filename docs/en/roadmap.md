# Roadmap

moniac is in alpha. The dates below are targets and move with the number of contributors.
The full development blueprint, in Korean, is `docs/blueprint/blueprint.ko.md` in the
repository, and `docs/blueprint/tasks/` holds one self-contained specification per work item.

| Phase | Version and target | Contents | Done when |
|---|---|---|---|
| 0 | 0.1.0, January 2027 | Name, licence and home decided; public repository; CI; PyPI release; this site | `pip install moniac` works and practice guides 1–3 run |
| 1 | 0.2, early 2027 | Subscripts (arrays), modules and macros, XMILE import and export, a PySD bridge | Textbook chapters 8–10 are covered |
| 2 | 0.3, mid 2027 | About ten more economic models, more data sources, loop dominance analysis, SALib and EMA Workbench adapters | Each new model has a replication test |
| 3 | 0.4, late 2027 | Multiplayer games, oTree export, estimating decision rules, more LLM features, practice guides 4–8 | A semester of teaching material |
| 4 | 1.0, end of 2027 | Stable API, benchmarks, type checking, a JOSS paper | A backward-compatibility policy is published |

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

## How to help

- Replicate a paper: one model file plus a test that reproduces a published figure or a
  closed-form result. `CONTRIBUTING.md` in the repository explains the format.
- Review or translate text between Korean and English.
- Write exercises for the practice guides.
- Report a model run whose result you cannot explain. These reports often find real bugs.
