# Python guide

This page shows how to use moniac from Python, in the order of a typical study: get a
model, run it, read the results, vary the parameters, analyse the model, run experiments
and save your work. Every example on this page runs as written; a test executes them. The
[API reference](reference.md) lists every function with all of its parameters, and the
[language reference](language.md) explains the model files.

```python
import moniac as mn
```

`import moniac` loads only NumPy, pandas and the model language. The analysis tools, the
charts and the data connectors load the first time you use them, so the import stays fast.

## Get a model

A model comes from the library, from a file, from text, or from Python code.

```python
solow = mn.load("solow_growth")   # a model from the built-in library
mn.library.names()                # the ids of every library model
```

`mn.load("my_model.md")` reads a model file and `mn.load("model.mdl")` converts a Vensim
file. `mn.parse` reads the same language from a string:

```python
inventory = mn.parse("""
stock inventory = 100 [units]
flow production: -> inventory = (target - inventory) / adjustment_time [units/week]
const target = 150 [units]
const adjustment_time = 4 [week]
@sim stop=30 dt=0.25 time_unit=week
""")
```

In Python, every method that adds an element returns the model, so the calls can be
chained:

```python
bathtub = (
    mn.Model("bathtub", stop=60, dt=0.25, time_unit="minute")
    .stock("water", 50, unit="L")
    .flow("inflow", 5, target="water", unit="L/minute")
    .flow("drain", "water / drain_time", source="water", unit="L/minute")
    .const("drain_time", 10, unit="minute")
)
```

## Look inside a model

In Jupyter, a model shows itself as a table of its variables. The same information is
available as data:

```python
solow.variables()     # one row per variable: kind, equation, unit, description
solow.stocks          # ['k']
solow.constants       # the parameters
solow.params          # their current values
solow.units           # the unit of every variable
solow.label("k", "ko")  # the Korean label from the model file
print(solow.source())   # the Python code moniac generated for the model
```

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

The time settings come from the model file (`@sim` or the `time:` front matter).
`method` is `"euler"`, `"rk2"` or `"rk4"`. The result keeps the units, labels and
parameters of the run in `df.attrs`.

## Read and plot the results

The `.sd` accessor adds system dynamics helpers to every result table:

```python
df.sd.plot()                          # the stocks
df.sd.plot(["y", "consumption"])      # chosen variables
df.sd.phase("k", "y")                 # one variable against another
df.sd.at(42.5)                        # every variable at t = 42.5, interpolated
df.sd.units()
```

`mn.plot` draws the same charts with more options, such as reference lines. Variables with
different units go into separate panels instead of sharing one axis:

```python
mn.plot(df, ["k", "k_star"], reference={"steady state": df["k_star"].iloc[-1]})
```

Call `mn.set_lang("ko")` to label charts and messages in Korean. `mn.use_korean_font()`
finds a font that can draw Hangul.

## Change parameters

Parameters passed to `run()` apply to that run only; `set()` changes the model's default
values.

```python
solow.run({"saving_rate": 0.3})                       # one run with another value
thrifty = solow.copy("thrifty").set(saving_rate=0.3)  # a variant with a new default
thrifty.params["saving_rate"]
```

A parameter can change over time. Pass a function of time or a pandas Series:

```python
policy = solow.run({"saving_rate": lambda t: 0.2 if t < 50 else 0.3})
policy["k"].iloc[-1]
```

A `data` variable is read from a time series at every step:

```python
import pandas as pd

shop = mn.parse("""
data demand [units/week]
stock stock_on_hand = 100 [units]
flow deliveries: -> stock_on_hand = 20 [units/week]
flow sales: stock_on_hand -> = demand [units/week]
@sim stop=10 time_unit=week
""")
demand = pd.Series([20, 20, 30, 30, 30], index=[0, 2, 4, 6, 10])
shop.run(data={"demand": demand})["stock_on_hand"].iloc[-1]
```

## Run many at once

A list of values runs an ensemble: every run in one vectorised pass. The result is an
`Ensemble`:

```python
runs = solow.run({"saving_rate": [0.1, 0.2, 0.3, 0.4]})
runs.final("consumption")      # the final values, next to the parameters
runs.plot("consumption")       # one line per run
runs.run(2)                    # the third run as an ordinary table
```

`monte_carlo` draws the parameters from distributions. Each distribution is
`("uniform", lo, hi)`, `("normal", mean, sd)`, `("lognormal", mu, sigma)`,
`("triangular", lo, mode, hi)` or `("choice", [values])`:

