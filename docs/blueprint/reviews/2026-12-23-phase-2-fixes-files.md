# Fixes of the review of phase 2: files in and out

Date: 23 December 2026 · base: `acefbf7` · review: [area B](2026-12-23-phase-2-review.md)

What happens now for each finding of area B, except B11 and B15, which belong to the
engine. The tests are in `tests/test_files_review.py`, those marked *bridge* in
`tests/test_pysd_bridge.py`, those marked *hardening* in `tests/test_hardening.py` and
those marked *conformance* in `tests/test_conformance.py`.

| Id | What happens now | Tests |
|---|---|---|
| B01 | A marked subscript belongs to the function that removes it, also where the left side has the same range and the equation is written element by element | `test_a_marked_subscript_is_the_dimension_that_its_function_removes`, `test_a_marked_subscript_keeps_its_dimension_in_a_part_of_two_dimensions` |
| B02 | A `{` that nothing closes is an error with its line in an equation, and ends with its field in a unit or a description (entry `comment_open`). A comment that hides equations is the entry `comment_long` | `test_a_brace_that_nothing_closes_drops_no_equation`, `test_a_brace_that_nothing_closes_in_an_equation_is_an_error_with_its_line`, `test_a_comment_that_closes_is_read_as_before`, `test_braces_are_matched_in_time_that_grows_with_the_file` |
| B03 | New limits, which count what the first run costs: 20,000 parts of a variable, 50,000 names, numbers, signs and calls written out, 100,000 and 2,000,000 numbers in lists | `test_parts_at_the_limit_are_read_and_run_in_time`, `test_the_terms_of_a_function_over_a_subrange_are_counted_for_the_first_run`, `test_the_order_of_a_delay_counts_for_each_part`, `test_lists_of_numbers_have_a_limit_of_their_own`; *hardening*: `test_the_limits_of_the_readers_are_the_numbers_of_the_guide` |
| B04 | `to_xmile()` refuses a variable that a reader would take for a built-in of XMILE that the document uses too, or for a time setting; names compare as section 3.2.2.2 says. `to_pysd()` refuses the names of PySD's time settings and runs the others | `test_a_variable_named_like_a_built_in_of_xmile_is_never_taken_for_it`, `test_the_same_variable_is_written_where_no_equation_uses_the_built_in`, `test_names_that_xmile_does_not_tell_apart_are_refused`; *bridge*: `test_a_variable_named_like_a_setting_of_pysd_is_refused`, `test_a_variable_named_like_a_built_in_of_xmile_runs_in_pysd` |
| B05 | `MEAN` and `SIZE` count the elements of the dimensions that they remove themselves | `test_a_mean_divides_by_the_elements_that_it_takes_itself` |
| B06 | A time setting in quotes is the setting; defined twice with two values it is the entry `control_twice` | `test_a_time_setting_in_quotes_is_the_setting`, `test_a_time_setting_defined_twice_is_in_the_report` |
| B07 | An `<element>` for a whole dimension beside one for an element of it, or two for one element, leave the variable out with the entry `array`; a subscript that fits nowhere is a `ParseError` | `test_an_element_for_a_whole_dimension_beside_its_elements_is_left_out`, `test_an_element_with_a_subscript_that_fits_nowhere_is_named` |
| B08 | `strict=True` shows three entries, each shortened, and the number of the others; the message of a syntax error of XMILE is shortened | `test_no_message_repeats_a_file` |
| B09 | A variable named like a setting repeats it only with its value; any other is the entry `control_value` | `test_a_variable_named_like_a_setting_repeats_it_only_with_its_value` |
| B10 | Ranges are found by their elements in a table | `test_ranges_with_the_same_elements_are_found_in_time_that_grows_with_the_file` |
| B12 | An unknown function passes the import, also with several words, and the first run names it. One that gets a text in quotes is named by the import | `test_an_unknown_function_passes_the_import_and_the_first_run_names_it`, `test_an_operator_that_is_missing_is_an_error_of_the_import`, `test_a_function_that_takes_a_text_is_named` |
| B13 | A flow with a `<multiplier>` is the entry `multiplier`. A model's `<sim_specs>` replace those of the file, setting by setting | `test_a_flow_with_a_multiplier_is_named_and_the_settings_of_the_model_win` |
| B14 | `mn.load` of a file that is not in UTF-8 is a `ParseError` with its name; a byte-order mark is taken (`moniac/files.py`) | `test_a_file_that_is_not_utf_8_is_an_error_with_its_name` |
| B16 | Two signs in a row and a `NOT` have parentheses, and `MIN` and `MAX` two arguments each. A lookup named like a function of PySD gets another name in PySD's document. Every error of PySD's reader is a short `ModelError` with PySD's as the cause | `test_signs_nots_and_extremes_are_written_in_the_safe_form`; *bridge*: `test_a_lookup_named_like_a_function_of_pysd_is_still_the_lookup`, `test_the_names_of_functions_that_the_bridge_knows_are_pysds`, `test_whatever_pysd_raises_is_a_short_error_of_moniac` |
| B17 | In PySD's document a comparison that stands as a number is `IF … THEN 1 ELSE 0`, an extreme inside an equation is a variable of its own, and an initial value is no integer. `VMIN` and `VMAX` that leave a dimension are refused by name | *bridge*: `test_logic_extremes_and_starting_values_have_moniacs_numbers`, `test_small_random_models_have_moniacs_numbers`, `test_an_extreme_that_leaves_a_dimension_is_named` |
| Note 1 | The conformance page shows text of a model file as text; the download, what it unpacks to and the number of files have limits; the workflow stops after 30 minutes | *conformance*: `test_the_text_of_a_file_is_only_text_in_the_report`, `test_an_archive_that_is_too_large_is_refused` |
| Note 2 | A nested `IF` and a lookup named like a function read back; an equation too deep for the reader is refused by the writer | `test_a_deep_equation_is_written_so_that_it_reads_back_or_not_at_all`, `test_a_lookup_named_like_a_function_reads_back` |
| Note 3 | Both readers take 80 levels and refuse 81; parentheses that change nothing do not count | `test_both_readers_take_eighty_levels` |
| Note 4 | An order from a variable of a macro is the entry `macro_order` | `test_an_order_from_a_constant_of_a_macro_is_in_the_report` |
| Note 5 | A second `<eqn>` is the entry `twice`; an empty Vensim text is an empty model, as the guide now says | `test_a_second_equation_of_a_variable_is_never_lost_in_silence`, `test_a_vensim_text_without_an_equation_is_an_empty_model` |
| Note 9 | Messages show a marked subscript as the file has it | `test_an_error_shows_a_marked_subscript_as_the_file_has_it` |
| Macros | The table of names of the guide has a test for each row | `test_names_that_mean_two_things_in_a_macro_mean_what_the_guide_says`, `test_names_that_a_macro_cannot_tell_apart_are_an_error`, `test_what_a_macro_cannot_hold_is_an_entry_and_nothing_is_computed` |

