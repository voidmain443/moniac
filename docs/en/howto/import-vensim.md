# Import a Vensim, Stella or XMILE model

Most models in textbooks and papers were built in Vensim or Stella. moniac reads Vensim's
`.mdl` files and XMILE files (`.xmile`, and Stella's `.stmx` and `.itmx`), so that such a
model can be studied, tested and extended in Python. Once imported, the model lives on as
an SD-Markdown file, and moniac's own specification, not the behaviour of the other tool,
defines what it means.

Vensim files go one way: moniac does not write `.mdl` files. XMILE, the exchange format
that Stella and other tools read, goes both ways: [`m.to_xmile`](#to-xmile) writes it, and
through it [`m.to_pysd`](#pysd) gives a model to PySD.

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
| Names with spaces or quotes, and Korean names | Functions moniac does not have, such as `ACTIVE INITIAL` or `ALLOCATE BY PRIORITY` |
| Units, and comments as descriptions | The sketch: positions, views and colours |
| `INITIAL TIME`, `FINAL TIME`, `TIME STEP`, `SAVEPER`, as numbers or as constants of the model | Time settings that an equation computes; the integration method and other settings chosen in Vensim's dialogs |

Names become identifiers: spaces turn into underscores and quotes go away, so
`"birth rate"` becomes `birth_rate` and `effect of crowding` becomes `effect_of_crowding`.
The range in front of a table's points, `[(0,0)-(4,2)]`, and the range after a unit are
dropped. The model runs with Euler, Vensim's default.

`DELAY N` and `SMOOTH N` are read as `DELAYN` and `SMOOTHN`. `GAME(x)` is read as `x`,
because moniac has no gaming mode.

Subscripts, macros, data equations and time settings that are not constants stop the
import with a `ParseError` that names the line. An unknown function passes the import and
stops the first run with an error that names the function and the variable. For a model
that needs these features, PySD, a separate package, runs the full Vensim language. moniac
has [named dimensions](../language.md#dimensions) of its own, and does not yet read the
subscripts of a Vensim or XMILE file into them. That and modules are planned.

## The import report { #report }

Both readers record what they left out or changed, in `m.meta["import"]`. Each entry has
an action, the place in the file (a line of a `.mdl` file, a path in an XMILE document),
the name it concerns and a message in English and Korean:

```python
for entry in m.meta["import"]["entries"]:
    print(entry["action"], entry["where"], entry["message"]["en"])
# ignored line 32 the diagram of the file is not read; moniac draws its own
# changed line 11 'birth rate' is called birth_rate in moniac
# changed line 14 'average lifetime' is called average_lifetime in moniac
# changed line 17 'effect of crowding' is called effect_of_crowding in moniac
```

| Action | Meaning |
|---|---|
| `skipped` | A part of the model was left out, or a behaviour of the file is not reproduced. The results may differ from the other tool's |
| `changed` | The reader wrote something another way with the same meaning: a new name, `MAX(…, 0)` for a one-way flow |
| `ignored` | Something that does not affect the results was not kept: the diagram, a range of values |

`strict=True` turns every `skipped` entry into a `ParseError` that lists the places, so a
model that loads with it has all of its equations:

```python
m = mn.read_vensim("population.mdl", strict=True)
```

The report is saved with the model in the JSON form (`m.save("population.json")`), not in
SD-Markdown.

## Stella and XMILE { #xmile }

Stella saves models as XMILE, and Vensim, Simlin, Insight Maker and other tools export it.
Save this model as `teacup.xmile`:

```python
Path("teacup.xmile").write_text("""<?xml version="1.0" encoding="utf-8"?>
<xmile version="1.0" xmlns="http://docs.oasis-open.org/xmile/ns/XMILE/v1.0">
  <header><name>Teacup</name><vendor>example</vendor><product version="1.0">by hand</product></header>
  <sim_specs method="Euler" time_units="Minute">
    <start>0</start><stop>30</stop><dt reciprocal="true">8</dt>
  </sim_specs>
  <model>
    <variables>
      <stock name="Teacup Temperature">
        <eqn>180</eqn>
        <outflow>Heat_Loss_to_Room</outflow>
        <units>Degrees</units>
      </stock>
      <flow name="Heat Loss to Room">
        <eqn>(Teacup_Temperature - Room_Temperature) / Characteristic_Time</eqn>
        <non_negative/>
        <units>Degrees/Minute</units>
      </flow>
      <aux name="Room Temperature"><eqn>70</eqn><units>Degrees</units></aux>
      <aux name="Characteristic Time"><eqn>10</eqn><units>Minute</units></aux>
    </variables>
  </model>
</xmile>
""", encoding="utf-8")

tea = mn.load("teacup.xmile")                      # or mn.read_xmile("teacup.xmile")
tea.stocks, tea.flows, tea.dt, tea.method          # (['Teacup_Temperature'], ['Heat_Loss_to_Room'], 0.125, 'euler')
tea.run()["Teacup_Temperature"].iloc[-1]           # 75.37...
```

`mn.read_xmile` takes a path or the text of a document, a `name` and `strict`. The model
is named after the file; the name in the header becomes its title. A string with a tag
(`<`) is the text of a document and any other string is a path, whatever files exist;
`mn.read_xmile(text=...)` always reads text. A document with a document type
(`<!DOCTYPE`) or an entity declaration is refused: a model needs neither.

| Read | Skipped, with an entry in the report |
|---|---|
| Stocks with their inflows and outflows, flows, auxiliaries | Arrays (`<dimensions>`, subscripts in equations) |
| Graphical functions (`<gf>`), on their own or inside a variable, with `<xpts>` or `<xscale>`; the types `continuous` and, on their own, `extrapolate` | Graphical functions of the type `discrete` |
| One-way flows (`<non_negative/>`), as `MAX(equation, 0)` | Non-negative stocks: the stock is read, but nothing stops it from falling below zero |
| Units, documentation, the simulation settings and the method | Modules, other models in the file and macros |
| XMILE's equation syntax: `IF … THEN … ELSE`, `=`, `<>`, `^`, `MOD`, `AND`, `OR`, `NOT`, quoted names, comments in braces | Conveyors, queues and variables without an equation |

A function that moniac does not have (`LOGNORMAL`, `PREVIOUS`, `SELF`, or a
vendor's own) is an error that names the function and the variable, as is a call to a
macro. The diagram (`<views>`) is ignored.

!!! warning "Non-negative stocks"

    Stella marks stocks as non-negative by default, and limits their outflows so that the
    stock stays at zero. moniac does not limit stocks. Where no flow can lower such a
    stock the mark changes nothing, and the report says so. Otherwise the entry is
    `skipped` and `strict=True` refuses the file. Clear the mark in Stella, or write the
    limit into the outflow, for example `MIN(desired_outflow, stock / DT)`.

XMILE's functions map to moniac's:

| XMILE | moniac |
|---|---|
| `SMTH1(x, t)`, `SMTH1(x, t, initial)`, `SMTH3`, `SMTHN(x, t, n)` | `SMOOTH(x, t)`, `SMOOTHI(x, t, initial)`, `SMOOTH3`, `SMOOTHN(x, t, x, n)` |
| `DELAY1`, `DELAY3`, `DELAYN(x, t, n)`, with or without an initial value | `DELAY1`, `DELAY1I`, `DELAY3`, `DELAY3I`, `DELAYN(x, t, x, n)` |
| `DELAY(x, t)`, `DELAY(x, t, initial)` | `DELAY_FIXED(x, t, INITIAL(x))`, `DELAY_FIXED(x, t, initial)` |
| `FORCST(x, t, horizon)`, `TREND(x, t)`, `INIT(x)` | `FORECAST(x, t, horizon)`, `TREND(x, t, 0)`, `INITIAL(x)` |
| `PULSE(volume, time)`, `PULSE(volume, time, interval)` | `volume / dt * PULSE(time, dt)`, `volume / dt * PULSE_TRAIN(time, dt, interval, INF)`: XMILE's pulse delivers a volume within one step |
| `RANDOM(low, high)`, `NORMAL(mean, sd)` | `RANDOM_UNIFORM(low, high)`, `RANDOM_NORMAL(-INF, INF, mean, sd)` |
| `EXPRND(mean)`, `POISSON(mean)` | `RANDOM_EXPONENTIAL(-INF, INF, 0, mean)`, `RANDOM_POISSON(-INF, INF, mean, 0, 1)` |
| `INT(x)`, `a MOD b`, `SAFEDIV(a, b)` | `x // 1` (the next integer below), `MODULO(a, b)`, `ZIDZ(a, b)` |
| `TIME`, `DT`, `STARTTIME`, `STOPTIME`, `PI` | `time`, `dt`, `initial_time`, `final_time`, `PI` |

`STEP`, `RAMP`, `MIN`, `MAX`, `ABS`, `EXP`, `LN`, `LOG10`, `SQRT` and the trigonometric
functions keep their names. Files that Vensim exported to XMILE often repeat the time
settings as variables (`TIME STEP`, `FINAL TIME`); the reader drops them and reads those
names as the settings.

The [checklist](#checklist) below applies to an XMILE model too. Compare with a run that
Stella exported as a CSV file.

## Write XMILE { #to-xmile }

`m.to_xmile` writes a model as XMILE 1.0, for Stella and other tools:

```python
m.to_xmile("population.xmile")          # writes the file and returns the text
print(m.to_xmile()[:38])                # <?xml version="1.0" encoding="utf-8"?>

back = mn.read_xmile("population.xmile", strict=True)
(back.run() - df).abs().max().max()     # 0.0
```

The same model always gives the same text, so the file can be kept under version control.
Every model of the library without dimensions comes back from XMILE with the same
results. XMILE holds less than a moniac model, and this is what happens to the rest:

| In the model | In the XMILE file |
|---|---|
| Functions XMILE lacks, such as `TANH`, `QUANTUM`, `PULSE_TRAIN`, `NPV`, `SAMPLE_IF_TRUE`, or `RANDOM_NORMAL` with bounds | Written in moniac's own namespace, as `moniac.TANH(x)`. The header declares `<options namespace="std, moniac"/>`. moniac reads them back; another tool reports an unknown function |
| `PULSE`, `XIDZ`, `ZIDZ`, `LOG(x, base)`, `INTEGER` | Written out with `IF … THEN … ELSE` and standard functions, so that every tool computes the same |
| A table inside an equation (`WITH_LOOKUP`) | A graphical function; one inside a longer equation gets a name of its own, `<variable>_table` |
| A stock written with `INTEG(rate, initial)` | A stock and a flow named `<stock>_net_flow` |
| A constant that an expression computes | An auxiliary with the attribute `moniac:kind="const"`, which other tools ignore |
| A data variable with values | An auxiliary: a number, or a graphical function of time. A data variable that gets its values at run time is an error |
| The save interval | The attribute `moniac:saveper` of `<sim_specs>` |
| Labels, references, thought experiments, the layout of the diagram | Not written. XMILE has no place for them, and the file has no `<views>`: the other tool draws its own diagram |
| Python functions (`mn.vectorize`) | An error: only the SD-Markdown language is written |
| [Dimensions](../language.md#dimensions) | An error: moniac does not write the arrays of XMILE yet. `m.save("model.md")` and `m.to_ir().to_json()` keep them |
| Two names that differ only in case | An error: XMILE does not tell them apart |

## Give the model to PySD { #pysd }

[PySD](https://pysd.readthedocs.io/) runs Vensim and XMILE models in Python. `m.to_pysd()`
writes the model as XMILE and has PySD read it, which gives a second implementation to
compare results with. It needs the extra `interop`:

```bash
pip install "moniac[interop]"
```

```python
theirs = m.to_pysd().run()
ours = m.run(method="euler")            # PySD integrates with Euler's method
(theirs[ours.columns] - ours).abs().max().max()    # 0.0
```

PySD knows the functions of XMILE, not the ones in moniac's namespace; a model that uses
one of those raises a `ModelError` that names them.

PySD translates the document into a Python program. A model is text that people share,
so moniac gives PySD the variables, the equations and the units only, and leaves out the
descriptions, the labels and the title: text that people wrote stays out of the program.
`m.to_xmile()` still writes them.

## Check the imported model { #checklist }

An import that runs is not yet a checked model. Go through these steps before you use the
results.

**1. Time settings.** Compare them with Vensim's control panel. A `.mdl` file does not
hold the method: set it if the Vensim model used another one (`m.method = "rk4"`, or
`m.run(method="rk4")`). An XMILE file names its method, and moniac uses it.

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
