# Fixes of the review of phase 2: numbers and runs

Date: 23 December 2026 · base: `cf62392` · part of the
[review of phase 2 before 0.3](2026-12-23-phase-2-review.md)

This is the record of the findings A01, A02, A11 to A19 and A21, of the notes on the
engine, and of B11 and B15, which have the causes of A17 and A12. Tests without a file
name are in `tests/test_engine_numbers.py`.

## What happens now

| Id | What happens now | Rule | Tests |
|---|---|---|---|
| A01 | The value that a run gives a constant is the order of the `SMOOTHN` and `DELAYN` calls that name it, on every way to a run, and for each member of an ensemble. A wrong value is an error that names the constant and the function; the simulator's `set` refuses an order. `m.set` after a run counts too | FN-SMOOTH-2, SEM-RUN-2, SEM-RUN-3 | `test_the_value_that_a_run_gives_an_order_is_the_order`, `test_setting_an_order_after_a_run_changes_the_next_run`, `test_an_order_in_a_module_in_a_macro_and_with_dimensions`, `test_an_order_with_dimensions_has_one_value`, `test_the_members_of_an_ensemble_have_their_own_orders`, `test_an_ensemble_of_orders_under_an_adaptive_method`, `test_an_ensemble_of_orders_draws_as_one_ensemble`, `test_everything_that_runs_a_model_gives_the_order`, `test_a_thought_experiment_gives_the_order`, `test_an_equilibrium_has_the_stocks_of_the_order`, `test_an_order_that_a_run_may_not_give`, `test_an_order_cannot_change_while_a_simulation_is_under_way`, `test_the_slider_of_an_order_between_two_whole_numbers`, `test_the_studio_answers_the_slider_of_an_order`, `test_the_forms_of_a_model_that_are_kept_are_few` |
| A02 | `MIN` and `MAX` are NaN when an argument is NaN, in a single run too, and `RAMP` after its start when its slope or end is. `AND` and `OR` of one argument give 1 or 0 in an ensemble and with dimensions, where they gave the argument (found here) | FN-MATH-6 (new), FN-TIME-5, SEM-VAL-3 | `test_the_smallest_and_the_largest_of_values_with_a_nan`, `test_a_guard_shows_a_nan_and_vmin_and_vmax_do_too`, `test_a_ramp_with_a_nan`, `test_and_and_or_of_one_argument_are_1_or_0`, `test_the_two_paths_of_every_pure_and_time_function_agree` |
| A02, zeros | Of a zero and a minus zero, `MIN` and `VMIN` give the minus zero and `MAX` and `VMAX` the zero, in every form and on every processor. The bounds of draws, `VECTOR_SELECT`, `ALLOCATE_BY_PRIORITY`, belts, queues and `mn.clip` use the same functions | FN-MATH-6, SEM-DIM-2 | `test_of_a_zero_and_a_minus_zero`, `test_a_zero_and_a_minus_zero_under_a_division_with_dimensions_and_written_out`, `test_the_bounds_of_a_draw_and_vector_select_take_the_same_zero`, `test_clip_of_plain_numbers_takes_the_zero_of_minimum_and_maximum`, `test_the_two_paths_of_every_pure_and_time_function_agree` |
| `DELAY_FIXED` on a step | A time of a whole number of steps gives the stored value in the forms for arrays too. They added 0 times the next value: NaN next to an infinity, and a zero for a minus zero (found with the signs of zeros) | FN-FIXED-2 | `test_a_fixed_delay_of_whole_steps_gives_the_stored_value_in_every_form` |
| A11 | The equations of a macro's elements are expanded with the dimensions of the call | SEM-MACRO-2 | `test_noise_in_a_macro_called_with_fewer_dimensions`, `test_every_function_of_the_context_in_an_element_of_a_macro` |
| A12, B15 | A part is checked with the dimensions of the part, so random functions and `PINK_NOISE` work there | FN-DIM-4 | `test_a_random_function_in_one_part`, `test_a_random_function_in_a_part_of_an_ir_document_and_of_a_python_model`, `test_a_random_function_for_one_element_of_a_vensim_range` |
| A13 | The key of an element holds a path, `"m.c[a]"`; the simulator's `set` takes the key of an element | SEM-MOD-1 | `test_the_key_of_one_element_of_a_constant_in_a_module`, `test_a_simulator_takes_the_key_of_an_element` |
| A14 | The stateful functions of a model add at most 20,000 hidden elements | FN-STATE-2 | `tests/test_hardening.py`: `test_the_order_of_a_smooth_or_a_delay_stops_at_a_limit`, `test_a_model_at_the_limit_of_hidden_elements_compiles_in_seconds`; `tests/spec/test_spec_functions.py`: `test_the_hidden_elements_of_one_model_have_a_limit` |
| A15 | `DELAY_FIXED` gives NaN for a time of NaN, the input of the step before for minus infinity and `init` for infinity, in the three forms | FN-FIXED-2 | `test_a_fixed_delay_with_a_time_that_is_no_finite_number` |
| A16 | The rule says that the shortest delay is one step; the numbers are unchanged | FN-FIXED-2 | `test_a_fixed_delay_under_one_step_is_a_delay_of_one_step` |
| A17, B11 | A number written in a call reaches the function as a double | SEM-VAL-1 | `test_a_whole_number_in_a_call_is_a_double`, `test_the_whole_numbers_of_the_compiler_stay_whole`, `test_a_remainder_by_zero_stays_nan_through_the_files` |
| A18 | `RANDOM_UNIFORM` and `RANDOM_NORMAL` outside their domain give NaN for that run and element only | FN-RAND-8 (new) | `test_draws_outside_the_domain_are_nan_for_their_run_and_element_alone`, `test_draws_at_the_edge_of_the_domain` |
| A19 | What an adaptive method refuses is read from the equations, not from the generated text | SEM-INT-5 | `test_a_name_is_no_reason_to_refuse_an_adaptive_method`, `test_what_an_adaptive_method_refuses_wherever_it_stands` |
| A21 | The rules promise equal numbers for the methods of a fixed step and agreement within the tolerance for the adaptive ones | SEM-DIM-2, SEM-MOD-1, SEM-MACRO-1 | `test_adaptive_methods_agree_with_the_model_written_out_within_the_tolerance` |
| Note 1 | A sum or product in an ensemble may differ in its last digits | SEM-RUN-3 | `test_a_sum_in_an_ensemble_agrees_to_its_last_digits` |
| Note 2 | An infinite `τ` above 0 is the error; minus infinity is one step | FN-CONVEYOR-2 | `test_the_length_of_a_belt_with_an_infinite_time` |
| Note 3 | A belt with an `init` below 0 has room up to its capacity | FN-CONVEYOR-3 | `test_a_belt_without_capacity_that_starts_below_zero` |
| Note 4 | A `const` of a macro uses only numbers and other constants | LANG-MACRO-1, SEM-MACRO-2 | `test_a_constant_of_a_macro_uses_numbers_and_constants` |
| Note 5 | `_PINK_WHITE` is an unknown function to a model | FN-CALL-1 | `test_the_function_inside_pink_noise_is_none_of_a_model` |

