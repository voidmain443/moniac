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
