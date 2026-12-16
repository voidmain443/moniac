# T30 · Multiplayer games and session records

Track G, after phase 2 · depends on: none · blocks: T31 · size: M

## Goal

Run classroom and laboratory experiments with several decision makers in one model, the
classic case being the four-stage beer game, and keep a clean record of every decision.

## What exists

`src/moniac/experiment/game.py`: `DecisionGame` for one decision maker (a rule function, a
widget, or `moniac.llm.LLMAgent`), built from a model's `game:` front matter;
`src/moniac/experiment/simulator.py` steps a model and lets callers set values between
steps. `stock_management.md` is one stage of the beer game.

## Scope

1. Library model `beer_game`: four echelons (retailer, wholesaler, distributor, factory)
   with order and shipping delays as in Sterman (1989), *Management Science* 35(3),
   321–339, doi:10.1287/mnsc.35.3.321, and the costs of that paper.
2. `MultiplayerGame`: roles declared in front matter (`game: {roles: {retailer: {decision:
   ..., observe: [...]}, ...}}`), each role played by a rule, a person or an LLM agent;
   players see only their own observations.
3. `Session`: treatment name, seed, player tokens (random, no personal data), and one
   record per decision (time step, role, observation, decision, wall-clock time). Export
   to CSV, and to Parquet when pyarrow is installed.
4. A hot-seat widget for playing all roles in one notebook.
5. Docs in both languages, including a short note on research ethics (approval by the
   institution's review board before human-subject experiments).

## Acceptance criteria

- Four rule players using Sterman's anchoring-and-adjustment rule produce the bullwhip
  effect: the variance of orders increases from retailer to factory (test the ordering).
- A session written to CSV and read back gives the same table.
- The single-player `DecisionGame` API keeps working unchanged.
