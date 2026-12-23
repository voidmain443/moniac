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

## State after the task on non-negative stocks, modules and macros

Done on 23 December 2026, on the branch `p2-xmile-stocks-modules`.

- **Non-negative stocks** (XMILE 2.6, 4.2, 4.8.4). The reader writes the limit into the
  outflows, in the order in which the stock lists them: `MIN(equation, stock / DT - earlier
  outflows)`, with a `changed` entry for each outflow. The `MAX` of section 4.8.4 is read
  as `MIN`, which the reference outputs confirm. Inflows are not counted (Stella counts
  them); an inflow that can be negative is not limited, with a `skipped` entry. A flow out
  of two non-negative stocks is limited by both, a uniflow is `MAX(MIN(...), 0)`, an
  outflow with other dimensions leaves every outflow of its stock unlimited (`skipped`),
  and Euler, RK2 and RK4 apply the limit at every stage; the adaptive methods refuse a
  model with `DT`, and a file that names one gets the entry `non_negative_method`.
  `read_xmile` and `mn.load` have no argument to turn the limit off. The limits are
  counted against `arrays.MAX_WRITTEN`.
- **Modules** (3.7.4, 4.7). A `<module>` and the named `<model>` of the same file become a
  module of moniac in the place of the `<module>`; `<connect>`, `access` and qualified
  names are read. `resource=` is never opened. In a file with modules no name has two
  underscores in a row.
- **Macros** (3.6.1, 4.8). A `<macro>` becomes a macro of moniac under the limits of the
  Vensim reader, which now live in `moniac.io.macros` with the order of the calls and the
  check. Option filters, a namespace, own settings, several definitions of a name,
  recursion, graphical functions, arrays and modules in a macro, and calls that need a
  default value are left out with entries.
- **Writer.** `to_xmile()` writes a `<model>` for each module, with a `<module>` and
  `<connect>`s, and `<macro>`s; `moniac:name`, `moniac:inputs` and `moniac:outputs` keep
  what XMILE has no place for. Every library model and catalog structure round-trips.
  The document for PySD refuses modules and macros: PySD 3.15 flattens the models of a
  file into one namespace, ignores `<module>` and `<connect>` and reads no `<macro>`.
  Tried with PySD 3.15: modules joined only by `<connect>` ran with the inputs' own
  equations (0 where moniac computes 3 and 6), a qualified name was a parse error of
  PySD, and a macro call a `NotImplementedError`. No name of a module or macro reaches
  PySD, so none becomes Python text.
- **Conformance.** 187 passed, 17 differ, 71 not supported (181, 15 and 79 before). The
  three hares-and-lynxes models with modules and the three teacups pass; the two
  `non_negative_all` models differ, because their reference output comes from PySD, which
  clips the stock where XMILE limits the outflows. The two `non_negative_stocks` models
  have an inflow that can be negative into a non-negative stock, which `strict=True`
  refuses; read without it they differ from their reference, which comes from PySD as
  well. The two `non_negative_flows` files are not well-formed XML. The eight XMILE files
  of the macro tests call `EXPRESSION MACRO(...)` or `SECOND MACRO(...)` and define no
  `<macro>`: the conversion from Vensim left the macros out, and the `.mdl` versions pass.
- **Found on the way.** The `<behavior>` of a model was looked up among all its children for
  every stock and flow, which made the old layout of Stella files quadratic; it is looked
  up once now.
- **After the review of the branch.** `to_xmile()` wrote a name that XMILE has itself
  (`pi`, `starttime`, `dt_`) into the model of a module or a macro, and a macro whose name
  is a function's for XMILE (`MIN_`, `ABS_`); both read back, strict and without an entry,
  as other numbers. The writer now checks each `<model>` and `<macro>` with its own names
  and equations, and refuses such macros, also `THEN` and `MOD`. An input that is the time
  or `PI` gets no `<connect>`. In the reader, a uniflow that a `<connect>` feeds is
  `MAX(input, 0)`; a non-negative stock that an outflow of a stock that can start below
  zero fills gets the `skipped` entry `non_negative_inflow` (the formula of 4.8.4 makes
  that outflow negative); a second `<model>` without a name and a `<non_negative>` whose
  text is neither `true` nor `false` get `skipped` entries.
- **After the review of hostile files.** The review found no way to run code or to open
  a file and no wrong number. The limit of a non-negative stock is counted against
  `arrays.MAX_WRITTEN` once for each equation of an outflow, which is an `<element>` or a
  number of a list, where it was counted once for each outflow: one stock with 50
  outflows of 100 elements, 241 KB, first ran in 5.8 s with 1.2 GB and is refused now. A
  name keeps at most 400 characters in the XML path of a place and in an entry of the
  report, for both readers; a module named with 100,000 characters and 1,000 connects,
  226 KB, was saved as 201 MB of JSON. A `<connect>` looks up the flows of its target
  once. `to_xmile()` refuses two macros whose names differ only in case, blanks or
  underscores, which a reader left out with their caller. In the reader as it was before
  the task, text of many digits that is no number is refused in one pass, and an arrayed
  auxiliary of numbers that a stock names as a flow is read as a flow, where the read
  ended in a `TypeError`. The small follow-ups of the [overview](README.md) list what was
  left: megabytes that take seconds, and a non-negative stock that starts below zero.
