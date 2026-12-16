<!-- Write in English or Korean. 영어나 한국어로 쓰면 된다. -->

## What this changes and why
변경 내용과 이유

<!-- Link the issue or the task (docs/blueprint/tasks/T...md) that this closes. -->

## Checks
점검 목록

<!-- The "Rules for every task" in docs/blueprint/tasks/README.md. Tick what you did and
strike out (~~like this~~) what does not apply. -->

- [ ] The commands that apply pass, and the new behaviour has tests:
  ```bash
  uv run --extra dev --extra jupyter pytest           # all tests
  uvx ruff check . && uvx ruff format --check .       # lint and format
  python scripts/check_links.py                       # links in the documentation
  MONIAC_NOTEBOOK_TESTS=1 uv run --extra dev --extra jupyter pytest tests/test_notebooks.py
  MONIAC_NETWORK_TESTS=1 uv run --extra dev pytest -m network   # only if you touch data sources
  uv run --extra docs python scripts/build_docs.py    # both sites, strict, with notebook pages
  ```
- [ ] Every user-facing text exists in English and Korean: messages in `src/moniac/i18n.py`,
  pages under `docs/en/` and `docs/ko/` with the same file names, notebooks under
  `examples/en/` and `examples/ko/` with the same file names.
- [ ] Korean prose is in the plain written style (한다체) and uses the standard terms of
  `src/moniac/glossary.yaml`, which the glossary pages (`docs/en/glossary.md`,
  `docs/ko/glossary.md`) list; `tests/test_glossary.py` reports a synonym to avoid.
- [ ] A new library model is one Markdown file in `src/moniac/library/models/` with
  `title`, `description`, `labels` and `pattern` in both languages, `references` (full
  citations with a DOI where one exists), at least one thought experiment and a unit on
  every definition (`m.check() == []`); it has a replication test, and
  `python scripts/gen_library_docs.py` has been run.
- [ ] New expression features go through the AST whitelist in
  `src/moniac/core/compiler.py`; nothing evaluates raw model text.
- [ ] No new required dependency: an optional one sits under an extra in `pyproject.toml`,
  is imported lazily, and its tests skip when it is missing.
- [ ] `CHANGELOG.md` has a line under `[Unreleased]`.
- [ ] Automated tests call no paid API (Claude, data services with quotas); they use fake
  clients, as `tests/test_cld_viz_io.py` does.

## Left undone and decisions for the maintainer
남은 일과 메인테이너가 정할 사항
