# Vensim and Stella

This page is informative. It lists the differences between this specification and Vensim
or Stella that were checked: each against a model of the
[SDXorg test models](https://github.com/SDXorg/test-models/tree/21aab02739dc5187bc9564e4d3de14e575905d2f)
and its reference output, or against a test of moniac. The [conformance](../conformance.md)
page reports the whole comparison. Neither tool was run for this page, and a difference that
was not checked is not listed.

The XMILE files of the test models are read too. Most of them are translations of the
Vensim models, and their reference output comes from Vensim. One difference between XMILE
and Vensim was checked, and is listed below; no run of Stella was compared.

## Semantic choices

These differences come from a choice of the specification. Each one is a provisional rule
and an [open question](open-questions.md) for version 1.0.

| Topic | This specification | Vensim | Checked with |
|---|---|---|---|
| `MODULO` of a negative number | The sign of the divisor: `MODULO(-9.1, 3)` is 2.9 ([FN-MATH-4](functions.md#FN-MATH-4)) | The sign of the dividend: −0.1 | [`tests/rounding/test_rounding.mdl`](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/rounding/test_rounding.mdl) and `tests/subscripted_round` (Vensim 7.3.4) |
| `DELAY FIXED` with a delay that is not a whole number of steps, or that changes | Interpolates between the stored inputs, takes a delay under one step as one step, and reads the delay at every step ([FN-FIXED-2](functions.md#FN-FIXED-2)) | Reads the delay once at the start and rounds it to whole steps | [`tests/delay_fixed/test_delay_fixed.mdl`](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/delay_fixed/test_delay_fixed.mdl) |
| `RANDOM NORMAL` outside its bounds | Clips a draw to the nearer bound ([FN-RAND-5](functions.md#FN-RAND-5)) | Draws from the normal distribution truncated to the bounds: for `RANDOM NORMAL(-100, 10, 5, 5)` the mean is 3.56, against 4.58 | `random/random_normal`, 500,000 draws of Vensim PLE 10.1.4 in `normal_vensim.tab` |
| `RANDOM EXPONENTIAL` and the other distributions outside their bounds | Clips a draw to the nearer bound ([FN-RAND-5](functions.md#FN-RAND-5)) | Draws from the distribution truncated to the bounds: for `RANDOM EXPONENTIAL(2, 100, 0, 1)` the mean is 3, against 2.14 | `random/random_exponential`, the statistics in `exponential_expected.tab` |
| `DELAY CONVEYOR` and `QUEUE FIFO` | Functions that give the outflow of a belt and of a queue ([FN-CONVEYOR-1](functions.md#FN-CONVEYOR-1), [FN-QUEUE-1](functions.md#FN-QUEUE-1)); the amount inside is a stock that the modeller writes | Vensim's `DELAY CONVEYOR` and `QUEUE FIFO` belong to its conveyor and queue variables and take other arguments | no reference output |
| The action and the fifth argument of `VECTOR SELECT` | The action is one of the numbers 0 to 4, written in the call, and the fifth argument is accepted and not used ([FN-DIM-5](functions.md#FN-DIM-5)) | The action may be an expression that changes during the run and has values above 4, and the fifth argument chooses what several or no selected values lead to. Vensim's actions 0 to 4 multiply every selected value by its selection, and its actions 6 to 10 do not: the Vensim reader writes the product for the first five and reads the others as moniac's 0 to 4 | [`tests/vector_select/test_vector_select.mdl`](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/vector_select/test_vector_select.mdl) |

## Differences between tools

These differences do not come from a rule; the specification already says what moniac
computes.

| Topic | This specification | Vensim | Checked with |
|---|---|---|---|
| Precision | IEEE 754 doubles ([SEM-VAL-1](semantics.md#SEM-VAL-1)) | Vensim 6.3 for Mac and Vensim PLE 7.1 computed these references in single precision | [`tests/exp/test_exp.mdl`](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/exp/test_exp.mdl), [`tests/lookups_with_expr/test_lookups_with_expr.mdl`](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/lookups_with_expr/test_lookups_with_expr.mdl), [`samples/SIR/SIR.mdl`](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/SIR/SIR.mdl), [`samples/Roessler_Chaos/roessler_chaos.mdl`](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/Roessler_Chaos/roessler_chaos.mdl) |
| Random numbers | Each call draws from its own NumPy stream ([FN-RAND-3](functions.md#FN-RAND-3)) | Its own generator: the same model gives other numbers | [`samples/Query_file/Query_file.mdl`](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/samples/Query_file/Query_file.mdl) |
| Time settings | Fixed before the run ([SEM-TIME-1](semantics.md#SEM-TIME-1)) | May be expressions that change during the run | [`tests/control_vars/test_control_vars.mdl`](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/control_vars/test_control_vars.mdl) |

## Names

Vensim writes some functions with blanks (`DELAY FIXED`, `IF THEN ELSE`), and SD-Markdown
reads those names too ([LANG-EXPR-7](language.md#LANG-EXPR-7)). The test model
[`tests/arguments/test_arguments.mdl`](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/arguments/test_arguments.mdl)
writes `SMOOTH N` for `SMOOTHN`, which SD-Markdown 0.1 does not read. The Vensim reader
turns `SMOOTH N` and `DELAY N` into `SMOOTHN` and `DELAYN`, and every column agrees with
Vensim.

## Comparisons in a row

`a > b > c` is a chain in SD-Markdown: it holds when `a > b` and `b > c` hold
([LANG-EXPR-3](language.md#LANG-EXPR-3)), so `3 > 2 > 1` is 1. XMILE 1.0 joins operators
of one level to the left (section 3.3.1 of the standard), which makes the same text
`(3 > 2) > 1`: the 1 of the first comparison is not greater than 1, and the result is 0.
The XMILE reader writes the parentheses that the standard means and records a `changed`
entry in the import report.

Vensim's
[documentation of its operators](https://www.vensim.com/documentation/operators.html)
gives the comparisons one level and does not say how a row of them is grouped, and Vensim
was not run for this page. The Vensim reader therefore refuses a row of comparisons with
a `ParseError` that asks for parentheses. Both are checked with tests of moniac
(`tests/test_xmile.py`, `tests/test_vensim_functions.py`).

## XMILE

XMILE 1.0 defines `INT` as the next integer below and `MOD` as the floored remainder
(section 3.3.1 of the standard), where Vensim's `INTEGER` drops the fraction and its
`MODULO` keeps the sign of the dividend. moniac reads an XMILE file by the standard:
`INT(x)` becomes `x // 1` and `a MOD b` becomes `MODULO(a, b)`. The XMILE translation of
the rounding test,
[`tests/rounding/test_rounding.xmile`](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/rounding/test_rounding.xmile),
therefore differs from its reference output, which Vensim computed.
