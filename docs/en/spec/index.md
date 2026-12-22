# moniac specification

Version 0.2, draft of 22 December 2026. It ships with moniac 0.3.

This specification defines what a moniac model means, apart from the code that runs it:
the SD-Markdown language that models are written in, the model IR that every way of
writing a model is read into, and the way a model is simulated. Results can be checked
against its rules, other tools can read and run moniac models from it, and teachers can
cite one text for what a function such as `SMOOTH3` or `DELAY_FIXED` computes.

The specification documents moniac as it is. Where the behaviour waits for a decision of the
maintainers, the rule says what moniac does now and is marked *provisional*; the
[open questions](open-questions.md) list the alternatives. Where Vensim or Stella behave
differently, the specification records the difference in an
[informative appendix](differences.md) and does not follow them by default: moniac's
specification, not the behaviour of another tool, defines what a model means.

## Parts

| Page | Contents |
|---|---|
| [SD-Markdown](language.md) | Documents, lines, definitions, dimensions, expressions, settings, front matter, causal loop diagrams, the grammar |
| [Model IR](ir.md) | The JSON form of a model, every field, versions |
| [Simulation](semantics.md) | The time grid, initial values, the order of equations, algebraic loops, integration methods, values, runs |
| [Built-in functions](functions.md) | Every function, the hidden stocks of stateful functions, time functions, lookups, random numbers |
| [Units](units.md) | Unit text, unit algebra and the unit check |
| [Vensim and Stella](differences.md) | Informative: differences that were checked |
| [Open questions for version 1.0](open-questions.md) | Informative: the provisional rules and their alternatives |

The [SD-Markdown reference](../language.md) and the [Python API](../reference.md) describe
the same things for users, with examples; this specification is the more precise text.

## Rules

The rules are the normative part. Each one starts with an id in bold, such as
**SEM-INIT-1**, and states one thing a conforming implementation does. The first part of
the id names the page (`LANG` for SD-Markdown, `IR`, `SEM` for simulation, `FN` for
built-in functions, `UNIT`), the second the topic. An id is never reused for another rule.
Text outside the rules, examples, notes and the pages marked informative explains the
rules and adds nothing to them.

A *provisional* rule describes the current behaviour where the maintainers have not
decided yet. It may change in version 1.0, and every provisional rule appears in the
[open questions](open-questions.md).

The words used for errors and warnings are moniac's classes: an error is one of the
exceptions that derive from `mn.MoniacError` (`ParseError`, `EquationError`,
`ModelError`, `UndefinedNameError`, `DimensionError`, `AlgebraicLoopError`,
`SimulationError`), and a
warning is a `SimulationWarning`. Another implementation reports the same conditions in
its own way.

## Conformance tests

Every rule has at least one test in moniac's test suite. A test names the rules it checks
with a pytest marker:

```python
import pytest

@pytest.mark.spec("SEM-INIT-1", "SEM-INIT-3")
def test_initial_values_follow_their_inputs(): ...
```

`python scripts/spec_rules.py` lists the rules of these pages and the tests that check
them, and fails when a rule has no test or a test names a rule that does not exist; the
test suite runs it. A test marked as an expected failure (`xfail` with `strict=True`)
checks a rule that moniac does not meet yet. The script lists those rules too, and each
one is named on the page of its rule.

The tests are part of moniac's repository under the MIT licence, so another tool can run
the same checks against its own results.

## Versions

The specification, the SD-Markdown language and the model IR each have a version number
of the form MAJOR.MINOR. All three are 0.2 now:

- the specification: version 0.2 ships with moniac 0.3, and version 1.0 with moniac 1.0;
- the language: SD-Markdown 0.2 is the language this version describes;
- the IR: the JSON form carries `"moniac_ir": "0.2"` ([IR-VER-1](ir.md#IR-VER-1)).

A new minor version adds to the one before and keeps the meaning of every model that was
valid in it; a new major version may change meanings and says which.

| Version | moniac | Changes |
|---|---|---|
| 0.1 | 0.2 | The first version |
| 0.2 | 0.3 | Named dimensions: `dim` lines, subscripts, lists of values and definitions part by part in SD-Markdown; `dims`, `values`, `cases` and the `subscript` node in the IR; `SUM`, `PROD`, `VMIN`, `VMAX` and `ELMCOUNT` |

## Licence and citation

The text of the specification, like the rest of moniac's documentation, is under the
[Creative Commons Attribution 4.0 International licence (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/)
([`docs/LICENSE.md`](https://github.com/voidmain443/moniac/blob/main/docs/LICENSE.md)).
Code samples, the grammar file [`sd-markdown.lark`](sd-markdown.lark) and the JSON Schema
[`ir-schema.json`](ir-schema.json) are also available under the MIT licence.

Suggested citation: moniac contributors, *moniac specification*, version 0.2, 2026,
<https://voidmain443.github.io/moniac/spec/>, CC BY 4.0.