## Found on the way

- `SUM(x[r!] * SUM(m[r, k!]))` was written so that another reader gives the inner `r` to
  the variable on the left. `to_xmile()` now refuses it, and writes every dimension that a
  function removes as `*` (`test_functions_over_a_dimension_keep_their_marks`).
- `SUM(x[*] * y[region])` of an XMILE file in a variable over `region` needs two names for
  one dimension, which moniac does not have. The variable is left out with an entry.
- In PySD 3.15, `(v[r] > 1) + (v[r] > 0)` is 1 where both hold, and `SMOOTHN`, `SMOOTHI`
  and `SMOOTH3I` lose the decimals of the first step when their initial value is a whole
  number. The document for PySD avoids both forms (B17).
- `INTEGER` of an infinity comes back from XMILE as NaN, because the reader writes XMILE's
  `INT(x)` as `x // 1`. This is left as it is.

## What was compared

- Readers before and after: 2,649 texts (the public test models, the library through XMILE
  and the texts of the tests), each with its IR, its run, its XMILE and its error. 46
  differ. Of the public files, four now pass the import and name the unknown function at
  the first run, five have a clearer error, and one is written to XMILE with more
  parentheses. No public file has other numbers. The rest are texts of tests: other
  messages, the new limits, more parentheses.
- The conformance page: 181 models pass, as before, and no model changes its status.
- Marked subscripts against PySD: 2,520 random definitions, all the same.
- The bridge against PySD: 910 random models (logic in arithmetic, functions of both,
  dimensions, stocks, smooths and delays). Where both run, no number differs. The rest are
  refused by name, or PySD stops with `ZeroDivisionError` where moniac has an infinity. The
  guide names that case and the power of a negative number, which is complex in PySD.

