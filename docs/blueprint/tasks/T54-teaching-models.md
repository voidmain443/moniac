# T54 · Classic teaching models beyond economics

Phase 3 · depends on: none · size: M

## Goal

Add the models that SD courses use across fields, so the library serves learners in any
discipline while economics stays the flagship (decision 5 in
`docs/blueprint/design-1.0.ko.md`).

## What exists

The library has 11 models. Nine are economic or financial; population, Bass diffusion and
the bathtub are general. Rule 4 of this README says what a library model needs.

## Scope

| Model | Source (verify each citation) | Test |
|---|---|---|
| SIR epidemic | Kermack and McKendrick (1927) | the final-size relation |
| Predator and prey | Lotka (1925), Volterra (1926) | the quantity conserved along orbits |
| Fishery and the commons | Gordon (1954), Schaefer (1954); Moxnes (1998) for the decision experiment | the open-access equilibrium in closed form |
| Project rework cycle | Cooper (1980); Lyneis and Ford (2007) | all work ends done; finish time in closed form when the error rate is zero |
| Market growth | Forrester (1968) | equilibrium in closed form for one parameter set |

Each model follows rule 4 (labels in both languages, full references with DOI where one
exists, a thought experiment, units on every definition) and links to the catalog page of
the structure it illustrates (T17), if that page exists.

## Acceptance criteria

- The parametrised library tests pass for every new model, and each has the test in the
  table.
- `python scripts/gen_library_docs.py` has been run and the library pages are current.
