# T03 · Release 0.1.0: addresses, the PyPI page and trusted publishing

Phase 0, done (0.1.0 released on 2026-12-15) · depends on: the maintainer's choice of repository · size: S

## Goal

Publish moniac 0.1.0 to PyPI from a tag, with a PyPI page whose images and links work and
documentation sites that know their address.

## What exists

- `.github/workflows/release.yml`: on a `v*` tag it checks the tag against
  `src/moniac/_version.py`, runs the tests, builds, runs `twine check --strict`, installs
  the wheel outside the source tree and tries it, publishes to PyPI through trusted
  publishing (environment `pypi`) and creates the GitHub release. Run by hand, it
  publishes the current version to TestPyPI (environment `testpypi`).
- `tests/test_hardening.py::test_version_is_the_same_everywhere` compares `CITATION.cff`
  with `__version__`.
- `README.md` and `README.ko.md` use relative paths for the logo, the studio animation,
  the gallery images and the links. They work on GitHub but not on PyPI, which shows
  `README.md` without the repository files. Both READMEs say that moniac is not on PyPI yet.
- The language links in `mkdocs.yml` and `mkdocs.ko.yml` are relative to the site root and
  work at any address; `site_url` is unset, so `sitemap.xml` is empty.
- `pyproject.toml` has no `[project.urls]`.
- The plan behind this task: `docs/blueprint/architecture.ko.md` (Korean), section 4.

## Scope

1. `[project.urls]`: Homepage and Documentation (the docs site), Repository, Issues,
   Changelog.
2. The PyPI page: add `hatch-fancy-pypi-readme` to `[build-system].requires`, make `readme`
   dynamic, and rewrite relative targets in `README.md` to absolute URLs at build time:
   `https://github.com/<owner>/<repo>/blob/main/...` for links and
   `https://raw.githubusercontent.com/<owner>/<repo>/main/...` for images, including the
   HTML `<img src>` and `<a href>` in the header. GitHub keeps the relative version.
3. `site_url` in `mkdocs.yml` (`https://<owner>.github.io/<repo>/`) and `mkdocs.ko.yml`
   (`https://<owner>.github.io/<repo>/ko/`).
4. Badges in both READMEs: PyPI version, supported Python versions (from PyPI), CI status,
   docs, licence. Remove the "not on PyPI yet" paragraphs and point the docs links of the
   header to the site.
5. Version 0.1.0 in `_version.py` and `CITATION.cff` (`version`, `date-released`), and the
   "Unreleased" entries of `CHANGELOG.md` moved under `0.1.0`.
6. Keep "Releasing" in `CONTRIBUTING.md` in step with what the workflow does.

These steps are the maintainer's, not the worker's: create the GitHub environments `pypi`
(with a required reviewer) and `testpypi`; add pending trusted publishers on pypi.org and
test.pypi.org for the project `moniac` and the workflow `release.yml`; set Pages to deploy
from GitHub Actions.

## Acceptance criteria

- `uv build` and `twine check --strict dist/*` pass, and the description in the wheel's
  `METADATA` has no relative `src="..."`, `href="..."` or `](...)` targets.
- A TestPyPI release shows the logo, the studio animation and working links.
- Both docs sites build with `--strict`, and `site/sitemap.xml` lists the pages.
- In a fresh environment, installing from TestPyPI and running `moniac studio bathtub
  --no-browser` serves the studio.
