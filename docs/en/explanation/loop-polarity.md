# How moniac finds feedback loops and their polarity

`m.loops()` lists every feedback loop of a model as reinforcing (R) or balancing (B). moniac
finds them in two steps. It first measures the polarity of every causal link by running the
model and nudging each input of each equation, and then it searches the graph of links for
closed paths and multiplies the signs along each one. This page describes both steps and
what their results mean.

## Links: which variables an equation uses

Every equation names the variables it reads, so the links come from the equations
themselves: an equation for `births` that uses `fish` gives a link `fish → births`. A flow
adds a link to its stocks, positive into the stock it fills and negative into the stock it
drains. A stock written as `INTEG(net_flow, initial)` gets a link from every variable in its
net flow. Constants and data variables appear in links but not in loops, because nothing in
the model feeds back into them. A table function is part of the equation that calls it, so
the link runs from the table's input to that equation.

## Polarity: measured, not derived

A link is positive when, other things equal, a rise in the cause raises the effect, and
negative when it lowers it. moniac measures this. It runs the model once, takes seven
evenly spaced times of the run, and at each one evaluates the equation twice, with the
input raised and lowered by a millionth of its size while every other input keeps its
value from the run. The sign of the difference is the polarity at that time:

| Signs at the seven times | Polarity |
|---|---|
| all positive (or zero) | `+` |
| all negative (or zero) | `-` |
| both positive and negative | `±`: the polarity depends on the state |
| all zero | `0`: the input has no effect in this run |

Measuring instead of deriving the sign from the formula works for every equation the
model can run: table functions, `MIN` and `MAX`, `IF THEN ELSE`, and Python functions
called through `@mn.vectorize`, for which no formula is available. The price is that the
result describes the states the run visits. A link whose sign would change only outside the
run's range keeps the sign the run shows, and `m.links(params=...)` or `run_kwargs=` measure
it in another run.

Smoothing and delay functions (`SMOOTH`, `DELAY1`, `DELAY3`, `TREND` and the rest) hold
hidden stocks. For the measurement each one is replaced by its input, so a link through
`SMOOTH(inventory, 2)` counts as a positive link from `inventory`, and it is marked
`delayed`:

```python
import moniac as mn

shop = mn.Model("shop", stop=30, time_unit="week")
inventory = shop.stock("inventory", 100, unit="units")
desired = shop.const("desired", 150, unit="units")
adjustment = shop.const("adjustment_time", 4, unit="week")
perceived = shop.aux("perceived_inventory", mn.smooth(inventory, 2), unit="units")
shop.flow("production", (desired - perceived) / adjustment, target=inventory, unit="units/week")
shop.links()
```

The table has one row per link, with its `polarity`, whether it is `delayed`, and its
`kind`: `info` for a link through an equation, `flow` for a flow into or out of a stock,
and `rate` for a link into a stock written with `INTEG`.
`perceived_inventory → production` is negative, and `adjustment_time → production` is `±`:
the inventory gap that the adjustment time divides changes sign during the run, as
perceived inventory overshoots the target.

## Loops: closed paths in the graph

The stocks, flows and auxiliaries and the links between them form a directed graph, and a
feedback loop is a closed path in it that visits no variable twice. moniac finds every such
path with a depth-first search from each variable in turn, visiting only variables that
come later in a fixed order, so each loop is found once. The search stops at 5,000
loops (`max_loops=`); large models can have that many, since the number of loops can grow
much faster than the number of variables.

A loop's polarity is the product of its links' signs. An even number of negative links
makes it reinforcing, an odd number balancing. If any link in it is `±` or `0`, the loop's
polarity is undetermined.

```python
shop.loops()
```

The shop has one loop, `inventory → perceived_inventory → production → inventory`, with
one negative link: B1, balancing, and delayed because it passes through the smoothing.

Loops are named R1, R2 ... for reinforcing, B1, B2 ... for balancing and U1 ... for
undetermined, shortest first within each kind. Each loop's path starts at its first stock.
The table also gives the number of variables (`length`), the number of stocks, whether the
loop is delayed, and the list of its variables.

## One equation, two loops

How the equations are written decides what moniac can see. In the logistic model of a
fishery, regrowth is one equation:

```python
fishery = mn.Model("fishery", stop=40, time_unit="year")
fish = fishery.stock("fish", 100, unit="tonnes")
capacity = fishery.const("capacity", 1000, unit="tonnes")
rate = fishery.const("growth_rate", 0.4, unit="1/year")
fishery.flow("regrowth", rate * fish * (1 - fish / capacity), target=fish, unit="tonnes/year")
fishery.loops()[["type", "path"]]      # U1: fish → regrowth → fish
```

Regrowth rises with the stock while fish are fewer than half the capacity and falls with it
above that, so over a run from 100 to 1,000 tonnes the link `fish → regrowth` is `±` and
the loop undetermined. Over the first five years, while the stock stays below 500, the same
loop is reinforcing: `fishery.loops(run_kwargs={"stop": 5})` reports R1.

Written as two flows, the same model has two loops with fixed polarities, one for births
and one for the deaths that crowding adds:

```python
fishery2 = mn.Model("fishery", stop=40, time_unit="year")
fish = fishery2.stock("fish", 100, unit="tonnes")
capacity = fishery2.const("capacity", 1000, unit="tonnes")
rate = fishery2.const("growth_rate", 0.4, unit="1/year")
fishery2.flow("births", rate * fish, target=fish, unit="tonnes/year")
fishery2.flow("crowding_deaths", rate * fish * fish / capacity, source=fish, unit="tonnes/year")
fishery2.loops()[["type", "path"]]     # R1 through births, B1 through crowding_deaths
```

The runs are identical; only the structure that moniac, and a reader, can see differs. This
is the usual advice in system dynamics: give each mechanism its own flow or auxiliary, so
each loop has one polarity.

## Causal loop diagrams

A causal loop diagram written as text, `mn.cld("income -> consumption (+)\n...")`, has no
equations to measure. Its polarities are the ones written in the text, and the same search
finds its loops and their polarities.

## What polarity does not tell

Polarity says which way a loop pushes, not how hard. The fishery's reinforcing and balancing
loops both act during the whole run; growth slows because the balancing loop becomes
stronger as the stock grows, so it comes to dominate. Which loop dominates the behaviour at a
given time is a separate question, answered by loop dominance analysis, which is planned.
