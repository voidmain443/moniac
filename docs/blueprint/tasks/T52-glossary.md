# T52 · Bilingual glossary of system dynamics terms

Phase 1 · depends on: none · blocks: T53 · size: M

## Goal

Fix one English and one Korean term for every concept moniac teaches, define each in both
languages, and check that messages, figures and documents use those terms. A shared
vocabulary is part of being the reference library for learners.

## What exists

- The standard Korean terms in rule 3 of this README (저량, 유량, 보조변수, 상수, 강화 루프,
  균형 루프, 인과지도, 저량-유량도, 사고실험) and the house style in `README.ko.md`.
- Messages in `src/moniac/i18n.py`, Korean pages in `docs/ko/`, Korean notebooks in
  `examples/ko/`.
- The textbook has a vocabulary appendix. Write definitions independently; do not copy it.

## Scope

1. `src/moniac/glossary.yaml`: for each term an id, the English and Korean terms, a
   definition of one or two sentences in each language, synonyms to avoid in prose (for
   example 레벨 for 저량), related terms, and the practice guide where it first appears.
   About 120 terms covering the topics of textbook chapters 1–14 and every concept the docs
   use.
2. Generated pages `docs/{en,ko}/glossary.md`, with a test that fails when they are stale,
   linked from the language reference and the practice guides.
3. `mn.glossary("stock")` returns both terms and definitions, for notebooks and for the LLM
   prompts in `src/moniac/llm/`.
4. A test that scans `src/moniac/i18n.py`, `docs/ko/` and `examples/ko/` for the synonyms
   to avoid and reports the file, the line and the standard term, with an allowlist for
   quotations.

## Acceptance criteria

- Both glossary pages build, and every term has both definitions.
- The synonym test runs in CI and passes on the repository after the fixes it finds.
