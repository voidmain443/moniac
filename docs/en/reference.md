# API reference

moniac's public Python API by task: every function, class and method with a short
description and a link to its full entry. The full entries, with signatures, parameters
and examples, are on one page per part of the API; the build renders them from the
docstrings, so they match the code of the version you read. For a
walk-through, start with the [Python guide](python.md); model files have their own
[SD-Markdown reference](language.md) and the `moniac` command its
[command-line page](cli.md).

`mn` stands for `import moniac as mn`. Methods are listed by class: `Model.run` is called
as `m.run(...)` on a model `m`, and `df.sd` is the accessor on the result table that
`m.run()` returns.

The entry pages: [Model](reference/model.md), [Variables and equations](reference/variables.md), [Functions for equations](reference/functions.md), [Loading and saving](reference/files.md), [The model IR](reference/ir.md), [Results](reference/results.md), [Structure and diagrams](reference/structure.md), [Analysis](reference/analysis.md), [Experiments, simulators and games](reference/experiments.md), [Charts](reference/charts.md), [Data](reference/data.md), [Model library](reference/library.md), [Structure catalog](reference/patterns.md), [Drafting models with Claude](reference/llm.md), [Language, glossary and Jupyter](reference/settings.md), [Errors](reference/errors.md).

## Building and inspecting a model { #model }

`stock`, `flow`, `aux`, `const`, `lookup` and `data` add a variable to the model and return it; `set`, `with_params` and `copy` return a model, and only `set` changes the model it is called on. A model gives its variables by name, `m["k"]`, `m["k", "y"]` or `m.k`, and iterating over it gives every variable.

| Name | Description |
|---|---|
| [`mn.Model`][moniac.Model] | A system dynamics model. |
| [`Model.stock`][moniac.Model.stock] | Add a stock (level) and return it. |
| [`Model.flow`][moniac.Model.flow] | Add a flow from the stock `source` to the stock `target` and return it. |
| [`Model.aux`][moniac.Model.aux] | Add an auxiliary variable, computed from other variables at every step, and return it. |
| [`Model.const`][moniac.Model.const] | Add a constant (parameter) and return it. |
| [`Model.lookup`][moniac.Model.lookup] | Add a table function and return it; call the result to use it in an equation. |
| [`Model.data`][moniac.Model.data] | Add an input read from a time series (a pandas Series, interpolated in time). |
| [`Model.dim`][moniac.Model.dim] | Add a named dimension and return it: `m.dim("region", ["seoul", "busan"])`. |
| [`Model.dims`][moniac.Model.dims] | The model's named dimensions by name, in the order they were added. |
| [`Model.dims_of`][moniac.Model.dims_of] | The names of the dimensions of the variable `name` (empty for a single value). |
| [`Model.element_values`][moniac.Model.element_values] | The values of the constant `name` that has dimensions: a pandas Series with one value for each element, indexed by the dimensions. |
| [`Model.constant_values`][moniac.Model.constant_values] | The value of every constant, computed ones included, as the engine holds them: a number, or an array for a constant with dimensions. |
| [`mn.Dim`][moniac.Dim] | A named dimension: `mn.Dim("region", ["seoul", "busan", "rest"])`. |
| [`mn.Module`][moniac.Module] | A part of a model with ports, added under a name: `StockManagement(m, "retailer")`. |
| [`Module.build`][moniac.Module.build] | Add the module's variables; return the outputs by name. |
| [`Module.members`][moniac.Module.members] | The names of the module's variables, those of the modules inside it included. |
| [`Module.modules`][moniac.Module.modules] | The modules directly inside this one, by their own name. |
| [`Model.module`][moniac.Model.module] | Add a model as a module and return the module: `m.module("labour", "population")`. |
| [`Model.modules`][moniac.Model.modules] | The model's modules by path, each after the module it is in: `m.modules["plant.line1"]`. |
| [`Model.add_module`][moniac.Model.add_module] | Add the record of a module: its path (`plant.line1`), ports and description. |
| [`Model.macro`][moniac.Model.macro] | Define a macro, a function with stocks of its own, and return it. |
| [`Model.macros`][moniac.Model.macros] | The model's macros by name, each a function that writes a call of it. |
| [`Model.add_macro`][moniac.Model.add_macro] | Add a macro given as the IR holds it (replaces one with the same name). |
| [`Model.add`][moniac.Model.add] | Add a ready-made `Element` (replaces one with the same name). |
| [`Model.remove`][moniac.Model.remove] | Delete a variable. |
| [`Model.set`][moniac.Model.set] | Change the default value of constants: `m.set(birth_rate=0.04)`. |
| [`Model.copy`][moniac.Model.copy] | Independent copy of the model (optionally renamed). |
| [`Model.with_params`][moniac.Model.with_params] | A copy of the model with new values for constants; this model stays as it is. |
| [`Model.invalidate`][moniac.Model.invalidate] | Forget the compiled form, so the next run compiles the model again. |
| [`Model.params`][moniac.Model.params] | Current constant values (computed constants are evaluated). |
| [`Model.stocks`][moniac.Model.stocks] | Names of the stocks. |
| [`Model.flows`][moniac.Model.flows] | Names of the flows. |
| [`Model.auxiliaries`][moniac.Model.auxiliaries] | Names of the auxiliary variables. |
| [`Model.constants`][moniac.Model.constants] | Names of the constants. |
| [`Model.lookup_names`][moniac.Model.lookup_names] | Names of the table functions. |
| [`Model.names`][moniac.Model.names] | Element names, optionally of one kind: `"stock"`, `"flow"`, `"aux"`, `"const"`, `"lookup"` or `"data"`. |
| [`Model.elements`][moniac.Model.elements] | Every element by name, in the order they were defined. |
| [`Model.units`][moniac.Model.units] | Unit of every element that has one. |
| [`Model.title`][moniac.Model.title] | Title from the front matter in the current language, else the name. |
| [`Model.description`][moniac.Model.description] | Description from the front matter in the current language. |
| [`Model.label`][moniac.Model.label] | Display label for a variable in the current language. |
| [`Model.variables`][moniac.Model.variables] | Table of all elements: kind, equation, unit and description. |
| [`Model.summary`][moniac.Model.summary] | One line with the number of stocks, flows, auxiliaries and constants. |
| [`Model.source`][moniac.Model.source] | The Python code generated for this model (for learning and debugging). |
| [`Model.functions`][moniac.Model.functions] | Python functions (`vectorize`) the equations call, by name. |

## Variables and equations { #variables }

