# moniac

System dynamics for economists, in Python.

moniac is a Python package for building stock-and-flow models in a short, Markdown-like
language and running them in Jupyter. Results are pandas tables and matplotlib charts, so
models sit next to the data analysis they are meant to explain.

![The moniac studio playing the stock management model of the beer game](assets/studio.gif)

```bash
pip install moniac        # or: uv add moniac
moniac studio bathtub     # open a library model in the studio
```

```python
import moniac as mn

m = mn.parse("""
stock debt = 100 [USD]
flow borrowing: -> debt = new_loans [USD/year]
flow interest:  -> debt = debt * interest_rate [USD/year]
flow repayment: debt -> = debt / maturity [USD/year]
const new_loans = 20 [USD/year]
const interest_rate = 0.05 [1/year]
const maturity = 10 [year]
@sim stop=50 dt=0.25 time_unit=year
""")

m.run({"interest_rate": [0.03, 0.06, 0.09, 0.12]}).plot("debt")
```

The last line is a thought experiment: four interest rates run as one vectorised
ensemble. Above 10% (one over the maturity) the reinforcing interest loop is stronger
than the balancing repayment loop and debt grows without limit.

## What you can do with it

| Task | Where to start |
|---|---|
| Write a model and run it | [Getting started](getting-started.md) |
| Look up the syntax and the built-in functions | [Language reference](language.md) |
| Use moniac from Python: runs, analysis, experiments | [Python guide](python.md), [API reference](reference.md) |
| Run thought experiments on published economics models | [Model library](library.md) |
| Work through hands-on exercises | [Practice guides](guides.md) |
| See every kind of chart and diagram | [Gallery](gallery.md) |
| Move sliders and watch a model run in the browser | [Getting started](getting-started.md#open-the-studio) |
| Fit a model to FRED, World Bank or Bank of Korea data | [Practice guides](guides.md), guide 3 |
| Turn a model into a decision game for a class or a lab | [Practice guides](guides.md), guide 2 |
| See where the project is going | [Roadmap](roadmap.md) |

## Design choices

- A model is a text file. It can be reviewed in a pull request, diffed, rendered on GitHub
  and generated or repaired by an LLM.
- Every library model cites its source and has a test that reproduces a published or
  analytic result.
- English and Korean are both first-class: messages, labels, charts, the library and these
  pages exist in both languages.
- moniac works alongside PySD, the EMA Workbench and SALib rather than replacing them.

moniac is released under the MIT licence. The name comes from MONIAC, the hydraulic
computer Bill Phillips built in 1949 to simulate a national economy with water.
