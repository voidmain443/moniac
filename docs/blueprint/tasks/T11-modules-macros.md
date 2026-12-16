# T11 · Modules and macros

Phase 2 · depends on: T10 · blocks: T17, T28, T33 · size: L

## Goal

Build larger models from tested parts. In Python, a structure becomes a module with input
and output ports whose variables live under the module's name (`retailer.inventory`), so
the same structure can be added many times. A library model or a file can be included as a
module, and macros define functions with their own stocks. This covers textbook sections
8.2 (macros), 9.13 (model integration) and 9.14 (variable bundles). Section 5.3 of
`docs/blueprint/design-1.0.ko.md` shows the intended code.

## What exists

- Built-in functions with internal state (`SMOOTH`, `DELAY3`, `DELAYN`, `TREND`) are
  expanded by the compiler into hidden stocks; reuse that mechanism for macros.
- Attribute access is not allowed in generated code (AST whitelist), so module members
  must flatten into ordinary identifiers before code generation.
- The Python guide reuses a structure through a plain function (`pipeline` in
  `docs/en/python.md`). It works, but names must be made unique by hand and nothing
  declares the inputs and outputs.

## Scope

1. Python modules:
   ```py
   class StockManagement(mn.Module):
       """Inventory with a supply line and an ordering rule."""

       inputs = ("demand",)
       outputs = ("orders", "inventory")

       def build(self, demand, delay=2, adjustment_time=4):
           inventory = self.stock("inventory", 12, unit="cases")
           ...
           return {"orders": orders, "inventory": inventory}

   stage = StockManagement(m, "retailer", demand=incoming)
   stage.orders  # a Variable shown as "retailer.orders"
   ```
   Names display with dots and flatten to `retailer__orders` internally. Modules can
   contain modules (`plant.line1.buffer`); `m.modules` lists them.
2. A model as a module: `m.module("labour", "population", birth_rate=fertility * 0.5)`
   takes a library id or a `.md` path; arguments bind the module's constants or
   auxiliaries to expressions of the parent.
3. SD-Markdown:
   ```sd
   module labour from "population" (birth_rate = fertility * 0.5)
   aux workers = labour.population * participation [people]
   ```
   plus a block form for modules defined in the same file, so that `m.save()` keeps every
   module a Python script built.
4. Macros, in one-line or block form (choose one and document it):
   ```sd
   macro SMOOTH_GROWTH(x, tau): stock level = x; flow adjust: -> level = (x - level) / tau; return level
   ```
   Each call site gets its own copy of the internal stocks.
5. Vensim `:MACRO:` import.
6. Diagrams draw a module as one box with its ports; `m.diagram(expand="retailer")` shows
   its inside.
7. Docs in both languages and a library example that composes `solow_growth` with
   `population` (labour force from population).

## Acceptance criteria

- The composed Solow-population model gives the same results as the same model written
  out by hand.
- Four `StockManagement` stages chained through `orders` give the same results as a
  hand-written four-stage model.
- A macro used twice keeps two independent internal states.
- Cycles between modules are reported with the module path in the message.
- Python → SD-Markdown → Python keeps the module structure (equal IR).
