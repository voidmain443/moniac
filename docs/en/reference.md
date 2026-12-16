# API reference

Every function, class and method of moniac's public Python API, with its signature and
the description from its docstring. The page is generated from the code by
`scripts/gen_api_docs.py`, so it matches the version it was built from. For a
walk-through, start with the [Python guide](python.md); model files have their own
[SD-Markdown reference](language.md).

`mn` stands for `import moniac as mn`. Methods are listed by class: `Model.run` is called
as `m.run(...)` on a model `m`, and `df.sd` is the accessor on the result table that
`m.run()` returns.

## Building and inspecting a model { #model }

`stock`, `flow`, `aux`, `const`, `lookup` and `data` add a variable to the model and return it; `set` and `copy` return a model. A model gives its variables by name, `m["k"]`, `m["k", "y"]` or `m.k`, and iterating over it gives every variable.

### `mn.Model`

```python
mn.Model(
    name: str = 'model',
    *,
    start: Number = 0.0,
    stop: Number = 100.0,
    dt: Number = 1.0,
    saveper: Number | None = None,
    method: str = 'euler',
    time_unit: str | None = None,
    title: str | dict | None = None,
    description: str | dict | None = None,
    meta: dict | None = None,
)
```

A system dynamics model.

Build it in Python: every builder method returns a `Variable`, and
Python operators on variables write the equations:

```python
m = mn.Model("population", stop=100, dt=0.25, time_unit="year")
population = m.stock("population", 1000, unit="people")
birth_rate = m.const("birth_rate", 0.03, unit="1/year")
lifetime = m.const("lifetime", 70, unit="year")
m.flow("births", population * birth_rate, target=population, unit="people/year")
m.flow("deaths", population / lifetime, source=population, unit="people/year")
df = m.run()
```

A model read from a file (`moniac.load`) or from text (`moniac.parse`)
is the same object; `m["population"]` or `m.population` gives its variables.
Iterating over a model gives its variables in the order they were defined.

### `Model.stock`

```python
Model.stock(
    name: str,
    initial: Number | Expr | str = 0.0,
    *,
    unit: str | None = None,
    doc: str | None = None,
    inflows: Iterable[str | Variable] = (),
    outflows: Iterable[str | Variable] = (),
    net: Expr | str | None = None,
    label: str | dict | None = None,
) -> Variable
```

Add a stock (level) and return it.

`initial` is a number or an expression of constants. The stock changes by
the flows that name it as `target` (inflows) or `source` (outflows);
`inflows=`/`outflows=` attach flows from this side instead. `net=`
gives the rate of change directly, like Vensim `INTEG(net, initial)`.

### `Model.flow`

```python
Model.flow(
    name: str,
    equation: Number | Expr | str,
    *,
    source: str | Variable | None = None,
    target: str | Variable | None = None,
    unit: str | None = None,
    doc: str | None = None,
    label: str | dict | None = None,
) -> Variable
```

Add a flow from the stock `source` to the stock `target` and return it.

Leave `source` out for a flow that comes from outside the model and
`target` out for one that leaves it.

### `Model.aux`

```python
Model.aux(
    name: str,
    equation: Number | Expr | str,
    *,
    unit: str | None = None,
    doc: str | None = None,
    label: str | dict | None = None,
) -> Variable
```

Add an auxiliary variable, computed from other variables at every step, and return it.

### `Model.const`

```python
Model.const(
    name: str,
    value: Number | Expr | str,
    *,
    unit: str | None = None,
    doc: str | None = None,
    label: str | dict | None = None,
) -> Variable
```

Add a constant (parameter) and return it.

`value` is a number, or an expression of other constants that is computed
again whenever they change.

### `Model.lookup`

```python
Model.lookup(
    name: str,
    points: Iterable | None = None,
    *,
    x: Iterable[float] | None = None,
    y: Iterable[float] | None = None,
    unit: str | None = None,
    doc: str | None = None,
    extrapolate: bool = False,
    label: str | dict | None = None,
) -> Lookup
```

Add a table function and return it; call the result to use it in an equation.

Give the points as `[(x1, y1), (x2, y2), ...]`, as `x=` and `y=`
sequences, or as a pandas Series (index = x). Between points the output is
interpolated linearly; outside them it is held flat unless `extrapolate=True`.

### `Model.data`

```python
Model.data(
    name: str,
    series: pd.Series | None = None,
    *,
    unit: str | None = None,
    doc: str | None = None,
    label: str | dict | None = None,
) -> Variable
```

Add an input read from a time series (a pandas Series, interpolated in time).

Leave `series` out to supply it later with `run(data=...)`.

### `Model.add`

```python
Model.add(element: Element) -> Variable | Lookup
```

Add a ready-made `Element` (replaces one with the same name).

### `Model.remove`

```python
Model.remove(name: str | Variable) -> Model
```

Delete a variable.

### `Model.set`

```python
Model.set(values: Mapping | None = None, /, **kwargs) -> Model
```

Change the default value of constants: `m.set(birth_rate=0.04)`.

A number replaces the value; an expression of other constants makes the
constant a computed one. Keys of `values` may be variables.

### `Model.copy`

```python
Model.copy(name: str | None = None) -> Model
```

Independent copy of the model (optionally renamed).

### `Model.invalidate`

```python
Model.invalidate() -> Model
```

Forget the compiled form, so the next run compiles the model again.

The builder methods do this themselves. Call it after changing an element in
place, for example `m.elements["births"].equation = "..."`.

### `Model.params`

```python
Model.params  # property -> dict[str, float]
```

Current constant values (computed constants are evaluated).

### `Model.stocks`

```python
Model.stocks  # property -> list[str]
```

Names of the stocks.

### `Model.flows`

```python
Model.flows  # property -> list[str]
```

Names of the flows.

### `Model.auxiliaries`

```python
Model.auxiliaries  # property -> list[str]
```

Names of the auxiliary variables.

### `Model.constants`

```python
Model.constants  # property -> list[str]
```

Names of the constants.

### `Model.lookup_names`

```python
Model.lookup_names  # property -> list[str]
```

Names of the table functions.

### `Model.names`

```python
Model.names(kind: str | None = None) -> list[str]
```

Element names, optionally of one kind: `"stock"`, `"flow"`, `"aux"`,
`"const"`, `"lookup"` or `"data"`.

### `Model.elements`

```python
Model.elements  # property -> dict[str, Element]
```

Every element by name, in the order they were defined.

### `Model.units`

```python
Model.units  # property -> dict[str, str]
```

Unit of every element that has one.

### `Model.title`

```python
Model.title  # property -> str
```

Title from the front matter in the current language, else the name.

### `Model.description`

```python
Model.description  # property -> str | None
```

Description from the front matter in the current language.

### `Model.label`

```python
Model.label(name: str, lang: str | None = None) -> str
```

Display label for a variable in the current language.

### `Model.variables`

```python
Model.variables() -> pd.DataFrame
```

