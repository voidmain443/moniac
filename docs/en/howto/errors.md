# Common errors and what they mean

This page lists the errors and warnings that moniac users meet most often, with the message
each one prints and the usual fix. Every message names the line, the variable or the
function at fault. After `mn.set_lang("ko")` the messages are in Korean.

## How errors are reported

Every error moniac defines derives from `mn.MoniacError`, so one `except` clause catches
them all:

| Class | Raised when |
|---|---|
| `mn.ParseError` | A line of a model file cannot be read; `error.line` holds its number |
| `mn.EquationError` | An equation has a syntax error, syntax moniac does not accept, or the wrong number of arguments |
| `mn.UndefinedNameError` | An equation uses a name or a function that does not exist |
| `mn.AlgebraicLoopError` | Variables depend on each other in a circle with no stock in between |
| `mn.ModelError` | Another problem of structure, such as a constant that uses a variable |
| `mn.SimulationError` | A run cannot start or go on, for example without a data series it needs |
| `mn.SimulationWarning` | A warning, not an error: the run produced NaN or infinity |
| `mn.data.DataSourceError` | A data service did not answer, turned the request down or did not accept the API key |

A model file is read line by line, so `mn.load` and `mn.parse` report at once a line they
cannot read and an equation with a syntax error, with the line's number in the message and
in `error.line`. Names and the number of arguments are checked when the model is compiled,
at the first `m.run()`, `m.check()` or `m.loops()`. A model built in Python has its
equations checked then too, so it reports a syntax error or a mistyped name only then.

```python
import warnings

import moniac as mn
```

## Parse errors

```python
try:
    mn.parse("""
stock inventory = 100 [units]
flow production -> inventory = 10 [units/week]
@sim stop=10
""")
except mn.ParseError as error:
    print(error)    # line 3: cannot read this definition: flow production -> inventory = ...
```

A flow needs a colon after its name: `flow production: -> inventory = 10 [units/week]`.
The same message appears for a missing `=`, a unit outside its brackets or a keyword
misspelt. When a name is defined twice the message gives both lines:
`'demand' is defined twice (lines 4 and 9)`.

Settings, units and the points of a lookup have messages of their own, such as
`line 1: 'fast' is not an integration method; use one of euler, rk2, ...` for
`@sim method=fast`.

## Equation errors

```python
m = mn.Model("shop", stop=10, time_unit="week")
inventory = m.stock("inventory", 100, unit="units")
m.aux("gap", "desired - (inventory", unit="units")
try:
    m.run()
except mn.EquationError as error:
    print(error)    # equation of 'gap' has a syntax error: desired - (inventory ('(' was never closed)
```

