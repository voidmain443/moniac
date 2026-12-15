# T12 · XMILE import and export, PySD bridge

Phase 1 · depends on: none · size: M

## Goal

Exchange models with Stella, Vensim and PySD through XMILE 1.0 (OASIS), so moniac users
can share work with the rest of the SD community.

## What exists

`src/moniac/io/vensim.py` reads `.mdl` files; `src/moniac/dsl/writer.py` writes SD-Markdown.
There is no XMILE support.

## Scope

1. `mn.read_xmile(path)` for `.xmile` and `.stmx`: stocks, flows (uniflow/biflow),
   auxiliaries, graphical functions, units, sim specs, and the built-in functions moniac
   has. Unknown functions raise an error that names them.
2. `m.to_xmile(path)`: write a valid XMILE 1.0 document (no diagram layout needed; if
   you add a simple layout, keep it deterministic).
3. PySD bridge in a new extra `interop = ["pysd>=3.15"]`: `m.to_pysd()` (through XMILE)
   and a test that compares moniac and PySD results for three library models.
4. Docs in both languages.

## Acceptance criteria

- Every library model round-trips (to XMILE and back) with identical results within
  1e-9, except documented features XMILE lacks.
- Test files are written for this project; do not vendor third-party models whose licence
  is unclear.
- PySD comparisons match within 1e-6 relative (skipped when PySD is absent).
