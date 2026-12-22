# moniac: notes for Claude Code

moniac is a Python library for system dynamics. Models are written as Python code or as
SD-Markdown documents, run with NumPy, and return pandas or polars tables. The goal is the
standard library for people who learn, teach and research system dynamics, with economics
as the flagship field.

## Read first

- `docs/blueprint/tasks/README.md`: direction, settled decisions, the dependency graph of
  the tasks and the rules every task follows. Each task has its own specification beside it.
- `CONTRIBUTING.md`: package layers, code rules, checks, building the docs, releasing.
- `docs/en/spec/`: what a model means, as numbered rules. The specification defines the
  behaviour; code that disagrees with a rule is a bug. `docs/en/spec/open-questions.md`
  lists the provisional rules.
- `docs/blueprint/design-1.0.ko.md` (Korean): the 1.0 design; section 10 holds the decisions.
- [Wiki](https://github.com/voidmain443/moniac/wiki): the current state and the next steps,
  and how to set up a new computer. It is a repository of its own
  (`https://github.com/voidmain443/moniac.wiki.git`, branch `master`), in English and
  Korean. Update both languages when the state changes.

## Commands

```bash
uv run --extra dev --extra jupyter pytest                    # tests
uvx ruff check . && uvx ruff format --check .                # lint and format
uv run --extra dev lint-imports                              # package layers
uv run --extra dev pyright src/moniac/core src/moniac/dsl src/moniac/analysis src/moniac/ir
uv run --extra docs python scripts/build_docs.py             # both documentation sites
uv run --no-project scripts/check_links.py                   # relative links
uv run moniac studio bathtub                                 # the studio, on this computer
```

In PowerShell, run one command per line and set variables with `$env:NAME = "1"`.
`docs/blueprint/tasks/README.md` lists the remaining checks.

## Rules

- Ask the maintainer each time before pushing `main`, pushing a tag or publishing. A push
  to `main` deploys the documentation site, and a `v*` tag publishes to PyPI, which cannot
  be undone. Do not run `docs.yml` by hand on another branch: it deploys that branch's site.
- Commit only when asked, on a branch other than `main`.
- Text that users see exists in English and Korean. English is the primary edition. Korean
  documentation uses the plain written style (한다체), messages the polite style (합니다체),
  and both use the terms in `src/moniac/glossary.yaml`.
- Models are text that people share: equations pass the whitelist in `core/expr.py`, and
  nothing evaluates model text or builds a file path from it.
- No new required dependency. Tests never call a paid API.
- After changing public functions, the glossary, library models, charts, the structures
  of `moniac.patterns` or the Vensim reader, run the matching generator
  (`scripts/gen_api_docs.py`, `gen_glossary_docs.py`, `gen_library_docs.py`,
  `make_gallery.py`, `make_catalog.py`, `conformance.py --write`). Tests fail when the API,
  glossary, library, gallery or catalog pages are stale; no test checks the conformance
  page. A change to a diagram's layout makes the diagrams of the gallery and of the
  catalog stale.

## Working with the maintainer

- The maintainer writes in Korean. Answer in Korean, in 합니다체.
- Show results on this computer: the studio, a notebook or a local docs preview. Do not
  publish web pages or artifacts unless asked.
- For parallel work, give each task its own worktree and branch, with its specification as
  the brief. Merge one branch at a time, rerun the checks after each merge, and then close
  the finished worker's terminal; keep its worktree and branch.
