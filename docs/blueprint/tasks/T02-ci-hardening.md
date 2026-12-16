# T02 · CI hardening: coverage, minimum versions, links, templates

Phase 1 · depends on: none · size: S

## Goal

Make the automated checks strict enough that a single maintainer can merge contributions
with confidence.

## What exists

`.github/workflows/ci.yml` runs ruff, pytest on Ubuntu with Python 3.11–3.14 plus macOS and
Windows with 3.13 (with `pytest-cov`), the practice notebooks (Ubuntu with `fonts-nanum`),
weekly network tests, and a package build with `twine check --strict`. `docs.yml` builds the
sites; `release.yml` publishes to PyPI from a `v*` tag through trusted publishing, after
installing the wheel outside the source tree, and to TestPyPI when run by hand.
`.github/dependabot.yml` already updates the GitHub Actions weekly.

Modules with no tests: the `%%sd` and `%%cld` magics (`jupyter.py`) and the response
parsing of the data connectors (`data/sources.py`, tested only against the live services
once a week). `DecisionGame.widget()` has no test either.

## Scope

1. Coverage: measure the current total, then fail CI below that number minus two points
   (`--cov-fail-under`). Write the coverage table to the job summary.
2. Minimum versions: a job that runs the tests with
   `uv run --resolution lowest-direct ...` so the lower bounds in `pyproject.toml` stay true.
   Raise a bound if it is wrong, and say which one in the report.
3. Links: a check that every relative link and image in `docs/`, `README*.md` and
   `CONTRIBUTING.md` resolves (a small script is enough; external URLs only weekly).
4. Offline tests: the magics with a fake IPython shell that records the registered
   functions and the namespace they write to; `fred`, `worldbank`, `ecos` and `kosis` with
   recorded responses in `tests/data/` and `urllib.request.urlopen` monkeypatched, covering
   period parsing, missing values and error payloads.
5. `.pre-commit-config.yaml` with ruff (lint and format).
6. Issue templates (bug, model request, translation) and a pull-request template whose
   checklist is the "Rules for every task" list in `docs/blueprint/tasks/README.md`.

## Acceptance criteria

- All jobs pass on a clean clone; a deliberately broken link or an uncovered new module
  makes CI fail.
- Templates exist in English with a Korean line under each heading.
