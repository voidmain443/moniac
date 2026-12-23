# Python guide

In moniac a model is Python code. Variables are Python objects, equations are Python
expressions built from them, and results are pandas tables, so NumPy, pandas, polars and
matplotlib work on both sides of a model. This page goes through the API in the order of a
study: write a model, run it, read the results, vary the parameters, analyse the model and
save it. Every example runs as written; a test executes them. The
[API reference](reference.md) lists every function with all of its parameters, and the
[SD-Markdown reference](language.md) describes the text format of model files.

| You write | You get |
|---|---|
| `m.stock(...)`, `m.flow(...)`, `m.aux(...)`, `m.const(...)` | a `Variable`, usable in equations and as a name |
| `a * b`, `np.exp(a)`, `mn.where(a > b, a, b)`, `mn.smooth(a, 4)` | an `Expr`, the equation moniac stores |
| `m.run()` | a pandas `DataFrame`, one column per variable |
| `m.run(rate=[0.1, 0.2, 0.3])` | an `Ensemble`, a time × variable × run array |
| `m.sweep(a=[1, 2], b=[3, 4, 5])` | an `Ensemble` of every combination, with `.sel(a=1)` and `.to_xarray()` |
| `for t in m.simulator(): ...` | a run you step through, changing it as it goes |

```python
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import moniac as mn
```

`import moniac` loads NumPy and pandas only. The analysis tools, the charts and the data
connectors load the first time you use them, so the import stays fast.

## A first model

`mn.Model` holds the variables and the time settings. Each method that adds a variable
returns it, and Python operators on variables write the equations:

```python
m = mn.Model("bathtub", stop=60, dt=0.25, time_unit="minute")

water = m.stock("water", 50, unit="L")
drain_time = m.const("drain_time", 10, unit="minute")
inflow = m.flow("inflow", 5, target=water, unit="L/minute")
drain = m.flow("drain", water / drain_time, source=water, unit="L/minute")

df = m.run()     # a pandas DataFrame: one row per time, one column per variable
df.sd.plot()     # the stocks
```

A flow drains its `source` stock and fills its `target` stock; leave one out for a flow
that comes from outside the model or leaves it. `water / drain_time` computes nothing yet.
It records the equation, and when the model runs moniac checks every equation, puts them
in order and generates one vectorised NumPy function for the whole model.

## Variables

`stock`, `flow`, `aux`, `const` and `data` return a `mn.Variable`, which knows its
definition:

```python
drain                    # <flow drain: water -> = water / drain_time [L/minute]>
drain.equation           # 'water / drain_time'
drain.source             # water, the stock it drains
water.inflows, water.outflows
drain_time.value         # 10.0: the current value of a constant
```

A variable is also a string, its name, so it works wherever a name does: as a column of a
result, as a key of a dictionary, as a label in a chart:

```python
df[water].iloc[-1]                     # the same as df["water"]
df[[water, drain]].head()
m.run({drain_time: 5})[water].iloc[-1]
```

A model read from a file gives its variables by name, the way a DataFrame gives its
columns:

```python
solow = mn.load("solow_growth")        # a model from the built-in library
k = solow["k"]                         # or solow.k
s, y = solow["saving_rate", "y"]
[v.name for v in solow]                # iterating over a model gives every variable
```

`solow.k` works for every name that is not also a method or setting of `Model` (such as
`run` or `stop`); `solow["k"]` always works.

## Equations are expressions

Arithmetic operators, comparisons and the functions in `mn` build equations. The math
functions take NumPy's names, and NumPy's own functions accept variables too. Here a copy
of the Solow model gets a few new variables:

```python
growth = solow.copy("growth")                       # solow itself stays as it is
k, y, s = growth["k", "y", "saving_rate"]
growth.aux("output_capital_ratio", y / k, unit="1/year")
growth.aux("log_capital", np.log(k), unit="1")
growth.aux("capped_saving", mn.minimum(s * y, 0.5), unit=y.unit)
```

Conditions combine with `&`, `|` and `~`, as in NumPy and pandas, with parentheses around
each comparison. `mn.where` picks one of two values (Vensim `IF THEN ELSE`):

```python
boom = (y > 1.5) & (mn.time > 20)
growth.aux("bonus_rate", mn.where(boom, 0.05, 0.0), unit="1")
```

An equation has no value while the model is being built: it is computed at every step of
a run. Python's `if`, `and`, `min` and `max` need a value at once, so they raise an error
that names the function to use instead:

```python
try:
    if y > 1.5:
        pass
except TypeError as error:
    print(error)    # 'y > 1.5' has no True/False value while the model is being built ...
```