| Message | Meaning and fix |
|---|---|
| `has a syntax error` | The text is not a valid expression: a bracket, an operator or a comma is missing. |
| `has a number that is not written in decimal: 0x10` | Numbers are decimal, such as `16`, `0.25`, `1_000` or `1e-3`. Hexadecimal, octal and binary numbers and doubled underscores (`1__0`) are refused. |
| `uses unsupported syntax (call)`, `(Attribute)` ... | The equation uses Python syntax that model equations do not allow, such as methods (`inventory.max()`), keyword arguments, strings or list comprehensions. Equations allow numbers, names, arithmetic, comparisons and calls to the built-in functions and table functions. [Why models are text](../explanation/models-as-text.md#safe) explains the rule. |
| `SMOOTH() takes 2 argument(s) but got 1` | The function was called with the wrong number of arguments; the [function list](../language.md#built-in-functions) gives them. |
| `SMOOTH() in 'y' cannot take a comparison as argument 2 (a time)` | Equations have no keyword arguments: `SMOOTH(x, time=3)` reads as `SMOOTH(x, time = 3)`, a comparison. Write the arguments in order, `SMOOTH(x, 3)`, as the message shows. The smoothing and delay functions, `TREND`, `FORECAST` and `NPV` refuse a comparison as a time, an initial value, an order or a rate. |
| `unknown function 'SMOTH' in 'r'. Did you mean 'SMOOTH', ...?` | No function has that name; the message suggests the closest ones. |
| `'coverage_tme' is not defined (used in 'sales'). Did you mean 'coverage_time'?` | A variable name is misspelt or the variable was never defined. |

## Expressions in Python

Equations written with Python operators have no value while the model is being built, so
Python's `if`, `and`, `or`, `min`, `max` and the `math` module raise a `TypeError` that names
the function to use instead:

```python
try:
    if inventory > 50:
        pass
except TypeError as error:
    print(error)    # 'inventory > 50' has no True/False value while the model is being built ...
```

Use `mn.where(condition, a, b)` for `if`, `&`, `|` and `~` for `and`, `or` and `not` (with
parentheses around each comparison), `mn.minimum` and `mn.maximum` for `min` and `max`, and
`mn.exp`, `mn.log` ... or NumPy's functions for `math`. A rule that needs real Python can
run inside a model through `@mn.vectorize`; see the
[Python guide](../python.md#python-functions-in-equations).

## Algebraic loops

An algebraic loop is a set of auxiliaries that depend on each other in a circle, with no
stock to hold a value from one step to the next. Here income depends on consumption and
consumption on income:

```python
econ = mn.Model("economy", stop=20, time_unit="year")
investment = econ.const("investment", 20, unit="dollars/year")
mpc = econ.const("propensity_to_consume", 0.8, unit="1")
income = econ.aux("income", "consumption + investment", unit="dollars/year")
econ.aux("consumption", "propensity_to_consume * income", unit="dollars/year")
try:
    econ.run()
except mn.AlgebraicLoopError as error:
    print(error)    # ... without a stock: consumption → income → consumption. Put a stock, ...
```

There are two ways out. Solve the equations by hand and write the reduced form, as the
Godley–Lavoie SIM model in the library does: here `income = investment / (1 - mpc)`. Or
put a delay on the loop, which is often the more realistic model: households adjust
consumption to income over time. The delay needs its own initial value, because its input
is not known before the loop has been computed:

```python
econ.aux("consumption", mpc * mn.smooth(income, 1, initial=100), unit="dollars/year")
econ.run()["income"].iloc[-1]     # 100.0
```

A similar message, `initial values depend on each other in a circle`, means that the
initial values form such a circle; give one of them a number.

## Other structure errors

| Message | Meaning and fix |
|---|---|
| `constant 'c' may only use numbers and other constants, but uses 's'` | A constant cannot change during the run. Declare it with `m.aux`. |
| `'drain_tme' is not a constant, lookup or data variable of this model. Did you mean 'drain_time'?` | `m.run(...)` received a name it cannot set: a typo, or a variable that is not a constant. |
| `data variable 'demand' has no series` | The model has a `data` variable and the run got no series for it: `m.run(data={"demand": series})`. |
| `flow 'f' connects to 'x', which is not a stock` | A flow's `source` or `target` must be a stock. |
| `method 'rk45' cannot run a model with random functions` | Adaptive solvers need a model without step-based functions; see [Choose an integrator](integrator.md). |

## Unit problems

Unit problems do not stop a run. `m.check()` returns them as a list, and an empty list
means the units are consistent:

```python
shop = mn.Model("shop", stop=10, dt=0.25, time_unit="week")
stock_on_hand = shop.stock("stock_on_hand", 50, unit="units")
demand = shop.const("demand", 10, unit="units/week")
coverage_time = shop.const("coverage_time", 4, unit="week")
shop.aux("desired_stock", demand * coverage_time, unit="units/week")
shop.flow("sales", demand, source=stock_on_hand, unit="units")
for issue in shop.check():
    print(issue.level, issue.code, issue.message)
```

`desired_stock` is declared in units per week, but demand times a time gives units; `sales`
is declared in units, but a flow out of a stock in units must be in units per week. Each
issue has a `level` (`warning` or `info`), a `code`, the `name` of the variable and the
`message`:

| Code | Meaning |
|---|---|
| `unit_mismatch` | The declared unit differs from the unit the equation gives. |
| `unit_add` | Two terms with different units are added, subtracted or compared. |
| `unit_flow` | A flow's unit is not its stock's unit per time unit. |
| `unit_dimensionless` | A function such as `EXP` or `LN` received a value with a unit. |
| `unit_expect` | A delay or smoothing time is not in time units. |
| `unit_missing` | (info) A variable has no unit, so the checks around it are skipped. |
| `flow_unconnected` | (info) A flow is not connected to any stock. |

Fix the equation when the units point to a real mistake, and the declared unit when the
equation is right. A conversion constant with its own unit, such as
`const days_per_week = 7 [day/week]`, makes a hidden conversion visible.

## NaN and infinity

A run that produces NaN (not a number) or infinity goes on, and moniac warns with a
`SimulationWarning` that names the first variable and the time:

```python
store = mn.Model("store", stop=10, dt=0.25, time_unit="week")
on_hand = store.stock("on_hand", 50, unit="units")
orders = store.aux("orders", mn.step(10, 2), unit="units/week")      # 0 before week 2
store.aux("coverage", on_hand / orders, unit="week")
with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    store.run()
print(caught[0].message)    # simulation produced NaN or infinity: 'coverage' at time 0
```

The usual causes are a division by a value that reaches zero, the logarithm or square root
of a negative value, an exponential that overflows, and a step too long for the model,
which makes the run grow without limit. For a ratio whose denominator can be zero, `mn.xidz`
gives the value to use in that case and `mn.zidz` gives 0:

```python
store.aux("coverage", mn.xidz(on_hand, orders, 99), unit="week")   # 99 weeks while orders are 0
store.run()["coverage"].iloc[0]     # 99.0
```

To stop at the first NaN instead of finishing the run, turn the warning into an error:

```python
with warnings.catch_warnings():
    warnings.simplefilter("error", mn.SimulationWarning)
    store.run()
```

`mn.extreme_conditions(m)` runs the model with every constant set to 0 and to ten times its
value, and lists the cases that produce NaN, infinity or negative stocks. A model that
passes it is safer to hand to students with sliders.

## Data services

The functions of `mn.data` call FRED, the World Bank, ECOS and KOSIS over the network, so
their errors come from outside the model:

| Message | Meaning |
|---|---|
| `FRED needs an API key, and each person uses their own: set FRED_API_KEY or pass api_key= ...` | A `ValueError`: moniac found no key and sent nothing |
| `FRED did not accept the API key (...)` | A `DataSourceError`: the service does not know the key |
| `FRED did not accept the request (...): 400 Bad Request for https://...` | A `DataSourceError`: the request is wrong, for example a series that does not exist |
| `api.worldbank.org did not respond after 3 attempts (...)` | A `DataSourceError`: the service is down or slow, or the computer has no way to it |
| `ECOS error: INFO-200 ...` | A `ValueError`: the service has no such data |

moniac ships no key: each person gets their own from the service, free of charge.
[Get API keys for the data services](data-keys.md) says where the keys come from and how to
set them, and lists [every error with what to do](data-keys.md#errors-and-what-to-do).

## In a browser kernel

The [practice guides](../guides.md) also run in JupyterLite, where Python is Pyodide inside
the browser. A browser kernel cannot open network connections or start a server, so three
features raise a `mn.MoniacError` there that says what to use instead:

| Call | Message | Use instead |
|---|---|---|
| `mn.data.worldbank(...)`, `fred`, `ecos`, `kosis` | `World Bank cannot be reached from a kernel that runs in the browser. ...` | A saved file read with pandas; the guides use the snapshots in `examples/data/`, which the browser site has in its folder `data/` |
| `m.studio()` | `The studio is a server on your own computer, so it cannot start in a kernel that runs in the browser. ...` | `m.explore()` for sliders, `m.diagram(run=m.run())` for the diagram with a run |
| `moniac.llm.generate(...)`, `LLMAgent` | `moniac.llm cannot call Claude from a kernel that runs in the browser. ...` | A computer of your own, or a client of your own passed as `client=` |

Everything else works as on a computer: models, runs, analyses, charts, sliders and games.
