<p align="center">
  <img src="docs/en/assets/logo.svg" alt="" width="104">
</p>

<h1 align="center">moniac</h1>

<p align="center">
  <strong>System dynamics in Python, for learning, teaching and research.</strong><br>
  Build stock-and-flow models from Python variables and operators, run them as NumPy ensembles,<br>
  get pandas or polars tables back, and watch them move in a studio that runs on your own computer.
</p>

<p align="center">
  <a href="https://pypi.org/project/moniac/"><img alt="PyPI version" src="https://img.shields.io/pypi/v/moniac?color=3776ab"></a>
  <a href="https://pypi.org/project/moniac/"><img alt="Python versions" src="https://img.shields.io/pypi/pyversions/moniac?logo=python&logoColor=white"></a>
  <a href="CHANGELOG.md"><img alt="Status: alpha" src="https://img.shields.io/badge/status-alpha-f47230"></a>
  <a href="https://github.com/voidmain443/moniac/actions/workflows/ci.yml"><img alt="Tests" src="https://github.com/voidmain443/moniac/actions/workflows/ci.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="MIT licence" src="https://img.shields.io/badge/licence-MIT-2ea44f"></a>
  <a href="https://voidmain443.github.io/moniac/"><img alt="Documentation in English and Korean" src="https://img.shields.io/badge/docs-English%20%C2%B7%20%ED%95%9C%EA%B5%AD%EC%96%B4-257de0"></a>
</p>

<p align="center">
  <a href="https://voidmain443.github.io/moniac/getting-started/"><b>Get started</b></a> ·
  <a href="https://voidmain443.github.io/moniac/python/">Python guide</a> ·
  <a href="https://voidmain443.github.io/moniac/reference/">API reference</a> ·
  <a href="https://voidmain443.github.io/moniac/gallery/">Gallery</a> ·
  <a href="https://voidmain443.github.io/moniac/library/">Model library</a> ·
  <a href="examples/en">Notebooks</a> ·
  <a href="README.ko.md">한국어</a>
</p>

<p align="center">
  <img src="docs/en/assets/studio.gif" alt="The moniac studio playing the stock management model of the beer game: the stocks fill, the flows run, and the chart compares a thought experiment with the default run" width="100%">
</p>

moniac builds and explores system dynamics models: stocks, the flows between them and the
feedback loops that drive them. A model is Python code. Variables are Python objects,
equations are expressions written with them, runs are pandas DataFrames and ensembles are
NumPy arrays, so `for` loops, NumPy, pandas, polars and matplotlib work on both sides of a
model. Any model can also be saved as SD-Markdown, a plain-text document that reads like a
paper and diffs cleanly in git.