A Python function with any logic can still run inside a model: see
[Python functions in equations](#python-functions-in-equations).

Every Vensim function has a Python name. Math functions take NumPy's name where NumPy has
one; the others take the Vensim name in lower case.

| Vensim | moniac | NumPy |
|---|---|---|
| `IF THEN ELSE(c, a, b)` | `mn.where(c, a, b)` | `np.where` |
| `a :AND: b`, `a :OR: b`, `:NOT: a` | `a & b`, `a \| b`, `~a` | `np.logical_and` ... |
| `MIN(a, b)`, `MAX(a, b)` | `mn.minimum(a, b)`, `mn.maximum(a, b)` | `np.minimum`, `np.maximum` |
| `ABS`, `EXP`, `LN`, `LOG10`, `SQRT` | `abs(x)`, `mn.exp`, `mn.log`, `mn.log10`, `mn.sqrt` | `np.abs`, `np.exp`, `np.log` ... |
| `LOG(x, base)` | `mn.log(x, base)` | |
| `SIN`, `COS`, `TAN`, `ARCSIN`, `ARCCOS`, `ARCTAN`, `TANH` | `mn.sin` ... `mn.tanh` | `np.sin` ... |
| `INTEGER(x)`, `ROUND(x)`, `SIGN(x)` | `mn.trunc(x)`, `round(x)`, `mn.sign(x)` | `np.trunc`, `np.round`, `np.sign` |
| `MODULO(a, b)`, `POWER(a, b)` | `a % b`, `a ** b` | `np.mod`, `np.power` |
| `XIDZ(a, b, x)`, `ZIDZ(a, b)`, `QUANTUM(x, q)` | `mn.xidz`, `mn.zidz`, `mn.quantum` | |
| `WITH LOOKUP(x, ((0, 1), ...))` | `mn.interp(x, xs, ys)` | `np.interp` |
| `Time`, `TIME STEP` | `mn.time`, `mn.time_step` | |
| `STEP`, `PULSE`, `RAMP`, `PULSE TRAIN` | `mn.step(height, start)`, `mn.pulse(start, width)`, `mn.ramp(slope, start, end)`, `mn.pulse_train` | |
| `RANDOM UNIFORM`, `RANDOM NORMAL`, `PINK NOISE` | `mn.random_uniform(low, high)`, `mn.random_normal(mean, sd)`, `mn.pink_noise` | |
| `RANDOM EXPONENTIAL`, `RANDOM POISSON`, `RANDOM GAMMA`, `RANDOM BETA` | `mn.random_exponential(mean)`, `mn.random_poisson(mean)`, `mn.random_gamma(shape, scale)`, `mn.random_beta(a, b)`; bounds as `low=`, `high=` | `rng.exponential`, `rng.poisson`, ... |
| `RANDOM BINOMIAL`, `RANDOM WEIBULL`, `RANDOM TRIANGULAR` | `mn.random_binomial(n, p)`, `mn.random_weibull(shape, scale)`, `mn.random_triangular(left, mode, right)` | |
| `SMOOTH`, `SMOOTHI`, `SMOOTH3`, `SMOOTH3I`, `SMOOTHN` | `mn.smooth(x, time, order=1, initial=None)` | |
| `DELAY1`, `DELAY1I`, `DELAY3`, `DELAY3I`, `DELAYN` | `mn.delay(x, time, order=1, initial=None)` | |
| `DELAY FIXED`, `TREND`, `FORECAST`, `INITIAL`, `NPV`, `SAMPLE IF TRUE` | `mn.delay_fixed`, `mn.trend`, `mn.forecast`, `mn.initial`, `mn.npv`, `mn.sample_if_true` | |
| `DELAY CONVEYOR`, `QUEUE FIFO`, `ACTIVE INITIAL` | `mn.delay_conveyor(x, time, initial=0, capacity=None)`, `mn.queue_fifo(x, rate, initial=0)`, `mn.active_initial(active, initial)` | |
| `LOOKUP FORWARD`, `LOOKUP BACKWARD`, `LOOKUP INVERT`, `LOOKUP AREA` | `mn.lookup_forward(table, x)`, `mn.lookup_backward(table, x)`, `mn.lookup_invert(table, y)`, `mn.lookup_area(table, a, b)`; `table` is what `m.lookup(...)` returns | |
| `GET DATA AT TIME` | `mn.get_data_at_time(data, time)`; `data` is what `m.data(...)` returns | |
| `VECTOR SELECT`, `VECTOR SORT ORDER`, `VECTOR RANK` | `mn.vector_select(selection, x, dim, missing=0, action="sum")`, `mn.vector_sort_order(x, dim)`, `mn.vector_rank(x, dim)` | `np.argsort` |
| `ALLOCATE BY PRIORITY` | `mn.allocate_by_priority(request, priority, width, supply, dim)` | |

`str()` of an expression is the equation moniac stores, spelled as in Vensim:

```python
str(mn.smooth(y, 3, order=3))          # 'SMOOTH3(y, 3)'
str(np.maximum(s * y - 0.1, 0))        # 'MAX(saving_rate * y - 0.1, 0)'
```

Called with plain numbers or arrays, the math functions compute the result at once, as
NumPy does: `mn.minimum(np.array([1, 5]), 3)` is `array([1, 3])`.

## Delays and smoothing

`mn.smooth` and `mn.delay` add the hidden stocks of an information delay and a material
delay. This shop smooths its demand forecast over four weeks and receives its orders
through a three-week, third-order supply line. Without a correction for goods already on
order it overshoots and oscillates, the classic result of the stock management problem:

```python
shop = mn.Model("shop", stop=60, dt=0.25, time_unit="week")
demand = shop.aux("demand", 100 + mn.step(20, 5), unit="units/week")
forecast_time = shop.const("forecast_time", 4, unit="week")
expected = shop.aux("expected_demand", mn.smooth(demand, forecast_time), unit="units/week")
inventory = shop.stock("inventory", 400, unit="units")
coverage = shop.const("coverage", 4, unit="week")
adjustment = shop.const("adjustment_time", 2, unit="week")
lead_time = shop.const("lead_time", 3, unit="week")
orders = shop.aux(
    "orders",
    mn.maximum(expected + (coverage * expected - inventory) / adjustment, 0),
    unit="units/week",
)
shop.flow("arrivals", mn.delay(orders, lead_time, order=3), target=inventory, unit="units/week")
shop.flow("sales", demand, source=inventory, unit="units/week")
shop.check()                     # [] means no unit or structure problems
shop.run().sd.plot()
```

## Table functions

A table function (a Vensim lookup) maps one value to another through points. `m.lookup`
returns it, and calling it with a variable writes it into an equation:

```python
effect = growth.lookup("effect_of_output", x=[0, 1, 2, 3], y=[0.6, 1.0, 1.2, 1.3])
growth.aux("confidence", effect(y), unit="1")
effect(1.5)                      # 1.1: called with a number, the table answers at once
```

`m.lookup` also takes `[(x1, y1), (x2, y2), ...]` or a pandas Series whose index holds the
x values. Between points the output is linear, and outside the table it is held flat. For
a table used in one equation only, `mn.interp(y, [0, 1, 2], [0.6, 1.0, 1.2])` (or
`np.interp`) writes it in place.

## Loops build structure

Because a model is Python code, loops, comprehensions and functions build its structure.
An aging chain of four cohorts:

```python
chain = mn.Model("aging_chain", stop=100, time_unit="year")
residence = chain.const("residence_time", 20, unit="year")
cohorts = [chain.stock(f"cohort_{i}", 250, unit="people") for i in range(4)]

chain.flow("births", 50, target=cohorts[0], unit="people/year")
for i, (younger, older) in enumerate(zip(cohorts, cohorts[1:])):
    chain.flow(f"aging_{i}", younger / residence, source=younger, target=older, unit="people/year")
chain.flow("deaths", cohorts[-1] / residence, source=cohorts[-1], unit="people/year")
population = chain.aux("population", sum(cohorts), unit="people")

chain.run()[cohorts].plot()      # pandas draws the four cohorts
```

NumPy arrays of variables work element by element: `np.array(cohorts, dtype=object) / 20`
is an array of four expressions. A function that adds variables is a building block that
can be used again, in this model or another:

```python
def pipeline(m, name, rate, transit_time):
    """Goods that take transit_time on average to arrive (a first-order material delay)."""
    in_transit = m.stock(f"{name}_in_transit", rate * transit_time)
    m.flow(f"{name}_shipped", rate, target=in_transit)
    return m.flow(f"{name}_received", in_transit / transit_time, source=in_transit)


trade = mn.Model("trade", stop=30)
shipped = trade.aux("shipments", 10 + mn.step(5, 5))
received = pipeline(trade, "goods", shipped, trade.const("transit_time", 4))
trade.run()[[shipped, received]].plot()
```

## Python functions in equations

Some rules are easier to write as Python than as one expression: a tax schedule, a
decision rule with branches, a call into another library. `mn.vectorize`, named after
`numpy.vectorize`, wraps a Python function so equations can call it. The function receives
plain numbers at every time step, so `if`, `for` and `min` work inside it:

```python
@mn.vectorize
def income_tax(income):
    """Two brackets: 6% up to 1,200 and 15% above."""
    if income <= 1200:
        return 0.06 * income
    return 72 + 0.15 * (income - 1200)


econ = mn.Model("tax", stop=10)
income = econ.const("income", 2000)
econ.aux("tax", income_tax(income))
econ.aux("disposable_income", income - income_tax(income))

income_tax(2000)                                   # 192.0: test the rule on its own
econ.run(income=[1000, 2000, 4000]).final("tax")   # once per run in an ensemble
```

A Python function runs slower than a built-in one. A model that calls one cannot be saved
to a model file either, because the file holds no Python code; keep such a model in a
`.py` file or a notebook.

## Models from files

SD-Markdown is moniac's file format: a Markdown document with the model code in `sd`
blocks, readable without Python. `mn.load` reads a file or a library model and `mn.parse`
reads the same text from a string. Both give the same `Model` that Python code builds:

```python
mn.library.names()                     # the ids of every library model
stocks = mn.parse("""
stock inventory = 100 [units]
flow production: -> inventory = (target - inventory) / adjustment_time [units/week]
const target = 150 [units]
const adjustment_time = 4 [week]
@sim stop=30 dt=0.25 time_unit=week
""")
stocks["production"].equation         # '(target - inventory) / adjustment_time'
```

`mn.load("my_model.md")` reads a model file, and `mn.load("model.mdl")` or
`mn.load("model.stmx")` converts a Vensim or XMILE file (see
[Import a Vensim, Stella or XMILE model](howto/import-vensim.md)). Any model can be saved
as a file:

```python
m.save("bathtub.md")             # a Markdown document: front matter and an sd block
print(m.to_markdown())
```

The saved file is the same text you write by hand, so it can go into git, be reviewed and be
read again by anyone. A model read from a file can be extended in Python:

```python
tub = mn.load("bathtub.md")
tub.aux("fill_ratio", tub.water / 100, unit="1")
tub.run()["fill_ratio"].iloc[-1]
```

## Look inside a model

In Jupyter, a model shows itself as a table of its variables. The same information is
available as data:

```python
solow.variables()     # one row per variable: kind, equation, unit, description
solow.stocks          # ['k']: the names of the stocks
solow.constants       # the names of the parameters
solow.params          # their current values
solow.units           # the unit of every variable
solow.label("k", "ko")  # the Korean label from the model file
print(solow.source())   # the Python code moniac generated for the model
```

## The model IR

However a model was written (in Python, in SD-Markdown or in Vensim), moniac turns it into
one intermediate representation (IR): immutable elements whose equations are expression
trees. The compiler checks and runs the IR, and you can read it, save it and compare
models with it:

```python
sm = mn.load("stock_management")
print(sm.explain())          # the plan: stocks, hidden stocks, order of equations, units
ir = sm.to_ir()              # a moniac.ir.Model: settings and elements
ir["orders"].equation        # Call(func='IF_THEN_ELSE', args=(Compare(...), ...))
sm.save("stock_management.json")           # the IR as stable JSON
again = mn.load("stock_management.json")   # mn.read_json does the same
faster = sm.copy().set(acquisition_delay=2)
mn.diff(sm, faster)          # one row per added, removed or changed element
```

`m.explain()` shows what the compiler makes of the model: the stocks and their rates of
change, the hidden stocks and auxiliaries that `SMOOTH`, `DELAY3` or `DELAY_FIXED` add, the
order in which initial values and the equations of each time step are computed, the unit
of every variable (inferred units in parentheses) and the integration method.
`m.explain(stage="expanded")` lists the IR after those functions were expanded, and
`m.source()` the Python code generated from it. The JSON file holds the same model as the
Markdown file, in a form other programs read easily; `mn.ir.schema()` returns its JSON
Schema, and `mn.from_ir` builds a model from an IR.

## Run it

`run()` returns a pandas DataFrame with one row per saved time and one column per
variable:

```python
df = solow.run()
df.tail()
df["consumption"].iloc[-1]
solow.run(stop=300, dt=0.5, method="rk4")  # other time settings for this run only
solow.check()                              # unit and structure problems; [] means none
```

The time settings come from `mn.Model(...)` or from the model file. `method` is
`"euler"`, `"rk2"` or `"rk4"`. The result keeps the units, labels and parameters of the run
in `df.attrs`.

Random functions such as `mn.random_normal` draw from `rng`. The default `rng=0` gives the
same numbers on every run, another int gives other numbers, and `rng=None` gives fresh ones
each time. A NumPy `Generator` hands one draw to each run. `df.attrs["rng"]` holds the int
that seeded the run, so any run can be repeated:

```python
noisy = mn.parse("stock s = 0\nflow f: -> s = RANDOM_NORMAL(-9, 9, 0, 1)\n@sim stop=20")
first = noisy.run(rng=None)                       # fresh random numbers
again = noisy.run(rng=first.attrs["rng"])         # the same numbers again
noisy.run(rng=np.random.default_rng(42))          # a NumPy Generator works too
```

`monte_carlo`, `sample`, `calibrate`, `optimize`, `Simulator` and `DecisionGame` take
`rng` in the same way. It replaces the older `seed`, which still works until moniac 1.0 but
warns.

## Results are pandas tables

The `.sd` accessor adds system dynamics helpers to every result table:

```python
df.sd.plot()                           # the stocks
df.sd.plot([y, "consumption"])         # chosen variables, by variable or by name
df.sd.phase(k, y)                      # one variable against another
df.sd.at(42.5)                         # every variable at t = 42.5, interpolated
df.sd.units()
```

Everything else is pandas, NumPy or matplotlib as usual:

```python
fig, ax = plt.subplots()
ax.plot(df.index, df[k], label="capital per worker")
ax.axhline(df["k_star"].iloc[-1], linestyle="--", label="steady state")
ax.set_xlabel(df.sd.time_label())
ax.legend()

df[[k, y]].describe()
df.to_numpy()                # the plain array
df.sd.to_long().head()       # time, variable, value: a tidy table for seaborn or plotnine
df.sd.to_polars()            # the same table in polars (pip install "moniac[polars]")
df.sd.to_xarray()            # an xarray Dataset, units in attrs (pip install "moniac[xarray]")
```

Results are pandas by default. With `mn.options.dataframe = "polars"`, `run()`, the tables
of an ensemble and the tables that analyses return are polars DataFrames instead; they have
the same `df.sd` helpers and keep their units. `with mn.options(dataframe="polars"):`
changes it for one block only:

```python
with mn.options(dataframe="polars"):
    table = solow.run()          # a polars DataFrame with time as its first column
    table.sd.plot(["k", "y"])
    table.sd.units()["k"]
```

Tables you pass to moniac, such as data for `run(data=...)` or `mn.calibrate`, may be
pandas, polars or pyarrow. A polars or pyarrow table has no index, so its `time` column,
or else its first column, gives the times.

`mn.plot` draws the `.sd` charts with more options, such as reference lines. Variables
with different units go into separate panels instead of sharing one axis:

```python
mn.plot(df, [k, "k_star"], reference={"steady state": df["k_star"].iloc[-1]})
```

English is the default language. Call `mn.set_lang("ko")`, or set the environment variable
`MONIAC_LANG=ko`, to label charts and messages in Korean. `mn.use_korean_font()` finds a font
that can draw Hangul.

## Change parameters

Constants given to `run()` apply to that run only, by name or keyed by the variable.
`set()` changes the model's default values:

```python
solow.run(saving_rate=0.3)                            # one run with another value
solow.run({s: 0.3})                                   # the same, keyed by the variable
thrifty = solow.copy("thrifty").set(saving_rate=0.3)  # a variant with a new default
thrifty.params["saving_rate"]
```

A `for` loop over values is a sensitivity study:

```python
fig, ax = plt.subplots()
for rate in [0.1, 0.2, 0.3, 0.4]:
    run = solow.run(saving_rate=rate)
    ax.plot(run.index, run["consumption"], label=f"s = {rate}")
ax.legend()
```

A parameter can change over time. Pass a function of time or a pandas Series:

```python
policy = solow.run(saving_rate=lambda t: 0.2 if t < 50 else 0.3)
policy["k"].iloc[-1]
```

A `data` variable reads a time series at every step:

```python
store = mn.Model("store", stop=10, time_unit="week")
sales_data = store.data("demand", unit="units/week")
on_hand = store.stock("stock_on_hand", 100, unit="units")
store.flow("deliveries", 20, target=on_hand, unit="units/week")
store.flow("sales", sales_data, source=on_hand, unit="units/week")

weekly = pd.Series([20, 20, 30, 30, 30], index=[0, 2, 4, 6, 10])
store.run(data={sales_data: weekly})[on_hand].iloc[-1]
```

## Run many at once

An array of values runs an ensemble, every run in one vectorised pass, as NumPy
broadcasting does. The result is an `Ensemble`, a time × variable × run array:

```python
runs = solow.run(saving_rate=np.linspace(0.1, 0.4, 4))
runs.final("consumption")                 # the final values, next to the parameters
runs.plot("consumption")                  # one line per run
np.asarray(runs).shape                    # (times, variables, runs)

for params, run in runs.runs():           # every run as an ordinary table
    print(f"s = {params['saving_rate']:.1f}: consumption {run['consumption'].iloc[-1]:.3f}")
```

`monte_carlo` draws the parameters from distributions. Each distribution is
`("uniform", lo, hi)`, `("normal", mean, sd)`, `("lognormal", mu, sigma)`,
`("triangular", lo, mode, hi)` or `("choice", [values])`:

```python
mc = solow.monte_carlo(
    {s: ("uniform", 0.15, 0.35), "depreciation": ("normal", 0.05, 0.005)},
    n=500,
)
mc.quantiles("y").iloc[-1]                     # 5%, 25%, 50%, 75%, 95% at the end
mc.probability("y", lambda v: v > 2)            # share of runs that end above 2
mc.sensitivity("y")                            # rank correlation with each parameter
mc.plot("y")                                   # a fan chart
mc.to_long().head()                            # tidy table for pandas or seaborn
mc.to_polars().head()                          # the same table in polars
```

`sweep` runs every combination of the values it gets, as one ensemble that remembers
the grid. `sel` picks runs by their parameter values, and `to_xarray` gives a Dataset with
one dimension per swept constant:

```python
grid = solow.sweep(saving_rate=[0.1, 0.2, 0.3], depreciation=[0.03, 0.05])  # 3 × 2 = 6 runs
grid.sel(saving_rate=0.2).plot("consumption")   # one line per depreciation rate
ds = grid.to_xarray()                           # dimensions: time, saving_rate, depreciation
ds["consumption"].isel(time=-1).to_pandas()     # final consumption, saving_rate × depreciation
```

`solow.sweep("saving_rate", [0.1, 0.2, 0.3])` varies one constant. `mn.sample` returns
the parameter sets of a Monte Carlo study without running the model.

## Dimensions

A model of several regions or age groups has the same equations for each of them. A
dimension names the groups once, and a variable with `dims=` holds one value for each
element:

```python
cities = mn.Model("cities", stop=50, time_unit="year")
region = cities.dim("region", ["seoul", "busan"])
age = cities.dim("age", ["0-14", "15-64", "65+"])

people = cities.stock(
    "population",
    pd.DataFrame([[1.0, 6.5, 1.8], [0.3, 2.2, 0.8]], index=region.elements, columns=age.elements),
    dims=[region, age],
    unit="million people",
)
mortality = cities.const("mortality", {"0-14": 0.0003, "15-64": 0.002, "65+": 0.04}, dims=age, unit="1/year")
deaths = cities.flow("deaths", people * mortality, source=people, unit="million people/year")
deaths.dims                                  # ('region', 'age'), the dimensions of its equation
```

A value is a number for every element, or values by element: a dictionary, a pandas Series
or DataFrame, or an array in the order of the dimensions. Operations match values by the
name of their dimensions, not by their position, so `people * mortality` multiplies every
region by the mortality of each age group. `sum`, `mean`, `min`, `max` and `prod` take
dimensions away, and `sel` and `isel` pick an element:

```python
cities.aux("by_region", people.sum("age"), unit="million people")    # dimension: region
cities.aux("total", people.sum(), unit="million people")             # one number
cities.aux("old_share", people.sel(age="65+") / people.sum("age"))   # dimension: region
```

A dictionary of expressions defines a variable part by part, an element at a time:

```python
cities.aux("weight", {"seoul": 1.0, "busan": people.sel(region="busan").sum() / 10}, dims=region)
```

The result has one column for each element. `sd.get` collects the columns of a variable,
`sd.plot` draws them and `to_xarray` keeps the dimensions:

```python
result = cities.run()
result["population[seoul,65+]"].iloc[-1]     # a column for each element
result.sd.get("population").head()           # one table, the columns indexed by region and age
result.sd.plot("by_region")                  # one line for each region
result.sd.to_xarray()["population"].dims     # ('time', 'region', 'age')
```

One axis shows up to 24 lines, the eight colours solid, then dashed, then dotted. Of more
elements `sd.plot` draws the first 24, and the legend says how many there are; name the
columns you want to see others.

A run changes a constant for every element, for some of them or for one, and an array for
one element runs an ensemble:

```python
cities.run(mortality=0.01)                              # every age group
cities.run({mortality: {"65+": 0.05}})                  # one age group, the others stay
runs = cities.run({"mortality[65+]": [0.03, 0.04, 0.05]})
runs.to_xarray()["population"].dims          # ('time', 'run', 'region', 'age')
```

Units, loops, `equilibrium()`, `explain()` and the simulator work as they do without
dimensions: a variable has one unit, and the loops are listed once for each variable, not
for each element. A dimension, an element or a shape that does not fit raises
`mn.DimensionError` with the name of the variable. In SD-Markdown the same model is written
with [`dim` lines and subscripts](language.md#dimensions), and
[`regional_migration`](library.md) in the library is a complete example.

## Modules and macros

A module is a part of a model with a name of its own. Write the structure once as a class,
with the ports it takes and gives, and add it under as many names as the model needs:

```python
class StockManagement(mn.Module):
    """One stage of a supply chain."""

    inputs = ("demand",)
    outputs = ("orders", "inventory")

    def build(self, demand, delay=2):
        inventory = self.stock("inventory", 12, unit="cases")
        supply = self.stock("supply_line", 8, unit="cases")
        expected = self.aux("expected", mn.smooth(demand, 2))
        orders = self.aux("orders", mn.maximum(0, expected + (12 - inventory) / 4 + (expected * delay - supply) / 4))
        self.flow("ordering", orders, target=supply)
        self.flow("arrivals", supply / delay, source=supply, target=inventory)
        self.flow("shipments", mn.minimum(demand, inventory), source=inventory)

chain = mn.Model("chain", stop=40, time_unit="week")
demand = chain.aux("customer_demand", 4 + mn.step(4, 5))
for name in ["retailer", "wholesaler", "distributor", "factory"]:
    demand = StockManagement(chain, name, demand=demand).orders     # each stage orders from the next

chain.modules                                    # the four modules by name
chain.run()["factory.inventory"].min()           # a variable of a module, by its path
```

Every input is a keyword argument: an expression of the model outside the module. `build`
adds the variables with `self.stock`, `self.flow`, `self.aux` and the other methods of a
model. A variable of a module has the module's name, a dot and its own name
(`retailer.orders`) in results, equations and overrides, and a module inside a module adds
a level (`mn.Module(plant, "line1")` gives `plant.line1.buffer`). A module changes names
only: the model computes what the same equations give without modules, and a variable of
one module may use any variable of another.

A whole model can be a module. `Model.module` takes the id of a library model, the path of
a model file or a `Model`, and each keyword argument replaces a constant or an auxiliary
of it with an equation of the model around it:

```python
growth = mn.Model("growth", stop=150, dt=0.25, method="rk4", time_unit="year")
labour = growth.module("labour", "population")
economy = growth.module("economy", "solow_growth", population_growth=labour.growth_rate)
growth.aux("total_output", economy.y * labour.population)
growth.run({"labour.birth_rate": 0.02})["economy.k"].iloc[-1]
growth.diagram()                       # each module is one box with its ports
growth.diagram(expand="economy")       # the inside of one module
```

The library model [`solow_population`](library.md) is this model as a file.

A macro is a function of your own with stocks inside. Describe it once, and every call
gets its own copy of the stocks, as every call of `mn.smooth` does:

```python
def adjust(body, x, tau):
    level = body.stock("level", x)
    body.flow("change", (x - level) / tau, target=level)
    return level

ADJUST = chain.macro("ADJUST", adjust)
chain.aux("slow_view", ADJUST(chain["customer_demand"], 8))
chain.aux("fast_view", ADJUST(chain["customer_demand"], 2))       # a second, independent state
```

`m.save("chain.md")` keeps every module and macro, and reading the file gives the same
model. In SD-Markdown they are [blocks](language.md#modules-and-macros). `m.to_xmile()`
writes them as the models and macros of XMILE, and
[the import guide](howto/import-vensim.md#to-xmile) says what it refuses.

The structures that most models share are modules that come with moniac. The
[structure catalog](patterns/index.md) has one function for each, from goal seeking and
delays to an aging chain, and `pt.stock_management` is the stage above with a unit on every
variable and its numbers as constants:

```python
from moniac import patterns as pt

beer = mn.Model("beer_game", stop=40, dt=0.25, time_unit="week")
incoming = beer.aux("customer_demand", 4 + mn.step(4, 5), unit="cases/week")
for name in ["retailer", "wholesaler", "distributor", "factory"]:
    stage = pt.stock_management(beer, name, demand=incoming, delay=2, adjustment_time=4)
    incoming = stage.orders
beer.check()                                        # [] : every unit fits
beer.run({"retailer.delay": 4})["factory.orders"].max()
pt.catalog()                                        # the structures, as a table
```

## Step through a run

A `Simulator` is a run you advance yourself. A `for` loop over it steps through the run,
so a policy is ordinary Python, with `if`, `max` and anything else, because inside the
loop every variable has a value:

```python
sim = solow.simulator()
for t in sim:                    # one dt per turn of the loop
    if t == 50:
        sim[s] = 0.3             # a policy change at t = 50
sim.history[k].iloc[-1]
sim.changes                      # the log of changes
```

`sim.steps(every=1)` takes one turn per time unit. Here a rule places the orders in the
stock management model every week:

```python
beer = mn.load("stock_management")
sim = beer.simulator()
sim["use_manual_orders"] = 1
for week in sim.steps(every=1):
    gap = 12 - sim["net_inventory"]
    sim["manual_orders"] = max(0, sim["customer_demand"] + gap / 2)
sim.history["total_cost"].iloc[-1]
```

A `DecisionGame` runs the same kind of rule, or a person, or a language model, one period
at a time and keeps the score:

```python
game = mn.DecisionGame.from_model(mn.load("stock_management"))
game.observation()             # what the player sees


def anchor_and_adjust(obs, t):
    gap = 12 - obs["net_inventory"]
    return max(0, obs["customer_demand"] + gap / 2)


game.play(anchor_and_adjust)   # the rule plays every round
game.score                     # total cost: lower is better
game.log.head()                # one row per round
```

In Jupyter, `game.widget()` lets you play it yourself, and `mn.llm.LLMAgent` lets Claude
play it.

## Structure: loops and diagrams

```python
solow.loops()              # R1, B1 ...: polarity, length and path of every loop
solow.links()              # every causal link with its polarity
solow.diagram()            # stock-and-flow diagram in system dynamics notation (SVG)
solow.diagram(run=True)    # with a small graph of the run in every variable
solow.diagram("cld")       # causal loop diagram of the same model
```

A diagram looks for a free place for every variable and for curves that cross little. With
more than 1,000 variables and links together it does not search: the variables stand in
rows in the order of the model, and links may run over names. Every variable and link is
still drawn. Below that size, a diagram compares each link with the links before it at most
3 billion times. A causal loop diagram of closely connected variables reaches this at about
300 links; the links after that still keep clear of names, but may cross more of the
others. For a large model, `expand=` and modules, or `positions=`, give a better view.

A causal loop diagram can also be written on its own, without equations:

```python
rates = mn.cld("""
interest_rate -> investment (-)
investment -> income (+)
income -> interest_rate (+, delay)
""")
rates.loops()
rates.diagram()
```

`m.studio()` opens the model in your browser, with a slider for every constant and a time
player. It runs on your computer only (127.0.0.1) and returns an object you can stop:

```python
studio = solow.studio()
studio.url
studio.stop()
```

In Jupyter, `m.explore()` puts sliders under a chart instead.

## Steady states

```python
eq = solow.equilibrium()
eq                    # <Equilibrium found: k=5.58431; stable>
eq.stocks["k"]
eq.stability          # "stable", "stable, damped oscillation", "unstable" ...
eq.eigenvalues
```

## Thought experiments

A model file can declare thought experiments: a question, the parameters that change and
the variables to watch. They run against the baseline:

```python
[e["id"] for e in solow.experiments]
result = solow.experiment("golden_rule")
result.question
result.table()               # baseline and scenario side by side
result.plot("consumption")
```

`mn.Experiment` compares scenarios you define in code:

```python
ex = mn.Experiment(solow, stop=200)
ex.add("baseline").add("thrifty", saving_rate=0.35).add("spendthrift", saving_rate=0.1)
result = ex.run()
result.table([k, "consumption"])
result["thrifty"].tail()     # the run of one scenario
```

## Fit the model to data

`calibrate` estimates constants by fitting the model to observed data. Here a logistic
model of Korea's population is fitted to the census series for 1960–2024, which ships with
the repository. The data column and the stock share the name `population`:

```python
data = pd.read_csv("examples/data/korea_population.csv", index_col="year")

korea = mn.Model("korea", start=1960, stop=2024, dt=0.25, time_unit="year")
initial = korea.const("initial_population", 25e6, unit="people")
rate = korea.const("growth_rate", 0.03, unit="1/year")
capacity = korea.const("capacity", 55e6, unit="people")
people = korea.stock("population", initial, unit="people")
korea.flow(
    "net_growth", rate * people * (1 - people / capacity), target=people, unit="people/year"
)

fit = mn.calibrate(
    korea, data, {rate: (0.005, 0.1), capacity: (30e6, 100e6), initial: (20e6, 30e6)}
)
fit.params             # the estimates
fit.stats              # RMSE, MAPE, R² and Theil's inequality statistics
fit.plot()             # the fitted run against the data
```

The data index is model time, or dates, which are converted to decimal years. To check
any run against data, use `df.sd.fit(data)` or `mn.fit_table`.

The data connectors return pandas Series for FRED, the World Bank, the Bank of Korea (ECOS)
and Statistics Korea (KOSIS). They need a network connection, and FRED, ECOS and KOSIS
also need a free key of your own in `FRED_API_KEY`, `ECOS_API_KEY` or `KOSIS_API_KEY`:

```python
gdp = mn.data.fred("GDPC1")                          # US real GDP
korea_population = mn.data.worldbank("SP.POP.TOTL", "KOR")
base_rate = mn.data.ecos("722Y001", "M", "202001", "202412", "0101000")
```

## Search for a policy

`optimize` finds the constants that minimise or maximise an objective, given as a function
of the result table or as a string such as `"final:consumption"`, `"mean:unemployment"`,
`"max:debt_ratio"`, `"sum:cost"` or `"at:2050:CO2"`. Maximising long-run consumption in the
Solow model finds the golden rule, a saving rate equal to the capital share:

```python
best = mn.optimize(solow, "final:consumption", {s: (0.05, 0.9)}, maximize=True)
best.params["saving_rate"], solow.params["capital_share"]
```

`backcast` works back from targets in the future. Here it finds the annual spending that
leaves 5,000 in wealth at age 95:

```python
plan = mn.load("retirement_wealth")
back = mn.backcast(plan, {"wealth": (95, 5000)}, {"annual_spending": (4000, 9000)})
back.controls
back.achieved
```

With `knots=[...]` the control becomes a path through those times instead of one value.

## Method chains

The functions for delays and smoothing are also methods of every variable and expression,
as `s.rolling(4).mean()` is in pandas. A method builds the same equation as the function
of the same name with the expression as its first argument, so `demand.smooth(4)` is
`mn.smooth(demand, 4)`, and a chain reads from left to right in the order of the
calculation:

```python
chain = mn.Model("chain", stop=40, dt=0.25, time_unit="week")
demand = chain.aux("demand", 100 + mn.step(20, 5), unit="units/week")
expected = chain.aux("expected_demand", demand.smooth(4), unit="units/week")
growth = chain.aux("demand_growth", demand.smooth(2).trend(5), unit="1/week")
inventory = chain.stock("inventory", 400, unit="units")
desired = chain.const("desired_inventory", 400, unit="units")
adjustment = chain.const("adjustment_time", 2, unit="week")
orders = chain.aux(
    "orders", expected + ((desired - inventory) / adjustment).clip(0), unit="units/week"
)
chain.flow("arrivals", orders.delay(3, order=3), target=inventory, unit="units/week")
chain.flow("sales", demand, source=inventory, unit="units/week")
chain.check()
expected.equation   # 'SMOOTH(demand, 4)'
orders.equation     # 'expected_demand + MAX((desired_inventory - inventory) / adjustment_time, 0)'
```

The methods are `smooth`, `delay`, `delay_fixed`, `trend`, `forecast`, `initial`, `npv`,
`sample_if` and `clip`. `clip` takes a lower and an upper limit, as `numpy.clip` does, and
either may be left out: `x.clip(0)` keeps `x` from going below zero.

`with_params` changes constants in a copy and leaves the model as it is, where `set`
changes the model itself. It takes the same arguments as `set`:

```python
cautious = chain.with_params(desired_inventory=600)
chain.params["desired_inventory"], cautious.params["desired_inventory"]   # (400.0, 600.0)
chain.with_params(adjustment_time=4).run()[inventory].iloc[-1]
```

Calibration, optimisation and backcasting are methods of the model too, like `sweep`,
`monte_carlo` and `equilibrium`. `m.calibrate(data, params)` is
`mn.calibrate(m, data, params)` and takes the same keywords. No analysis changes the model
it receives:

```python
fit = korea.calibrate(
    data, {rate: (0.005, 0.1), capacity: (30e6, 100e6), initial: (20e6, 30e6)}
)
fitted = korea.with_params(fit.params)   # korea keeps its own values
best = solow.optimize("final:consumption", {s: (0.05, 0.9)}, maximize=True)
back = plan.backcast({"wealth": (95, 5000)}, {"annual_spending": (4000, 9000)})
```

The results of these analyses and of `equilibrium` share four members. `summary()` gives a
headline and short tables, which a notebook shows as HTML. `to_frame()` gives the values
found as a table, one row per constant with its bounds, and `plot()` draws the result.
`model` is the model behind the result.

```python
fit.summary()                # the estimates and the fit statistics
best.to_frame()              # value, lower and upper bound of each constant
back.plot()                  # the run with the policy, the targets as diamonds
solow.equilibrium().plot()   # the eigenvalues in the complex plane
```

Where two results used different names for the same thing, both names now work: `fit.run`
is `fit.simulated`, the run with the estimates, and `back.params` is `back.controls`, the
policy found. The `model` of a calibration is a copy with the estimates; for the other
analyses it is the model analysed.

## Test the model

```python
mn.dt_test(solow)              # rerun with half the time step: are the results stable?
mn.extreme_conditions(solow)   # extreme parameter values: NaN, infinity or negative stocks?
```

## Draft a model with Claude

`mn.llm.generate` asks Claude for a model, then parses, runs and unit-checks the reply and
sends any problems back for repair. It needs `pip install "moniac[llm]"` and credentials:
sign in with `ant auth login` or set `ANTHROPIC_API_KEY`.

```python
from moniac import llm

draft = llm.generate("Household debt, house prices and consumption")
draft.problems           # [] when the model parsed, ran and passed the unit check
draft.model.loops()
```

## Jupyter

`%load_ext moniac` adds two cell magics. `%%sd` turns a cell of SD-Markdown into a model,
and `%%cld` into a causal loop diagram:

```text
%load_ext moniac

%%sd bathtub --run
stock water = 50 [L]
flow inflow: -> water = 5 [L/min]
flow drain: water -> = water / 10 [L/min]
@sim stop=60 dt=0.25
```

`--run` also runs the model and plots the stocks, and `--diagram` draws it. Install the
extras for sliders and games with `pip install "moniac[jupyter]"`.

## The command line

The `moniac` command runs without Python code:

```bash
moniac list                          # the library models
moniac run solow_growth > solow.csv  # a run as CSV
moniac studio solow_growth           # the studio in your browser
moniac studio my_model.md --lang ko --port 8800 --no-browser
uvx moniac studio bathtub            # try it without installing
```

## Errors

Every error moniac defines derives from `mn.MoniacError`, and the message names the
variable or the line at fault:

```python
try:
    mn.parse("stock x = y [units]").run()
except mn.MoniacError as error:
    print(type(error).__name__, error)   # UndefinedNameError 'y' is not defined (used in 'x').
```

The [API reference](reference.md#errors) lists every error class.