Operators on variables build an `Expr`, and comparisons a `Condition`; moniac stores `str(expr)` as the equation. A variable is also a `str` equal to its name, so it works as a column name, a dictionary key or a chart label. The methods of `Expr` build the same equations as the functions of the same name, so they chain: `price.smooth(2).trend(5)`.

| Name | Description |
|---|---|
| [`mn.Variable`][moniac.Variable] | A model variable (stock, flow, auxiliary, constant or data). |
| [`Variable.kind`][moniac.core.symbolic.Variable.kind] | `"stock"`, `"flow"`, `"aux"`, `"const"` or `"data"`. |
| [`Variable.equation`][moniac.core.symbolic.Variable.equation] | The equation text: the initial value of a stock, the formula of a flow or auxiliary. |
| [`Variable.unit`][moniac.core.symbolic.Variable.unit] | The unit given in the definition (None if there is none). |
| [`Variable.doc`][moniac.core.symbolic.Variable.doc] | The description given in the definition. |
| [`Variable.value`][moniac.core.symbolic.Variable.value] | Current value of a constant (computed constants are evaluated). |
| [`Variable.source`][moniac.core.symbolic.Variable.source] | For a flow: the stock it drains, or None when it comes from outside the model. |
| [`Variable.target`][moniac.core.symbolic.Variable.target] | For a flow: the stock it fills, or None when it leaves the model. |
| [`Variable.inflows`][moniac.core.symbolic.Variable.inflows] | For a stock: the flows that fill it. |
| [`Variable.outflows`][moniac.core.symbolic.Variable.outflows] | For a stock: the flows that drain it. |
| [`Variable.element`][moniac.core.symbolic.Variable.element] | The `Element` that defines this variable. |
| [`Variable.dims`][moniac.core.symbolic.Variable.dims] | The names of the variable's dimensions (empty for a single value). |
| [`mn.Expr`][moniac.Expr] | An equation built from model variables with Python operators. |
| [`Expr.smooth`][moniac.core.symbolic.Expr.smooth] | Exponential smoothing over `time`: `x.smooth(4)` is `mn.smooth(x, 4)`. |
| [`Expr.delay`][moniac.core.symbolic.Expr.delay] | Material delay with average delay `time`: `x.delay(3)` is `mn.delay(x, 3)`. |
| [`Expr.delay_fixed`][moniac.core.symbolic.Expr.delay_fixed] | The value `time` time units ago: `x.delay_fixed(2, 0)` is `mn.delay_fixed(x, 2, 0)`. |
| [`Expr.trend`][moniac.core.symbolic.Expr.trend] | Fractional growth rate averaged over `time`: `x.trend(5)` is `mn.trend(x, 5)`. |
| [`Expr.forecast`][moniac.core.symbolic.Expr.forecast] | Extrapolation `horizon` ahead: `x.forecast(5, 10)` is `mn.forecast(x, 5, 10)`. |
| [`Expr.initial`][moniac.core.symbolic.Expr.initial] | The value at the start of the run: `x.initial()` is `mn.initial(x)`. |
| [`Expr.npv`][moniac.core.symbolic.Expr.npv] | Net present value discounted at `rate`: `x.npv(0.05)` is `mn.npv(x, 0.05)`. |
| [`Expr.sample_if`][moniac.core.symbolic.Expr.sample_if] | Sampled while `condition` holds and held otherwise: `mn.sample_if_true`. |
| [`Expr.clip`][moniac.core.symbolic.Expr.clip] | Limited to `lower` and `upper`, either of which may be left out, as in NumPy. |
| [`Expr.dims`][moniac.core.symbolic.Expr.dims] | The names of the dimensions of this expression (empty for a single value). |
| [`Expr.sel`][moniac.core.symbolic.Expr.sel] | One element of a dimension, by name: `population.sel(region="seoul")`. |
| [`Expr.isel`][moniac.core.symbolic.Expr.isel] | One element of a dimension, by position: `population.isel(age=0)`. |
| [`Expr.sum`][moniac.core.symbolic.Expr.sum] | The sum over `dim`: a dimension, its name, or several of them. |
| [`Expr.mean`][moniac.core.symbolic.Expr.mean] | The mean over `dim` (every dimension when left out). |
| [`Expr.min`][moniac.core.symbolic.Expr.min] | The smallest value over `dim` (every dimension when left out): `VMIN(x[age!])`. |
| [`Expr.max`][moniac.core.symbolic.Expr.max] | The largest value over `dim` (every dimension when left out): `VMAX(x[age!])`. |
| [`Expr.prod`][moniac.core.symbolic.Expr.prod] | The product over `dim` (every dimension when left out): `PROD(x[age!])`. |
| [`mn.Condition`][moniac.Condition] | The result of a comparison, for `where` and `& \| ~`. |
| [`mn.Lookup`][moniac.Lookup] | A table function (Vensim lookup). Call it with an input to use it in an equation: |
| [`Lookup.points`][moniac.core.symbolic.Lookup.points] | The `(x, y)` points of the table. |
| [`mn.vectorize`][moniac.vectorize] | Use a Python function inside model equations, as `numpy.vectorize` does. |
| [`vectorize.evaluate`][moniac.core.symbolic.vectorize.evaluate] | Run the function at simulation time: floats for one run, arrays for an ensemble. |

## Functions for equations { #functions }

Called with variables, these functions build an equation; the math functions called with numbers or arrays compute at once, as NumPy does. NumPy's own functions (`np.exp`, `np.maximum`, `np.where` ...) accept variables too. The [Python guide](python.md) maps every Vensim function to its name here.