Table of all elements: kind, equation, unit and description.

### `Model.summary`

```python
Model.summary() -> str
```

One line with the number of stocks, flows, auxiliaries and constants.

### `Model.source`

```python
Model.source() -> str
```

The Python code generated for this model (for learning and debugging).

### `Model.functions`

```python
Model.functions  # property -> dict
```

Python functions (`vectorize`) the equations call, by name.

## Variables and equations { #variables }

Operators on variables build an `Expr`, and comparisons a `Condition`; moniac stores `str(expr)` as the equation. A variable is also a `str` equal to its name, so it works as a column name, a dictionary key or a chart label.

### `mn.Variable`

A model variable (stock, flow, auxiliary, constant or data).

The model methods `stock`, `flow`,
`aux`, `const` and
`data` return one; `m["name"]` and `m.name` return the
variable of a model read from a file.

A variable is also a string, its name, so it works wherever a name does: as a
column of a result (`df[rate]`), a dictionary key (`m.run(params={rate: 0.3})`)
or a chart label. Arithmetic operators build expressions instead of joining text.

**Attributes**

- `name`: The variable's name.
- `model`: The `Model` it belongs to.

### `Variable.kind`

```python
Variable.kind  # property -> str
```

`"stock"`, `"flow"`, `"aux"`, `"const"` or `"data"`.

### `Variable.equation`

```python
Variable.equation  # property -> str
```

The equation text: the initial value of a stock, the formula of a flow or auxiliary.

### `Variable.unit`

```python
Variable.unit  # property -> str | None
```

The unit given in the definition (None if there is none).

### `Variable.doc`

```python
Variable.doc  # property
```

The description given in the definition.

### `Variable.value`

```python
Variable.value  # property -> float
```

Current value of a constant (computed constants are evaluated).

### `Variable.source`

```python
Variable.source  # property -> Variable | None
```

For a flow: the stock it drains, or None when it comes from outside the model.

### `Variable.target`

```python
Variable.target  # property -> Variable | None
```

For a flow: the stock it fills, or None when it leaves the model.

### `Variable.inflows`

```python
Variable.inflows  # property -> list[Variable]
```

For a stock: the flows that fill it.

### `Variable.outflows`

```python
Variable.outflows  # property -> list[Variable]
```

For a stock: the flows that drain it.

### `Variable.element`

```python
Variable.element  # property
```

The `Element` that defines this variable.

### `mn.Expr`

An equation built from model variables with Python operators.

`+ - * / // % **`, unary minus and `abs()` give arithmetic; `< <= > >= == !=`
give conditions; `&`, `|` and `~` combine conditions (`and`, `or` and
`not` cannot be overloaded in Python). NumPy functions such as `np.exp` and
`np.where` also accept expressions. `str(expr)` is the equation text.

An expression has no value until the model runs, so `if expr:`, `float(expr)`
and Python's `min`/`max` raise an error that names the function to use instead.

### `mn.Condition`

The result of a comparison, for `where` and `& | ~`.

Comparing two model variables with `==` or `!=` also answers the plain
Python question "is this the same variable?" when it is used as `True`/`False`,
so variables work in lists (`x in [a, b]`) and as dictionary keys.

### `mn.Lookup`

A table function (Vensim lookup). Call it with an input to use it in an equation:

```python
effect = m.lookup("effect", [(0, 1.0), (1, 0.8), (2, 0.2)])
m.aux("births", population * birth_rate * effect(density))
```

Like a `Variable` it is also its name, so it works as a key of `params`.

**Attributes**

- `name`: The table function's name.
- `model`: The `Model` it belongs to.

### `Lookup.points`

```python
Lookup.points  # property -> tuple[tuple[float, float], ...]
```

The `(x, y)` points of the table.

### `mn.vectorize`

```python
mn.vectorize(fn: Callable, *, name: str | None = None)
```

Use a Python function inside model equations, as `numpy.vectorize` does.

The function receives plain numbers at every time step, so it can use `if`,
`for`, `min` and anything else Python offers:

```python
@mn.vectorize
def income_tax(income):
    if income <= 1200:
        return 0.06 * income
    return 72 + 0.15 * (income - 1200)

m.aux("tax", income_tax(income))
```

Called with model variables it returns an `Expr`; called with numbers it
simply runs, so it can be tested on its own. In ensemble runs it is called once
per run. A model that uses one cannot be saved to a model file, because the
function lives in Python.

### `vectorize.evaluate`

```python
vectorize.evaluate(*args)
```

Run the function at simulation time: floats for one run, arrays for an ensemble.

## Functions for equations { #functions }

Called with variables, these functions build an equation; the math functions called with numbers or arrays compute at once, as NumPy does. NumPy's own functions (`np.exp`, `np.maximum`, `np.where` ...) accept variables too. The [Python guide](python.md) maps every Vensim function to its name here.

### `mn.where`

```python
mn.where(condition, x, y)
```

`x` where `condition` holds, otherwise `y` (Vensim `IF THEN ELSE`).

### `mn.minimum`

```python
mn.minimum(x, y, *more)
```

The smaller value (Vensim `MIN`). Python's `min()` cannot compare expressions.

### `mn.maximum`

```python
mn.maximum(x, y, *more)
```

The larger value (Vensim `MAX`). Python's `max()` cannot compare expressions.

### `mn.clip`

```python
mn.clip(x, lower, upper)
```

`x` limited to the range from `lower` to `upper`.

### `mn.exp`

```python
mn.exp(x)
```

e to the power `x` (Vensim `EXP`).

### `mn.log`

```python
mn.log(x, base=None)
```

Natural logarithm (Vensim `LN`), or the logarithm to `base` (Vensim `LOG`).

### `mn.log10`

```python
mn.log10(x)
```

Base-10 logarithm (Vensim `LOG10`).

### `mn.sqrt`

```python
mn.sqrt(x)
```

Square root (Vensim `SQRT`).

### `mn.sin`

```python
mn.sin(x)
```

Sine of `x` in radians.

### `mn.cos`

```python
mn.cos(x)
```

Cosine of `x` in radians.

### `mn.tan`

```python
mn.tan(x)
```

Tangent of `x` in radians.

### `mn.arcsin`

```python
mn.arcsin(x)
```

Inverse sine.

### `mn.arccos`

```python
mn.arccos(x)
```

Inverse cosine.

### `mn.arctan`

```python
mn.arctan(x)
```

Inverse tangent.

### `mn.tanh`

```python
mn.tanh(x)
```

Hyperbolic tangent.

### `mn.sign`

```python
mn.sign(x)
```

-1, 0 or 1 by the sign of `x`.

### `mn.trunc`

```python
mn.trunc(x)
```

`x` without its fractional part (Vensim `INTEGER`).

### `mn.round`

```python
mn.round(x)
```

`x` rounded to the nearest whole number (Vensim `ROUND`).

### `mn.abs`

