# Practice guides

The practice guides are Jupyter notebooks in `examples/en` (Korean versions in
`examples/ko`). Each one takes about an hour and ends with questions to try on your own.
The notebooks are saved with their outputs, so the charts also show on GitHub; the slider
and game cells need a running Jupyter kernel. The [glossary](glossary.md) defines every
term the guides use, in English and Korean.

```bash
pip install "moniac[jupyter]" jupyterlab
jupyter lab examples/en
```

| Guide | Topics | Textbook chapters |
|---|---|---|
| 1 · Stocks, flows and feedback | Bathtub dynamics, steady states, thought experiments, the time step, a capital accumulation model, causal loop diagrams | 3–7 |
| 2 · Patterns, thought experiments and a decision game | Four basic patterns, delays, Solow's golden rule, sliders for thought experiments, Goodwin's cycle, Keen's debt crisis, the beer game played by rules and by you | 8–11 |
| 3 · Data, calibration and policy | Korea's population 1960–2024, a logistic model, calibration and Theil statistics, Monte Carlo projection, validation, backcasting a retirement plan | 11–14 |

The chapter numbers refer to Kwak Sang-man and Yoo Jae-guk, *System Dynamics Modeling and
Simulation* (2nd ed., in Korean). The guides follow its order of topics but are written
independently, with moniac instead of Vensim.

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
