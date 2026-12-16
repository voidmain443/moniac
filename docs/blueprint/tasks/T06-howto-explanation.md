# T06 · How-to guides and explanation pages

Phase 1 · depends on: T01 (the site structure) · size: M

## Goal

Fill the How-to and Explanation sections of both documentation sites, so a reader who has
done the getting-started page can finish real tasks and understands why the tool behaves as
it does.

## What exists

- Seven pages per language: home, getting started, the language, the model library,
  practice guides, gallery, roadmap. T01 groups them into Learn, How-to, Reference and
  Explanation and leaves a short index page in the two new sections.
- The facts the pages need are in the code, the tests and `docs/blueprint/blueprint.ko.md`
  (for example section 4.2 on the Keen model, where fixed-step RK4 turned the result upside
  down and the adaptive solvers were added).
- The plan: `docs/blueprint/architecture.ko.md` (Korean), section 5.2.

## Scope

How-to pages, each a task from start to finish with code that runs:

1. Load statistics and calibrate a model (FRED or World Bank without a key; ECOS and KOSIS
   with `ECOS_API_KEY` and `KOSIS_API_KEY`), then read the fit statistics.
2. Choose an integrator and a time step (`dt_test`, adaptive methods, when Euler is fine).
3. Move a Vensim model to moniac (what `read_vensim` reads, what it does not, a checklist).
4. Run a decision game in class (`DecisionGame`, the widget, collecting results).
5. Use the studio (opening, sliders, thought experiments, kept runs, saving the layout,
   stopping it).
6. Common errors and what they mean (parse errors, units, algebraic loops, NaN warnings).

Explanation pages:

1. Why models are text (review, diffs, tests, LLM drafting).
2. Numerical integration and stability, with the Keen model as the example.
3. How moniac finds feedback loops and their polarity.

## Rules

- Every page in `docs/en/` and `docs/ko/` with the same file name. Korean in the plain
  written style (한다체) with the terms in `CONTRIBUTING.md` (저량, 유량, 보조변수, ...).
- Code blocks must run: `tests/test_docs_examples.py` executes them. Blocks that need a key
  or the network use the markers that test already knows.

## Acceptance criteria

- Both sites build with `--strict`, and every new page is in `nav`.
- `pytest tests/test_docs_examples.py` passes with the new pages.
