# T20 · Business-cycle and growth models

Phase 2 · depends on: none · size: M

## Goal

Add five classic macro-dynamics models to the library, each with a thought experiment and a
test that reproduces a published or closed-form result.

| id | Model | Source |
|---|---|---|
| `samuelson_accelerator` | Multiplier-accelerator | Samuelson (1939), *Review of Economics and Statistics* 21(2), 75–78, doi:10.2307/1927758 |
| `kaldor_cycle` | Nonlinear trade cycle | Kaldor (1940), *Economic Journal* 50(197), 78–92, doi:10.2307/2225740 |
| `phillips_stabilisation` | Proportional, integral and derivative stabilisation policy | Phillips (1954), *Economic Journal* 64(254), 290–323, doi:10.2307/2226835 |
| `harrod_domar` | Warranted and natural growth | Harrod (1939), doi:10.2307/2225181; Domar (1946), doi:10.2307/1905364 |
| `long_wave` | Capital self-ordering and the long wave | Sterman (1985), *JEBO* 6(1), 17–53, doi:10.1016/0167-2681(85)90023-X |

## What exists

Eleven library models in `src/moniac/library/models/`; `goodwin_cycle.md` and
`solow_growth.md` show the expected depth of the prose and front matter, and
`tests/test_library.py` shows replication tests.

## Notes on each model

- Samuelson is a difference equation. Formulate it with stocks and `method: euler`,
  `dt: 1` so the simulation reproduces the difference equation exactly; test the four
  regions of the (multiplier, accelerator) plane (monotone, damped oscillation, explosive
  oscillation, explosive) against the characteristic roots.
- Kaldor: choose a published parameter set with a limit cycle; test that two different
  starting points converge to the same cycle amplitude.
- Phillips (1954): a demand shock with P, PI and PID policies. Test the qualitative
  results of the paper: P leaves a permanent output gap, adding I removes it, adding D
  damps the oscillation that I creates. This model is the flagship example; give it a
  thorough description in both languages and link it from `README.md`.
- Harrod-Domar: test that output grows at s/v when the economy starts on the warranted
  path, and that a small deviation grows (knife edge).
- Long wave: reproduce the order of magnitude of the period in the base run of the paper
  (several decades); state the exact number you find and the paper's number in the test.

## Acceptance criteria

The rules in `README.md` (this folder), item 4 in particular. Check every number in a test
against the paper or a derivation; write the derivation in the model's prose when it is short.
