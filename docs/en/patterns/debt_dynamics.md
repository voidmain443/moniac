# Debt dynamics

Function: `pt.debt_dynamics` · Group: Economy

Debt grows for two reasons: new borrowing, here a fixed share of income, and interest on the debt that exists. Interest is a reinforcing loop, since debt makes interest and unpaid interest makes debt.

What a borrower can carry depends on income, so the variable to watch is the debt ratio, debt divided by income. Income that grows pulls the ratio down while interest pushes it up. The ratio settles at `deficit_ratio / (growth - interest_rate)` when income grows faster than the interest rate, and rises without limit when it does not. Because income is a flow per unit of time, the ratio is counted in units of time: 0.5 is half a year's income, or 50% of annual income. The example takes its income from another structure, `pt.exponential_growth`.

## Add it to a model

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("public_debt", stop=100, dt=0.25, method="rk4", time_unit="year")
gdp = pt.exponential_growth(m, "gdp", initial=1000, growth_rate=0.04, unit="USD/year")
s = pt.debt_dynamics(m, "state", income=gdp.quantity, deficit_ratio=0.02,
                     interest_rate=0.02, initial_ratio=0.5)
m.run()[[s.debt_ratio]].sd.plot()
```

![Behaviour of Debt dynamics](../assets/patterns/debt_dynamics_run.png)

Income grows by 4% a year, the state borrows 2% of it and pays 2% interest. The debt ratio rises from 0.5 years of income towards 0.02 / (0.04 - 0.02) = 1 year: it is 0.73 after 30 years and 0.93 after 100, while the debt itself grows 102-fold.

The function and its defaults:

```text
pt.debt_dynamics(
    model, name,
    income,
    deficit_ratio=0.03,
    interest_rate=0.02,
    initial_ratio=0.5,
    unit="USD",
)
```

## Structure

### Causal loop diagram

![Debt dynamics: Causal loop diagram](../assets/patterns/debt_dynamics_cld.svg)

The causal links that start or end at a variable of `state`, and the feedback loops that these links close. Constants are left out. The diagram also shows the variables of the model that these links join to `state`: `gdp.quantity`.

### Stock-and-flow diagram

![Debt dynamics: Stock-and-flow diagram](../assets/patterns/debt_dynamics_sfd.svg)

`m.diagram(expand="state")` opens the module; without `expand` a module is one box with its ports.

## Ports

| Port | Direction | Unit |
|---|---|---|
| `income` | input | `USD/year` |
| `debt` | output | `USD` |
| `debt_ratio` | output | `year` |

A port is a member of the module: `state.debt` in results and equations, and `s.debt` on the module that the function returns. The units are those of the example.

## Equations

The members of `state` as the example defines them, with names written as inside the module. A parameter given as a number is a constant, to change in `m.run({"state.deficit_ratio": ...})`.

| Member | Kind | Equation | Unit |
|---|---|---|---|
| `income` | input | `gdp.quantity` | `USD/year` |
| `deficit_ratio` | constant | `0.02` | `1` |
| `interest_rate` | constant | `0.02` | `1/year` |
| `initial_ratio` | constant | `0.5` | `year` |
| `debt` | stock | `INTEG(borrowing + interest, initial_ratio * income)` | `USD` |
| `borrowing` | flow | `deficit_ratio * income` | `USD/year` |
| `interest` | flow | `interest_rate * debt` | `USD/year` |
| `debt_ratio` | auxiliary | `debt / income` | `year` |

## Thought experiment

What happens to the debt ratio when the interest rate rises to the growth rate, and above it?

```python
runs = m.run({"state.interest_rate": [0.02, 0.04, 0.05]})
runs.plot(s.debt_ratio)
```

![Thought experiment with Debt dynamics](../assets/patterns/debt_dynamics_experiment.png)

It no longer settles. At 4%, the growth rate, the ratio rises in a straight line by the deficit, to 2.5 years of income after 100 years. At 5% it grows exponentially, to 4.8 years. A deficit that was harmless at 2% interest cannot be carried at 5%.

## References

- Domar, E. D. (1944). The "burden of the debt" and the national income. American Economic Review, 34(4), 798–827.

API reference: [`pt.debt_dynamics`](../reference/patterns.md#moniac.patterns.debt_dynamics). Back to the [structure catalog](index.md).