```python
mn.abs(x)
```

Absolute value (Vensim `ABS`); `abs(x)` works too.

### `mn.quantum`

```python
mn.quantum(x, q)
```

`x` rounded down to a multiple of `q` (Vensim `QUANTUM`).

### `mn.xidz`

```python
mn.xidz(a, b, x)
```

`a / b`, or `x` when `b` is zero (Vensim `XIDZ`).

### `mn.zidz`

```python
mn.zidz(a, b)
```

`a / b`, or 0 when `b` is zero (Vensim `ZIDZ`).

### `mn.interp`

```python
mn.interp(x, xp, fp=None)
```

Table function written in place (Vensim `WITH LOOKUP`), like `numpy.interp`.

`interp(x, [0, 1, 2], [1.0, 0.8, 0.2])` or `interp(x, [(0, 1.0), (1, 0.8), (2, 0.2)])`.
The output is held flat outside the table.

### `mn.time`

```python
mn.time  # Expr
```

The simulation time (Vensim `Time`), for use in equations: `mn.where(mn.time > 10, a, b)`.

### `mn.time_step`

```python
mn.time_step  # Expr
```

The time step of the run (Vensim `TIME STEP`), for use in equations.

### `mn.step`

```python
mn.step(height, start)
```

0 before `start`, then `height` (Vensim `STEP`).

### `mn.pulse`

```python
mn.pulse(start, width)
```

1 from `start` for `width` time units, else 0 (Vensim `PULSE`).

### `mn.ramp`

```python
mn.ramp(slope, start, end=None)
```

0 until `start`, then rising by `slope` per time unit until `end` (Vensim `RAMP`).

### `mn.pulse_train`

```python
mn.pulse_train(start, width, interval, end)
```

Pulses of `width` every `interval` from `start` until `end` (Vensim `PULSE TRAIN`).

### `mn.random_uniform`

```python
mn.random_uniform(low, high, seed=0)
```

A new uniform random number every step (Vensim `RANDOM UNIFORM`).

### `mn.random_normal`

```python
mn.random_normal(mean, sd, *, low=-inf, high=inf, seed=0)
```

A new normal random number every step, cut to `[low, high]` (Vensim `RANDOM NORMAL`).

### `mn.pink_noise`

```python
mn.pink_noise(mean, sd, correlation_time, seed=0)
```

Autocorrelated (first-order smoothed) noise (Vensim `PINK NOISE`).

### `mn.smooth`

```python
mn.smooth(x, time, *, order=1, initial=None)
```

Exponential smoothing of `x` over `time` (Vensim `SMOOTH`, `SMOOTH3`, `SMOOTHN`).

