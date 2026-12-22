# Practice guides

The practice guides are Jupyter notebooks in `examples/en` (Korean versions in
`examples/ko`). Each one takes about an hour and ends with questions to try on your own.
The notebooks are saved with their outputs, so the charts also show on GitHub; the slider
and game cells need a running kernel. The [glossary](glossary.md) defines every
term the guides use, in English and Korean.

| Guide | Topics | Textbook chapters | Run it |
|---|---|---|---|
| 1 · Stocks, flows and feedback | Bathtub dynamics, steady states, thought experiments, the time step, a capital accumulation model, causal loop diagrams | 3–7 | [in the browser](https://voidmain443.github.io/moniac/lite/notebooks/index.html?path=en/01_stocks_flows_feedback.ipynb) · [in Colab](https://colab.research.google.com/github/voidmain443/moniac/blob/main/examples/en/01_stocks_flows_feedback.ipynb) |
| 2 · Patterns, thought experiments and a decision game | Four basic patterns, delays, Solow's golden rule, sliders for thought experiments, Goodwin's cycle, Keen's debt crisis, the beer game played by rules and by you | 8–11 | [in the browser](https://voidmain443.github.io/moniac/lite/notebooks/index.html?path=en/02_patterns_experiments_games.ipynb) · [in Colab](https://colab.research.google.com/github/voidmain443/moniac/blob/main/examples/en/02_patterns_experiments_games.ipynb) |
| 3 · Data, calibration and policy | Korea's population 1960–2024, a logistic model, calibration and Theil statistics, Monte Carlo projection, validation, backcasting a retirement plan | 11–14 | [in the browser](https://voidmain443.github.io/moniac/lite/notebooks/index.html?path=en/03_data_calibration_policy.ipynb) · [in Colab](https://colab.research.google.com/github/voidmain443/moniac/blob/main/examples/en/03_data_calibration_policy.ipynb) |

The chapter numbers refer to Kwak Sang-man and Yoo Jae-guk, *System Dynamics Modeling and
Simulation* (2nd ed., in Korean). The guides follow its order of topics but are written
independently, with moniac instead of Vensim.

## Three ways to run a guide

**In the browser, with nothing installed.** "In the browser" opens the notebook in
[JupyterLite](https://voidmain443.github.io/moniac/lite/lab/index.html), a Jupyter that is part of this site. Python runs
inside the browser (Pyodide), so nothing is installed and nothing is sent to a server.
Run the cells from the top: the first one installs moniac, and loading Python takes about
a minute the first time. The sliders and the game work there. Your changes stay in that
browser; download the notebook to keep it. Three things need a computer of your own and
raise an error that says what to use instead: the studio (`m.studio()`), the data
services (`mn.data`; the guides read the snapshots in `examples/data/`) and the LLM
helpers (`moniac.llm`). Charts with Korean text use the font Nanum Gothic, which the
site carries under the SIL Open Font License.

**In Google Colab.** "In Colab" opens the notebook from GitHub; a Google account runs it.
The first cell installs moniac from PyPI, downloads the data the guide reads and, in the
Korean notebooks, installs a Korean font. The studio does not open there, because it is
a server on the computer that runs Python.

**On your computer.** Everything works, the studio included:

```bash
pip install "moniac[jupyter]" jupyterlab
jupyter lab examples/en
```

The first cell does nothing there: it installs moniac only in Colab and in JupyterLite.

## The textbook, chapter by chapter

| Chapter | Topic | In moniac |
|---|---|---|
| 1 | Introduction to system dynamics | This site, the [model library](library.md) |
| 2 | Forecasting, uncertainty, backcasting | `mn.backcast`, `monte_carlo` |
| 3 | Model files, interface, variables | SD-Markdown documents, `mn.parse`, `mn.load`, Jupyter; `mn.read_vensim` for `.mdl` files |
| 4 | Causal loop diagrams | `mn.cld`, the `%%cld` magic, `m.loops()` |
| 5 | Stock and flow diagrams | `stock` and `flow` lines, `m.diagram()`, `@sim` settings |
| 6 | Calculus, steady state, units | `INTEG`, `m.equilibrium()`, units in `[...]`, `m.check()` |
| 7 | Time, the time step, time functions | `dt`, `method`, `mn.dt_test`, `STEP`, `PULSE`, `RAMP`, `time` |
| 8 | Macros and built-in functions | [Built-in functions](language.md#built-in-functions); macros are planned as reusable modules |
| 9 | Modelling patterns: exponential, transition, asymptotic, limits, waves, inventory, Bass diffusion, bathtub, competition and learning, networks, integration, modules | Library models for most patterns; competition, learning, network and module patterns are planned |
| 10 | Connecting variables: multiplicative and additive forms, dimensionless numbers, subscripts, seasonality | Lookups and dimensionless units; subscripts are planned; seasonality with `SIN` or data series |
| 11 | Random numbers, policy optimisation, calibration, policy experiments | `RANDOM_NORMAL`, `PINK_NOISE`, `mn.optimize`, `mn.calibrate`, `mn.Experiment` |
| 12 | Sensitivity simulation, backcasting, ABM and SD | `monte_carlo`, `sample`, `backcast`; agent-based coupling is planned |
| 13 | Databases | `mn.data` (FRED, World Bank, ECOS, KOSIS) and pandas for files and SQL |
| 14 | Validation | `fit_stats`, `fit_table`, `dt_test`, `extreme_conditions` |
| 15 | Modelling with LLMs and RAG | `moniac.llm.generate` (retrieves similar library models as examples), `LLMAgent` |

## Guide 4 (planned): drafting a model with an LLM

Until the notebook is written, this is the whole workflow:

```python
from moniac import llm

draft = llm.generate("Household debt, house prices and consumption in a small open economy")
draft            # the model text, with any problems left after the repair rounds
m = draft.model
m.loops()
```

`llm.generate` sends the SD-Markdown reference and the two most similar library models to
Claude, then parses, runs and unit-checks the reply and sends any problems back for repair.
Sign in with `ant auth login` or set `ANTHROPIC_API_KEY` first.
