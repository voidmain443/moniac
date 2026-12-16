# T22 · Finance and investment models

Phase 3 · depends on: none · size: M

## Goal

Grow the investment track of the library: models that connect investment decisions to
economic feedback, each with a thought experiment.

| id | Model | Source |
|---|---|---|
| `keen_monetary` | Monetary Minsky model | Keen (2013), *JEBO* 86, 221–235, doi:10.1016/j.jebo.2011.01.010 |
| `brock_hommes` | Heterogeneous beliefs and routes to chaos | Brock and Hommes (1998), *JEDC* 22(8–9), 1235–1274, doi:10.1016/S0165-1889(98)00011-6 |
| `bulls_bears` | Bulls, bears and market sheep | Day and Huang (1990), *JEBO* 14(3), 299–329, doi:10.1016/0167-2681(90)90061-H |
| `kelly_sizing` | Position size, growth and ruin | Kelly (1956), *Bell System Technical Journal* 35(4), 917–926, doi:10.1002/j.1538-7305.1956.tb03809.x |

## Notes

- Brock-Hommes and Day-Huang are maps; use `method: euler`, `dt: 1`. Test a parameter
  value below and above the bifurcation the paper reports (a fixed point versus a cycle
  or chaos; for chaos, a positive largest Lyapunov exponent estimated from the run).
- Kelly: wealth under a fixed fraction with random returns (`RANDOM_NORMAL` with a seed,
  ensemble of runs). Test that `mn.optimize` over the fraction finds the growth-optimal
  fraction close to μ/σ² for log-normal returns, and that a fraction of twice that value
  has a lower median growth rate.
- Keen (2013): reproduce the qualitative pattern of the paper (a long moderation of
  cycles followed by a debt-driven breakdown) and test the debt ratio trend; state in the
  test which figure it follows.
- Every description, in both languages, ends with a sentence saying the model is an
  educational thought experiment, not investment advice.

## Acceptance criteria

The rules in `README.md` (this folder). Prefer adaptive solvers only when the model has no
random functions; otherwise keep fixed-step methods and check `mn.dt_test`.
