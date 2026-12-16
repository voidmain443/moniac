# T25 · Loop dominance analysis (Loops that Matter)

Phase 3 · depends on: none · blocks: T32 · size: M

## Goal

Show which feedback loop drives behaviour at each moment, so users can explain shifts
such as the turn from reinforcing to balancing in S-shaped growth, or the collapse in
Keen's model.

## Method

Implement the Loops that Matter (LTM) link and loop scores of Schoenberg, Davidsen and
Eberlein (2020), *System Dynamics Review* 36(2), 158–190, doi:10.1002/sdr.1658, with the
revisions in Schoenberg, Hayward and Eberlein (2023), *System Dynamics Review* 39(2),
140–151, doi:10.1002/sdr.1728 (including the revised flow-to-stock score). The relative
loop score of a loop is its loop score divided by the sum of absolute loop scores of the
analysed loops, so it lies between −1 and 1.

## What exists

`src/moniac/analysis/loops.py` enumerates loops, determines polarity numerically and
labels loops R, B or U (undetermined); paths start at a stock.

## Scope

1. `m.loop_dominance(df=None, loops=None)` → DataFrame indexed by time, one column per
   loop, values the relative loop scores; computed from a run (`df`) or a fresh run.
2. `mn.plot_loop_dominance(...)`: stacked or line view, loop labels from `m.loops()`.
3. A short explanation and an example in `docs/{en,ko}/language.md` or a new page.

## Acceptance criteria

- Logistic population (the model in practice guide 3): the reinforcing contribution
  dominates before the inflection point and the balancing one after; the switch happens
  within one time step of the analytical inflection time (population = capacity / 2).
- Bathtub: the single balancing loop has a relative score of −1 whenever the water level changes (scores are 0 in equilibrium, where nothing changes).
- Goodwin: dominance alternates with the cycle; test the period of the alternation.
- Results match the worked examples in the papers where the papers give numbers.
