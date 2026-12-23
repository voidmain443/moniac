# SD-Markdown reference

SD-Markdown is the text format of moniac's model files. Python code builds the same models
from variables and operators, as the [Python guide](python.md) shows; `m.save()` writes any
model as SD-Markdown and `mn.load()` reads it back. The text format suits the places where
a model is read without Python: a pull request, a page on GitHub, the appendix of a paper
or the reply of a language model.

An SD-Markdown model is either plain model code or a Markdown document that contains
model code in fenced `sd` blocks. `mn.parse(text)` and `mn.load(path)` accept both. The
[glossary](glossary.md) defines the system dynamics terms used here in English and Korean.
This page explains the language with examples; the [specification](spec/language.md) defines
it rule by rule, with its grammar.

## Documents

````text
---                          ← optional YAML front matter
title: {en: ..., ko: ...}
time: {start: 0, stop: 100, dt: 0.25, unit: year}
---

Prose for readers. It is ignored by the parser.

```sd                         ← model code; a document may hold several sd blocks
stock population = 1000 [people]
...
```

```cld                        ← optional causal loop diagram (see below)
births -> population (+)
```
````

Without any fenced block the whole text is read as model code.

## Definitions

One definition per line. A definition may continue on the next line when brackets are
still open, the line ends with a comma, or it ends with a backslash.

| Form | Meaning |
|---|---|
| `stock NAME = initial [unit]` | A stock. Its net flow comes from the flows attached to it. |
| `NAME = INTEG(net_flow, initial) [unit]` | A stock in Vensim style, without separate flow definitions. |
| `flow NAME: SOURCE -> TARGET = rate [unit/time]` | A flow from `SOURCE` to `TARGET`. Leave one side empty for a source or sink outside the model. `→` works as well as `->`. |
| `const NAME = value [unit]` | A parameter. An expression of other constants is allowed and is recomputed when they change. |
| `aux NAME = expression [unit]` | An auxiliary variable. The keyword is optional: without one, an expression defines an auxiliary, a bare number a constant, a list of points a lookup, and `INTEG(...)` a stock. |
| `lookup NAME = (x1, y1), (x2, y2), ... [unit]` | A table function with linear interpolation, held flat outside its range. Call it as `NAME(x)`. |
| `data NAME [unit]` | An exogenous time series, supplied with `run(data={...})`. |

Korean keywords are equivalent: `저량` (stock), `유량` (flow), `보조`/`보조변수` (aux),
`상수` (const), `표` (lookup), `자료` (data). `constant` and `table` are accepted aliases.

Names are Unicode identifiers: letters, digits and underscores, not starting with a digit.
`time`, `dt`, `TIME_STEP`, `INITIAL_TIME`, `FINAL_TIME`, `SAVEPER`, `PI` and `INF` are
reserved.

Numbers are decimal, with an optional fraction and exponent and underscores between digits
(`0.03`, `2e6`, `1_000`). `INF` is infinity: `const cap = INF` turns a limit such as
`MIN(cap, demand)` off, and `m.const("cap", math.inf)` is saved that way. A number too large
for a float, such as `1e309`, is infinity too. NaN has no written form, so a constant cannot
be NaN.

A `#` starts a comment. A comment on a definition line becomes the variable's
documentation.

## Units

Units go in square brackets after the definition. They are products and quotients of
words with integer powers: `people/year`, `USD/(person*year)`, `units/week^2`, `1/year`.
`1`, `dmnl`, `dimensionless`, `%`, `fraction` and `ratio` mean dimensionless. Unknown words
are base units of their own, as in Vensim. Common plural and Korean forms are merged
(`years`, `yr` and `년` are all `year`).

`m.check()` infers units through every equation and reports flows that do not match their
stock per time unit, sums of different units and arguments of `EXP`, `LN` and similar
functions that are not dimensionless.

## Expressions

