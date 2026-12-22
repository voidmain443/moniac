# Import a Vensim model

Most models in textbooks and papers were built in Vensim or Stella. moniac reads Vensim's
`.mdl` files so that such a model can be studied, tested and extended in Python. The import
goes one way: moniac does not write `.mdl` files. Once imported, the model lives on as an
SD-Markdown file, and moniac's own specification, not Vensim's behaviour, defines what it
means. XMILE, the exchange format of Stella and other tools, is planned as moniac's format
for exchanging models with other tools, for import and export.

## Read the file

To follow along, save this small Vensim model as `population.mdl`. It has one stock, two
rates, a quoted name, a table function and the control section:

```python
from pathlib import Path

Path("population.mdl").write_text(r"""{UTF-8}
Population= INTEG (births-deaths, 1000)
	~	people
	~	The stock.	|
births= Population*"birth rate"*effect of crowding(Population/1000)
	~	people/Year
	~		|
deaths= Population/average lifetime
	~	people/Year
	~		|
"birth rate"= 0.03
	~	1/Year
	~		|
average lifetime= 50
	~	Year
	~		|
effect of crowding([(0,0)-(4,2)],(0,1),(1,1),(4,0.5))
	~	Dmnl
	~		|
INITIAL TIME = 0
	~	Year
	~		|
FINAL TIME = 50
	~	Year
	~		|
TIME STEP = 0.25
	~	Year
	~		|
SAVEPER = TIME STEP
	~	Year
	~		|
\\\---/// Sketch information - do not modify anything except names
V300  Do not put anything below this section - it will be ignored
""", encoding="utf-8")
```

`mn.load` reads it like any model file, and `mn.read_vensim` does the same with a name for
the model:

```python
import moniac as mn

m = mn.load("population.mdl")
m = mn.read_vensim("population.mdl", name="population")
m.stocks, m.flows                # (['Population'], ['births', 'deaths'])
df = m.run()
```

`mn.read_vensim(text=...)` reads the text of a model instead of a file. A string of several
lines in the place of the path is read as text too. A string of one line is always a path,
whatever files exist, so text that someone else wrote cannot name a file to read. Files may
be in UTF-8 or in CP949, the encoding that Korean Windows uses.

## What is read and what is not

| Read | Not read |
|---|---|
| Stocks (`INTEG`), constants and auxiliaries | Subscripts (arrays) |
| Table functions, on their own or as `WITH LOOKUP`, with or without a range | Macros |
| The functions in the [function table](../python.md#equations-are-expressions), with their Vensim names | Data equations (`:=`, `GET XLS DATA` and the other `GET` functions) |
| Names with spaces or quotes, and Korean names | Functions moniac does not have, such as `ACTIVE INITIAL`, `ALLOCATE BY PRIORITY` or `GAME` |
| Units, and comments as descriptions | The sketch: positions, views and colours |
| `INITIAL TIME`, `FINAL TIME`, `TIME STEP`, `SAVEPER` | The integration method and other settings chosen in Vensim's dialogs |

Names become identifiers: spaces turn into underscores and quotes go away, so
`"birth rate"` becomes `birth_rate` and `effect of crowding` becomes `effect_of_crowding`.
The range in front of a table's points, `[(0,0)-(4,2)]`, and the range after a unit are
dropped. The model runs with Euler, Vensim's default.

Subscripts, macros and data equations stop the import with a `ParseError` that names the
line. An unknown function passes the import and stops the first run with an error that
names the function and the variable. For a model that needs these features, PySD, a
separate package, runs the full Vensim language. Named dimensions and modules are planned
for moniac itself.

## Check the imported model { #checklist }

An import that runs is not yet a checked model. Go through these steps before you use the
results.

**1. Time settings.** Compare them with Vensim's control panel. Set the method if the
Vensim model used another one (`m.method = "rk4"`, or `m.run(method="rk4")`).

```python
m.start, m.stop, m.dt, m.saveper, m.time_unit, m.method   # (0.0, 50.0, 0.25, 0.25, 'Year', 'euler')
```

**2. Units.** `m.check()` returns a list of problems; `[]` means the units are consistent.
Vensim unit names such as `Year` and `Dmnl` stay as they were written.

```python
m.check()                        # []
```

**3. Stocks and flows.** moniac turns the rates in `INTEG(births - deaths, ...)` into
flows when the first argument is a sum or difference of named variables and each of those
variables feeds at most one stock in each direction. A stock whose `INTEG` holds a longer
expression keeps it as an equation: it still runs, but diagrams show the stock without flow
pipes. Give such a rate a name of its own, in Vensim before the import or with `m.flow` in
moniac, if you want to see it as a flow.

**4. Feedback loops.** Compare the loops with the ones the model is known for:

```python
m.loops()[["type", "path"]]      # R1 through births, B1 through deaths
```

**5. Numbers.** Export a run from Vensim as a tab-separated file with time running down,
and compare it with moniac's run of the same model. With the same method and `dt` the two
should agree to rounding:

```python
import re

import pandas as pd


def compare_with_vensim(model, path):
    """Fit statistics of a moniac run against a Vensim export (tab-separated, time down)."""
    vensim = pd.read_csv(path, sep="\t", index_col=0)
    vensim.columns = [re.sub(r"\W+", "_", c.strip().strip('"')).strip("_") for c in vensim.columns]
    return mn.fit_table(model.run(), vensim)[["n", "rmse", "mape"]]
```

`compare_with_vensim(m, "population.tab")` gives one row per variable found in both. Random
functions are the exception: moniac and Vensim draw different numbers, so compare their
averages over many runs instead of single runs.

**6. A model file.** Save the model as SD-Markdown. From here on the `.md` file is the
model:

```python
m.save("population.md")
```

Read it back and check that it gives the same run:

```python
again = mn.load("population.md")
(again.run() - df).abs().max().max()    # 0.0
```

Then fill in what Vensim did not have: a `title` and a `description`, `labels` in English
and Korean, `references`, and thought experiments (see the
[SD-Markdown reference](../language.md#front-matter)). Vensim's diagram layout is not
imported; arrange the variables in the [studio](studio.md) and save the layout next to the
model file.
