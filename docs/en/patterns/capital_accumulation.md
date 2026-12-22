# Capital accumulation

Function: `pt.capital_accumulation` · Group: Economy

Capital produces output, a share of output is saved and invested, and investment adds to capital: a reinforcing loop. Capital also wears out in proportion to itself, a balancing loop. Whether growth goes on depends on how much output an extra unit of capital adds. With diminishing returns (`capital_share` below 1) each addition yields less, investment grows more slowly than depreciation, and capital approaches the steady state at which the two are equal.

This is the core of the growth model of Solow with a constant labour force; the library model `solow_growth` adds population growth and technical progress. Output is written relative to a reference point, `productivity * (capital / reference_capital) ** capital_share`, so that every number has a unit that can be checked.

## Add it to a model

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("economy", stop=150, dt=0.25, method="rk4", time_unit="year")
s = pt.capital_accumulation(m, "economy", initial=40, saving_rate=0.2, depreciation_rate=0.05)
m.run()[[s.capital, s.output]].sd.plot()
```

![Behaviour of Capital accumulation](../assets/patterns/capital_accumulation_run.png)

From a capital of 40 the economy grows towards a steady state of 130, where an output of 32.4 a year and a saving rate of 20% just replace the 5% of capital that wears out. Half of the way is covered in year 22.

The function and its defaults:

```text
pt.capital_accumulation(
    model, name,
    initial=100,
    saving_rate=0.2,
    depreciation_rate=0.05,
    capital_share=0.3,
    productivity=30,
    reference_capital=100,
    unit="USD",
)
```

## Structure

### Causal loop diagram

![Capital accumulation: Causal loop diagram](../assets/patterns/capital_accumulation_cld.svg)

The causal links that start or end at a variable of `economy`, and the feedback loops that these links close. Constants are left out.

### Stock-and-flow diagram

![Capital accumulation: Stock-and-flow diagram](../assets/patterns/capital_accumulation_sfd.svg)

`m.diagram(expand="economy")` opens the module; without `expand` a module is one box with its ports.

## Ports

| Port | Direction | Unit |
|---|---|---|
| `capital` | output | `USD` |
| `output` | output | `USD/year` |

A port is a member of the module: `economy.capital` in results and equations, and `s.capital` on the module that the function returns. The units are those of the example. The structure has no input port: it is driven by its parameters.

## Equations

The members of `economy` as the example defines them, with names written as inside the module. A parameter given as a number is a constant, to change in `m.run({"economy.initial": ...})`.

| Member | Kind | Equation | Unit |
|---|---|---|---|
| `initial` | constant | `40` | `USD` |
| `saving_rate` | constant | `0.2` | `1` |
| `depreciation_rate` | constant | `0.05` | `1/year` |
| `capital_share` | constant | `0.3` | `1` |
| `productivity` | constant | `30` | `USD/year` |
| `reference_capital` | constant | `100` | `USD` |
| `capital` | stock | `INTEG(investment - depreciation, initial)` | `USD` |
| `output` | auxiliary | `productivity * (capital / reference_capital) ** capital_share` | `USD/year` |
| `investment` | flow | `saving_rate * output` | `USD/year` |
| `depreciation` | flow | `depreciation_rate * capital` | `USD/year` |
| `consumption` | auxiliary | `output - investment` | `USD/year` |

## Thought experiment

Does a higher saving rate always mean more to consume in the long run?

```python
runs = m.run({"economy.saving_rate": [0.1, 0.2, 0.3, 0.4]})
runs.plot("economy.consumption")
```

![Thought experiment with Capital accumulation](../assets/patterns/capital_accumulation_experiment.png)

No. Consumption after 150 years is 21.69, 25.92, 26.97 and 26.15 a year for saving rates of 10%, 20%, 30% and 40%. It is highest at 30%, the capital share: the golden rule. Beyond it the extra capital costs more to maintain than it adds to output.

## References

- Solow, R. M. (1956). A contribution to the theory of economic growth. Quarterly Journal of Economics, 70(1), 65–94. https://doi.org/10.2307/1884513

API reference: [`pt.capital_accumulation`](../reference/patterns.md#moniac.patterns.capital_accumulation). Back to the [structure catalog](index.md).
