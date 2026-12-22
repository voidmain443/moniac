# Structure catalog

A few small structures recur in almost every system dynamics model: a stock that
approaches a goal, a delay, an inventory with a supply line. `moniac.patterns` has them as
functions. Each function adds one structure to a model as a [module](../python.md#modules-and-macros)
and returns it, so a structure is one line of a model and may be used as often as the
model needs it:

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("beer_game", stop=40, dt=0.25, time_unit="week")
incoming = m.aux("customer_demand", 4 + mn.step(4, 5), unit="cases/week")
stages = []
for name in ["retailer", "wholesaler", "distributor", "factory"]:
    stage = pt.stock_management(m, name, demand=incoming, delay=2, adjustment_time=4)
    stages.append(stage)
    incoming = stage.orders              # the next stage takes these orders as its demand

m.run()[[s.inventory for s in stages]].sd.plot()
```

- The variables of a structure are members of its module: `retailer.inventory` in
  results, equations and overrides, and `stage.inventory` in Python.
- The ports are the inputs a structure takes from the model and the outputs it is meant
  to give. An input is a number or any expression of the model.
- A parameter given as a number becomes a constant of the module, which a run can
  change (`m.run({"retailer.delay": 4})`); given as an expression it becomes an
  auxiliary.
- Every member has a unit, built from `unit=` and the time unit of the model, so
  `m.check()` stays empty, and a Korean label for charts and diagrams.
- A structure is a module and nothing more: the model computes what the same equations
  give when they are written out by hand, and `m.save()` writes them as a `module`
  block.

`pt.catalog()` gives the list below as a table. Each page has the causal loop diagram,
the stock-and-flow diagram, the typical behaviour, the equations, one thought experiment
and the sources. The pages are written by `scripts/make_catalog.py`, which runs every
example, so the figures and the numbers in the text are what the package computes.

## Growth and adjustment

Textbook topic: Exponential change, approach to a goal, limits to growth.

| Structure | Function | Inputs | Outputs |
|---|---|---|---|
| [Exponential growth](exponential_growth.md) | `pt.exponential_growth` | – | `quantity`, `growth` |
| [Exponential decay](exponential_decay.md) | `pt.exponential_decay` | – | `quantity`, `decay` |
| [Goal seeking](goal_seeking.md) | `pt.goal_seeking` | `goal` | `state`, `adjustment` |
| [Logistic growth](logistic_growth.md) | `pt.logistic_growth` | – | `population`, `net_growth` |
| [Overshoot and collapse](overshoot_and_collapse.md) | `pt.overshoot_and_collapse` | – | `population`, `resource` |

## Delays and expectations

Textbook topic: Delays, expectations and the oscillation they cause.

| Structure | Function | Inputs | Outputs |
|---|---|---|---|
| [Material delay](material_delay.md) | `pt.material_delay` | `inflow` | `outflow`, `in_transit` |
| [Information delay](information_delay.md) | `pt.information_delay` | `actual` | `perceived` |
| [Adaptive expectations](adaptive_expectations.md) | `pt.adaptive_expectations` | `actual` | `expected` |
| [Trend extrapolation](trend_extrapolation.md) | `pt.trend_extrapolation` | `actual` | `trend`, `forecast` |

## Chains

Textbook topic: Stocks in a row: transitions between states.

| Structure | Function | Inputs | Outputs |
|---|---|---|---|
| [Aging chain](aging_chain.md) | `pt.aging_chain` | `inflow` | `total`, `outflow` |
| [Co-flow](coflow.md) | `pt.coflow` | `quantity`, `inflow`, `outflow`, `inflow_attribute` | `average` |

## Decisions

Textbook topic: Inventory, orders and capacity.

| Structure | Function | Inputs | Outputs |
|---|---|---|---|
| [Stock management](stock_management.md) | `pt.stock_management` | `demand` | `orders`, `inventory` |
| [Capacity expansion](capacity_expansion.md) | `pt.capacity_expansion` | `demand` | `capacity`, `utilisation` |

## Diffusion

Textbook topic: Diffusion of products and diseases.

| Structure | Function | Inputs | Outputs |
|---|---|---|---|
| [Bass diffusion](bass_diffusion.md) | `pt.bass_diffusion` | – | `adopters`, `adoption` |
| [SIR epidemic](sir.md) | `pt.sir` | – | `susceptible`, `infectious`, `recovered` |

## Competition and learning

Textbook topic: Competition and learning.

| Structure | Function | Inputs | Outputs |
|---|---|---|---|
| [Learning curve](learning_curve.md) | `pt.learning_curve` | `production` | `unit_cost`, `experience` |
| [Attractiveness and market share](market_share.md) | `pt.market_share` | `attractiveness`, `competitor_attractiveness` | `market_share` |

## Economy

Textbook topic: Putting the patterns together in models of an economy.

| Structure | Function | Inputs | Outputs |
|---|---|---|---|
| [Capital accumulation](capital_accumulation.md) | `pt.capital_accumulation` | – | `capital`, `output` |
| [Debt dynamics](debt_dynamics.md) | `pt.debt_dynamics` | `income` | `debt`, `debt_ratio` |

## A structure of your own

A structure is a class that inherits from `mn.Module`: list its `inputs` and `outputs`
and add its variables in `build`, as the [Python guide](../python.md#modules-and-macros)
shows. `pt.Pattern` is the base class of this catalog; it adds `param`, which makes a
constant of a number and an auxiliary of an expression, and the labels.

## Stocks or a dimension

The material delay of order n and the aging chain are rows of stocks. Each is built as
that many stocks with names of their own (`stage_1`, `stage_2`; `young`, `adult`, `old`),
not as one stock over a dimension. The stages of a delay are few and take part in no
equation outside the module. The cohorts of an aging chain differ in residence time and
loss rate, and a model usually names one of them (`people.adult`). A dimension is
declared for the whole model, so a structure that added one could collide with the
model's own dimensions, and it would hide the chain in the stock-and-flow diagram. Use a
dimension of your own beside the structure when a model has dozens of cohorts.

## Sources

The catalog was written for moniac: its text, equations and figures are its own. The
textbook topic beside each group says where a course usually treats the structures. A
catalogue of small structures of this kind was first collected by Hines; each page lists
the sources of its structure.

- Hines, J. (2005). Molecules of structure: Building blocks for system dynamics models
  (Version 2.02). LeapTec and Ventana Systems.
- Sterman, J. D. (2000). Business dynamics: Systems thinking and modeling for a complex
  world. Irwin/McGraw-Hill.