| Name | Description |
|---|---|
| [`mn.where`][moniac.where] | `x` where `condition` holds, otherwise `y` (Vensim `IF THEN ELSE`). |
| [`mn.minimum`][moniac.minimum] | The smaller value (Vensim `MIN`). Python's `min()` cannot compare expressions. |
| [`mn.maximum`][moniac.maximum] | The larger value (Vensim `MAX`). Python's `max()` cannot compare expressions. |
| [`mn.clip`][moniac.clip] | `x` limited to the range from `lower` to `upper`. |
| [`mn.exp`][moniac.exp] | e to the power `x` (Vensim `EXP`). |
| [`mn.log`][moniac.log] | Natural logarithm (Vensim `LN`), or the logarithm to `base` (Vensim `LOG`). |
| [`mn.log10`][moniac.log10] | Base-10 logarithm (Vensim `LOG10`). |
| [`mn.sqrt`][moniac.sqrt] | Square root (Vensim `SQRT`). |
| [`mn.sin`][moniac.sin] | Sine of `x` in radians. |
| [`mn.cos`][moniac.cos] | Cosine of `x` in radians. |
| [`mn.tan`][moniac.tan] | Tangent of `x` in radians. |
| [`mn.arcsin`][moniac.arcsin] | Inverse sine. |
| [`mn.arccos`][moniac.arccos] | Inverse cosine. |
| [`mn.arctan`][moniac.arctan] | Inverse tangent. |
| [`mn.tanh`][moniac.tanh] | Hyperbolic tangent. |
| [`mn.sign`][moniac.sign] | -1, 0 or 1 by the sign of `x`. |
| [`mn.trunc`][moniac.trunc] | `x` without its fractional part (Vensim `INTEGER`). |
| [`mn.round`][moniac.round] | `x` rounded to the nearest whole number (Vensim `ROUND`). |
| [`mn.abs`][moniac.abs] | Absolute value (Vensim `ABS`); `abs(x)` works too. |
| [`mn.quantum`][moniac.quantum] | `x` rounded down to a multiple of `q` (Vensim `QUANTUM`). |
| [`mn.xidz`][moniac.xidz] | `a / b`, or `x` when `b` is zero (Vensim `XIDZ`). |
| [`mn.zidz`][moniac.zidz] | `a / b`, or 0 when `b` is zero (Vensim `ZIDZ`). |
| [`mn.interp`][moniac.interp] | Table function written in place (Vensim `WITH LOOKUP`), like `numpy.interp`. |
| [`mn.time`](reference/functions.md#moniac.time) | The simulation time (Vensim `Time`), for use in equations: `mn.where(mn.time > 10, a, b)`. |
| [`mn.time_step`](reference/functions.md#moniac.time_step) | The time step of the run (Vensim `TIME STEP`), for use in equations. |
| [`mn.step`][moniac.step] | 0 before `start`, then `height` (Vensim `STEP`). |
| [`mn.pulse`][moniac.pulse] | 1 from `start` for `width` time units, else 0 (Vensim `PULSE`). |
| [`mn.ramp`][moniac.ramp] | 0 until `start`, then rising by `slope` per time unit until `end` (Vensim `RAMP`). |
| [`mn.pulse_train`][moniac.pulse_train] | Pulses of `width` every `interval` from `start` until `end` (Vensim `PULSE TRAIN`). |
| [`mn.random_uniform`][moniac.random_uniform] | A new uniform random number every step (Vensim `RANDOM UNIFORM`). |
| [`mn.random_normal`][moniac.random_normal] | A new normal random number every step, cut to `[low, high]` (Vensim `RANDOM NORMAL`). |
| [`mn.random_exponential`][moniac.random_exponential] | A new number from the exponential distribution every step, held inside `[low, high]` (Vensim `RANDOM EXPONENTIAL`). |
| [`mn.random_poisson`][moniac.random_poisson] | A new whole number from the Poisson distribution every step, held inside `[low, high]` (Vensim `RANDOM POISSON`). A `mean` below 0 gives NaN. |
| [`mn.random_gamma`][moniac.random_gamma] | A new number from the gamma distribution every step, held inside `[low, high]` (Vensim `RANDOM GAMMA`). A `shape` that is not above 0 gives NaN. |
| [`mn.random_beta`][moniac.random_beta] | A new number from the beta distribution every step, held inside `[low, high]` (Vensim `RANDOM BETA`). An `a` or `b` that is not above 0 gives NaN. |
| [`mn.random_binomial`][moniac.random_binomial] | The number of successes among `n` trials of probability `p`, drawn anew every step (Vensim `RANDOM BINOMIAL`). NaN for a `p` outside `[0, 1]` or an `n` below 0. |
| [`mn.random_weibull`][moniac.random_weibull] | A new number from the Weibull distribution every step, held inside `[low, high]` (Vensim `RANDOM WEIBULL`). A `shape` that is not above 0 gives NaN. |
| [`mn.random_triangular`][moniac.random_triangular] | A new number from the triangular distribution over `[left, right]` with its peak at `mode` every step (Vensim `RANDOM TRIANGULAR`). NaN unless `left <= mode <= right`. |
| [`mn.pink_noise`][moniac.pink_noise] | Autocorrelated (first-order smoothed) noise (Vensim `PINK NOISE`). |
| [`mn.smooth`][moniac.smooth] | Exponential smoothing of `x` over `time` (Vensim `SMOOTH`, `SMOOTH3`, `SMOOTHN`). |
| [`mn.delay`][moniac.delay] | Material delay of `x` with average delay `time` (Vensim `DELAY1`, `DELAY3`, `DELAYN`). |
| [`mn.delay_fixed`][moniac.delay_fixed] | `x` exactly `time` time units ago; `initial` before that (Vensim `DELAY FIXED`). |
| [`mn.delay_conveyor`][moniac.delay_conveyor] | The outflow of a conveyor: what it takes in comes out exactly `time` later. |
| [`mn.queue_fifo`][moniac.queue_fifo] | The outflow of a first-in-first-out queue that lets at most `rate` pass. |
| [`mn.trend`][moniac.trend] | Fractional growth rate of `x`, averaged over `time` (Vensim `TREND`). |
| [`mn.forecast`][moniac.forecast] | `x` extrapolated `horizon` time units ahead from its trend (Vensim `FORECAST`). |
| [`mn.initial`][moniac.initial] | The value `x` had at the start of the run (Vensim `INITIAL`). |
| [`mn.npv`][moniac.npv] | Net present value of `stream` discounted at `rate` (Vensim `NPV`). |
| [`mn.sample_if_true`][moniac.sample_if_true] | `x` sampled whenever `condition` holds, held otherwise (Vensim `SAMPLE IF TRUE`). |
| [`mn.active_initial`][moniac.active_initial] | `active` at every step, and `initial` while the initial values are computed. |
| [`mn.lookup_forward`][moniac.lookup_forward] | The `y` of the first point of the lookup `table` at or after `x`, without interpolation (Vensim `LOOKUP FORWARD`). |
| [`mn.lookup_backward`][moniac.lookup_backward] | The `y` of the last point of the lookup `table` at or before `x`, without interpolation (Vensim `LOOKUP BACKWARD`). |
| [`mn.lookup_invert`][moniac.lookup_invert] | The smallest `x` at which the lookup `table` gives `y` (Vensim `LOOKUP INVERT`). |
| [`mn.lookup_area`][moniac.lookup_area] | The area under the lookup `table` from `start` to `end` (Vensim `LOOKUP AREA`). |
| [`mn.get_data_at_time`][moniac.get_data_at_time] | The value of the data variable `data` at `time`, which may be another time than the one being computed (Vensim `GET DATA AT TIME`). |
| [`mn.vector_select`][moniac.vector_select] | The values of `x` at which `selection` is not 0, combined over `dim`. |
| [`mn.vector_sort_order`][moniac.vector_sort_order] | The positions of the elements of `x` along `dim` in sorted order, counted from 0: the first value is the position of the smallest element. |
| [`mn.vector_rank`][moniac.vector_rank] | The rank of every element of `x` along `dim`, counted from 1: the smallest element has rank 1, or the largest with `ascending=False`. |
| [`mn.allocate_by_priority`][moniac.allocate_by_priority] | `supply` split over the requesters along `dim`, the higher priorities first. |

## Loading and saving { #files }

Models come from the library, from files or from text, and are saved as Markdown documents or as JSON.

| Name | Description |
|---|---|
| [`mn.load`][moniac.load] | Load a model file (`.md`/`.sd`/`.mdl`/`.xmile`/`.stmx`/`.json`) or a model from the built-in library. |
| [`mn.parse`][moniac.parse] | Read a model from moniac text or a Markdown document. |
| [`mn.parse_file`][moniac.parse_file] | Read a model from a `.md` / `.sd` file. |
| [`mn.read_vensim`][moniac.io.vensim.read_vensim] | Convert a Vensim `.mdl` file, or the text of one, into a `Model`. |
| [`mn.read_xmile`][moniac.io.xmile.read_xmile] | Read an XMILE model (`.xmile`, or Stella's `.stmx`), from a path or from text. |
| [`Model.save`][moniac.Model.save] | Save as a Markdown model file (`.md`), or as the model's IR in JSON (`.json`). |
| [`Model.to_markdown`][moniac.Model.to_markdown] | A literate Markdown document with front matter and an `sd` block. |
| [`Model.to_xmile`][moniac.Model.to_xmile] | The model as an XMILE 1.0 document, the interchange format of system dynamics tools; written to `path` when one is given. `moniac.read_xmile` reads it back. See `moniac.io.xmile_write` for what XMILE has no place for. |
| [`Model.to_pysd`][moniac.Model.to_pysd] | The model as a PySD model, through XMILE (needs `moniac[interop]`). |
| [`Model.to_text`][moniac.Model.to_text] | The model in the moniac language (equations only). |
| [`Model.from_text`][moniac.Model.from_text] | Same as `moniac.parse`. |
| [`Model.from_file`][moniac.Model.from_file] | Same as `moniac.parse_file`. |

## The model IR { #ir }

Every way of writing a model gives the same intermediate representation (IR): immutable elements whose equations are expression trees. `m.to_ir()` returns it, `m.save("model.json")` writes it as stable JSON, `m.explain()` shows what the compiler makes of it, and `mn.diff` compares two models through it.

| Name | Description |
|---|---|
| [`Model.to_ir`][moniac.Model.to_ir] | The model's IR (`moniac.ir`): the form the compiler checks and runs. |
| [`Model.explain`][moniac.Model.explain] | What the compiler makes of the model, as text (and a table in notebooks). |
| [`mn.from_ir`][moniac.from_ir] | A `Model` from its IR, the inverse of `Model.to_ir`. |
| [`mn.read_json`][moniac.read_json] | Read a model saved as JSON (`m.save("model.json")`, or `ir.to_json()`). |
| [`mn.diff`][moniac.diff] | Added, removed and changed elements from model `a` to model `b`. |
| [`mn.ir`][moniac.ir] | The model IR: one form for every way of writing a model. |
| [`ir.Model`][moniac.ir.Model] | The IR of a model: its name, settings, metadata and elements. |
| [`ir.Model.to_json`][moniac.ir.Model.to_json] | The IR as JSON text: sorted keys, two-space indents, one line per equation. |
| [`ir.Model.from_json`][moniac.ir.Model.from_json] | Read the JSON written by `to_json`. |
| [`ir.Settings`][moniac.ir.Settings] | Simulation settings: the time grid and the integration method. |
| [`ir.Element`][moniac.ir.Element] | One named element of a model. |
| [`ir.DataRef`][moniac.ir.DataRef] | The values of a `data` element that the model carries with it. |
| [`ir.Expr`][moniac.ir.Expr] | Base class of the expression nodes. |
| [`ir.Number`][moniac.ir.Number] | A number literal. |
| [`ir.Name`][moniac.ir.Name] | A reference to a model element or to a reserved name (`time`, `dt`, `PI`). |
| [`ir.Call`][moniac.ir.Call] | A call of a built-in function, a lookup or a Python function of the model. |
| [`ir.Unary`][moniac.ir.Unary] | A unary operation: `-x`, `+x` or `not x`. |
| [`ir.Binary`][moniac.ir.Binary] | A binary operation: arithmetic, or the logical `and` and `or`. |
| [`ir.Compare`][moniac.ir.Compare] | A comparison, possibly chained: `a < b` or `0 <= x < 1`. |
| [`ir.Conditional`][moniac.ir.Conditional] | `then if test else orelse`, the inline form of `IF_THEN_ELSE(test, then, orelse)`. |
| [`ir.Points`][moniac.ir.Points] | A literal table of `(x, y)` points: the second argument of `WITH_LOOKUP`. |
| [`ir.walk`][moniac.ir.walk] | Every node of `expr`, parents before children, in written order. |
| [`ir.names`][moniac.ir.names] | The names `expr` reads, in written order, each once (function names excluded). |
| [`ir.calls`][moniac.ir.calls] | The calls in `expr`, outer calls before the calls in their arguments. |
| [`ir.transform`][moniac.ir.transform] | Rebuild `expr` bottom-up: `fn` gets each node after its children were rebuilt. |
| [`ir.schema`][moniac.ir.schema] | The JSON Schema of the IR's JSON form, as a dictionary. |

## Running and checking { #run }

`run` returns a pandas DataFrame indexed by time, or an `Ensemble` when a parameter is given several values.

| Name | Description |
|---|---|
| [`Model.run`][moniac.Model.run] | Simulate the model. |
| [`Model.check`][moniac.Model.check] | Structural and unit checks; returns a list of issues (empty is good). |

## Results { #results }

A single run is a DataFrame with the `df.sd` helpers; many runs are an `Ensemble`. Tables are pandas unless `mn.options.dataframe` says `"polars"`; polars tables have the same `df.sd` helpers. An argument of the type `TableLike` (`moniac.core.frames.TableLike`) takes a pandas DataFrame or Series, a polars DataFrame, LazyFrame or Series, a pyarrow Table, or any object with a `to_pandas()` method; a table without an index takes its `time` column, or else its first column, as the times.

| Name | Description |
|---|---|
| [`mn.options`][moniac.core.options.Options] | Settings for the whole session, read and set as attributes. |
| [`options.dataframe`][moniac.core.options.Options.dataframe] | The library of returned tables: `"pandas"` or `"polars"`. |
| [`df.sd.plot`][moniac.core.results.SDAccessor.plot] | Line chart of the chosen columns (all stocks by default). |
| [`df.sd.get`][moniac.core.results.SDAccessor.get] | The values of one variable: `df.sd.get("population")`. |
| [`df.sd.phase`][moniac.core.results.SDAccessor.phase] | Phase plot: `y` against `x`. |
| [`df.sd.at`][moniac.core.results.SDAccessor.at] | All variables at `time` (linear interpolation). |
| [`df.sd.units`][moniac.core.results.SDAccessor.units] | Unit of every column that has one. |
| [`df.sd.fit`][moniac.core.results.SDAccessor.fit] | Fit statistics (RMSE, MAPE, Theil decomposition) against data. |
| [`df.sd.time_label`][moniac.core.results.SDAccessor.time_label] | Axis label for time, with the time unit: `"time (year)"`. |
| [`df.sd.to_long`][moniac.core.results.SDAccessor.to_long] | Tidy table with columns `time, variable, value` (for seaborn, plotnine, polars). |
| [`df.sd.to_polars`][moniac.core.results.SDAccessor.to_polars] | The table as a polars DataFrame, with time as the first column (needs `polars`). |
| [`df.sd.to_xarray`][moniac.core.results.SDAccessor.to_xarray] | The table as an `xarray.Dataset` with the dimension `time` (needs `xarray`); the units are in the `attrs` of every variable. |
| [`pl.DataFrame.sd`][moniac.core.results.SDNamespace] | `df.sd` on a polars result table: the helpers of the pandas accessor. |
| [`mn.Ensemble`][moniac.Ensemble] | Many runs of one model, stored as a `time × variable × run` array. |
| [`Ensemble.n_runs`][moniac.Ensemble.n_runs] | Number of runs (also `len(ensemble)`). |
| [`Ensemble.shape`][moniac.Ensemble.shape] | `(times, variables, runs)`: the shape of `values`. |
| [`Ensemble.runs`][moniac.Ensemble.runs] | Iterate over the runs: `for params, df in ens.runs(): ...`. |
| [`Ensemble.run`][moniac.Ensemble.run] | One member as an ordinary result table. |
| [`Ensemble.mean`][moniac.Ensemble.mean] | Mean of `name` across runs at every time. |
| [`Ensemble.quantiles`][moniac.Ensemble.quantiles] | Quantiles across runs at every time (columns are the quantiles). |
| [`Ensemble.at`][moniac.Ensemble.at] | Values at `time` (linear interpolation) for every run. |
| [`Ensemble.final`][moniac.Ensemble.final] | Final values of every run, next to the parameters that produced them. |
| [`Ensemble.probability`][moniac.Ensemble.probability] | Share of runs for which `predicate(value)` is true. |
| [`Ensemble.sensitivity`][moniac.Ensemble.sensitivity] | Correlation between each varied parameter and the output. |
| [`Ensemble.varying`][moniac.Ensemble.varying] | Parameters that differ between runs. |
| [`Ensemble.run_labels`][moniac.Ensemble.run_labels] | A label per run: the value when one parameter varies, else `"a=1, b=2"`. |
| [`Ensemble.sel`][moniac.Ensemble.sel] | The runs whose parameters have the given values, as a smaller ensemble. |
| [`Ensemble.to_long`][moniac.Ensemble.to_long] | Long table: `run, time, variable, value` (plus parameter columns). |
| [`Ensemble.to_polars`][moniac.Ensemble.to_polars] | The long table of `to_long` as a polars DataFrame (needs `polars`). |
| [`Ensemble.to_xarray`][moniac.Ensemble.to_xarray] | The runs as an `xarray.Dataset` (needs `xarray`), one data variable per model variable, with the units in `attrs`. |
| [`Ensemble.plot`][moniac.Ensemble.plot] | One line per run for small sweeps (up to 8 runs), otherwise a fan chart. |

## Structure and diagrams { #structure }

Feedback loops, causal links, stock-and-flow diagrams, the studio and causal loop diagrams.

| Name | Description |
|---|---|
| [`Model.loops`][moniac.Model.loops] | Feedback loops with their polarity (R = reinforcing, B = balancing). |
| [`Model.links`][moniac.Model.links] | Causal links with their polarity. |
| [`Model.diagram`][moniac.Model.diagram] | Stock-and-flow (`"sfd"`) or causal loop (`"cld"`) diagram. |
| [`Model.studio`][moniac.Model.studio] | Open the model in moniac studio, a page served from this computer. |
| [`Model.explore`][moniac.Model.explore] | Sliders for constants that re-run the model and redraw it (Jupyter). |
| [`mn.loops`][moniac.analysis.loops.loops] | Feedback loops: id (R1, B1 ...), polarity, length, variables and path. |
| [`mn.links`][moniac.analysis.loops.links] | Every causal link `source → target` with its polarity. |
| [`mn.cld`][moniac.dsl.cld.cld] | Read a causal loop diagram from text (see module docs for the syntax). |
| [`mn.CLD`][moniac.dsl.cld.CLD] | A causal loop diagram: named variables joined by signed links. |
| [`CLD.from_model`][moniac.dsl.cld.CLD.from_model] | The causal structure of a quantitative model (constants left out). |
| [`CLD.from_text`][moniac.dsl.cld.CLD.from_text] | Read a diagram from text; same as `moniac.cld`. |
| [`CLD.variables`][moniac.dsl.cld.CLD.variables] | Variable names in the order they first appear. |
| [`CLD.table`][moniac.dsl.cld.CLD.table] | The links: source, target, polarity and whether they are delayed. |
| [`CLD.loops`][moniac.dsl.cld.CLD.loops] | Feedback loops with their polarity (R = reinforcing, B = balancing). |
| [`CLD.label`][moniac.dsl.cld.CLD.label] | The text a drawing shows for a variable. |
| [`CLD.diagram`][moniac.dsl.cld.CLD.diagram] | The diagram: variables on a circle with curved signed links and loop markers (`style="sketch"`, SVG), or Mermaid text (`style="mermaid"`). |

## Analysis { #analysis }

Steady states, sensitivity, calibration, policy search and validation. The `Model` methods are shortcuts for the functions with the model as first argument, and no analysis changes the model it receives. The result objects all answer `summary()`, `to_frame()`, `plot()` and `model` (`AnalysisResult`).

| Name | Description |
|---|---|
| [`Model.equilibrium`][moniac.Model.equilibrium] | Find a steady state and classify its stability. |
| [`mn.equilibrium`][moniac.analysis.equilibrium.equilibrium] | Find stock values where every net flow is zero, then classify stability. |
| [`EquilibriumResult`][moniac.analysis.equilibrium.EquilibriumResult] | What `equilibrium` found. |
| [`EquilibriumResult.plot`][moniac.analysis.equilibrium.EquilibriumResult.plot] | The eigenvalues in the complex plane, with the stable half shaded. |
| [`Model.sweep`][moniac.Model.sweep] | Run once per value of `param`, or once per combination of values (vectorised). |
| [`mn.sweep`][moniac.analysis.sensitivity.sweep] | Run once for every value of `param`, or for every combination of values. |
| [`Model.monte_carlo`][moniac.Model.monte_carlo] | Monte Carlo runs with parameters drawn from `dists`. |
| [`mn.monte_carlo`][moniac.analysis.sensitivity.monte_carlo] | `n` runs with parameters drawn from `dists`. |
| [`mn.sample`][moniac.analysis.sensitivity.sample] | Draw `n` parameter sets. `method`: `"lhs"` (Latin hypercube) or `"random"`. |
| [`Model.calibrate`][moniac.Model.calibrate] | Estimate constants by fitting the model to data: `mn.calibrate(m, data, params)`. |
| [`mn.calibrate`][moniac.analysis.calibration.calibrate] | Estimate constants by fitting the model to data. |
| [`CalibrationResult`][moniac.analysis.calibration.CalibrationResult] | What `calibrate` found. |
| [`CalibrationResult.plot`][moniac.analysis.calibration.CalibrationResult.plot] | Simulated lines against the data points, one panel per target. |
| [`Model.optimize`][moniac.Model.optimize] | Constants that minimise or maximise an objective: `mn.optimize(m, objective, params)`. |
| [`mn.optimize`][moniac.analysis.optimize.optimize] | Find constants (within bounds) that minimise — or maximise — an objective. |
| [`OptimizeResult`][moniac.analysis.optimize.OptimizeResult] | What `optimize` found. |
| [`OptimizeResult.plot`][moniac.analysis.optimize.OptimizeResult.plot] | The run with the best constants: the objective's variable, or else the stocks. |
| [`Model.backcast`][moniac.Model.backcast] | The policy that reaches future targets: `mn.backcast(m, targets, controls)`. |
| [`mn.backcast`][moniac.analysis.optimize.backcast] | Find the policy that reaches future targets. |
| [`BackcastResult`][moniac.analysis.optimize.BackcastResult] | What `backcast` found. |
| [`BackcastResult.plot`][moniac.analysis.optimize.BackcastResult.plot] | The run with the policy, with the targets as diamonds. |
| [`AnalysisResult`][moniac.analysis.protocol.AnalysisResult] | What every analysis result answers: `summary()`, `to_frame()`, `plot()`, `model`. |
| [`AnalysisResult.summary`][moniac.analysis.protocol.AnalysisResult.summary] | A headline and short tables, shown as HTML in a notebook. |
| [`AnalysisResult.to_frame`][moniac.analysis.protocol.AnalysisResult.to_frame] | The values the analysis found, as a table. |
| [`AnalysisResult.plot`][moniac.analysis.protocol.AnalysisResult.plot] | A chart of the result (matplotlib). |
| [`AnalysisResult.model`][moniac.analysis.protocol.AnalysisResult.model] | The model behind the result. Analyses never change the model they receive. |
| [`Summary`][moniac.analysis.protocol.Summary] | A short report of an analysis result: a headline and one or more small tables. |
| [`mn.fit_stats`][moniac.analysis.validation.fit_stats] | Fit statistics for two equally long sequences (NaN pairs are dropped). |
| [`mn.fit_table`][moniac.analysis.validation.fit_table] | Fit statistics per variable: simulation interpolated at the data times. |
| [`mn.dt_test`][moniac.analysis.validation.dt_test] | Integration-error test: rerun with `dt / factor` and compare. |
| [`mn.extreme_conditions`][moniac.analysis.validation.extreme_conditions] | Run extreme cases and report NaN/infinite values and negative stocks. |

## Experiments, simulators and games { #experiments }

Scenarios compared side by side, runs advanced step by step, and decisions made every period by people, rules or language models.

| Name | Description |
|---|---|
| [`Model.experiments`][moniac.Model.experiments] | Thought experiments shipped with the model (from its front matter). |
| [`Model.experiment`][moniac.Model.experiment] | Run a thought experiment from the model file: baseline vs. scenario. |
| [`mn.Experiment`][moniac.experiment.scenarios.Experiment] | A set of named scenarios run on the same model. |
| [`Experiment.add`][moniac.experiment.scenarios.Experiment.add] | Add a scenario: constants to change, as a dict or as keywords. |
| [`Experiment.run`][moniac.experiment.scenarios.Experiment.run] | Run every scenario and return an `ExperimentResult`. |
| [`ExperimentResult`][moniac.experiment.scenarios.ExperimentResult] | The runs of an experiment, one result table per scenario. |
| [`ExperimentResult.table`][moniac.experiment.scenarios.ExperimentResult.table] | Scenario × variable table of final values (or values at a time). |
| [`ExperimentResult.plot`][moniac.experiment.scenarios.ExperimentResult.plot] | One variable across the scenarios (default: the first watched one). |
| [`Model.simulator`][moniac.Model.simulator] | Step-by-step simulator for interactive use and decision games. |
| [`mn.Simulator`][moniac.experiment.simulator.Simulator] | A run you advance yourself, changing constants on the way. |
| [`Simulator.time`][moniac.experiment.simulator.Simulator.time] | The current time. |
| [`Simulator.done`][moniac.experiment.simulator.Simulator.done] | True once the run has reached its stop time. |
| [`Simulator.state`][moniac.experiment.simulator.Simulator.state] | Current value of every recorded variable. |
| [`Simulator.steps`][moniac.experiment.simulator.Simulator.steps] | Iterate over the run, advancing between the turns of a `for` loop. |
| [`Simulator.set`][moniac.experiment.simulator.Simulator.set] | Change constants from the current time onwards: `sim.set(tax_rate=0.3)`. |
| [`Simulator.step`][moniac.experiment.simulator.Simulator.step] | Advance `n` time steps (`dt` each). |
| [`Simulator.advance`][moniac.experiment.simulator.Simulator.advance] | Advance by `duration` time units, or until time `until`. |
| [`Simulator.run_to_end`][moniac.experiment.simulator.Simulator.run_to_end] | Advance to the stop time and return `history`. |
| [`Simulator.history`][moniac.experiment.simulator.Simulator.history] | The run so far, as a result table. |
| [`Simulator.changes`][moniac.experiment.simulator.Simulator.changes] | Log of parameter changes made during the run. |
| [`mn.DecisionGame`][moniac.experiment.game.DecisionGame] | A model in which one constant is decided every `period` by a person or a program. |
| [`DecisionGame.from_model`][moniac.experiment.game.DecisionGame.from_model] | Build the game described in the model's front matter (`game:`). |
| [`DecisionGame.observation`][moniac.experiment.game.DecisionGame.observation] | The observed variables now: `{name: value}`. |
| [`DecisionGame.decide`][moniac.experiment.game.DecisionGame.decide] | Apply a decision for the next period and return the new observation. |
| [`DecisionGame.play`][moniac.experiment.game.DecisionGame.play] | Let `policy(observation, time) -> decision` play until the end (or `rounds`). |
| [`DecisionGame.log`][moniac.experiment.game.DecisionGame.log] | One row per round: time, what was observed, and the decision. |
| [`DecisionGame.history`][moniac.experiment.game.DecisionGame.history] | Full simulated trajectory (every dt). |
| [`DecisionGame.score`][moniac.experiment.game.DecisionGame.score] | The score so far (None when the game has no score). |
| [`DecisionGame.time`][moniac.experiment.game.DecisionGame.time] | The current time. |
| [`DecisionGame.done`][moniac.experiment.game.DecisionGame.done] | True once the game has reached its horizon. |
| [`DecisionGame.widget`][moniac.experiment.game.DecisionGame.widget] | Play the game in Jupyter (requires `ipywidgets`). |

## Charts { #charts }

matplotlib charts in moniac's style. Each returns the axes (or figure) it drew on.

| Name | Description |
|---|---|
| [`mn.plot`][moniac.viz.plot.plot] | Line chart of `columns` over time. |
| [`mn.plot_phase`][moniac.viz.plot.plot_phase] | Plot `y` against `x` (a trajectory in state space). |
| [`mn.plot_compare`][moniac.viz.plot.plot_compare] | One variable across scenarios: `{"baseline": df1, "policy": df2}`. |
| [`mn.plot_ensemble`][moniac.viz.plot.plot_ensemble] | Fan chart: median line with central bands across runs (e.g. 50% and 90%). |
| [`mn.plot_fit`][moniac.viz.plot.plot_fit] | Simulated lines against observed points, one panel per variable. |
| [`mn.use_korean_font`][moniac.viz.style.use_korean_font] | Make matplotlib draw Korean text. |

## Data { #data }

Series from statistical services, as pandas objects. They need a network connection; ECOS and KOSIS also need a free API key.

| Name | Description |
|---|---|
| [`mn.data.fred`][moniac.data.fred] | A FRED series, e.g. `fred("GDPC1")` (US real GDP) or `fred("UNRATE")`. |
| [`mn.data.worldbank`][moniac.data.worldbank] | A World Bank indicator by year, e.g. `worldbank("NY.GDP.MKTP.KD", "KOR")`. |
| [`mn.data.ecos`][moniac.data.ecos] | A Bank of Korea ECOS series (한국은행 경제통계시스템). |
| [`mn.data.kosis`][moniac.data.kosis] | Rows of a KOSIS statistics table (통계청 KOSIS 통계자료 API), as a DataFrame. |
| [`mn.data.to_decimal_year`][moniac.data.to_decimal_year] | Convert dates to decimal years: 2020-07-02 -> about 2020.5. |

## Model library { #library }

The models that ship with moniac; see the [model library](library.md) for what each one shows.

| Name | Description |
|---|---|
| [`mn.library.names`][moniac.library.names] | Ids of the library models, sorted. |
| [`mn.library.catalog`][moniac.library.catalog] | One row per library model: title, domain, behaviour pattern and reference. |
| [`mn.library.load`][moniac.library.load] | A library model as a `Model` (also `mn.load(name)`). |
| [`mn.library.read`][moniac.library.read] | The Markdown source of a library model. |
| [`mn.library.path`][moniac.library.path] | Path of a library model file; suggests close names for a typo. |

## Structure catalog { #patterns }

`pt` stands for `from moniac import patterns as pt`. Each function adds a structure to a model as a module (`mn.Module`) and returns it; the [structure catalog](patterns/index.md) has a page for each, with its diagrams, its behaviour and a thought experiment.

| Name | Description |
|---|---|
| [`pt.catalog`][moniac.patterns.catalog] | One row per structure: its title, group, input and output ports and first source. |
| [`pt.names`][moniac.patterns.names] | The names of the functions that add a structure, in the order of the catalog. |
| [`pt.exponential_growth`][moniac.patterns.exponential_growth] | Add exponential growth: a stock that grows by the fraction `growth_rate` of itself in every unit of time, `initial * exp(growth_rate * t)`. |
| [`pt.exponential_decay`][moniac.patterns.exponential_decay] | Add exponential decay: a stock that loses `1 / time_constant` of itself in every unit of time, `initial * exp(-t / time_constant)`. |
| [`pt.goal_seeking`][moniac.patterns.goal_seeking] | Add goal seeking: a stock that moves towards `goal` and closes `1 / adjustment_time` of the remaining gap in every unit of time. |
| [`pt.logistic_growth`][moniac.patterns.logistic_growth] | Add logistic growth: a stock that grows almost exponentially while it is small and levels off at `carrying_capacity`, along an S-shaped curve. |
| [`pt.overshoot_and_collapse`][moniac.patterns.overshoot_and_collapse] | Add overshoot and collapse: a population that harvests a renewable resource. |
| [`pt.material_delay`][moniac.patterns.material_delay] | Add a material delay of the given `order`: a chain of `order` stocks, each of which passes on its contents with the time constant `delay_time / order`. |
| [`pt.information_delay`][moniac.patterns.information_delay] | Add an information delay: the value that someone perceives follows the actual value with the average delay `delay_time` (exponential smoothing). |
| [`pt.adaptive_expectations`][moniac.patterns.adaptive_expectations] | Add adaptive expectations: the expected value is revised by `1 / adjustment_time` of its error, `actual - expected`, in every unit of time. |
| [`pt.trend_extrapolation`][moniac.patterns.trend_extrapolation] | Add trend extrapolation: the fractional growth rate that a decision maker reads from the recent past of `actual`, and a forecast `forecast_horizon` ahead. |
| [`pt.aging_chain`][moniac.patterns.aging_chain] | Add an aging chain: one stock for each of `cohorts`, in which whatever enters stays `residence_time` on average and then moves on to the next cohort. |
| [`pt.coflow`][moniac.patterns.coflow] | Add a co-flow: the average of an attribute of what a stock of the model holds, such as the average skill of a workforce or the average age of machines. |
| [`pt.stock_management`][moniac.patterns.stock_management] | Add stock management with a supply line: one stage of a supply chain, as in the beer game. |
| [`pt.capacity_expansion`][moniac.patterns.capacity_expansion] | Add capacity expansion: capacity that follows demand through a construction delay. |
| [`pt.bass_diffusion`][moniac.patterns.bass_diffusion] | Add Bass diffusion: potential adopters become adopters through advertising (`innovation`, the coefficient p) and through word of mouth (`imitation`, the coefficient q, times the share of the market that has adopted). |
| [`pt.sir`][moniac.patterns.sir] | Add the SIR model of an epidemic in a closed population. |
| [`pt.learning_curve`][moniac.patterns.learning_curve] | Add a learning curve: the unit cost falls to `progress_ratio` of its value whenever cumulative production doubles. |
| [`pt.market_share`][moniac.patterns.market_share] | Add attractiveness and market share: customers move towards the product that is more attractive, in proportion. |
| [`pt.capital_accumulation`][moniac.patterns.capital_accumulation] | Add capital accumulation: the share `saving_rate` of output is invested, and capital wears out at `depreciation_rate`. |
| [`pt.debt_dynamics`][moniac.patterns.debt_dynamics] | Add debt dynamics: debt grows by new borrowing, the share `deficit_ratio` of income, and by interest on itself. |
| [`pt.Pattern`][moniac.patterns.Pattern] | A structure of the catalog: a module whose members have units and Korean labels. |
| [`Pattern.param`][moniac.patterns.Pattern.param] | A parameter of the structure: a constant for a number, and an auxiliary for an expression of the model, which may change during the run. |
| [`Pattern.port`][moniac.patterns.Pattern.port] | Give the input port `variable` its unit and its Korean label. |
| [`Pattern.named`][moniac.patterns.Pattern.named] | The labels of the member `name`: its path in English, and the module's path with the Korean term `ko` in Korean. |

## Drafting models with Claude { #llm }

Needs the `llm` extra (`pip install "moniac[llm]"`) and credentials: sign in with `ant auth login` or set `ANTHROPIC_API_KEY`.

| Name | Description |
|---|---|
| [`mn.llm.generate`][moniac.llm.generate] | Ask Claude for a model of `description`; validate it and ask for fixes. |
| [`GenerationResult`][moniac.llm.GenerationResult] | What `generate` returned. |
| [`mn.llm.validate`][moniac.llm.validate] | Problems in a model document, as sentences an LLM can act on (empty = clean). |
| [`mn.llm.system_prompt`][moniac.llm.system_prompt] | Instructions that teach an LLM the moniac language, with optional example models. |
| [`mn.llm.retrieve`][moniac.llm.retrieve] | Ids of the `k` library models closest to `description` (TF-IDF cosine). |
| [`mn.llm.extract`][moniac.llm.extract] | The model document in an LLM reply: front matter plus the `sd` blocks. |
| [`mn.llm.LLMAgent`][moniac.llm.LLMAgent] | An LLM decision-maker for `DecisionGame`. |

## Language, glossary and Jupyter { #settings }

| Name | Description |
|---|---|
| [`mn.set_lang`][moniac.set_lang] | Set the language for messages and plot labels: `"en"` or `"ko"`. |
| [`mn.get_lang`][moniac.get_lang] | Return the current language code (`"en"` or `"ko"`). |
| [`mn.glossary`][moniac.terms.glossary] | Look up a system dynamics term in English and Korean (`mn.glossary`). |
| [`%load_ext moniac`][moniac.jupyter] | Jupyter cell magics. |

## Errors { #errors }

The errors moniac defines all derive from `MoniacError`, so `except mn.MoniacError` catches them; some also derive from the built-in exception that fits them. A missing model file raises Python's own `FileNotFoundError`.

| Class | Derives from | Meaning |
|---|---|---|
| [`mn.MoniacError`][moniac.errors.MoniacError] | `Exception` | Base class for all moniac errors. |
| [`mn.ParseError`][moniac.errors.ParseError] | `MoniacError` | The model text could not be read. |
| [`mn.EquationError`][moniac.errors.EquationError] | `MoniacError` | An equation is not valid. |
| [`mn.ModelError`][moniac.errors.ModelError] | `MoniacError` | The model structure is not valid (undefined names, loops, wiring). |
| [`mn.UndefinedNameError`][moniac.errors.UndefinedNameError] | `ModelError` | An equation refers to a name that is not defined. |
| [`mn.DimensionError`][moniac.errors.DimensionError] | `ModelError` | A dimension, an element of one or a subscript does not fit the model. |
| [`mn.AlgebraicLoopError`][moniac.errors.AlgebraicLoopError] | `ModelError` | Auxiliaries depend on each other in a circle with no stock in between. |
| [`mn.SimulationError`][moniac.errors.SimulationError] | `MoniacError` | The simulation could not be run. |
| [`mn.data.DataSourceError`][moniac.data.sources.DataSourceError] | `MoniacError`, `ConnectionError` | A data service did not answer, turned the request down or did not accept the key. |
| [`mn.llm.LLMError`][moniac.llm.LLMError] | `MoniacError`, `RuntimeError` | The LLM did not return a usable answer. |
| [`moniac.viz.studio.StudioError`][moniac.viz.studio.StudioError] | `MoniacError`, `ValueError` | A request the studio cannot serve (answered with HTTP 400). |
| [`mn.SimulationWarning`][moniac.errors.SimulationWarning] | `UserWarning` | Something looks wrong in the simulation results (NaN, infinity). |