`order=3` gives a third-order smooth. `initial` sets the starting value
(default: the input's starting value), as Vensim `SMOOTHI` does.

### `mn.delay`

```python
mn.delay(x, time, *, order=1, initial=None)
```

Material delay of `x` with average delay `time` (Vensim `DELAY1`, `DELAY3`, `DELAYN`).

The output starts at the input's starting value unless `initial` is given.
`order=3` gives the third-order delay Vensim calls `DELAY3`.

### `mn.delay_fixed`

```python
mn.delay_fixed(x, time, initial)
```

`x` exactly `time` time units ago; `initial` before that (Vensim `DELAY FIXED`).

### `mn.trend`

```python
mn.trend(x, time, initial=0)
```

Fractional growth rate of `x`, averaged over `time` (Vensim `TREND`).

### `mn.forecast`

```python
mn.forecast(x, time, horizon)
```

`x` extrapolated `horizon` time units ahead from its trend (Vensim `FORECAST`).

### `mn.initial`

```python
mn.initial(x)
```

The value `x` had at the start of the run (Vensim `INITIAL`).

### `mn.npv`

```python
mn.npv(stream, rate, initial=0, factor=1)
```

Net present value of `stream` discounted at `rate` (Vensim `NPV`).

### `mn.sample_if_true`

```python
mn.sample_if_true(condition, x, initial)
```

`x` sampled whenever `condition` holds, held otherwise (Vensim `SAMPLE IF TRUE`).

## Loading and saving { #files }

Models come from the library, from files or from text, and are saved as Markdown documents.

### `mn.load`

```python
mn.load(name_or_path: str | PathLike[str]) -> Model
```

Load a model file (`.md`/`.sd`/`.mdl`) or a model from the built-in library.

### `mn.parse`

```python
mn.parse(text: str, name: str | None = None) -> Model
```

Read a model from moniac text or a Markdown document.

### `mn.parse_file`

```python
mn.parse_file(path) -> Model
```

Read a model from a `.md` / `.sd` file.

### `mn.read_vensim`

```python
mn.read_vensim(path_or_text, name: str | None = None) -> Model
```

Convert a Vensim `.mdl` file (path or text) into a `Model`.

### `Model.save`

```python
Model.save(path: str | PathLike[str]) -> None
```

Save as a Markdown model file (`.md`).

A model whose equations call Python functions (`vectorize`)
cannot be saved, because a model file holds no Python code.

### `Model.to_markdown`

```python
Model.to_markdown() -> str
```

A literate Markdown document with front matter and an `sd` block.

### `Model.to_text`

```python
Model.to_text() -> str
```

The model in the moniac language (equations only).

### `Model.from_text`

```python
Model.from_text(text: str, name: str | None = None) -> Model
```

Same as `moniac.parse`.

### `Model.from_file`

```python
Model.from_file(path: str | PathLike[str]) -> Model
```

Same as `moniac.parse_file`.

## Running and checking { #run }

`run` returns a pandas DataFrame indexed by time, or an `Ensemble` when a parameter is given several values.

### `Model.run`

```python
Model.run(
    params: Mapping | None = None,
    *,
    start: Number | None = None,
    stop: Number | None = None,
    dt: Number | None = None,
    saveper: Number | None = None,
    method: str | None = None,
    seed: int | None = 0,
    data: pd.DataFrame | Mapping | None = None,
    include_constants: bool = False,
    replicates: int | None = None,
    **overrides,
) -> pd.DataFrame | Ensemble
```

Simulate the model.

`m.run(saving_rate=0.3)` runs with one constant changed, so a `for` loop
over values is a sweep; an array value (`saving_rate=np.linspace(0.1, 0.4, 7)`)
runs all of them at once and returns an `Ensemble`.

**Parameters**

- `params`: Overrides for constants, lookups and data variables, keyed by name or by variable. A number replaces a constant; a list or array runs an *ensemble* (one run per value, all in one vectorised pass); a `pandas.Series` or a function of time makes the constant time-varying.
- `start`, `stop`, `dt`, `saveper`, `method`: Override the model's time settings. `method` is `"euler"`, `"rk2"` or `"rk4"`.
- `seed`: Seed for random functions (runs with the same seed are identical).
- `data`: A DataFrame or dict of Series for `data` variables.
- `include_constants`: Add a column for every constant to a single run's table (the values are also in `df.attrs["params"]`).
- `replicates`: Run this many copies at once (useful with random functions, which then draw independently for every copy). Returns an Ensemble.
- `**overrides`: Constants by name, the same as `params` (`m.run(saving_rate=0.3)`). A constant whose name is one of the options above goes in `params`.

**Returns**

pandas.DataFrame for a single run, `Ensemble` when any parameter
is an array.

### `Model.check`

```python
Model.check(units: bool = True) -> list[Issue]
```

Structural and unit checks; returns a list of issues (empty is good).

## Results { #results }

A single run is a DataFrame with the `df.sd` helpers; many runs are an `Ensemble`.

### `df.sd.plot`

```python
df.sd.plot(columns=None, **kwargs)
```

Line chart of the chosen columns (all stocks by default).

### `df.sd.phase`

```python
df.sd.phase(x: str, y: str, **kwargs)
```

Phase plot: `y` against `x`.

### `df.sd.at`

```python
df.sd.at(time: float) -> pd.Series
```

All variables at `time` (linear interpolation).

### `df.sd.units`

```python
df.sd.units() -> dict
```

Unit of every column that has one.

### `df.sd.fit`

```python
df.sd.fit(
    observed: pd.DataFrame | pd.Series,
    columns: Sequence[str] | None = None,
) -> pd.DataFrame
```

Fit statistics (RMSE, MAPE, Theil decomposition) against data.

### `df.sd.time_label`

```python
df.sd.time_label() -> str
```

Axis label for time, with the time unit: `"time (year)"`.

### `df.sd.to_long`

```python
df.sd.to_long() -> pd.DataFrame
```

Tidy table with columns `time, variable, value` (for seaborn, plotnine, polars).

### `df.sd.to_polars`

```python
df.sd.to_polars() -> pl.DataFrame
```

The table as a polars DataFrame, with time as the first column (needs `polars`).

### `mn.Ensemble`

```python
mn.Ensemble(
    times: ArrayLike,
    names: Iterable[str],
    values: ArrayLike,
    params: pd.DataFrame | None = None,
    meta: dict | None = None,
)
```

Many runs of one model, stored as a `time × variable × run` array.

### `Ensemble.n_runs`

```python
Ensemble.n_runs  # property -> int
```

Number of runs (also `len(ensemble)`).

### `Ensemble.shape`

```python
Ensemble.shape  # property -> tuple[int, int, int]
```

`(times, variables, runs)`: the shape of `values`.

### `Ensemble.runs`

```python
Ensemble.runs() -> Iterator[tuple[pd.Series, pd.DataFrame]]
```

Iterate over the runs: `for params, df in ens.runs(): ...`.

`params` is a Series with the values that set the run (its `name` is the
run number) and `df` is the run's result table, as `run` returns it.

### `Ensemble.run`

```python
Ensemble.run(i: int) -> pd.DataFrame
```

One member as an ordinary result table.

### `Ensemble.mean`

```python
Ensemble.mean(name: str) -> pd.Series
```

Mean of `name` across runs at every time.

### `Ensemble.quantiles`

```python
Ensemble.quantiles(
    name: str,
    q: Sequence[float] = (0.05, 0.25, 0.5, 0.75, 0.95),
) -> pd.DataFrame
```

Quantiles across runs at every time (columns are the quantiles).

### `Ensemble.at`

```python
Ensemble.at(time: float, name: str | None = None) -> pd.DataFrame | pd.Series
```

Values at `time` (linear interpolation) for every run.

### `Ensemble.final`

```python
Ensemble.final(name: str | None = None) -> pd.DataFrame | pd.Series
```

Final values of every run, next to the parameters that produced them.

### `Ensemble.probability`

```python
Ensemble.probability(
    name: str,
    predicate: Callable[[float], bool],
    at: str | float = 'final',
) -> float
```

Share of runs for which `predicate(value)` is true.

`at` is `"final"`, `"min"`, `"max"` or a time.

### `Ensemble.sensitivity`

```python
Ensemble.sensitivity(
    name: str,
    at: str | float = 'final',
    method: Literal['spearman', 'pearson', 'src'] = 'spearman',
) -> pd.Series
```

Correlation between each varied parameter and the output.

`method`: `"spearman"` (rank), `"pearson"` or `"src"`
(standardised regression coefficients).

### `Ensemble.varying`

```python
Ensemble.varying() -> list[str]
```

Parameters that differ between runs.

### `Ensemble.run_labels`

```python
Ensemble.run_labels() -> list[str]
```

A label per run: the value when one parameter varies, else `"a=1, b=2"`.

### `Ensemble.to_long`

```python
Ensemble.to_long() -> pd.DataFrame
```

Long table: `run, time, variable, value` (plus parameter columns).

### `Ensemble.to_polars`

```python
Ensemble.to_polars() -> pl.DataFrame
```

The long table of `to_long` as a polars DataFrame (needs `polars`).

### `Ensemble.plot`

```python
Ensemble.plot(name: str, kind: str = 'auto', **kwargs)
```

One line per run for small sweeps (up to 8 runs), otherwise a fan chart.

`kind="lines"` or `kind="fan"` forces the form.

## Structure and diagrams { #structure }

Feedback loops, causal links, stock-and-flow diagrams, the studio and causal loop diagrams.

### `Model.loops`

```python
Model.loops(**kwargs) -> pd.DataFrame
```

Feedback loops with their polarity (R = reinforcing, B = balancing).

### `Model.links`

```python
Model.links(**kwargs) -> pd.DataFrame
```

Causal links with their polarity.

### `Model.diagram`

```python
Model.diagram(
    kind: str = 'sfd',
    *,
    style: str = 'sketch',
    run=None,
    baseline=None,
    positions=None,
    lang: str | None = None,
    **kwargs,
)
```

Stock-and-flow (`"sfd"`) or causal loop (`"cld"`) diagram.

The default `style="sketch"` draws the model in system dynamics notation as
SVG: stocks as boxes, flows as pipes with valves, curved links marked with
their polarity, and R/B markers for the feedback loops. `run=` (a result,
or `True` to run the model) puts a small graph of each variable's behaviour
into the diagram and `baseline=` adds a second run in grey. A layout saved
from `studio` is used when there is one. `style="mermaid"` gives the
Mermaid text diagram (`direction=`, `constants=`, `polarity=`).

### `Model.studio`

```python
Model.studio(
    *,
    port: int | None = None,
    open_browser: bool = True,
    lang: str | None = None,
    **kwargs,
) -> Studio
```

Open the model in moniac studio, a page served from this computer.

The page shows the stock-and-flow diagram with a slider on every constant
and a small graph in every variable; moving a slider re-runs the model at
once, and a time player fills the stocks and runs the flows. Returns the
running `moniac.viz.studio.Studio`: `.url` is its address,
`.show()` embeds it in a local notebook and `.stop()` ends it. Other
keywords go to `run`.

### `Model.explore`

```python
Model.explore(
    params: Iterable[str] | None = None,
    watch: Iterable[str] | None = None,
    **kwargs,
) -> Explorer
```

Sliders for constants that re-run the model and redraw it (Jupyter).

`params` names the constants to put on sliders (default: every constant
with a number value, up to 12) and `watch` the variables to draw
(default: the stocks, up to 4). `ranges={"name": (min, max)}` overrides
a slider's range; other keywords go to `run`. The run with the
default values stays on the chart in grey. See
`moniac.viz.explore.Explorer`.

### `mn.loops`

```python
mn.loops(
    model: Model,
    params: Mapping | None = None,
    samples: int = 7,
    max_loops: int = 5000,
    run_kwargs: dict | None = None,
) -> pd.DataFrame
```

Feedback loops: id (R1, B1 ...), polarity, length, variables and path.

### `mn.links`

```python
mn.links(
    model: Model,
    params: Mapping | None = None,
    samples: int = 7,
    run_kwargs: dict | None = None,
) -> pd.DataFrame
```

Every causal link `source → target` with its polarity.

Columns: `source, target, polarity, delayed, kind` where kind is
`"flow"` (flow → stock) or `"info"` (information link).

### `mn.cld`

```python
mn.cld(text: str, title: str | None = None) -> CLD
```

Read a causal loop diagram from text (see module docs for the syntax).

### `mn.CLD`

```python
mn.CLD(links: list[dict] | None = None, title: str | None = None)
```

A causal loop diagram: named variables joined by signed links.

### `CLD.from_model`

```python
CLD.from_model(model, **kwargs) -> CLD
```

The causal structure of a quantitative model (constants left out).

### `CLD.from_text`

```python
CLD.from_text(text: str, title: str | None = None) -> CLD
```

Read a diagram from text; same as `moniac.cld`.

### `CLD.variables`

```python
CLD.variables  # property -> list[str]
```

Variable names in the order they first appear.

### `CLD.table`

```python
CLD.table() -> pd.DataFrame
```

The links: source, target, polarity and whether they are delayed.

### `CLD.loops`

```python
CLD.loops() -> pd.DataFrame
```

Feedback loops with their polarity (R = reinforcing, B = balancing).

### `CLD.diagram`

```python
CLD.diagram(*, style: str = 'sketch', positions=None, **kwargs)
```

The diagram: variables on a circle with curved signed links and loop markers
(`style="sketch"`, SVG), or Mermaid text (`style="mermaid"`).

## Analysis { #analysis }

Steady states, sensitivity, calibration, policy search and validation. The `Model` methods are shortcuts for the functions with the model as first argument.

### `Model.equilibrium`

```python
Model.equilibrium(**kwargs) -> EquilibriumResult
```

Find a steady state and classify its stability.

### `mn.equilibrium`

```python
mn.equilibrium(
    model: Model,
    guess: dict | None = None,
    params: dict | None = None,
    t: float | None = None,
    tol: float = 1e-10,
) -> EquilibriumResult
```

Find stock values where every net flow is zero, then classify stability.

`guess` gives starting values for some stocks (default: the initial
values). Time-dependent inputs are evaluated at `t` (default: start).

### `EquilibriumResult`

What `equilibrium` found.

**Attributes**

- `success`, `residual`: Whether a steady state was found, and the largest net flow left there.
- `stocks`, `values`: Stock values at the steady state, and every variable there.
- `eigenvalues`, `jacobian`: The linearisation around the steady state.
- `stability`: A sentence such as `"stable, damped oscillation"`.
- `period`: Period of the oscillation in time units, when the eigenvalues are complex.

### `Model.sweep`

```python
Model.sweep(param: str | Variable, values: Iterable[float], **kwargs) -> Ensemble
```

Run once per value of `param` (vectorised).

### `mn.sweep`

```python
mn.sweep(
    model: Model,
    param: str | Variable,
    values: Iterable[float],
    **run_kwargs,
) -> Ensemble
```

Run once for every value of `param`.

### `Model.monte_carlo`

```python
Model.monte_carlo(dists: Mapping | None = None, n: int = 200, **kwargs) -> Ensemble
```

Monte Carlo runs with parameters drawn from `dists`.

### `mn.monte_carlo`

```python
mn.monte_carlo(
    model: Model,
    dists: Mapping | None = None,
    n: int = 200,
    seed: int | None = 0,
    sampling: str = 'lhs',
    **run_kwargs,
) -> Ensemble
```

`n` runs with parameters drawn from `dists`.

With no `dists` the runs differ only through random functions in the
model (`RANDOM_NORMAL`, `PINK_NOISE`...), which draw independently
for every run.

### `mn.sample`

```python
mn.sample(
    dists: Mapping,
    n: int,
    seed: int | None = 0,
    method: str = 'lhs',
) -> pd.DataFrame
```

Draw `n` parameter sets. `method`: `"lhs"` (Latin hypercube) or `"random"`.

Each distribution is `("uniform", lo, hi)`, `("normal", mean, sd)`,
`("lognormal", mu, sigma)`, `("triangular", lo, mode, hi)`,
`("choice", [values])` or a frozen `scipy.stats` distribution.

### `mn.calibrate`

```python
mn.calibrate(
    model: Model,
    data: pd.DataFrame | pd.Series,
    params: dict,
    *,
    targets: dict | None = None,
    weights: dict | None = None,
    normalize: bool = True,
    method: str = 'least_squares',
    seed: int | None = 0,
    maxiter: int | None = None,
    popsize: int = 15,
    run_kwargs: dict | None = None,
) -> CalibrationResult
```

Estimate constants by fitting the model to data.

**Parameters**

- `data`: DataFrame (or Series) indexed by time — numbers in model time or dates (converted to decimal years).
- `params`: `{"name": (low, high)}` or `(low, high, start)`.
- `targets`: `{"model_variable": "data_column"}`; by default every data column that is also a model variable.
- `weights`: Relative weight per target variable.
- `normalize`: Divide each target's errors by the standard deviation of its data so series of different scale count equally.
- `method`: `"least_squares"` (local, fast), `"differential_evolution"` (global; all candidates of a generation run as one ensemble) or `"nelder-mead"`.

### `CalibrationResult`

What `calibrate` found.

**Attributes**

- `params`: The estimates, `{name: value}`.
- `success`, `message`, `nfev`: Whether the optimiser converged, its message and the number of model runs.
- `cost`: The final value of the (normalised) sum of squared errors.
- `stats`: Fit statistics per target variable (`fit_table`).
- `simulated`, `observed`: The run with the estimates and the data it was fitted to.
- `model`, `method`, `bounds`: The model, the optimiser and the bounds used.

### `CalibrationResult.plot`

```python
CalibrationResult.plot(**kwargs)
```

Simulated lines against the data points, one panel per target.

### `mn.optimize`

```python
mn.optimize(
    model: Model,
    objective: Callable[[pd.DataFrame], float] | str | Sequence[str],
    params: dict,
    *,
    maximize: bool = False,
    method: str = 'differential_evolution',
    seed: int | None = 0,
    maxiter: int = 100,
    popsize: int = 15,
    run_kwargs: dict | None = None,
) -> OptimizeResult
```

Find constants (within bounds) that minimise — or maximise — an objective.

`objective` is a function of the result table, or a string such as
`"final:GDP"`, `"mean:unemployment"`, `"max:debt_ratio"`,
`"sum:cost"` (time integral) or `"at:2050:CO2"`.

### `OptimizeResult`

What `optimize` found.

**Attributes**

- `params`, `value`: The best constants and the objective there.
- `run`: The run with those constants.
- `success`, `message`, `nfev`: Whether the optimiser converged, its message and the number of model runs.

### `mn.backcast`

```python
mn.backcast(
    model: Model,
    targets: dict,
    controls: dict,
    *,
    knots: Sequence[float] | None = None,
    smoothness: float = 0.0,
    run_kwargs: dict | None = None,
) -> BackcastResult
```

Find the policy that reaches future targets.

**Parameters**

- `targets`: `{"CO2": 350}` (value at the final time), `{"CO2": (2050, 350)}` or `{"CO2": [(2030, 400), (2050, 350)]}`.
- `controls`: Constants the policy may change, with bounds: `{"carbon_tax": (0, 200)}`.
- `knots`: `None` for a constant policy. A list of times (e.g. `[2025, 2030, 2040, 2050]`) makes each control a piecewise-linear path through those times, and the values at the knots are solved for.
- `smoothness`: Penalty on changes between consecutive knot values (relative to the bounds); larger values give smoother paths.

### `BackcastResult`

What `backcast` found.

**Attributes**

- `controls`: `{name: value}` for a constant policy, or a table of values at the knots.
- `run`: The run with that policy.
- `achieved`: One row per target: variable, time, target, value reached and the gap.
- `success`, `message`: Whether the optimiser converged, and its message.

### `BackcastResult.plot`

```python
BackcastResult.plot(columns=None, **kwargs)
```

The run with the policy, with the targets as diamonds.

### `mn.fit_stats`

```python
mn.fit_stats(simulated: ArrayLike, observed: ArrayLike) -> dict
```

Fit statistics for two equally long sequences (NaN pairs are dropped).

### `mn.fit_table`

```python
mn.fit_table(
    simulated: pd.DataFrame,
    observed: pd.DataFrame | pd.Series,
    columns: Sequence[str] | None = None,
) -> pd.DataFrame
```

Fit statistics per variable: simulation interpolated at the data times.

### `mn.dt_test`

```python
mn.dt_test(
    model: Model,
    factor: int = 2,
    columns: Sequence[str] | None = None,
    params: Mapping | None = None,
    tolerance: float = 0.01,
    **run_kwargs,
) -> pd.DataFrame
```

Integration-error test: rerun with `dt / factor` and compare.

Returns the largest change relative to each variable's range; `ok` is
True when it stays below `tolerance`.

### `mn.extreme_conditions`

```python
mn.extreme_conditions(
    model: Model,
    cases: dict | None = None,
    factor: float = 10.0,
    **run_kwargs,
) -> pd.DataFrame
```

Run extreme cases and report NaN/infinite values and negative stocks.

`cases` maps a case name to parameter overrides. By default every
constant is set to 0 and to `factor` times its value.

## Experiments, simulators and games { #experiments }

Scenarios compared side by side, runs advanced step by step, and decisions made every period by people, rules or language models.

### `Model.experiments`

```python
Model.experiments  # property -> list[dict]
```

Thought experiments shipped with the model (from its front matter).

### `Model.experiment`

```python
Model.experiment(id: str | None = None, **run_kwargs) -> ExperimentResult
```

Run a thought experiment from the model file: baseline vs. scenario.

### `mn.Experiment`

```python
mn.Experiment(model: Model, **run_kwargs)
```

A set of named scenarios run on the same model.

```python
ex = mn.Experiment(model, stop=50)
ex.add("baseline").add("policy", tax_rate=0.3)
ex.run().table()
```

Keywords given here go to every `Model.run`.

### `Experiment.add`

```python
Experiment.add(name: str, params: dict | None = None, **kw_params) -> Experiment
```

Add a scenario: constants to change, as a dict or as keywords.

### `Experiment.run`

```python
Experiment.run(**run_kwargs) -> ExperimentResult
```

Run every scenario and return an `ExperimentResult`.

### `ExperimentResult`

The runs of an experiment, one result table per scenario.

`result["policy"]` is one table; iterating gives the scenario names.

### `ExperimentResult.table`

```python
ExperimentResult.table(
    columns: Sequence[str] | None = None,
    at: str | float = 'final',
) -> pd.DataFrame
```

Scenario × variable table of final values (or values at a time).

### `ExperimentResult.plot`

```python
ExperimentResult.plot(column: str | None = None, **kwargs)
```

One variable across the scenarios (default: the first watched one).

### `Model.simulator`

```python
Model.simulator(**kwargs) -> Simulator
```

Step-by-step simulator for interactive use and decision games.

### `mn.Simulator`

```python
mn.Simulator(
    model: Model,
    params: Mapping | None = None,
    *,
    start: float | None = None,
    stop: float | None = None,
    dt: float | None = None,
    method: str | None = None,
    seed: int | None = 0,
    data: pd.DataFrame | Mapping | None = None,
)
```

A run you advance yourself, changing constants on the way.

```python
sim = model.simulator()
sim.advance(10)            # ten time units
sim.set(tax_rate=0.3)      # a policy change at t = 10
sim.run_to_end()           # the whole run, as a result table
```

Iterating steps through the run: `for t in sim:` gives the current time,
and the next turn of the loop advances one step (`steps` takes other
intervals). `sim["x"]` reads a variable now and `sim["rate"] = 0.3`
changes a constant from now on. `params` and the time settings work as in
`Model.run`.

### `Simulator.time`

```python
Simulator.time  # property -> float
```

The current time.

### `Simulator.done`

```python
Simulator.done  # property -> bool
```

True once the run has reached its stop time.

### `Simulator.state`

```python
Simulator.state  # property -> dict
```

Current value of every recorded variable.

### `Simulator.steps`

```python
Simulator.steps(every: float | None = None) -> Iterator[float]
```

Iterate over the run, advancing between the turns of a `for` loop.

Yields the current time first, then advances `every` time units (one
`dt` by default) before each later turn, and stops after the stop time.
Read and change the run inside the loop with `sim[...]`.

### `Simulator.set`

```python
Simulator.set(params: Mapping | None = None, /, **kwargs) -> Simulator
```

Change constants from the current time onwards: `sim.set(tax_rate=0.3)`.

A value can also be a function of time or a pandas Series, as in `Model.run`.

### `Simulator.step`

```python
Simulator.step(n: int = 1) -> Simulator
```

Advance `n` time steps (`dt` each).

### `Simulator.advance`

```python
Simulator.advance(
    duration: float | None = None,
    until: float | None = None,
) -> Simulator
```

Advance by `duration` time units, or until time `until`.

### `Simulator.run_to_end`

```python
Simulator.run_to_end() -> pd.DataFrame
```

Advance to the stop time and return `history`.

### `Simulator.history`

```python
Simulator.history  # property -> pd.DataFrame
```

The run so far, as a result table.

### `Simulator.changes`

```python
Simulator.changes  # property -> pd.DataFrame
```

Log of parameter changes made during the run.

### `mn.DecisionGame`

```python
mn.DecisionGame(
    model: Model,
    decision: str,
    observe: Sequence[str] | None = None,
    *,
    period: float = 1.0,
    horizon: float | None = None,
    params: dict | None = None,
    switch: str | None = None,
    score: Callable[[pd.DataFrame], float] | None = None,
    seed: int | None = 0,
    title: str | None = None,
)
```

A model in which one constant is decided every `period` by a person or a program.

**Parameters**

- `decision`: The constant that each round sets.
- `observe`: Variables shown to the player (default: the stocks).
- `period`, `horizon`: Time between decisions, and the stop time (default: the model's).
- `switch`: A constant set to 1 for the game, to turn the model's own rule off.
- `score`: A function of the history that scores the game.
- `params`, `seed`, `title`: Constants for the game, the seed for random functions, a title.

`from_model` reads all of these from a model file's `game:` section.

### `DecisionGame.from_model`

```python
DecisionGame.from_model(model: Model, **overrides) -> DecisionGame
```

Build the game described in the model's front matter (`game:`).

`game: {decision, switch, observe, period, horizon, score, minimize}`;
`score` names a variable whose final value is the score.

### `DecisionGame.observation`

```python
DecisionGame.observation() -> dict
```

The observed variables now: `{name: value}`.

### `DecisionGame.decide`

```python
DecisionGame.decide(value: float) -> dict
```

Apply a decision for the next period and return the new observation.

### `DecisionGame.play`

```python
DecisionGame.play(
    policy: Callable[[dict, float], float],
    rounds: int | None = None,
) -> pd.DataFrame
```

Let `policy(observation, time) -> decision` play until the end (or `rounds`).

### `DecisionGame.log`

```python
DecisionGame.log  # property -> pd.DataFrame
```

One row per round: time, what was observed, and the decision.

### `DecisionGame.history`

```python
DecisionGame.history  # property -> pd.DataFrame
```

Full simulated trajectory (every dt).

### `DecisionGame.score`

```python
DecisionGame.score  # property -> float | None
```

The score so far (None when the game has no score).

### `DecisionGame.time`

```python
DecisionGame.time  # property -> float
```

The current time.

### `DecisionGame.done`

```python
DecisionGame.done  # property -> bool
```

True once the game has reached its horizon.

### `DecisionGame.widget`

```python
DecisionGame.widget(chart: list[str] | None = None)
```

Play the game in Jupyter (requires `ipywidgets`).

## Charts { #charts }

matplotlib charts in moniac's style. Each returns the axes (or figure) it drew on.

### `mn.plot`

```python
mn.plot(
    df: pd.DataFrame,
    columns: str | Sequence[str] | None = None,
    *,
    ax: Axes | None = None,
    title: str | None = None,
    ylabel: str | None = None,
    labels: dict | None = None,
    subplots: bool | None = None,
    reference: dict | None = None,
    figsize: tuple[float, float] | None = None,
) -> Axes | np.ndarray
```

Line chart of `columns` over time.

Variables with different units are drawn as small multiples instead of
sharing one axis (no dual axes). `reference` adds dashed reference lines,
e.g. `{"equilibrium": 100}`.

### `mn.plot_phase`

```python
mn.plot_phase(
    df: pd.DataFrame,
    x: str,
    y: str,
    *,
    ax: Axes | None = None,
    title: str | None = None,
    labels: dict | None = None,
    figsize: tuple[float, float] | None = None,
) -> Axes
```

Plot `y` against `x` (a trajectory in state space).

### `mn.plot_compare`

```python
mn.plot_compare(
    results: Mapping[str, pd.DataFrame],
    column: str,
    *,
    ax: Axes | None = None,
    title: str | None = None,
    ylabel: str | None = None,
    figsize: tuple[float, float] | None = None,
    legend_title: str | None = None,
) -> Axes
```

One variable across scenarios: `{"baseline": df1, "policy": df2}`.

### `mn.plot_ensemble`

```python
mn.plot_ensemble(
    ens: Ensemble,
    name: str,
    *,
    bands: Sequence[float] = (50, 90),
    ax: Axes | None = None,
    title: str | None = None,
    runs: int = 0,
    figsize: tuple[float, float] | None = None,
    color_slot: int = 0,
) -> Axes
```

Fan chart: median line with central bands across runs (e.g. 50% and 90%).

### `mn.plot_fit`

```python
mn.plot_fit(
    simulated: pd.DataFrame,
    observed: pd.DataFrame,
    columns: Sequence[str] | None = None,
    *,
    title: str | None = None,
    figsize: tuple[float, float] | None = None,
) -> np.ndarray
```

Simulated lines against observed points, one panel per variable.

### `mn.use_korean_font`

```python
mn.use_korean_font(font: str | None = None) -> str | None
```

Make matplotlib draw Korean text.

`font` may be a font family name or a path to a `.ttf`/`.otf` file.
Without an argument the first installed Korean font is used. Returns the
family name, or None if no Korean font was found.

## Data { #data }

Series from statistical services, as pandas objects. They need a network connection; ECOS and KOSIS also need a free API key.

### `mn.data.fred`

```python
mn.data.fred(
    series_id: str,
    start: str | None = None,
    end: str | None = None,
) -> pd.Series
```

A FRED series, e.g. `fred("GDPC1")` (US real GDP) or `fred("UNRATE")`.

### `mn.data.worldbank`

```python
mn.data.worldbank(
    indicator: str,
    country: str = 'KOR',
    start: int | None = None,
    end: int | None = None,
) -> pd.Series
```

A World Bank indicator by year, e.g. `worldbank("NY.GDP.MKTP.KD", "KOR")`.

### `mn.data.ecos`

```python
mn.data.ecos(
    stat_code: str,
    cycle: str,
    start: str,
    end: str,
    *items: str,
    api_key: str | None = None,
    lang: str = 'kr',
    max_rows: int | None = None,
) -> pd.Series
```

A Bank of Korea ECOS series (한국은행 경제통계시스템).

Example — the BOK base rate, monthly:

```python
ecos("722Y001", "M", "202001", "202412", "0101000")
```

`cycle` is `"A"` (annual), `"Q"`, `"M"` or `"D"`; `start`/`end`
use the matching format (`"2020"`, `"2020Q1"`, `"202001"`,
`"20200101"`). The key comes from `api_key` or `ECOS_API_KEY`;
`api_key="sample"` (ECOS's public test key) returns at most 10 rows.

### `mn.data.kosis`

```python
mn.data.kosis(
    org_id: str,
    tbl_id: str,
    *,
    itm_id: str = 'ALL',
    obj_l1: str = 'ALL',
    prd_se: str = 'Y',
    start: str | None = None,
    end: str | None = None,
    api_key: str | None = None,
    **extra,
) -> pd.DataFrame
```

Rows of a KOSIS statistics table (통계청 KOSIS 통계자료 API), as a DataFrame.

Experimental: KOSIS tables differ a lot, so this returns the raw rows with
`PRD_DE` (period) and `DT` (value, numeric) columns; select the series
you need and index it by period. The key comes from `api_key` or
`KOSIS_API_KEY`.

### `mn.data.to_decimal_year`

```python
mn.data.to_decimal_year(index) -> np.ndarray
```

Convert dates to decimal years: 2020-07-02 -> about 2020.5.

Numeric input is returned as floats unchanged.

## Model library { #library }

The models that ship with moniac; see the [model library](library.md) for what each one shows.

### `mn.library.names`

```python
mn.library.names() -> list[str]
```

Ids of the library models, sorted.

### `mn.library.catalog`

```python
mn.library.catalog(lang: str | None = None) -> pd.DataFrame
```

One row per library model: title, domain, behaviour pattern and reference.

### `mn.library.load`

```python
mn.library.load(name: str) -> Model
```

A library model as a `Model` (also `mn.load(name)`).

### `mn.library.read`

```python
mn.library.read(name: str) -> str
```

The Markdown source of a library model.

### `mn.library.path`

```python
mn.library.path(name: str) -> Path
```

Path of a library model file; suggests close names for a typo.

## Drafting models with Claude { #llm }

Needs the `llm` extra (`pip install "moniac[llm]"`) and credentials: sign in with `ant auth login` or set `ANTHROPIC_API_KEY`.

### `mn.llm.generate`

```python
mn.llm.generate(
    description: str,
    *,
    lang: str | None = None,
    model: str = 'claude-opus-5-5',
    client=None,
    max_rounds: int = 3,
    examples: int | list[str] = 2,
    effort: str = 'high',
    max_tokens: int = 16000,
    fallbacks='default',
    units: bool = True,
) -> GenerationResult
```

Ask Claude for a model of `description`; validate it and ask for fixes.

The loop stops when `validate` finds no problems or after
`max_rounds` replies. The result holds the parsed `Model` (or
None), the document text and any problems left.

### `GenerationResult`

What `generate` returned.

**Attributes**

- `model`: The parsed `Model`, or None when the text never parsed.
- `text`: The model document from the last reply.
- `problems`: Problems `validate` still finds (empty when `ok`).
- `rounds`: Number of replies used.

### `mn.llm.validate`

```python
mn.llm.validate(text: str, run: bool = True, units: bool = True) -> list[str]
```

Problems in a model document, as sentences an LLM can act on (empty = clean).

### `mn.llm.system_prompt`

```python
mn.llm.system_prompt(lang: str | None = None, examples: list[str] | None = None) -> str
```

Instructions that teach an LLM the moniac language, with optional example models.

`examples` are library model ids (see `retrieve`); their full
Markdown source is appended as worked examples.

### `mn.llm.retrieve`

```python
mn.llm.retrieve(description: str, k: int = 2) -> list[str]
```

Ids of the `k` library models closest to `description` (TF-IDF cosine).

### `mn.llm.extract`

```python
mn.llm.extract(text: str) -> str
```

The model document in an LLM reply: front matter plus the `sd` blocks.

Text without `sd` fences is returned unchanged (it may be bare model code).

### `mn.llm.LLMAgent`

```python
mn.llm.LLMAgent(
    instructions: str,
    decision: str = 'decision',
    *,
    model: str = 'claude-opus-5-5',
    client=None,
    memory: int = 8,
    effort: str = 'medium',
    max_tokens: int = 4000,
    fallbacks='default',
    bounds: tuple[float, float] | None = (0.0, inf),
)
```

An LLM decision-maker for `DecisionGame`.

```python
agent = mn.llm.LLMAgent("You manage a retailer. Each week choose how many "
                        "cases to order. Keep inventory near 12 cases.",
                        decision="orders")
game.play(agent)
agent.log   # decisions with the model's stated reasons
```

Each round is one API request with the instructions, the current
observation and the last `memory` rounds.

## Language and Jupyter { #settings }

### `mn.set_lang`

```python
mn.set_lang(lang: str) -> None
```

Set the language for messages and plot labels: `"en"` or `"ko"`.

### `mn.get_lang`

```python
mn.get_lang() -> str
```

Return the current language code (`"en"` or `"ko"`).

### `%load_ext moniac`

Jupyter cell magics.

```python
%load_ext moniac

%%sd bathtub --run
stock water = 50 [L]
flow inflow: -> water = 5 [L/min]
flow drain: water -> = water / 10 [L/min]
@sim stop=60 dt=0.25

%%cld rates
interest_rate -> investment (-)
investment -> income (+)
income -> interest_rate (+, delay)
```

`%%sd NAME` stores the model in the notebook variable `NAME` (default
`model`); `--run` also runs it and plots the stocks, `--diagram` shows
the stock-and-flow diagram. `%%cld NAME` stores a causal loop diagram and
shows it with its loops.

## Errors { #errors }

The errors moniac defines all derive from `MoniacError`, so `except mn.MoniacError` catches them; some also derive from the built-in exception that fits them. A missing model file raises Python's own `FileNotFoundError`.

| Class | Derives from | Meaning |
|---|---|---|
| `mn.MoniacError` | `Exception` | Base class for all moniac errors. |
| `mn.ParseError` | `MoniacError` | The model text could not be read. |
| `mn.EquationError` | `MoniacError` | An equation is not valid. |
| `mn.ModelError` | `MoniacError` | The model structure is not valid (undefined names, loops, wiring). |
| `mn.UndefinedNameError` | `ModelError` | An equation refers to a name that is not defined. |
| `mn.AlgebraicLoopError` | `ModelError` | Auxiliaries depend on each other in a circle with no stock in between. |
| `mn.SimulationError` | `MoniacError` | The simulation could not be run. |
| `mn.data.DataSourceError` | `MoniacError`, `ConnectionError` | A data service could not be reached or returned an error. |
| `mn.llm.LLMError` | `MoniacError`, `RuntimeError` | The LLM did not return a usable answer. |
| `moniac.viz.studio.StudioError` | `MoniacError`, `ValueError` | A request the studio cannot serve (answered with HTTP 400). |
| `mn.SimulationWarning` | `UserWarning` | Something looks wrong in the simulation results (NaN, infinity). |
