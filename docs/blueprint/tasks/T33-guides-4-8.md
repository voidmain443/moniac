# T33 · Practice guides 4–8

Phase 3 · depends on: T01, T11, T32 (and T10 through T11) · size: L

## Goal

Complete the practice guides that follow the textbook (곽상만·유재국, 『시스템 다이내믹스
모델링과 시뮬레이션: Vensim의 활용』 제2판, 북코리아, 2026), in English and Korean.
Follow the topics and their order only; write all text, models and figures independently.

| Notebook | Topic | Chapters |
|---|---|---|
| `04_llm_modelling` | Drafting and checking a model with an LLM | 15 |
| `05_modules_integration` | Modules, macros and combining models | 9.13–9.14, 8.2 |
| `06_subscripts_seasonality` | Subscripts and seasonal factors | 10.4–10.5 |
| `07_sensitivity_backcasting` | Global sensitivity analysis and backcasting | 12 |
| `08_databases_validation` | Data sources, calibration and validation | 13–14 |

## What exists

Guides 1–3 in `examples/{en,ko}/` show the format: about an hour each, short Markdown
cells between code cells, at least one thought experiment, figures with labels in the
reader's language, and questions at the end. `tests/test_notebooks.py` runs every
notebook when `MONIAC_NOTEBOOK_TESTS=1` and requires the same file names in both folders.

## Rules

- Write the guides in `scripts/make_notebooks.py`, which defines every cell once with its
  English and Korean text and writes both notebooks; do not edit the `.ipynb` files by hand.
- The notebooks are saved with their outputs. Cells that show sliders or games get
  `tags=["widget"]` and keep no output, because widgets need a live kernel; follow such a
  cell with a static result (for example `ex.experiment(...).figure`) so readers on GitHub
  see the outcome.
- Guide 4 must run without an API key: ship a recorded reply (a model text file in
  `examples/data/`) and use it when no credentials are found, with a note on how to run
  it live.
- Data comes from snapshots in `examples/data/` with attribution, not from live calls.
- Every number quoted in a Markdown cell is checked against the executed output.
- Update the tables in `docs/{en,ko}/guides.md`.

## Acceptance criteria

All ten notebooks run in CI without errors or warnings; the Korean notebooks pass the
Korean style rules in `README.md` (this folder).