## Where a constant is read before a run

The order of `SMOOTHN` and `DELAYN` (`core/stateful.py`) is the only place where the
compiler reads the value of a constant of the model. The others that were looked at:

- `core/lowering.py` copies values into the IR, and a run puts its own in their place.
- `core/passes.py` takes the action of `VECTOR_SELECT` only as a written number, and asks
  of a constant only whether it has a value.
- `core/dims.py` reads sizes and names of dimensions, no values.
- `core/compiler.py` writes a constant as a name, never as its value.
- `core/macros.py` writes the constants of a macro into its copies. They belong to the
  macro, and no run can name them.
- The compiled model was kept when `m.set` gave an order another number. It is made again.

## Ensembles with several orders

An order is a number of hidden stocks, so each has code of its own. The ensemble is
computed once for each different order, and each member is taken from the pass that has
its order. All members are computed in each pass, so the random functions draw what they
draw in any ensemble. Two or three orders cost milliseconds; 50 different orders took
0.6 s against 0.16 s for a loop of single runs, and 200 took 8.8 s against 1.6 s.

## What was compared

- Before and after, bit for bit: 1,219 runs. They are every library model and every
  structure of `moniac.patterns` with `euler`, `rk2`, `rk4` and `rk45` and as an ensemble,
  120 random models, 56 models with every random function, and every conformance model
  that reads. The differences are 13 random models that were refused before (A12), and
  one where `MAX` hid a NaN (A02).