| Syntax | Meaning |
|---|---|
| `+ - * / ^ **` | Arithmetic. `^` is power. `×`, `÷`, `−` and `·` are read as `*`, `/`, `-` and `*`. |
| `< <= > >= == != <> =` | Comparisons. A single `=` inside an expression compares, as in Vensim. `≤ ≥ ≠` work too. |
| `and or not`, `:AND: :OR: :NOT:` | Logic. |
| `IF_THEN_ELSE(cond, a, b)` | Conditional, evaluated element-wise in ensembles. |
| `time`, `dt` | The current time and the time step. |

Names with spaces from Vensim (`average lifetime`) are written with underscores
(`average_lifetime`). Function names are case-insensitive, and `IF THEN ELSE` with spaces
is accepted.

## Dimensions

A `dim` line names a dimension and its elements. A variable with the dimension in brackets
after its name has one value for each element, and its equation is written once:

```sd
dim region: seoul, busan
dim age: "0-14", "15-64", "65+"

stock population[region, age] = 1.0, 6.5, 1.8; 0.3, 2.2, 0.8   [million people]
flow deaths[region, age]: population -> = population * mortality   [million people/year]
const mortality[age] = 0.0003, 0.002, 0.04   [1/year]
aux by_region[region] = SUM(population[age!])   [million people]
aux total = SUM(population[region!, age!])   [million people]
aux old_share[region] = population["65+"] / by_region
```

