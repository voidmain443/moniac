# T21 · Stock-flow consistent models and a transactions-matrix check

Phase 2 · depends on: none · size: M

## Goal

Extend the Godley-Lavoie family beyond SIM and give modellers a check that every flow is
recorded twice and every balance sheet adds up, the core discipline of stock-flow
consistent (SFC) modelling.

## What exists

`src/moniac/library/models/godley_lavoie_sim.md` and its test (first-period income
20/0.52, steady state 100, household money equal to money supply every period).

## Scope

1. Models `godley_lavoie_pc` (portfolio choice, chapter 4) and `godley_lavoie_bmw` (bank
   money world, chapter 7) from Godley and Lavoie (2007), *Monetary Economics*. Use
   discrete time (`method: euler`, `dt: 1`) as in the book.
2. A front-matter section that declares sectors and assigns each flow to a paying and a
   receiving sector, and each stock to the sector balance sheets where it is an asset or a
   liability:
   ```yaml
   sfc:
     sectors: [households, firms, government, central_bank]
     flows: {taxes: [households, government], wages: [firms, households]}
     stocks: {money: {asset: households, liability: central_bank}}
   ```
3. `m.sfc_check()` returns the transactions-flow matrix and the balance-sheet matrix as
   DataFrames for a chosen time, and a list of violations (rows or columns that do not
   sum to zero within a tolerance) over the whole run.
4. Docs in both languages: what SFC consistency means and how to read the two matrices.

## Acceptance criteria

- PC and BMW steady states equal the analytical steady states derived from the model
  equations (write the derivation in the model prose); check the book's printed tables
  only where you can read them.
- `sfc_check()` passes on SIM, PC and BMW, and reports the exact row on a deliberately
  broken copy of SIM in the tests.
