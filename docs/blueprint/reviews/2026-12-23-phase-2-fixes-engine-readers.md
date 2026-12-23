# Fixes of the review of phase 2: readers, units and messages of the engine

The findings are those of [the review](2026-12-23-phase-2-review.md). This part answers A03,
A05 to A09, A20, A22 and four notes of area A, and two notes of area B. Unless another file
is named, the tests are in the last block of `tests/test_hardening.py`.

| Finding | What happens now | Tests |
|---|---|---|
| A03, A07 | `mn.parse` and `mn.cld` read a line in time in proportion to its length. No rule changes: what is read is the same. The expressions no longer give back what they matched, a trailing `[unit]` of a setting is found from the end of the line, and a link is split by two small functions | `test_a_line_is_read_in_time_in_proportion_to_its_length`, `test_lines_with_odd_blanks_read_as_before`, `test_the_places_of_many_names_are_found_in_one_pass` |
| A05 | No public call ends in `RecursionError`. Each works, or raises the `EquationError` of a run ("split it into several variables"); from a caller that is deep itself it may be the error that says so. `loops()`, `links()` and the causal loop diagram work wherever the model runs. `mn.diff`, which the review did not name, had the same fault under Python 3.11 | `test_a_long_sum_ends_no_call_in_a_recursion_error`, `test_loops_are_found_where_a_model_with_a_long_sum_runs`, `test_the_search_for_links_leaves_the_trees_of_a_model_as_they_are` |
| A06 | A unit with a power that is no finite number, or in more than 100 pairs of parentheses, is a base unit of its own (UNIT-3, extended). An equation with such a power has an unknown unit | `test_a_power_that_is_no_finite_number_ends_no_unit_check` |
| A08 | The factors of a unit are added up in one table, and `^` is matched once | `test_a_unit_of_many_factors_is_read_once_through`, `test_a_unit_means_what_the_product_of_its_factors_means` |
| A09 | A period below one time step is a `ModelError` when the game is made. A round lasts the whole number of steps nearest to the period, and at least one. A game that would keep more than 100,000,000 values up to its horizon is refused when it is made (LANG-FM-4, extended; SEM-RUN-5) | `test_every_round_of_a_game_moves_the_time`, `test_a_game_keeps_at_most_what_a_run_saves` |
| A20 | NaN in a point, a data value or a list of values is a `ModelError` that names the element, from the Python API, from an IR document and inside a macro (LANG-LEX-7 and IR-DOC-4, extended). A save period of NaN is refused as the other settings are, and infinity in one part of a constant reads back | `test_nan_in_what_a_model_file_holds_is_refused_when_the_model_is_built`, `test_every_number_that_the_writer_writes_reads_back` |
| A22 | Every word of the model in an issue of `check()` passes `shown_text`, and so do the errors that are made without `msg()`. The long values of one message share 400 characters | `test_no_message_and_no_issue_holds_a_long_name_whole`, `test_issues_that_look_alike_when_shortened_are_all_reported` |
| Note: line ends of `str.splitlines` | The places in an equation are counted in the lines that Python's parser counts. Of the eight characters only the form feed hid anything; the test keeps all eight | `test_a_character_that_only_python_strings_break_at_hides_nothing`, `test_a_line_break_in_an_equation_leaves_the_places_right` |
| Note: `SUM(3)` | The error names the variable | `test_a_function_over_a_dimension_names_its_variable_in_a_model_without_any` |
| Note: cost at the limit of LANG-MOD-8 | Stated beside the other costs in the guide "Import a Vensim model", in both languages | |
| Note: `start: 12:30:45` | Unchanged, as decided | |
| Area B, note 6: depth of an IR document | An equation of a document has at most 100 levels and 250 terms on the way to one value (IR-DOC-5, new). `from_ir` refuses a deeper one, and `save("model.json")` does not write one | `test_a_document_that_is_read_is_no_deeper_than_the_rest_takes`, `test_a_model_too_deep_for_a_document_is_not_saved_as_one` |
| Area B, note 8: text on the line of `@sim` | A method or a time unit that would read back as something else is refused by `to_text()`, `to_markdown()` and `save()` (LANG-LIMIT-1, extended). A model may still be built with a method that moniac does not know, as in 0.2.0 | `test_the_text_of_a_setting_is_written_as_itself_or_not_at_all` |

## What was compared

The code before the fixes (`cf62392`) and after them ran on the same inputs, and everything
they returned was compared: the model as JSON with the line of every element, or the type,
the line and the text of the error.

- 8,278 texts of the library, the documents, the patterns and the tests, through `mn.parse`
  and `mn.cld`: no difference.
- 24,000 random lines through `mn.parse` and 12,000 through `mn.cld`: no difference.
- 12,000 random equations through `parse_expr`: 17 differ, and each of the 17 holds one of
  the eight characters of the note. `x[a <form feed>.WITH LOOKUP(...)]` passed and is refused.
- The 13 library models with the other model files of the repository, and 271 unit texts of
  the probes: `check()`, `units`, `params`, `links()`, `loops()`, `explain()`, the written
  text and the JSON have no difference.

## What was measured

On an Apple laptop, Python 3.12. The probes of the review ran under their own guard.

| Input | Before | After |
|---|---|---|
| `mn.parse`, a setting with 600 blanks | 0.16 s, the cube (5.5 s at 2,000) | under 0.001 s, also at 200,000 |
| `mn.parse`, a definition with 6,000 blanks | 0.41 s, the square | under 0.001 s, also at 200,000 |
| `mn.cld`, 200 blanks | 0.35 s, the fourth power | under 0.001 s, also at 200,000 |
| `check()`, a unit of 1,000 factors | 0.22 s (4.4 s at 4,000) | 0.011 s at 4,000 |
| `to_markdown()`, the same unit | 0.46 s (9.5 s at 4,000) | 0.004 s at 4,000 |
| 23 forms of a long sum, 200 to 1,500 terms, every call, from 0 and 300 frames deep | 191 pairs of form and call with an error of Python's | none, under Python 3.11, 3.12 and 3.14 |
| The longest issue of `check()` | 20,048 characters | 167 |

The probes `p49` and `p50` find no shape of a line above the first power.

## What bounds a game

The simulator keeps every step, so a game grows with the steps up to its horizon. That
number times the variables is at most what a run saves, and it is checked when the game is
made and in `Simulator.run_to_end()`. The log has one row for each round, and a round is at
least one step. `Simulator.step(n)` and `advance()` stop at the stop time and keep what the
caller asks for. The widget takes a game that is already made, and the studio plays none, so
both meet the error where the game is made.