- An element is a name, or text in quotation marks when it is not a name (`"0-14"`).
  The text is words with one blank between them, without commas, square brackets,
  quotation marks or backslashes; [LANG-DIM-1](spec/language.md#LANG-DIM-1) has the
  whole rule. `차원` is the Korean keyword.
- The brackets of the subscripts touch the name. In a model with dimensions, a unit after
  the name needs a blank in front of it: `stock x[region] [people] = 1`.
- A list of numbers gives a constant or the initial value of a stock one value for each
  element, in the order of the dimensions. A `;` may end each row.
- Values are matched by the names of their dimensions. `population * mortality` multiplies
  every region by the mortality of each age group.
- `population[seoul]` picks an element, in any order of the subscripts. `SUM`, `PROD`,
  `VMIN` and `VMAX` work over the dimensions marked with `!`, and `ELMCOUNT(region)` is the
  number of elements.
- A variable needs every dimension of its equation, so `aux total = population` is an
  error that names `total` and its line.

A variable can be defined part by part, with an element in place of a dimension:

```sd
dim region: seoul, busan
stock population[region] = 9, 3
aux weight[seoul] = 1
aux weight[busan] = population[busan] / 10
```

The results have a column for each element, `population[seoul,65+]`. The
[Python guide](python.md#dimensions) shows how to read them, and the
[specification](spec/language.md#dimensions) has the rules. Lookups and data variables have
no dimensions, and there are no subranges or mappings between dimensions.

## Modules and macros

A `module` block gives a part of the model a name of its own. Its variables are called by
the module's name, a dot and their own name. Inside the block a name is looked up in the
module first and then outside it:

```sd
aux customer_demand = 4 + STEP(4, 5) [cases/week]

module retailer:                                   # one stage of a supply chain
  input demand = customer_demand [cases/week]
  stock inventory = 12 [cases]
  flow arrivals: -> inventory = orders [cases/week]
  flow shipments: inventory -> = MIN(demand, inventory) [cases/week]
  aux orders = MAX(0, demand + (12 - inventory) / 4) [cases/week]
  output orders, inventory
end

module wholesaler from "retailer" (demand = retailer.orders)
module labour from "population" (birth_rate = 0.02)
aux total_inventory = retailer.inventory + wholesaler.inventory [cases]
```

`input` defines what the module is given: its equation is read outside the block.
`output` lists what the module gives; diagrams draw both as ports. `module NAME from "ID"`
adds a copy of a module defined above, or a model of the [library](library.md) by its id,
and the arguments in parentheses replace constants or auxiliaries of it. The text in
quotes is a name and never a file: to add a model from a file, use
[`Model.module`](python.md#modules-and-macros) in Python. Blocks nest (`plant.line1.buffer`),
and Korean keywords work too: `모듈`, `입력`, `출력`, `끝`.

A `macro` block defines a function with variables of its own. Every call gets its own
copy of them:

```sd
macro ADJUST(x, tau):                    # a first-order smooth, written out
  stock level = x
  flow change: -> level = (x - level) / tau
  return level
end

aux expected = ADJUST(customer_demand, 4)
aux slow = ADJUST(customer_demand, 12)
```

The equations of a macro use its parameters, its own variables, the built-in functions and
other macros. A macro may not call itself, and one call may expand to at most 1000 copies
of macros. The rules are in the specification:
[modules](spec/language.md#modules) and [macros](spec/language.md#macros).

## Built-in functions

| Function | Result |
|---|---|
| `ABS`, `EXP`, `LN`, `LOG(x, base)`, `LOG10`, `SQRT`, `SIN`, `COS`, `TAN`, `ARCSIN`, `ARCCOS`, `ARCTAN`, `TANH`, `SIGN` | Mathematical functions |
| `MIN(a, b, ...)`, `MAX(a, b, ...)`, `POWER(a, b)`, `MODULO(a, b)`, `INTEGER(x)`, `ROUND(x)`, `QUANTUM(x, q)` | Arithmetic helpers |
| `XIDZ(a, b, x)`, `ZIDZ(a, b)` | `a / b`, or `x` (`0`) when `b` is zero |
| `AND`, `OR`, `NOT`, `IF_THEN_ELSE(c, a, b)` | Logic |
| `STEP(height, t0)` | `0` before `t0`, `height` from `t0` on |
| `PULSE(start, width)` | `1` for `width` time units from `start` (at least one time step) |
| `PULSE_TRAIN(start, width, interval, end)` | Repeated pulses |
| `RAMP(slope, start[, end])` | Rises with `slope` from `start`, flat after `end` |
| `SMOOTH(x, τ)`, `SMOOTHI(x, τ, init)` | First-order exponential smoothing (information delay) |
| `SMOOTH3(x, τ)`, `SMOOTH3I(x, τ, init)`, `SMOOTHN(x, τ, init, n)` | Third- and n-th order smoothing |
| `DELAY1(x, τ)`, `DELAY1I(x, τ, init)` | First-order material delay |
| `DELAY3(x, τ)`, `DELAY3I(x, τ, init)`, `DELAYN(x, τ, init, n)` | Third- and n-th order material delay |
| `DELAY_FIXED(x, τ, init)` | Pipeline delay: the input exactly `τ` time units ago |
| `DELAY_CONVEYOR(x, τ, init[, capacity])` | The outflow of a conveyor: what entered `τ` time units ago, `init` before that. With a capacity, what does not fit on the belt waits in front of it |
| `QUEUE_FIFO(x, rate[, init])` | The outflow of a queue that lets at most `rate` pass; the rest waits, `init` at the start |
| `TREND(x, τ, init_trend)` | Fractional growth rate of `x` per time unit |
| `FORECAST(x, τ, horizon)` | Trend extrapolation `horizon` time units ahead |
| `INITIAL(x)` | The value of `x` at the start of the run |
| `ACTIVE_INITIAL(active, initial)` | `active` during the run; `initial` while the initial values are computed, which breaks a circle of initial values |
| `SAMPLE_IF_TRUE(cond, x, init)` | Holds `x` whenever `cond` is true, keeps the last held value otherwise |
| `NPV(stream, rate, init, factor)` | Net present value of a stream, discounted continuously |
| `RANDOM_UNIFORM(lo, hi[, seed])` | One uniform draw per time step |
| `RANDOM_NORMAL(lo, hi, mean, sd[, seed])` | One normal draw per time step, clipped to `[lo, hi]` |
| `RANDOM_EXPONENTIAL(lo, hi, shift, stretch[, seed])` | `shift + stretch * X` with `X` exponential with mean 1, clipped to `[lo, hi]` like the next ones |
| `RANDOM_POISSON(lo, hi, mean, shift, stretch[, seed])` | `X` is a Poisson count with the mean `mean` |
| `RANDOM_GAMMA(lo, hi, order, shift, stretch[, seed])`, `RANDOM_WEIBULL(lo, hi, shape, shift, stretch[, seed])` | `X` has the gamma or the Weibull distribution with that shape and the scale 1 |
| `RANDOM_BETA(lo, hi, alpha, beta, shift, stretch[, seed])` | `X` has the beta distribution |
| `RANDOM_BINOMIAL(lo, hi, p, n, shift, stretch[, seed])` | `X` is the number of successes in `n` trials with the probability `p` |
| `RANDOM_TRIANGULAR(lo, hi, start, peak, end[, seed])` | A draw from the triangle over `[start, end]` with its top at `peak` |
| `PINK_NOISE(mean, sd, τ[, seed])` | First-order autocorrelated noise with standard deviation `sd` |
| `WITH_LOOKUP(x, ((x1, y1), (x2, y2), ...))` | An inline table function |
| `LOOKUP_FORWARD(table, x)`, `LOOKUP_BACKWARD(table, x)` | The `y` of the next or of the previous point of the lookup `table`, without interpolation |
| `LOOKUP_INVERT(table, y)` | The smallest `x` at which the lookup gives `y` |
| `LOOKUP_AREA(table, a, b)` | The area under the lookup from `a` to `b` |
| `GET_DATA_AT_TIME(data, t)` | The data variable `data` at the time `t` instead of now |
| `SUM(x[d!])`, `PROD(x[d!])`, `VMIN(x[d!])`, `VMAX(x[d!])`, `ELMCOUNT(d)` | Sum, product, smallest and largest value over the [dimensions](#dimensions) marked with `!`; the number of elements of a dimension |
| `VECTOR_SELECT(selection, x[d!], missing, action)` | The sum (action 0), product (1), smallest (2), largest (3) or mean (4) of the values of `x` where `selection` is not 0; `missing` where nothing is selected |
| `VECTOR_SORT_ORDER(x, direction)`, `VECTOR_RANK(x, direction)` | Along one dimension: the positions of the elements in sorted order, counted from 0, and the rank of each element, counted from 1; ascending when `direction` is above 0 |
| `ALLOCATE_BY_PRIORITY(request, priority, width, supply)` | Divides `supply` among the elements of a dimension, the highest priority first; requesters whose priorities are closer than `width` share |

The smoothing functions, the material delays (`DELAY1`, `DELAY3`, `DELAYN` and their `I`
forms), `TREND`, `FORECAST`, `INITIAL`, `NPV` and `PINK_NOISE` add hidden stocks to the
model, so they integrate with the same method as the visible stocks. `DELAY_FIXED` keeps a
buffer of past inputs instead, and `SAMPLE_IF_TRUE` keeps its last value, updated once per
step, so it holds the same sample with every fixed-step method. `DELAY_CONVEYOR` and
`QUEUE_FIFO` keep what is on the belt and what waits, and move it once per step.

A conveyor and a queue give their outflow. What is inside them is a stock that you write,
filled by the input and drained by the function; the waiting time follows from it:

```sd
aux calls = 12 + STEP(6, 5)
const capacity = 15
stock waiting = 20
flow arriving: -> waiting = calls
flow served: waiting -> = QUEUE_FIFO(calls, capacity, 20)
aux waiting_time = ZIDZ(waiting, served)
```

A random function with a parameter outside its range, such as a negative Poisson mean,
gives NaN for that step. The [specification](spec/functions.md) defines every function
with its edge cases.
`mn.functions` lists every function name.

## Simulation settings

```sd
@sim start=0 stop=100 dt=0.25 method=rk4 saveper=1 time_unit=year
```

Vensim control lines (`INITIAL TIME = 0`, `FINAL TIME = 100`, `TIME STEP = 0.25`,
`SAVEPER = 1`) and the front matter keys `time` and `method` set the same values.
Arguments to `m.run(...)` override all of them.

| Method | Kind |
|---|---|
| `euler` (default), `rk2`, `rk4` | Fixed time step. Works with every function. |
| `rk45`, `rk23`, `dop853`, `radau`, `bdf`, `lsoda` | Adaptive SciPy solvers, sampled every `saveper`. Not for models with random functions, `DELAY_FIXED`, `DELAY_CONVEYOR`, `QUEUE_FIFO`, `SAMPLE_IF_TRUE` or `TIME_STEP` in equations. |

## Front matter

| Key | Meaning |
|---|---|
| `id`, `title`, `description` | Identification. `title` and `description` may be `{en: ..., ko: ...}`. |
| `domain`, `pattern` | Keywords for the library catalogue. |
| `time: {start, stop, dt, unit, saveper}` | Simulation time. |
| `method` | Integration method. |
| `labels: {en: {name: label}, ko: {...}}` | Display names for charts and tables. |
| `references` | A list of citations, each a string with a DOI link where one exists. |
| `experiments` | Thought experiments (below). |
| `game` | A decision game (below). |
| `summary` | Shown as the description when there is none. |
| `layout: {name: [x, y]}` | Where diagrams draw variables ([LANG-FM-5](spec/language.md#LANG-FM-5)). |

### Thought experiments

```yaml
experiments:
  - id: debt_crisis
    question: {en: "If initial employment is 70% instead of 75%, ...", ko: "..."}
    params: {initial_employment: 0.70}   # the scenario
    baseline: {}                          # optional changes to the baseline
    run: {stop: 300}                      # optional run settings
    watch: [employment_rate, debt_ratio]  # columns for the summary table
```

`m.experiment("debt_crisis")` runs the baseline and the scenario and returns a result with
`question`, `table()` and `plot(column)`. `params` and `baseline` take numbers for
constants and data variables, and the points of a lookup:

```yaml
    params: {growth_rate: 0.03, effect_of_crowding: [[0, 1], [1, 0.5], [2, 0]]}
```

`watch` takes variables, and `run` takes `start`, `stop`, `dt`, `saveper`, `method`,
`seed` (or `rng`) and `data`, numbers for data variables. A constant does not go under
`run`: to change it in both runs, write it under `baseline` and under `params`. Every
experiment has an `id` of its own, other than `baseline`. Anything else is a `ParseError` that names the
experiment, the key and the line ([LANG-FM-3](spec/language.md#LANG-FM-3)).

### Decision games

```yaml
game:
  decision: manual_orders     # the constant the player sets each round
  switch: use_manual_orders   # optional: set to 1 while a person plays
  observe: [net_inventory, supply_line, customer_demand]
  period: 1                   # time between decisions
  score: total_cost           # a variable whose final value is the score
  minimize: true
```

`mn.DecisionGame.from_model(m)` builds the game. `game.widget()` plays it in Jupyter and
`game.play(rule)` plays it with a function of the observation and the time.

## Causal loop diagrams

A `cld` block, `mn.cld(text)` or the `%%cld` magic reads qualitative diagrams:

```cld
income -> consumption (+)
consumption -> income (+)
interest_rate -> investment (-)
investment -> income (+)
income -> interest_rate (+, delay)
```

Polarity goes in brackets, after a colon or after a space: `(+)`, `(-, delay)`, `: -`,
`+`. Add `delay`, `||` or `지연` inside the annotation to mark a delayed link. The result
lists reinforcing and balancing loops, and `diagram()` draws the variables on a circle with
signed curved links, delay marks and loop markers (SVG; `style="mermaid"` gives Mermaid text
instead). The example has a reinforcing loop R1 (income → consumption → income) and a
delayed balancing loop B1 (income → interest_rate → investment → income).

## Vensim compatibility

`mn.read_vensim(path)` (or `mn.load("model.mdl")`) imports equations, `INTEG`, lookups with
or without a range, the control section and documentation. Flows are recovered when an
`INTEG` net flow is a sum of named rates. Subscripts, macros and data equations are not
supported yet and raise a clear error.
