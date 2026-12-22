# Stock management

Function: `pt.stock_management` · Group: Decisions

Whoever keeps a stock at a goal while filling it takes time manages two stocks: the inventory, and the supply line of what is ordered and has not arrived. The orders of this structure have three parts: the demand that is expected, a share of the gap between the desired and the actual inventory, and a share of the gap of the supply line, weighted by `supply_line_weight`. Each gap closes a balancing loop. The loop through the inventory contains the acquisition delay, and a balancing loop with a delay oscillates when it is pushed hard. The loop through the supply line has no delay and damps the first: it stops the stage from ordering again what is already on its way.

Stages in a row pass their orders on as demand, so each stage sees a larger swing than its customer caused. The example is the supply chain of the beer game, four stages chained through `orders`.

## Add it to a model

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("beer_game", stop=40, dt=0.25, time_unit="week")
incoming = m.aux("customer_demand", 4 + mn.step(4, 5), unit="cases/week")
stages = []
for name in ["retailer", "wholesaler", "distributor", "factory"]:
    s = pt.stock_management(m, name, demand=incoming, delay=2, adjustment_time=4)
    stages.append(s)
    incoming = s.orders              # the next stage takes these orders as its demand
m.run()[[stage.inventory for stage in stages]].sd.plot()
```

![Behaviour of Stock management](../assets/patterns/stock_management_run.png)

Customers order 8 cases a week instead of 4 from week 5. The retailer's orders peak at 8.7 cases a week and the factory's at 10.0: every stage adds to the swing. The factory's inventory falls to 6.2 cases, and all four are back within half a case of the goal of 12 by week 32.

The function and its defaults:

```text
pt.stock_management(
    model, name,
    demand,
    delay=2,
    adjustment_time=4,
    desired_inventory=12,
    expectation_time=2,
    supply_line_weight=1,
    shipment_time=1,
    unit="cases",
)
```

## Structure

### Causal loop diagram

![Stock management: Causal loop diagram](../assets/patterns/stock_management_cld.svg)

The causal links that start or end at a variable of `retailer`, and the feedback loops that these links close. Constants are left out. The diagram also shows the variables of the model that these links join to `retailer`: `customer_demand`, `wholesaler.demand`.

### Stock-and-flow diagram

![Stock management: Stock-and-flow diagram](../assets/patterns/stock_management_sfd.svg)

`m.diagram(expand="retailer")` opens the module; without `expand` a module is one box with its ports.

## Ports

| Port | Direction | Unit |
|---|---|---|
| `demand` | input | `cases/week` |
| `orders` | output | `cases/week` |
| `inventory` | output | `cases` |

A port is a member of the module: `retailer.orders` in results and equations, and `s.orders` on the module that the function returns. The units are those of the example.

## Equations

The members of `retailer` as the example defines them, with names written as inside the module. A parameter given as a number is a constant, to change in `m.run({"retailer.delay": ...})`.

| Member | Kind | Equation | Unit |
|---|---|---|---|
| `demand` | input | `customer_demand` | `cases/week` |
| `delay` | constant | `2` | `week` |
| `adjustment_time` | constant | `4` | `week` |
| `desired_inventory` | constant | `12` | `cases` |
| `expectation_time` | constant | `2` | `week` |
| `supply_line_weight` | constant | `1` | `1` |
| `shipment_time` | constant | `1` | `week` |
| `expected_demand` | auxiliary | `SMOOTH(demand, expectation_time)` | `cases/week` |
| `desired_supply_line` | auxiliary | `expected_demand * delay` | `cases` |
| `inventory` | stock | `INTEG(acquisitions - shipments, desired_inventory)` | `cases` |
| `supply_line` | stock | `INTEG(orders - acquisitions, desired_supply_line)` | `cases` |
| `orders` | flow | `MAX(0, expected_demand + (desired_inventory - inventory) / adjustment_time + supply_line_weight * (desired_supply_line - supply_line) / adjustment_time)` | `cases/week` |
| `acquisitions` | flow | `supply_line / delay` | `cases/week` |
| `shipments` | flow | `MIN(demand, inventory / shipment_time)` | `cases/week` |

## Thought experiment

What does the factory see when the retailer's supplier takes 2, 4 or 8 weeks to deliver?

```python
runs = m.run({"retailer.delay": [2, 4, 8]})
runs.plot("factory.orders")
```

![Thought experiment with Stock management](../assets/patterns/stock_management_experiment.png)

Its orders peak at 10.0, 10.4 and 11.5 cases a week. A longer delay at the retailer means a longer supply line to fill after the step in demand, and the three stages behind it amplify those extra orders although nothing changed in their own part of the chain.

## References

- Sterman, J. D. (1989). Modeling managerial behavior: Misperceptions of feedback in a dynamic decision making experiment. Management Science, 35(3), 321–339. https://doi.org/10.1287/mnsc.35.3.321
- Sterman, J. D. (2000). Business dynamics: Systems thinking and modeling for a complex world. Irwin/McGraw-Hill.

API reference: [`pt.stock_management`](../reference/patterns.md#moniac.patterns.stock_management). Back to the [structure catalog](index.md).
