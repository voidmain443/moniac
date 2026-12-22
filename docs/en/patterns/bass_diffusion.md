# Bass diffusion

Function: `pt.bass_diffusion` · Group: Diffusion

A new product spreads through two channels. Some people adopt it because of advertising, at the rate `innovation` (the coefficient p) of those who have not adopted yet. Others adopt because they meet adopters: `imitation` (the coefficient q) times the share of the market that has adopted. Word of mouth is a reinforcing loop, since adopters make adopters, and the shrinking pool of potential adopters is a balancing loop that ends the growth.

Advertising starts the process when there is no adopter to imitate, which logistic growth cannot do. Adoption, the sales of a product bought once, rises to a peak and falls; the adopters follow an S-shaped curve. The library model `bass_diffusion` has the same equations as a file.

## Add it to a model

```python
import moniac as mn
from moniac import patterns as pt

m = mn.Model("launch", stop=20, dt=0.0625, method="rk4", time_unit="year")
s = pt.bass_diffusion(m, "product", market_size=1000, innovation=0.03, imitation=0.38)
m.run()[[s.adopters, s.adoption]].sd.plot()
```

![Behaviour of Bass diffusion](../assets/patterns/bass_diffusion_run.png)

In a market of 1,000 people adoption peaks in year 6.2 at 111 people a year, when 460 have adopted. Half the market has adopted in year 6.6, and 996 people after 20 years.

The function and its defaults:

```text
pt.bass_diffusion(
    model, name,
    market_size=1000,
    innovation=0.03,
    imitation=0.38,
    initial_adopters=0,
    unit="people",
)
```

## Structure

### Causal loop diagram

![Bass diffusion: Causal loop diagram](../assets/patterns/bass_diffusion_cld.svg)

The causal links that start or end at a variable of `product`, and the feedback loops that these links close. Constants are left out.

### Stock-and-flow diagram

![Bass diffusion: Stock-and-flow diagram](../assets/patterns/bass_diffusion_sfd.svg)

`m.diagram(expand="product")` opens the module; without `expand` a module is one box with its ports.

## Ports

| Port | Direction | Unit |
|---|---|---|
| `adopters` | output | `people` |
| `adoption` | output | `people/year` |

A port is a member of the module: `product.adopters` in results and equations, and `s.adopters` on the module that the function returns. The units are those of the example. The structure has no input port: it is driven by its parameters.

## Equations

The members of `product` as the example defines them, with names written as inside the module. A parameter given as a number is a constant, to change in `m.run({"product.market_size": ...})`.

| Member | Kind | Equation | Unit |
|---|---|---|---|
| `market_size` | constant | `1000` | `people` |
| `innovation` | constant | `0.03` | `1/year` |
| `imitation` | constant | `0.38` | `1/year` |
| `initial_adopters` | constant | `0` | `people` |
| `potential_adopters` | stock | `INTEG(- adoption, market_size - initial_adopters)` | `people` |
| `adopters` | stock | `INTEG(adoption, initial_adopters)` | `people` |
| `adoption_from_advertising` | auxiliary | `innovation * potential_adopters` | `people/year` |
| `adoption_from_word_of_mouth` | auxiliary | `imitation * potential_adopters * adopters / market_size` | `people/year` |
| `adoption` | flow | `adoption_from_advertising + adoption_from_word_of_mouth` | `people/year` |

## Thought experiment

If word of mouth is half as strong, how much later do sales peak?

```python
runs = m.run({"product.imitation": [0.19, 0.38]})
runs.plot(s.adoption)
```

![Thought experiment with Bass diffusion](../assets/patterns/bass_diffusion_experiment.png)

By 2.2 years: sales peak in year 8.4 instead of year 6.2, and the peak is 64 people a year instead of 111. The same people adopt in the end, spread over a longer time.

## References

- Bass, F. M. (1969). A new product growth for model consumer durables. Management Science, 15(5), 215–227. https://doi.org/10.1287/mnsc.15.5.215

API reference: [`pt.bass_diffusion`](../reference/patterns.md#moniac.patterns.bass_diffusion). Back to the [structure catalog](index.md).
