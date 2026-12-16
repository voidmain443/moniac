# T14 · Model IR: a public intermediate representation, JSON and `m.explain()`

Phase 1 · depends on: T04 · blocks: T10, T12, T28, T29, T51 · size: L

## Goal

Give every way of writing a model one shared form. The Python API, SD-Markdown, the XMILE
and Vensim readers and LLM drafts all produce the same model IR; checks and code
generation run on the IR once. polars works the same way: expressions build a plan, and
engines run the plan. The design is section 4 of `docs/blueprint/design-1.0.ko.md`
(Korean).

## What exists

- `Model` keeps its elements in `_elements` (`src/moniac/core/elements.py`).
- `src/moniac/core/compiler.py` parses equation text to Python AST, checks it against a
  whitelist, expands stateful functions into hidden stocks, sorts the equations and
  generates NumPy code (`CompiledModel`). `m.source()` shows the generated code.
- `src/moniac/dsl/parser.py` and `writer.py` read and write SD-Markdown;
  `src/moniac/io/vensim.py` reads `.mdl` into a `Model`.

## Scope

1. `moniac.ir`: frozen dataclasses for the model (name, simulation settings, metadata) and
   its elements (kind, name, equation as an expression tree, unit, documentation, flow
   source and target, lookup points, data reference, and `dims`, an empty tuple until T10),
   plus `IR_VERSION`. Expression nodes are a small closed set (number, name, call, unary,
   binary, comparison, conditional), not Python `ast` objects.
2. `m.to_ir()`, `mn.from_ir(ir)`, `ir.to_json()`, `mn.read_json(path)` and
   `m.save("model.json")`. The JSON carries `"moniac_ir": IR_VERSION` and is stable
   (sorted keys, numbers written the same way on every platform) so that diffs are
   readable.
3. Passes as separate functions on the IR, in the order the compiler runs them today: name
   resolution, unit inference, stateful-function expansion, dependency sorting, loop
   detection. The code generator reads the expanded IR.
4. Front ends produce IR. `Model`, the SD-Markdown parser and the Vensim reader build it;
   users see no change.
5. `m.explain()`: a plan as text with `_repr_html_`: evaluation order, the hidden stocks
   each stateful function created, the unit of every variable and the integration method.
   `m.explain(stage="expanded")` shows the IR after expansion. Keep `m.source()`.
6. `mn.diff(a, b)`: added, removed and changed elements between two models, from their IR,
   as a DataFrame.
7. A JSON Schema for the IR in `src/moniac/ir/schema.json`; T51 publishes it.

## Acceptance criteria

- For every library model and every model in `examples/`: Python → IR → JSON → IR → model
  gives identical runs, and IR → SD-Markdown → IR gives an equal IR.
- The run time of every library model changes by less than 10% (measure before and after).
- `m.explain()` on the stock management model shows the hidden stocks of its delays and
  smoothings.
- The schema validates the IR of every library model in the tests (`jsonschema` in the dev
  extra).
