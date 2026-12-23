# moniac

System dynamics in Python, for learning, teaching and research, with economics as the
flagship field.

moniac is a Python package for building stock-and-flow models and running them in
Jupyter. A model is Python code: variables are objects, equations are expressions written
with operators and NumPy functions, runs are pandas tables and ensembles are NumPy arrays.
Models therefore sit next to the data analysis they are meant to explain, and any model
can be saved as a plain-text document.

![The moniac studio playing the stock management model of the beer game](assets/studio.gif)

```bash
pip install moniac        # or: uv add moniac
moniac studio bathtub     # open a library model in the studio
```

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

m.run(interest_rate=np.array([0.03, 0.06, 0.09, 0.12])).plot(debt)
```

The last line is a thought experiment: four interest rates run as one vectorised
ensemble. Above 10% (one over the maturity) the reinforcing interest loop is stronger
than the balancing repayment loop and debt grows without limit.

## What you can do with it

| Task | Where to start |
|---|---|
| Build a model and run it | [Getting started](getting-started.md) |
| Write models with Python: variables, operators, NumPy functions, loops | [Python guide](python.md), [API reference](reference.md) |
| Read and write model files | [SD-Markdown reference](language.md) |
| Give variables named dimensions, and build a model from modules and macros | [Python guide](python.md#dimensions), [SD-Markdown reference](language.md) |
| Add a standard structure, such as a delay or a supply line, in one line | [Structure catalog](patterns/index.md) |
| Bring in a model from Vensim or Stella (XMILE) | [Import guide](howto/import-vensim.md) |
| Run thought experiments on published economics models | [Model library](library.md) |
| Work through hands-on exercises | [Practice guides](guides.md) |
| See every kind of chart and diagram | [Gallery](gallery.md) |
| Move sliders and watch a model run in the browser | [Getting started](getting-started.md#open-the-studio) |
| Fit a model to FRED, World Bank or Bank of Korea data | [Practice guides](guides.md), guide 3 |
| Turn a model into a decision game for a class or a lab | [Practice guides](guides.md), guide 2 |
| See where the project is going | [Roadmap](roadmap.md) |

## Design choices

- A model is Python code, built the way NumPy builds arrays and pandas builds tables.
  `for` loops and functions build structure, and the PyData stack works on the results.
- Any model is also a text file. It can be reviewed in a pull request, diffed, rendered on
  GitHub and generated or repaired by an LLM.
- Every library model cites its source and has a test that reproduces a published or
  analytic result.
- English is the default language, and Korean is supported throughout: `mn.set_lang("ko")`
  switches messages, labels and charts, and the library and these pages have Korean versions.
- moniac works alongside PySD, the EMA Workbench and SALib rather than replacing them.

moniac is released under the MIT licence, and this documentation under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The name comes from MONIAC, the hydraulic
computer Bill Phillips built in 1949 to simulate a national economy with water.