What a model means is defined by an open
[specification](https://voidmain443.github.io/moniac/spec/), and a test checks each of its
rules. moniac is made for people who learn, teach and research system dynamics, with
economics as its flagship field and thought experiments at its centre. English is the
default language, and Korean is supported throughout.

The project is in alpha, so the API and the file format can still change before 1.0.

## Highlights

- **Models are Python.** `m.stock`, `m.flow`, `m.aux` and `m.const` return variables, and
  operators, NumPy functions and `mn.smooth`, `mn.delay` or `mn.where` turn them into
  equations. Loops and functions build structure: an aging chain is a list comprehension, a
  supply line a function you call twice.
- **Results are the PyData stack.** A run is a pandas DataFrame with a `.sd` accessor and an
  ensemble is a time × variable × run array. `mn.options.dataframe = "polars"` returns polars
  tables instead, and `to_xarray()` gives an xarray Dataset with the units. A variable is
  also a string equal to its name, so `df[debt]` and `m.run({rate: 0.1})` work as they read.
- **Thought experiments in one line.** An array of parameter values runs as one vectorised
  NumPy ensemble. Model files carry their own questions, and the thirteen models of the
  library come with them.
- **Structure that scales.** A variable can have named dimensions, so one equation holds
  for every region or age group. A model can be built from modules and macros, and
  `mn.patterns` has nineteen standard structures, such as a delay or an inventory with a
  supply line, each of which is one line of a model.
- **Models are documents too.** Any model saves as Markdown with YAML front matter and an
  `sd` code block: it reads well on GitHub, diffs cleanly in git and runs as it is. Vensim
  `.mdl` files and XMILE files (Stella) can be imported, and a model can be written as
  XMILE.
- **An open specification.** The SD-Markdown grammar, the model's intermediate
  representation with its JSON Schema, and the simulation rules are written down in a
  versioned specification of 202 numbered rules, each checked by a test. `m.explain()` shows
  how functions such as `SMOOTH` and `DELAY_FIXED` expand into stocks.
- **See the structure and the dynamics.** Diagrams in the notation of Vensim and Stella,
  with polarities, delays and loop markers; a small graph of the run in every variable; a
  studio with sliders and a time player.
- **Check the model.** Unit checking, feedback loops with their polarity, equilibria with
  eigenvalues, and tests for extreme conditions and the time step.
- **From data to policy.** FRED, World Bank, Bank of Korea ECOS and KOSIS connectors,
  calibration with fit statistics, Monte Carlo and Latin hypercube sensitivity analysis,
  policy optimisation and backcasting to targets.
- **For the classroom and the lab.** Any model becomes a decision game, played in Jupyter
  by people, by a rule or by an LLM agent, and a `for` loop over a simulator plays it in
  plain Python.
- **Korean as well as English.** English is the default; `mn.set_lang("ko")` switches labels,
  messages and charts to Korean. The documentation and the library come in both languages,
  models can use Korean names, in Python and in model files, and `mn.glossary("stock")`
  looks up 146 system dynamics terms in both languages.

## Install

```bash
pip install moniac                # or, in a uv project: uv add moniac
pip install "moniac[jupyter]"     # + ipywidgets for sliders and decision games
pip install "moniac[all]"         # + polars, xarray and the Anthropic SDK (drafting models with Claude)
pip install "moniac[interop]"     # + PySD, to run a model there as well (m.to_pysd())
uvx moniac studio bathtub         # try the studio without installing anything
```

moniac needs Python 3.11 or newer. `uv tool install moniac` installs the `moniac` command
on its own, and `pip install "moniac @ git+https://github.com/voidmain443/moniac"` installs the latest
development version from GitHub.

The [practice notebooks](examples/en) also run with nothing installed: in the browser,
where Python runs inside the page (JupyterLite), or in Google Colab.

| Practice guide | | |
|---|---|---|
| 1 · Stocks, flows and feedback | [Run in the browser](https://voidmain443.github.io/moniac/lite/notebooks/index.html?path=en/01_stocks_flows_feedback.ipynb) | [Open in Colab](https://colab.research.google.com/github/voidmain443/moniac/blob/main/examples/en/01_stocks_flows_feedback.ipynb) |
| 2 · Patterns, thought experiments and a decision game | [Run in the browser](https://voidmain443.github.io/moniac/lite/notebooks/index.html?path=en/02_patterns_experiments_games.ipynb) | [Open in Colab](https://colab.research.google.com/github/voidmain443/moniac/blob/main/examples/en/02_patterns_experiments_games.ipynb) |
| 3 · Data, calibration and policy | [Run in the browser](https://voidmain443.github.io/moniac/lite/notebooks/index.html?path=en/03_data_calibration_policy.ipynb) | [Open in Colab](https://colab.research.google.com/github/voidmain443/moniac/blob/main/examples/en/03_data_calibration_policy.ipynb) |

## Quick start

Household debt grows with new loans and interest and shrinks with repayment:

```python
import numpy as np
import moniac as mn

m = mn.Model("household_debt", stop=50, dt=0.25, time_unit="year")
debt = m.stock("debt", 100, unit="USD")
new_loans = m.const("new_loans", 20, unit="USD/year")
interest_rate = m.const("interest_rate", 0.05, unit="1/year")
maturity = m.const("maturity", 10, unit="year")

m.flow("borrowing", new_loans, target=debt, unit="USD/year")
m.flow("interest", debt * interest_rate, target=debt, unit="USD/year")
m.flow("repayment", debt / maturity, source=debt, unit="USD/year")

df = m.run()        # pandas DataFrame indexed by time, one column per variable
df.sd.plot()        # matplotlib chart with labels and units
m.check()           # unit check: [] means every equation is consistent
m.loops()           # R1 debt → interest → debt, B1 debt → repayment → debt
m.equilibrium()     # debt settles at 400 = new_loans / (1/maturity − interest_rate)
```

`debt * interest_rate` computes nothing yet: it records the equation. When the model runs,
moniac checks the equations, puts them in order and compiles the whole model into one
vectorised NumPy function.

A thought experiment is one more line. An array of values runs as one vectorised ensemble,
and the diagram can carry a run inside it:

```python
runs = m.run(interest_rate=np.array([0.03, 0.06, 0.09, 0.12]))
runs.plot(debt)
m.diagram(run=m.run(interest_rate=0.08), baseline=df)
```

<table>
  <tr>
    <td width="50%"><img src="docs/en/assets/gallery/02_debt_rates.png" alt="Household debt at four interest rates"></td>
    <td width="50%"><img src="docs/en/assets/gallery/05_debt_diagram_run.svg" alt="Stock-and-flow diagram of household debt with a small graph of the run in every stock and flow"></td>
  </tr>
</table>

At 3% and 6% debt levels off. At 12% the interest rate is above the repayment rate
(1/maturity = 10%): the reinforcing loop R1 overpowers the balancing loop B1 and debt grows
without limit.

## Python around the model

A model is Python, so the tools you already use work on it and around it:

```python
import matplotlib.pyplot as plt

for rate in [0.03, 0.06, 0.09]:                # a sensitivity study is a for loop
    plt.plot(m.run(interest_rate=rate)[debt], label=f"{rate:.0%}")
plt.legend()

runs.final(debt)                               # final values next to the parameters
np.asarray(runs).shape                         # (times, variables, runs)
df.sd.to_polars()                              # the run as a polars DataFrame

sim = m.simulator()                            # step through a run, changing it on the way
for t in sim:
    if sim[debt] > 250 and sim[interest_rate] > 0.03:   # every variable has a value here
        sim[interest_rate] = 0.03                       # a policy rule in plain Python
```

Structure can come from loops too. An aging chain of four cohorts:

```python
chain = mn.Model("aging_chain", stop=100)
cohorts = [chain.stock(f"cohort_{i}", 250) for i in range(4)]
chain.flow("births", 50, target=cohorts[0])
for young, old in zip(cohorts, cohorts[1:]):
    chain.flow(f"aging_{young}", young / 20, source=young, target=old)
chain.flow("deaths", cohorts[-1] / 20, source=cohorts[-1])
chain.run()[cohorts].plot()
```

`mn.vectorize` lets an equation call any Python function, such as a tax schedule written
with `if`. The [Python guide](docs/en/python.md) covers the whole API.

## The studio

```bash
moniac studio stock_management    # a model from the built-in library
moniac studio household_debt.md   # a model file, such as examples/household_debt.md
```

`moniac studio`, or `m.studio()` in Python, opens the model in your browser from a server
on 127.0.0.1, so nothing leaves your computer. The diagram is the control panel:

- every constant has a slider; each move re-runs the model in milliseconds and redraws
  every graph over the default run in grey;
- the play button fills the stocks and runs the flows over time;
- clicking a variable shows its chart, its equation, its inflows and outflows and the
  feedback loops it belongs to;
- the thought experiments of the model file are one click away, and a run can be kept for
  comparison;
- variables can be dragged into place, and the layout is saved next to the model file.

```python
st = mn.load("stock_management").studio()   # opens http://127.0.0.1:8765
st.stop()
```

In Jupyter, `m.explore()` puts the same sliders under a chart in the notebook.

## Models as documents

`m.save("household_debt.md")` writes a model as SD-Markdown: YAML front matter for metadata
and thought experiments, prose for readers, and an `sd` block for the model. The file reads
well on GitHub, diffs cleanly in git and runs as it is. `mn.load` reads it back, and
`mn.parse` reads the same text from a string. [`examples/household_debt.md`](examples/household_debt.md)
is a complete one, with a question and a thought experiment:

````markdown
---
title: {en: Household debt, ko: 가계 부채}
time: {start: 0, stop: 50, dt: 0.25, unit: year}
labels:
  ko: {debt: 부채, interest_rate: 금리}
experiments:
  - id: rate_hike
    question: {en: "What happens if the interest rate doubles?", ko: "금리가 두 배가 되면 부채는 어떻게 되나?"}
    params: {interest_rate: 0.10}
    watch: [debt]
---

Debt grows with new loans and interest and shrinks with repayment.

```sd
stock debt = 100 [USD]
flow borrowing: -> debt = new_loans [USD/year]
flow interest:  -> debt = debt * interest_rate [USD/year]
flow repayment: debt -> = debt / maturity [USD/year]
const new_loans = 20 [USD/year]
const interest_rate = 0.05 [1/year]
const maturity = 10 [year]
```
````

```python
m = mn.load("household_debt.md")
m.experiment("rate_hike").plot("debt")   # baseline and scenario, with the question as context
```

| Line | Meaning |
|---|---|
| `stock NAME = 100 [unit]` | A stock and its initial value. Flows attach to it. |
| `NAME = INTEG(inflow - outflow, 100)` | The same stock in Vensim style. |
| `flow NAME: SOURCE -> TARGET = rate [unit/time]` | A flow between stocks. Leave a side empty for a cloud. |
| `const NAME = 0.05 [1/year]` | A parameter. It can be changed for each run. |
| `aux NAME = expression` | An auxiliary variable. |
| `lookup NAME = (0, 1), (1, 0.8), (2, 0.5)` | A table function, called as `NAME(x)`. |
| `data NAME [unit]` | A time series supplied at run time. |
| `@sim start=0 stop=100 dt=0.25 method=rk4 time_unit=year` | Simulation settings. |
| `# text` | A comment. After a definition it becomes the variable's documentation. |

In model files, equations use Python arithmetic and Vensim built-ins such as `SMOOTH`,
`DELAY3`, `DELAY_FIXED`, `STEP`, `PULSE`, `RAMP`, `TREND`, `IF_THEN_ELSE`, `XIDZ` and
`RANDOM_NORMAL` (`mn.functions` lists all of them). In Python the same functions are
`mn.smooth`, `mn.delay`, `mn.delay_fixed`, `mn.step`, `mn.where` and so on; the
[Python guide](docs/en/python.md) has the table. Korean keywords work too: `저량`, `유량`,
`보조`, `상수`, `표`, `자료`. The [SD-Markdown reference](docs/en/language.md) has every
line form.

## Thought experiments from the library

```python
mn.library.catalog()               # the built-in models as a DataFrame
m = mn.load("keen_minsky")
res = m.experiment("debt_crisis")  # baseline against scenario
res.question                       # 'If initial employment is 70% instead of 75%, ...'
res.table()
res.plot("debt_ratio")
```

| Model | What it shows | Source |
|---|---|---|
| `population` | Exponential growth from a reinforcing and a balancing loop | Sterman (2000) |
| `bathtub` | Stocks accumulate flows; first-order goal seeking | Sweeney & Sterman (2000) |
| `bass_diffusion` | S-shaped adoption from advertising and word of mouth | Bass (1969) |
| `solow_growth` | Convergence to a steady state; the golden-rule saving rate | Solow (1956) |
| `goodwin_cycle` | Wage share and employment cycle without damping | Goodwin (1967) |
| `keen_minsky` | Private debt: a good equilibrium or a debt explosion | Keen (1995); Grasselli & Costa Lima (2012) |
| `godley_lavoie_sim` | The simplest stock-flow consistent model | Godley & Lavoie (2007) |
| `stock_management` | One stage of the beer game; ignoring the supply line | Sterman (1989) |
| `commodity_cycle` | Capacity built on high prices; the capital cycle | Meadows (1970) |
| `retirement_wealth` | The sequence of returns around retirement | Bengen (1994) |
| `market_reflexivity` | Trend followers against value investors (a teaching toy) | Soros (1987) |

The replications are tested: the Bass peak matches the closed form, Solow's numerical
steady state matches the analytic one, Goodwin's first integral stays constant to about
1e-12, and Keen's model converges from 75% employment and explodes from 70%, as in Grasselli
& Costa Lima (2012).

## Data, calibration and policy analysis

```python
kor = mn.data.worldbank("NY.GDP.MKTP.KD", "KOR", 1990, 2024)   # Korea's real GDP, no key needed
gdp = mn.data.fred("GDPC1")                                    # US real GDP; FRED_API_KEY
rate = mn.data.ecos("722Y001", "M", "202001", "202412", "0101000")  # BOK base rate; ECOS_API_KEY
```

FRED, ECOS and KOSIS give each person a free API key of their own. moniac ships none and
reads yours from `FRED_API_KEY`, `ECOS_API_KEY` or `KOSIS_API_KEY`; the guide
[Get API keys for the data services](https://voidmain443.github.io/moniac/howto/data-keys/)
says where each key comes from and how to set it. This product uses the
FRED® API but is not endorsed or certified by the Federal Reserve Bank of St. Louis;
whoever calls `mn.data.fred` is bound by the [FRED® API Terms of Use](https://fred.stlouisfed.org/docs/api/terms_of_use.html).

```python
pop = mn.load("population")
observed = pop.run({"birth_rate": 0.035})[["population"]].iloc[::20]   # stand-in for real data
fit = mn.calibrate(pop, observed, {"birth_rate": (0.01, 0.06)})
fit.params      # {'birth_rate': 0.035...}
fit.stats       # RMSE, MAPE, R², Theil's U and its bias/variance/covariance shares
fit.plot()

ens = pop.monte_carlo({"birth_rate": ("uniform", 0.02, 0.04), "lifetime": ("normal", 50, 5)}, n=500)
ens.plot("population")            # fan chart of the median and the central bands
ens.sensitivity("population")     # rank correlation of each parameter with the outcome

solow = mn.load("solow_growth")
best = mn.optimize(solow, "final:consumption", {"saving_rate": (0.05, 0.9)},
                   maximize=True, run_kwargs={"stop": 400})
best.params     # saving_rate ≈ 0.30, the golden rule
mn.backcast(pop, {"population": (100, 2000)}, {"birth_rate": (0, 0.1)})   # reach 2,000 by year 100
```

## Decision games

Any model with a decision variable can be played round by round. In Jupyter,
`game.widget()` opens a small control panel; a rule or an agent plays the same game:

```python
game = mn.DecisionGame.from_model(mn.load("stock_management"))
game.play(lambda obs, t: max(0, obs["customer_demand"] + (12 - obs["net_inventory"]) / 2))
game.score      # total inventory and backlog cost of this ordering rule
game.history    # the full simulated path as a DataFrame
```

`moniac.llm.LLMAgent` turns a Claude model into a subject for the same game, for
experiments in the style of the beer-game studies with LLM agents.

## Vensim models, Claude and Jupyter

```python
m = mn.load("model.mdl")      # Vensim import: equations, INTEG, lookups, control section
m = mn.load("model.stmx")     # Stella and XMILE import; m.meta["import"] lists what was left out
m.to_xmile("model.xmile")     # XMILE export, for Stella and other tools
print(m.to_markdown())        # the same model as an SD-Markdown document
```

```python
from moniac import llm

draft = llm.generate("A housing market where rising prices attract speculative buyers")
draft            # the model, checked and repaired until it parses, runs and passes the unit check
```

`llm.generate` uses `claude-opus-5-5` by default and sends the SD-Markdown reference with the
most similar library models as examples; sign in with the Anthropic CLI (`ant auth login`)
or set `ANTHROPIC_API_KEY`. In Jupyter, `%load_ext moniac` adds the `%%sd` and `%%cld` cell
magics, and `mn.set_lang("ko")` switches labels, messages and charts to Korean.

## Learn more

| | |
|---|---|
| [Getting started](docs/en/getting-started.md) | Build a model, run it, change parameters, open the studio |
| [Python guide](docs/en/python.md) | Models from variables, operators, NumPy functions and loops; runs, ensembles, analysis and games |
| [SD-Markdown](docs/en/language.md) | The file format: every line form, function and setting |
| [API reference](docs/en/reference.md) | Every function, class and method, with its parameters |
| [Practice notebooks](examples/en) | Stocks and feedback; patterns, experiments and games; data, calibration and policy. They also run [in the browser](https://voidmain443.github.io/moniac/lite/lab/index.html) |
| [Gallery](docs/en/gallery.md) | Every kind of chart and diagram, with the code that draws it |
| [Model library](docs/en/library.md) | The thirteen models and their thought experiments |
| [Roadmap](docs/en/roadmap.md) and [blueprint](docs/blueprint/blueprint.ko.md) | Where the project is going (the blueprint is in Korean) |
| [Wiki](https://github.com/voidmain443/moniac/wiki) | The project's direction, architecture, decisions, and how to develop and release it |

## Related tools

[PySD](https://github.com/SDXorg/pysd) runs Vensim and XMILE models in Python,
[BPTK-Py](https://github.com/transentis/bptk_py) builds SD and agent-based models in
Python, and the [EMA Workbench](https://github.com/quaquel/EMAworkbench) and
[SALib](https://github.com/SALib/SALib) handle exploratory modelling and sensitivity
analysis. moniac focuses on models written as Python code and plain text, on economics,
thought experiments and teaching, and aims to work alongside these tools.

## Contributing, citing, licence

Contributions are welcome: [CONTRIBUTING.md](CONTRIBUTING.md) explains the layout of the
repository and the checks to run, and [`docs/blueprint/tasks`](docs/blueprint/tasks/README.md)
lists specified tasks ready to pick up. If you use moniac in research, please cite it with
the metadata in [CITATION.cff](CITATION.cff). moniac is released under the
[MIT licence](LICENSE). The documentation in `docs/` is under [CC BY 4.0](docs/LICENSE.md),
and the code samples in it are also available under MIT.

The name comes from MONIAC, the hydraulic computer Bill Phillips built at the LSE in 1949
to simulate a national economy with water flowing between tanks.
