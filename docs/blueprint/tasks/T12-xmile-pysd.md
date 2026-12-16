# T12 · XMILE import and export, better Vensim import, PySD bridge

Phase 2 · depends on: T14 · size: M

## Goal

Bring existing models into moniac, and exchange models with other tools through XMILE 1.0
(OASIS), the open interchange standard. Vensim `.mdl` stays an import path: moniac reads
it so learners can move textbook and paper models over, but does not write it or follow
Vensim's behaviour (decision 7 in `docs/blueprint/design-1.0.ko.md`).

## What exists

`src/moniac/io/vensim.py` reads `.mdl` files into a `Model`, without subscripts, macros or
data equations; `mn.load("x.mdl")` and `mn.read_vensim()` call it.
`src/moniac/dsl/writer.py` writes SD-Markdown. There is no XMILE support.

## Scope

1. `mn.read_xmile(path)` for `.xmile` and `.stmx`, producing IR (T14): stocks, flows
   (uniflow and biflow), auxiliaries, graphical functions, units, sim specs, the built-in
   functions moniac has (mapped to moniac names), arrays if T10 is merged and modules if
   T11 is merged. Unknown functions raise an error that names them.
2. `m.to_xmile(path)`: a valid XMILE 1.0 document. No diagram layout is needed; a simple
   layout, if you add one, must be deterministic.
3. Import report: both readers record what they skipped or changed, with line numbers or
   XML paths, in `model.meta["import"]`; `strict=True` turns any skip into an error.
4. Vensim reader: move it onto the IR, and fix what T13's conformance report shows it gets
   wrong for constructs it claims to support. Subscripts and macros in `.mdl` belong to T10
   and T11.
5. PySD bridge in a new extra `interop = ["pysd>=3.15"]`: `m.to_pysd()` (through XMILE)
   and a comparison test for three library models. Also evaluate whether PySD's translator
   could read the `.mdl` constructs moniac's reader lacks (licence, API stability, speed)
   and report; do not adopt it in this task.
6. Docs in both languages: extend the how-to page on moving a Vensim model (T06) to Stella
   and XMILE.

## Acceptance criteria

- Every library model round-trips through XMILE with identical results within 1e-9,
  except documented features XMILE lacks.
- In T13's conformance report, every XMILE test model whose constructs moniac supports is
  imported and matches.
- Test files are written for this project; do not vendor third-party models whose licence
  is unclear.
- PySD comparisons match within 1e-6 relative (skipped when PySD is absent).