- Every pure and time function on a grid of 13 special values, single against array: no
  difference now. Before, `MIN`, `MAX`, `RAMP`, and `AND` and `OR` of one argument
  differed. The path for arrays changed only for those two.
- `DELAY_FIXED` with a time of NaN gave 0, the first input, at the second step in an
  ensemble; it gives NaN there now, as at all later steps.
- 300 random models with dimensions and 150 with macros and modules against the same
  model written out, and 670 ensembles against single runs: no difference.
- What version 0.2.0 ran and is refused now: a value of an order that is no whole number
  or varies in time, `Simulator.set` of an order, a call of `_PINK_WHITE`, and more than
  20,000 hidden elements. Version 0.2.0 has no limit of hidden elements; the 100,000 was
  never released.

## Zeros of both signs

These were compared after the rest, against `e2257ff`, with the sign of a zero counted.

- 1,243 runs before and after: no number of the library or the patterns changes, nor one of
  the 120 random models and the 56 with random functions. Of the conformance models,
  `test_non_negative_all1.xmile` and `test_non_negative_all2.xmile` change in one zero: the
  flow `if_else`, `MAX(-time, 0)` at time 0, was a minus zero and is a zero. No value
  changes.
- Every pure and time function of up to four arguments on 13 special values (7 for four
  arguments), single against arrays: only `MIN` and `MAX` differed, and nothing does now.
  476 combinations of a function with state or a table and its inputs, as a single run, an
  ensemble and with a dimension: only `DELAY_FIXED` differed, and nothing does now.
- 600 random models against themselves written out: 589 are equal and 11 differ in the last
  digits, as SEM-DIM-2 allows for sums. Seed 73, which differed in a number, is equal.
- The tests, the grid and the 476 combinations also ran on x86 (Rosetta, NumPy 2.5.5).
- Cost: the extra work is done where a result is a zero. Before it, `MIN` of arrays asks
  whether two arguments can be zero and whether the result has one, 0.3 to 0.5 microseconds
  a call up to 1,000 members. A model of little else than `MIN` and `MAX` takes as long as
  before in a single run, about 20 % longer with 1,000 members and 7 to 18 % longer with
  50,000.

## What the limit of hidden elements costs

One call at the size given, compiled and run for two steps, peak of the process (it
starts at 86 to 90 MB):

| Hidden elements | `SMOOTHN` | `DELAYN` | `SMOOTHN` with a dimension of 4 |
|---|---|---|---|
| 20,000 | 0.8 s, 394 MB | 0.9 s, 400 MB | 1.7 s, 929 MB |
| 22,000 | | | 1.9 s, 1,022 MB |
| 25,000 | 1.0 s, 459 MB | | 2.1 s, 1,120 MB |
| 50,000 | 2.5 s, 815 MB | 2.2 s, 880 MB | 4.2 s, 2,200 MB |

With 40 elements in the dimension the peak at 20,000 is 987 MB. The memory is taken by
the `compile()` of Python on the generated source: about 13 KB for a stage without a
dimension and 40 KB for one with a dimension. The maintainer confirms the number later.
The largest numbers that models add today are 2 in the library, 1 in the patterns (each
structure alone) and 28 in the conformance models (`test_subscripted_delays.mdl`).

A stage would be cheaper if the generated source did not name each one: the stages of a
call could be one block of the state array, with one vector expression for all of their
rates. That changes the expanded IR, or adds a form of it for chains, and is left for
later work.
