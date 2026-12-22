# T18 · More built-in functions

Phase 2 · depends on: T13, T10 (for array functions) · size: L

## Goal

Complete the set of functions that SD courses and research models need, chosen by that
need and not to match another tool. Python names are the default (`mn.delay_conveyor`);
the names used in Vensim and older models are accepted as aliases in SD-Markdown and by
the importers. The list is section 6.1 of `docs/blueprint/design-1.0.ko.md`.

## What exists

53 built-ins in `src/moniac/core/functions.py`; stateful ones expand into hidden stocks in
the compiler, one expander per function after T04. T13 gives every function group a test
module, T51 holds the definitions, and T10 added `SUM`, `PROD`, `VMIN`, `VMAX` and
`ELMCOUNT` (rules FN-DIM-1 to FN-DIM-4). T12 added the XMILE reader and writer, whose
function tables are `src/moniac/io/xmile_functions.py`.

Since the security review, every value is an IEEE double and a truth value is 1 or 0
(SEM-VAL-1, SEM-VAL-3), in the scalar code generator and in the one for dimensions
(`_DimCodeGen`), and a division by zero follows the specification instead of stopping the
run. `tests/spec/test_spec_semantics.py` holds the cases; a new function joins them.

## Scope

| Group | Add |
|---|---|
| Delays and queues | `delay_conveyor` (transit time, optional capacity), `queue_fifo` |
| Initial values | `active_initial` (one value during initialisation, another during the run) |
| Lookups | `lookup_forward`, `lookup_backward`, `lookup_invert`, `lookup_area` |
| Allocation | `allocate_by_priority` (supply split across requesters by priority) |
| Random | Poisson, exponential, gamma, beta, triangular, binomial, Weibull, drawing from the run's streams (`RunContext.draw`) with the same seed rules as `random_normal` |
| Arrays | `vector_select`, `vector_sort_order`, `vector_rank` |
| Data | `get_data_at_time` (a data variable's value at a given time) |

For every function: its definition (equations and edge cases) in the specification (T51),
a test in T13's layout, the alias names (`DELAY CONVEYOR`, `DELAY_CONVEYOR`), the mapping
in the Vensim and XMILE readers, and docs in both languages. Where published definitions
differ between tools (for example the priority curve of allocation), write down moniac's
choice and the reason in the specification and test against it.

## Acceptance criteria

- Every new function passes its test at two time steps and in an ensemble.
- Adaptive integrators reject functions that need a fixed step, with a clear message, as
  they do for `DELAY_FIXED` today.
- Models that do not use the new functions are not slower by more than 10%.
- A function that keeps a buffer (a conveyor, a queue) takes its size from the model. A
  size past a limit that the specification names (a transit time of 10 ** 12 steps) is
  an error with the function's name before the buffer exists.
- A random function with a parameter outside its range (a negative rate) gives the value
  that its rule in the specification names, in one run and in an ensemble, and never an
  error of NumPy.

## State after the merge of 22 December 2026

All of the scope is merged: 19 functions, each with its rule in
`docs/en/spec/functions.md`, a test in `tests/functions/`, the name with blanks that
Vensim writes, a Python function and documentation in both languages.

- `DELAY_CONVEYOR` and `QUEUE_FIFO` give their outflow, as every delay of the library
  does, and lose nothing (FN-CONVEYOR-1 to 4, FN-QUEUE-1, FN-CONSERVE-1). They are not
  Vensim's functions of the same names, which belong to its conveyor and queue variables
  and take other arguments; `docs/en/spec/differences.md` says so. A conveyor of more than
  10 ** 7 steps, or of no finite length, is an error before the belt exists
  (`CONVEYOR_LIMIT`).
- The new random functions give NaN for a parameter outside its range and clip a draw to
  the bounds, where Vensim draws from the truncated distribution (FN-RAND-5 to 7; the
  open questions list the alternative).
- `VECTOR_SORT_ORDER` counts positions from 0 and `VECTOR_RANK` counts ranks from 1.
  `VECTOR_SELECT` takes its action as a number from 0 to 4 written in the call, and
  `ALLOCATE_BY_PRIORITY` uses a rectangular priority curve (FN-DIM-5 and 6, FN-ALLOC-1
  and 2).
- The lookup functions and `GET_DATA_AT_TIME` take the name of a lookup or of a data
  variable where they read one, and anything else there is an error (FN-CALL-5).
- The merge added three things: `LOOKUP_AREA` is 0 between equal bounds at infinity
  too, the reader of IR documents refuses a call site that is not a whole number from 1,
  and the Korean messages take `을(를)` and `이(가)` after a name.
- Models without the new functions run as fast as before (bathtub 1.0 ms, a model of
  10,000 elements 29 ms for 200 steps).

Not done:

- The new functions have no method forms (`x.delay_conveyor(...)`).
- The XMILE reader still skips `<conveyor>` and `<queue>` stocks.
- The vector functions and the allocation are checked against NumPy and calculations by
  hand, not against output of Vensim.
- `ALLOCATE_BY_PRIORITY` needs memory that grows with the square of the number of
  requesters (129 MB for 2,000), and `DELAY_CONVEYOR` in an ensemble whose runs have
  belts of different lengths is about 30 times slower than `DELAY_FIXED`.
- The Vensim reader reads Vensim's `DELAY CONVEYOR` and `QUEUE FIFO` as moniac's
  functions without a report entry. The rest of T10 changes that.
