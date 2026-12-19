# Why models are text

In moniac you build a model in Python, with `m.stock`, `m.flow` and NumPy-style expressions,
but what the model keeps of every equation is text: `wealth * interest_rate`, not a
compiled function or a picture. That text is the same whether the equation came from
Python operators, from a string, from an SD-Markdown file, from a Vensim import or from a
language model, and one compiler checks all of it. This page explains why moniac is built
that way and how the Python API and SD-Markdown meet.

## One equation, two spellings

Python operators on variables do not compute anything while the model is being built. They
record the equation:

```python
import difflib

import moniac as mn

m = mn.Model("savings", stop=40, time_unit="year")
wealth = m.stock("wealth", 100, unit="dollars")
rate = m.const("interest_rate", 0.03, unit="1/year")
spending = m.const("spending", 2, unit="dollars/year")
interest = m.flow("interest", wealth * rate, target=wealth, unit="dollars/year")
m.flow("withdrawals", spending, source=wealth, unit="dollars/year")

interest.equation        # 'wealth * interest_rate'
print(m.to_text())       # the whole model as SD-Markdown definitions
```

`m.to_text()` prints the definitions as a model file holds them:

```sd
@sim start=0 stop=40 dt=1 method=euler time_unit=year

stock wealth = 100 [dollars]

flow interest: -> wealth = wealth * interest_rate [dollars/year]
flow withdrawals: wealth -> = spending [dollars/year]

const interest_rate = 0.03 [1/year]
const spending = 2 [dollars/year]
```

Functions are spelled the way system dynamics textbooks and model files spell them:
`str(mn.smooth(x, 3, order=3))` is `'SMOOTH3(x, 3)'`. Python is the language for building a
model, with loops, functions and NumPy; SD-Markdown is the language for keeping it. Both
describe the same object.

## Review

A model file reads like the equations in a paper. A colleague who reviews a pull request
sees `flow interest: -> wealth = wealth * interest_rate [dollars/year]`, with its unit,
rather than coordinates in XML or a binary file. On GitHub the same file shows as a
document: the front matter with the title and the thought experiments, prose that explains
the model, and the `sd` block with the equations. The model library is written this way,
and every model in it can be read without running anything.

## Diffs

Because each definition is one line, a change to the model is a change to a few lines:

```python
before = m.to_text()
m.set(interest_rate=0.04)
after = m.to_text()
print("".join(difflib.unified_diff(before.splitlines(True), after.splitlines(True), n=0)))
```

```text
---
+++
@@ -8 +8 @@
-const interest_rate = 0.03 [1/year]
+const interest_rate = 0.04 [1/year]
```

The diagram layout is kept apart, in `<model>.layout.json` next to the model file. Moving a
box in the studio therefore never shows up as a change of the model. In a Vensim `.mdl`
file the equations and the sketch share one file, and in XMILE both are XML, so a diff mixes
positions with equations.

## Tests

A model that is text can be loaded in a test like any other input, and the test can check
both its structure and its behaviour:

```python
def test_interest_beats_spending():
    model = mn.parse(after)
    assert model.check() == []                       # units are consistent
    assert model.run()["wealth"].iloc[-1] > 100      # 4% on 100 is more than 2 spent


test_interest_beats_spending()
```

The library works this way. The tests load every model file, run it, require the unit
check to pass, and compare most models with a published figure or a closed-form result.
When a change to the engine moves a result, a test fails and names the model.

## Safe to read { #safe }

Model text is untrusted input: a file from a colleague, a model downloaded with a paper, a
draft from a language model. moniac never evaluates that text. It parses each equation with
Python's `ast` module and checks every node against a short whitelist: numbers, names,
arithmetic, comparisons, conditionals and calls of a function by its name. Anything else,
an attribute, a string, a lambda, a call of a call, stops moniac before any code runs; in a
model file the message names the line:

```python
try:
    mn.parse("""
stock wealth = 100 [dollars]
flow leak: wealth -> = __import__("os").getcwd() [dollars/year]
@sim stop=10
""").run()
except mn.EquationError as error:
    print(error)    # line 3: equation of 'leak' uses unsupported syntax (call)
```

Names are then resolved against the model's own variables and moniac's built-in functions,
so `open(...)` is an unknown function, and moniac writes the Python code it runs itself,
from the checked tree. A Python function can still run inside a model, but only one you
pass in your own code with `@mn.vectorize`, never one named in a file.

## Drafts from a language model

A language model writes text well, and a text format with a checker turns its draft into
something that can be verified. `mn.llm.generate` asks Claude for a model in SD-Markdown,
then parses it, runs it and checks its units, and sends any problems back for repair:

```python
from moniac import llm

draft = llm.generate("Household debt, house prices and consumption")
draft.problems           # [] when the draft parsed, ran and passed the unit check
print(draft.model.to_text())
```

The draft is then a file like any other: a person reads it, runs its thought experiments
and reviews each later change as a diff. The whitelist matters most here, since nobody has
read the draft before it is parsed.

## Where Python and SD-Markdown meet

Every route into a model ends in the same compiler:

| Route | What it produces |
|---|---|
| Python operators, `m.flow("f", wealth * rate)` | an expression whose text is the equation |
| A string, `m.aux("gap", "desired - inventory")` | the text itself |
| An SD-Markdown file, `mn.load("model.md")` | one line of text per definition |
| A Vensim file, `mn.load("model.mdl")` | text rewritten into moniac's spelling |
| A language model, `mn.llm.generate(...)` | an SD-Markdown document |

The compiler parses the text, applies the whitelist, resolves the names, checks the units,
puts the equations in order and generates one vectorised NumPy function for the whole
model. Because all routes share this path, a model built in Python can be saved with
`m.save("model.md")` and read back to the same model, and a model read from a file can be
extended in Python. Python loops and functions that build structure leave plain definitions
behind: an aging chain built in a `for` loop is saved as its four cohorts.

One thing does not cross over. A function decorated with `@mn.vectorize` is Python code,
and a model file holds no Python code, so a model that calls one stays in a `.py` file or a
notebook; `m.save` says so instead of writing a file that cannot be read back.

The shared path is a public data structure, the [model IR](../spec/ir.md): every route
produces the same one. `m.save("model.json")` writes it as JSON and `mn.load` reads it
back, `mn.diff(a, b)` lists the elements that differ between two models, and
`m.explain()` shows the order of the equations, the hidden stocks behind functions such as
`SMOOTH`, and the units.

The 1.0 design keeps SD-Markdown as a modelling language equal to the Python API, not only
an export format. Named dimensions, the next large addition, will be written with brackets
in both (see the [roadmap](../roadmap.md)).