## What was measured

An Apple laptop, one process each, a file of 0.2 to 8 KB just under the limit of 50,000 or
of 20,000 parts. "Peak" is the memory of the whole process.

| Shape | Parts or terms | Reading | First run | Peak |
|---|---|---|---|---|
| A range as a number | 8,056 | 0.23 s | 1.50 s | 342 MB |
| An exception, a long equation | 2,303 | 0.47 s | 2.80 s | 357 MB |
| A stock | 16,129 | 0.37 s | 2.20 s | 595 MB |
| `SMOOTH` | 6,910 | 0.15 s | 1.57 s | 469 MB |
| `DELAY3`, at the 20,000 hidden elements of FN-STATE-2 | 2,808 | 0.05 s | 1.25 s | 531 MB |
| A macro with a stock | 4,398 | 0.11 s | 0.87 s | 297 MB |
| One sum over a subrange | 19,906 | 0.37 s | 2.56 s | 240 MB |
| Many long sums | 9,667 | 0.48 s | 2.53 s | 292 MB |

The largest counts of the public models: 101 parts of a variable, 13,332 written out, 351
numbers. For B10, 1,000 ranges with a variable each take 0.05 s and 2,000 take 0.10 s.

## Follow-up before the merge: time in proportion to the length

The first fixes brought two passes that took the square of a line (`text_argument` and
`function_name` in `io/vensim_text.py`). Looking for the same fault in the rest of the
branch found one more, in both writers: the name of a table or of an extreme that a writer
takes out of an equation was looked for from the first number again for every part of the
variable. The name of a function that moniac does not know has at most six words now; more
words in front of a parenthesis are an equation without its operators.

| Shape | Size | At `7f69fd4` | Now |
|---|---|---|---|
| A name of n letters, then a text in quotes | 64,000 | 2.84 s | 0.05 s |
| A name of n letters, then `MESSAGE('q', 1)` | 64,000 | 2.84 s | 0.05 s |
| n words, then `(1)` | 16,000 | 7.57 s | 0.04 s |
| n words, then `IF THEN ELSE(1, 2, 3)` | 16,000 | 7.82 s | 0.04 s |
| `to_xmile()`, n parts with a table each | 3,000 | 3.67 s | 0.67 s |
| The document for PySD, n parts with a `VMAX` each | 3,000 | 3.28 s | 0.74 s |

Tests: `test_a_line_is_read_in_time_in_proportion_to_its_length`,
`test_the_name_of_a_function_has_at_most_six_words`,
`test_names_that_a_writer_makes_for_the_parts_of_a_variable_take_time_with_them`.

The merge with the fixes of the numbers brought the limit of 20,000 hidden elements
(FN-STATE-2). The material delays reach it before the limits of the reader: 3,800 parts with
a `DELAY3` each are read, and the first run refuses more than 2,857 with an error that
names the variable, the function and the limit. The reader does not count these elements a
second time. Of the other functions with a memory, `SMOOTH`, `SMOOTH3`, `SMOOTH N` of order
8, `DELAY FIXED`, `TREND` and `FORECAST` run at the limit of the reader. Test:
`test_a_file_with_more_hidden_elements_than_a_model_may_have_names_the_call`.

A document in JSON may nest an equation 100 levels deep (IR-DOC-5), and a reader of XMILE or
Vensim takes 80. `to_xmile()` writes 80 levels and refuses more with a `ModelError`, so
`test_a_document_that_is_read_is_no_deeper_than_the_rest_takes` of the engine's readers asks
for that at 100 levels, and for the same number after reading back at 80.
