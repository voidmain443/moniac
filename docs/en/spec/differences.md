# Vensim and Stella

This page is informative. It lists the differences between this specification and Vensim
or Stella that were checked: each against a model of the
[SDXorg test models](https://github.com/SDXorg/test-models/tree/21aab02739dc5187bc9564e4d3de14e575905d2f)
and its reference output, or against a test of moniac. The [conformance](../conformance.md)
page reports the whole comparison. Neither tool was run for this page, and a difference that
was not checked is not listed.

No difference with Stella has been checked: the test models written for Stella are XMILE
files, which moniac 0.2 does not read yet.

## Semantic choices

These differences come from a choice of the specification. Each one is a provisional rule
and an [open question](open-questions.md) for version 1.0.

| Topic | This specification | Vensim | Checked with |
|---|---|---|---|
| `MODULO` of a negative number | The sign of the divisor: `MODULO(-9.1, 3)` is 2.9 ([FN-MATH-4](functions.md#FN-MATH-4)) | The sign of the dividend: −0.1 | [`tests/rounding/test_rounding.mdl`](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/rounding/test_rounding.mdl) and `tests/subscripted_round` (Vensim 7.3.4) |
| `DELAY FIXED` with a delay that is not a whole number of steps, or that changes | Interpolates between the stored inputs and reads the delay at every step ([FN-FIXED-2](functions.md#FN-FIXED-2)) | Reads the delay once at the start and rounds it to whole steps | [`tests/delay_fixed/test_delay_fixed.mdl`](https://github.com/SDXorg/test-models/blob/21aab02739dc5187bc9564e4d3de14e575905d2f/tests/delay_fixed/test_delay_fixed.mdl) |
| `RANDOM NORMAL` outside its bounds | Clips a draw to the nearer bound ([FN-RAND-5](functions.md#FN-RAND-5)) | Draws from the normal distribution truncated to the bounds: for `RANDOM NORMAL(-100, 10, 5, 5)` the mean is 3.56, against 4.58 | `random/random_normal`, 500,000 draws of Vensim PLE 10.1.4 in `normal_vensim.tab` |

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
writes `SMOOTH N` for `SMOOTHN`, which SD-Markdown 0.1 does not read; written as
`SMOOTHN`, every column agrees with Vensim.
