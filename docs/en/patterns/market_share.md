# Attractiveness and market share

Function: `pt.market_share` · Group: Competition and learning

Customers compare. This structure gives each product an attractiveness, a positive number that the model makes from price, quality, delivery delay or whatever customers weigh, and says that a product's share is its attractiveness divided by the sum over all products. Shares then always add up to one, and what counts is the attractiveness relative to the others, not its size.

Customers do not switch at once, so the market share is a stock that approaches the indicated share over `adjustment_time`. Feed the attractiveness from a variable that the share itself improves, such as a learning curve or a network of users, and the structure becomes the reinforcing loop by which the larger product gets larger.

## Add it to a model

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("market", stop=20, dt=0.125, method="rk4", time_unit="year")
ours = m.aux("our_attractiveness", 1 + mn.step(1, 5), unit="1")
others = m.const("other_products", 3, unit="1")
s = pt.market_share(m, "product", attractiveness=ours, competitor_attractiveness=others,
                    adjustment_time=2)
m.run()[[s.market_share, "product.indicated_share"]].sd.plot()
```

![Behaviour of Attractiveness and market share](../assets/patterns/market_share_run.png)

Our product is as attractive as 1 against 3 for the others, a share of 25%. In year 5 its attractiveness doubles. The indicated share jumps to 40% at once, and the market share follows: 34.5% two years later and 40.0% at the end.

The function and its defaults:

```text
pt.market_share(
    model, name,
    attractiveness,
    competitor_attractiveness,
    adjustment_time=2,
    initial=None,
)
```

## Structure

### Causal loop diagram

![Attractiveness and market share: Causal loop diagram](../assets/patterns/market_share_cld.svg)

The causal links that start or end at a variable of `product`, and the feedback loops that these links close. Constants are left out. The diagram also shows the variables of the model that these links join to `product`: `our_attractiveness`.

### Stock-and-flow diagram

![Attractiveness and market share: Stock-and-flow diagram](../assets/patterns/market_share_sfd.svg)

`m.diagram(expand="product")` opens the module; without `expand` a module is one box with its ports.

## Ports

| Port | Direction | Unit |
|---|---|---|
| `attractiveness` | input | `1` |
| `competitor_attractiveness` | input | `1` |
| `market_share` | output | `1` |

A port is a member of the module: `product.market_share` in results and equations, and `s.market_share` on the module that the function returns. The units are those of the example.

## Equations

The members of `product` as the example defines them, with names written as inside the module. A parameter given as a number is a constant, to change in `m.run({"product.adjustment_time": ...})`.

| Member | Kind | Equation | Unit |
|---|---|---|---|
| `attractiveness` | input | `our_attractiveness` | `1` |
| `competitor_attractiveness` | input | `other_products` | `1` |
| `adjustment_time` | constant | `2` | `year` |
| `indicated_share` | auxiliary | `attractiveness / (attractiveness + competitor_attractiveness)` | `1` |
| `market_share` | stock | `INTEG(share_change, indicated_share)` | `1` |
| `share_change` | flow | `(indicated_share - market_share) / adjustment_time` | `1/year` |

## Thought experiment

Attractiveness doubled and the share rose from 25% to 40%, not to 50%. What happens when the competitors answer and double theirs too?

```python
runs = m.run({"other_products": [3, 6]})
runs.plot(s.market_share)
```

![Thought experiment with Attractiveness and market share](../assets/patterns/market_share_experiment.png)

The share ends at 25.0% instead of 40.0%: back where it began, since 2 against 6 is 1 against 3. Until year 5 that run shows what standing still costs: a share of 14.3% against competitors who improved alone.

## References

- Bell, D. E., Keeney, R. L., & Little, J. D. C. (1975). A market share theorem. Journal of Marketing Research, 12(2), 136–141. https://doi.org/10.1177/002224377501200202
- Sterman, J. D. (2000). Business dynamics: Systems thinking and modeling for a complex world. Irwin/McGraw-Hill.

API reference: [`pt.market_share`](../reference/patterns.md#moniac.patterns.market_share). Back to the [structure catalog](index.md).
