# T11 · Modules and macros

Phase 1 · depends on: T10 · blocks: T33 · size: L

## Goal

Build larger models from tested parts: reuse a library model or a file as a module with
inputs and outputs, and define macros with their own internal stocks. This covers
textbook sections 8.2 (macros), 9.13 (model integration) and 9.14 (variable bundles).

## What exists

- Built-in functions with internal state (`SMOOTH`, `DELAY3`, `DELAYN`, `TREND`) are
  expanded by the compiler into hidden stocks; reuse that mechanism for macros.
- Attribute access is not allowed in generated code (AST whitelist), so module members
  must flatten into ordinary identifiers before code generation.

## Scope

1. Modules. Proposed syntax, adjust and document:
   ```sd
   module labour from "population" (birth_rate = fertility * 0.5)
   aux workers = labour.population * participation [people]
   ```
   `from` takes a library model id or a relative `.md` path. Arguments bind the module's
   constants or auxiliaries to expressions in the parent. Names flatten to
   `labour__population` internally and display as `labour.population`.
2. Macros:
   ```sd
   macro SMOOTH_GROWTH(x, tau): stock level = x; flow adjust: -> level = (x - level) / tau; return level
   ```
   or a multi-line block form; choose one and document it. Each call site gets its own
   copy of the internal stocks.
3. Vensim `:MACRO:` import.
4. Diagrams draw a module as one box with its inputs and outputs.
5. Docs in both languages and a library example that composes `solow_growth` with
   `population` (labour force from population).

## Acceptance criteria

- The composed Solow-population model gives the same results as the same model written
  out by hand.
- A macro used twice keeps two independent internal states.
- Cycles between modules are reported with the module path in the message.
