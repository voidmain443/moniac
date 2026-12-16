# T51 · Specification: SD-Markdown, the model IR and simulation semantics

Phase 1 · depends on: T14 · size: L

## Goal

Define what a moniac model means independently of the code, so that results can be
checked against rules, other tools can read moniac models, and teachers can cite one
source. The specification is versioned, and conformance tests check each of its rules.
Where Vensim or Stella behave differently, the specification records the difference but
does not follow them by default (decision 7 in `docs/blueprint/design-1.0.ko.md`).

## What exists

- `docs/{en,ko}/language.md` describes SD-Markdown for users; in practice the parser is
  the definition.
- T14: the IR and its JSON Schema. T13: the conformance runner and a list of candidate
  rules found in differences.
- The numerical behaviour lives in the code: initialisation order in
  `src/moniac/core/compiler.py`, the integrators in `src/moniac/core/integrator.py`, time
  and stateful functions in `src/moniac/core/functions.py`.

## Scope

1. Pages in `docs/en/spec/` and `docs/ko/spec/`. The English text is normative; the Korean
   pages translate it and say so.
   - Language: the SD-Markdown grammar (EBNF, or a grammar file the tests use to parse
     every example), front-matter keys, keywords in both languages, function names and
     their aliases.
   - IR: the JSON Schema from T14, a description of every field, versioning rules.
   - Semantics: the time grid and `saveper`; initialisation order; what each integration
     method computes per step; how each stateful function expands into stocks (SMOOTH,
     SMOOTHI, SMOOTH3, DELAY1, DELAY3, DELAYN, DELAY FIXED, TREND, FORECAST, NPV); time
     functions at boundaries and with different dt (STEP, PULSE, PULSE TRAIN, RAMP); lookup
     interpolation and extrapolation; unit algebra; random streams and `rng`; what an
     algebraic loop is and when it is an error.
2. Every normative statement has an id (`SEM-INIT-1`). Tests name the ids they check
   (`@pytest.mark.spec("SEM-INIT-1")`), and a script lists rules without a test.
3. An informative appendix on what Vensim and Stella do differently, only where checked.
4. Version 0.1 of the specification ships with moniac 0.2; version 1.0 ships with
   moniac 1.0 (T40). The specification text is under CC BY 4.0 like the rest of `docs/`
   (decided on 16 December 2026, see [`docs/LICENSE.md`](../../LICENSE.md)).

## Acceptance criteria

- Every rule has at least one test, and the listing script reports none missing.
- Every SD-Markdown example in the docs parses with the published grammar.
- The IR of every library model validates against the published schema.
