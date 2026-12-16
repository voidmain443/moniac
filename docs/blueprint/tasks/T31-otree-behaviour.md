# T31 · oTree export and decision-rule estimation

Track G, after phase 2 · depends on: T30 · size: M

## Goal

Take a moniac game to an online or laboratory experiment with oTree, and estimate the
decision rules participants used from the records.

## Scope

1. `game.to_otree(path)`: write an oTree app (models, pages, templates) in which each
   group's moniac `Simulator` runs on the server and the pages show each player's
   observations. A new extra `experiments = ["otree>=5"]` for the tests. oTree reference:
   Chen, Schonger and Wickens (2016), *Journal of Behavioral and Experimental Finance* 9,
   88–97, doi:10.1016/j.jbef.2015.12.001.
2. `mn.estimate_rule(session, rule="anchoring_adjustment")`: least-squares fit of the
   ordering heuristic in Sterman (1989) (the weights on the stock and supply-line gaps and
   the expectation smoothing), with standard errors and fit statistics; accept a custom
   rule as a function with named parameters.
3. Docs in both languages.

## Acceptance criteria

- Estimation recovers the parameters of synthetic players with known parameters and
  noise, within two standard errors, in at least 90% of 100 seeded trials.
- The generated oTree project passes oTree's bot tests when oTree is installed (skipped
  otherwise).
