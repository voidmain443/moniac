# Getting started

## Install

```bash
pip install "moniac[jupyter]"
```

Until the first PyPI release, install from GitHub:
`pip install "moniac[jupyter] @ git+https://github.com/voidmain443/moniac"`.
moniac needs Python 3.11 or newer. The core depends only on NumPy, pandas, SciPy,
matplotlib and PyYAML.

## Build a model

A model is built from Python variables. Each method adds one variable to the model and
returns it, and arithmetic on variables writes the equations:

```python
import moniac as mn

m = mn.Model("inventory", stop=40, dt=0.25, time_unit="week")

inventory = m.stock("inventory", 100, unit="units")
demand = m.const("demand", 20, unit="units/week")
desired = m.const("desired_inventory", 150, unit="units")
adjustment_time = m.const("adjustment_time", 4, unit="week")
production_rate = m.aux(
    "production_rate", demand + (desired - inventory) / adjustment_time, unit="units/week"
)

m.flow("production", production_rate, target=inventory, unit="units/week")
shipments = m.flow("shipments", demand, source=inventory, unit="units/week")
```

`target=inventory` says that the flow fills `inventory`, and `source=inventory` that it
drains it; the other side is outside the model. Units are checked. The first argument is
the name the variable has in results, charts and diagrams, and the Python variable can be
called anything.

An equation can also be given as text, `m.aux("gap", "desired_inventory - inventory")`,
which may name a variable defined further down. The same model as a model file looks like
this, and `mn.parse` reads it:

```python
same = mn.parse("""
stock inventory = 100 [units]
flow production: -> inventory = production_rate [units/week]
flow shipments: inventory -> = demand [units/week]
aux production_rate = demand + (desired_inventory - inventory) / adjustment_time [units/week]
const demand = 20 [units/week]
const desired_inventory = 150 [units]
const adjustment_time = 4 [week]
@sim stop=40 dt=0.25 time_unit=week
""")
```

## Run it and look at the result

```python
df = m.run()           # a pandas DataFrame, one column per variable
df.sd.plot()           # stocks by default; pass a list of variables for others
df.sd.plot([production_rate, shipments])
df[inventory].max()    # a variable is also its column name
m.check()              # unit issues, [] when everything is consistent
m.loops()              # B1: inventory → production_rate → production → inventory
m.diagram()            # stock-and-flow diagram in system dynamics notation (SVG)
m.diagram(run=m.run()) # the same, with a small graph of the run in every variable
```

`m.run()` takes other time settings for one run: `m.run(stop=80, dt=0.125,
method="rk4")`.

## Change parameters

```python
m.run(adjustment_time=8)                        # one run
runs = m.run(adjustment_time=[1, 2, 4, 8])      # four runs as one ensemble
runs.plot(inventory)
runs.final(inventory)
```

In Jupyter, sliders let you try values by hand. Each move re-runs the model and draws the
new run over the default one, which stays in grey:

```python
m.explore()                                              # a slider for each constant
m.explore([adjustment_time], watch=[inventory, production_rate])
```

A parameter can also vary in time: pass a function of time or a pandas Series.

```python
m.run(demand=lambda t: 20 if t < 10 else 25)
```

## Open the studio

The studio shows the model in your browser, from a server on your own computer
(127.0.0.1). The diagram carries a slider under every constant and a small graph in every
variable. Moving a slider re-runs the model at once, and the play button fills the stocks
and runs the flows over time.

```python
st = m.studio()        # opens http://127.0.0.1:8765 in the browser
st.show()              # or inside a notebook on this computer
st.stop()
```

From a terminal, `moniac studio inventory.md` opens a model file and
`moniac studio stock_management` a library model; Ctrl+C stops it. Click a variable for
its chart, its equation and the variables that drive it; hover a loop in the list to see
it in the diagram; drag variables into place and press "Save layout" to keep the layout
in `inventory.layout.json` next to the model, where `m.diagram()` also finds it. The
address can carry a starting state: `?exp=full_pipeline&sel=net_inventory&t=0.5`.

![The studio](assets/studio.png)

## Save the model as a document

```python
m.save("inventory.md")         # front matter, prose placeholder and an sd block
```

The file can be read again, by moniac or by anyone:

```python
m2 = mn.load("inventory.md")
```

A model document can declare thought experiments in its front matter. See the
[SD-Markdown reference](language.md#front-matter) and the [model library](library.md).

## Korean

English is the default. `mn.set_lang("ko")` switches a session to Korean, and the
environment variable `MONIAC_LANG=ko` does it for every session and for the studio.

```python
mn.set_lang("ko")     # messages, chart text and library labels in Korean
```

Variable names may be Korean, in Python and in model files, and model files may use
Korean keywords (`저량`, `유량`, `보조`, `상수`, `표`, `자료`). Charts pick an installed
Korean font automatically.

## Next steps

- [Python guide](python.md): equations, delays, table functions, loops, Python functions in
  equations, ensembles, analysis, experiments, data and games, and the
  [API reference](reference.md) with every parameter
- [SD-Markdown reference](language.md): every line form, function and setting of model files
- [Model library](library.md): eleven economics and finance models with thought experiments
- [Practice guides](guides.md): notebooks that follow the course of a system dynamics textbook
- [Gallery](gallery.md): every kind of chart and diagram, with the code that draws it, and the studio
