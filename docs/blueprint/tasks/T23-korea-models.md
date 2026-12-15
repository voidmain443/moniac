# T23 · Korean population, pension and household-debt models

Phase 2 · depends on: T24 (data); T10 (subscripts) preferred · size: L

## Goal

Three models of current Korean policy questions, calibrated to official data, with
thought experiments that a Korean reader recognises.

1. `korea_population`: births, deaths and ageing for Korea, with the total fertility rate
   as the policy lever. With T10 merged, use age groups as a dimension; otherwise an ageing
   chain of a few stocks (0–14, 15–64, 65+).
2. `korea_pension`: the National Pension fund with contributions, benefits and returns,
   driven by the population model's age structure (a module if T11 has merged, otherwise
   one combined model).
3. `korea_household_debt`: household credit, house prices and interest rates, with the
   loan-to-value and debt-service ratio rules as policy levers.

## Data

Use the T24 connectors (KOSIS, ECOS, Korea Real Estate Board) to fetch the series, then
save snapshots under `examples/data/` with a README entry giving the source, the table or
series code, the download date and the licence, as `examples/data/README.md` does for the
World Bank population file. Tests use the snapshots, never the network.

## Acceptance criteria

- Calibration with `mn.calibrate` against the snapshots; report R² and Theil's
  decomposition in the model prose.
- For the pension model, compare the fund-exhaustion year under the official assumptions
  with the latest National Pension actuarial projection, and state both numbers and the
  source in the prose. Do not adjust parameters only to hit that year.
- All three models pass the library rules in `README.md`; Korean is the primary language
  of the prose for these models, with a full English version.
