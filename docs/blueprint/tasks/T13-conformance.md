# T13 · Tests for every built-in function and a conformance suite

Phase 1 · depends on: none · blocks: T18 · size: M

## Goal

Make the numbers moniac produces checkable by anyone. Every built-in function gets a test
against a closed-form result or a hand calculation, and a conformance runner executes
public reference models and reports where moniac agrees and where it differs. This is the
test base for the specification (T51), for new functions (T18) and for other engines (T29).

## What exists

- `src/moniac/core/functions.py` registers 53 built-ins in `BUILTINS` (pure, time, random,
  stateful, special); `PUBLIC_FUNCTIONS` lists the public names.
- Function tests are spread over `tests/test_engine.py`, `tests/test_python_api.py` and
  others. Seven built-ins have no test: `FORECAST`, `NPV`, `PINK_NOISE`, `SAMPLE_IF_TRUE`,
  `ZIDZ`, `SMOOTH3I`, `DELAY1I`. A manual check against closed forms in December 2026 found
  no error in them, so this task is about locking behaviour in, not about known bugs.
- [SDXorg test-models](https://github.com/SDXorg/test-models) holds small models in Vensim
  (`.mdl`) and XMILE form, each with a canonical `output.csv`. Its README produces the
  canonical output with STELLA/iThink, so the files are one tool's results, not ground
  truth.

## Scope

1. `tests/functions/`: one module per function group. Check each function against a closed
   form or a hand calculation at two time steps (for example dt 1 and 0.25) and in an
   ensemble (array parameters), plus its edge cases: zero or negative delay time, the first
   and last step of a run, a change of input in the middle of a delay.
2. `scripts/conformance.py`: download test-models at a pinned commit into a cache (do not
   vendor it; check its licence before copying any file into this repository), import each
   model moniac can read, run it and compare with `output.csv` (relative tolerance 1e-6,
   wider documented tolerances where the reference uses another integration step).
3. A generated report `docs/{en,ko}/conformance.md`: one row per model with passed,
   differs (largest error and the variable) or not supported (the construct), and a
   summary count. Add it to `nav` under Reference.
4. Classify every difference in the report: a moniac bug (fix it, or open an issue and
   link it), a semantic choice (list it as a candidate rule for T51), or a difference
   between tools (say which tool does what, only where you checked).
5. CI: unit tests on every push; the conformance runner weekly and by hand, failing when a
   model that passed before fails now.

## Acceptance criteria

- A test enumerates `PUBLIC_FUNCTIONS` and fails if a name has no test in
  `tests/functions/`.
- The report lists every model of the pinned commit, and the runner exits non-zero on a
  regression.
- No downloaded file is committed.