```python
mc = solow.monte_carlo(
    {"saving_rate": ("uniform", 0.15, 0.35), "depreciation": ("normal", 0.05, 0.005)},
    n=500,
)
mc.quantiles("y").iloc[-1]                     # 5%, 25%, 50%, 75%, 95% at the end
mc.probability("y", lambda v: v > 2)            # share of runs that end above 2
mc.sensitivity("y")                            # rank correlation with each parameter
mc.plot("y")                                   # a fan chart
mc.to_long().head()                            # tidy table for pandas or seaborn
```

`sweep` runs one parameter over a range, and `mn.sample` returns the parameter sets
without running the model.

## Structure: loops and diagrams

```python
solow.loops()              # R1, B1 ...: polarity, length and path of every loop
solow.links()              # every causal link with its polarity
solow.diagram()            # stock-and-flow diagram in system dynamics notation (SVG)
solow.diagram(run=True)    # with a small graph of the run in every variable
solow.diagram("cld")       # causal loop diagram of the same model
```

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
result.table(["k", "consumption"])
result["thrifty"].tail()     # the run of one scenario
```

## Fit the model to data

`calibrate` estimates constants by fitting the model to observed data. Here a logistic
model is fitted to Korea's population, 1960–2024 (the file ships with the repository):

```python
data = pd.read_csv("examples/data/korea_population.csv", index_col="year")

population = mn.parse("""
stock population = initial_population [people]
flow net_growth: -> population = growth_rate * population * (1 - population / capacity) [people/year]
const initial_population = 25e6 [people]
const growth_rate = 0.03 [1/year]
const capacity = 55e6 [people]
@sim start=1960 stop=2024 dt=0.25 time_unit=year
""")

fit = mn.calibrate(
    population,
    data,
    {
        "growth_rate": (0.005, 0.1),
        "capacity": (30e6, 100e6),
        "initial_population": (20e6, 30e6),
    },
)
fit.params             # the estimates
fit.stats              # RMSE, MAPE, R² and Theil's inequality statistics
fit.plot()             # the fitted run against the data
```

The data index is model time, or dates, which are converted to decimal years. To check
any run against data, use `df.sd.fit(data)` or `mn.fit_table`.

The data connectors return pandas Series for FRED, the World Bank, the Bank of Korea (ECOS)
and Statistics Korea (KOSIS). They need a network connection, and ECOS and KOSIS also
need a free key in `ECOS_API_KEY` or `KOSIS_API_KEY`:

```python
gdp = mn.data.fred("GDPC1")                          # US real GDP
korea = mn.data.worldbank("SP.POP.TOTL", "KOR")      # population of Korea
base_rate = mn.data.ecos("722Y001", "M", "202001", "202412", "0101000")
```

## Search for a policy

`optimize` finds the constants that minimise or maximise an objective, given as a function
of the result table or as a string such as `"final:consumption"`, `"mean:unemployment"`,
`"max:debt_ratio"`, `"sum:cost"` or `"at:2050:CO2"`. Maximising long-run consumption in the
Solow model finds the golden rule, a saving rate equal to the capital share:

```python
best = mn.optimize(solow, "final:consumption", {"saving_rate": (0.05, 0.9)}, maximize=True)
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

## Test the model

```python
mn.dt_test(solow)              # rerun with half the time step: are the results stable?
mn.extreme_conditions(solow)   # extreme parameter values: NaN, infinity or negative stocks?
```

## Step by step, and decision games

A `Simulator` advances a run a few steps at a time, so a policy can change in the middle:

```python
sim = solow.simulator()
sim.advance(50)                # the first 50 years
sim.set(saving_rate=0.3)       # a policy change at t = 50
history = sim.run_to_end()
sim.changes
```

A `DecisionGame` asks for one decision per period, from a person, a rule or a language
model. The stock management model ships with a game:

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

## Save your work

```python
bathtub.save("bathtub.md")       # a Markdown document: front matter and an sd block
print(bathtub.to_markdown())
mn.load("bathtub.md").run().tail()
```

The saved file is the same language you write by hand, so it can go into git, be reviewed
and be read again by anyone.

## Jupyter

`%load_ext moniac` adds two cell magics. `%%sd` turns a cell into a model, and `%%cld`
into a causal loop diagram:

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
