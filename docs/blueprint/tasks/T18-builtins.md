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
module, T51 holds the definitions, and T10 adds `SUM`, `PROD`, `VMIN`, `VMAX` and
`ELMCOUNT`.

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
