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
- T10 is merged: a variable can have dimensions, and the compiler has a second code
  generator for them (`_DimCodeGen`). A module and a macro work with dimensions as a
  built-in function with state does.

## Constraints from the security review

Model text is untrusted, and modules and macros give it new ways to name things and to
grow. `CHANGELOG.md` (0.2.0, Security) and `tests/test_hardening.py` show the rules that
hold today.

- Nothing builds a file path from model text. In SD-Markdown, `module x from "name"`
  takes the id of a library model, which `moniac.library` checks against its own list,
  or a module defined in the same document. A path comes from a program only
  (`m.module("labour", "labour.md")`), and such a module is saved in the block form, so
  the saved text names no file. Whether a model file may include a file beside it is the
  maintainer's decision; list it in the report and do not build it.
- The whitelist in `src/moniac/core/expr.py` stays the only way from text to code. A
  dotted name (`labour.population`) becomes a plain name before code is generated; an
  attribute of anything else, and a name with two underscores at its start
  (`x.__class__`), stay errors, and no attribute access reaches generated code.
- A flat name (`retailer__orders`) cannot be defined a second time by a variable of the
  model that is called that, before or after NFKC (`tests/test_hardening.py` has the
  tests for duplicate names).
- A macro is expanded on the syntax tree, never by putting text into text. A macro that
  calls itself, modules that include each other and an expansion that grows past a limit
  that the specification names (a macro that calls another twice, ten levels deep) are
  errors with the path in the message, reached within a second.
- The writer keeps every definition on its line (`src/moniac/dsl/writer.py`); a module's
  name, its arguments and the lines of a block follow the same rule. Names of modules and
  ports in diagrams are escaped as labels are.
- Every value is an IEEE double and a truth value is 1 or 0 (SEM-VAL-1, SEM-VAL-3) in
  the code of a module and of a macro, with and without dimensions.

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

## State after the merge of 22 December 2026

Items 1 to 4, 6 and 7 are merged, with 17 rules in the specification: LANG-MOD-1 to 7,
LANG-MACRO-1 and 2, IR-MOD-1 to 3, SEM-MOD-1 and 2, SEM-MACRO-1 to 3. The acceptance
criteria are tests in `tests/spec/test_spec_modules.py`.

- A member of a module is named by a path with dots (`retailer.orders`) in the model, the
  IR, the columns of a result and the keys that change a value. Generated code writes the
  path with two underscores (`code_name` in `src/moniac/ir/nodes.py`), and a model cannot
  define two names that become one there (LANG-MOD-5). A path names a variable and reads
  no attribute of anything (LANG-MOD-4, LANG-EXPR-8).
- `module NAME from "ID"` takes a module that the document defines above the line, or the
  id of a library model, and never the path of a file (LANG-MOD-6). A program can name a
  file: `m.module("labour", "labour.md")`.
- Macros are written as a block. The equations of a macro use its parameters, its own
  elements, reserved names, built-in functions and other macros. One call expands to at
  most 1000 copies and 20 levels, and a macro that calls itself is an error
  (SEM-MACRO-3). A parameter can stand for a lookup or a data variable (LANG-MACRO-2).
- `m.diagram()` draws a module as one box with its ports, and `expand=` opens it.
- The IR stays version 0.2, which is not released, with `modules`, `macros` and paths.
- The library models run as fast as before; the new `solow_population` takes 8 ms.

Not done:

- Item 5, the import of Vensim's `:MACRO:`. It follows after the rest of T10 is merged,
  because both change `src/moniac/io/vensim.py`.
- XMILE: `to_xmile()` refuses a model with modules or macros, and the reader reads none.
- The studio draws the variables of a module one by one, without the module's box.
- The prompt of `mn.llm` does not mention modules and macros.

## What the security review of the merge found

A review of the merge on 22 December 2026 found no code execution, no file access and no
HTML injection. It confirmed ten problems, each with a reproduction. They are not fixed
in this commit: the fixes are a follow-up of this task, started the same day.

1. A module that copies itself, or that holds two copies of the module before it, doubles
   with every line: thirteen lines give 8192 elements in 4 s. Module copies have no limit.
2. The limit of a macro counts one call. Ten calls in a 5 KB file expand to 512,011
   hidden elements, 6 s and 625 MB.
3. A later block of a module made with `from` does not see the members that came with the
   copy: a name there reads a variable outside the module, without an error.
4. A later block of such a module replaces a member that the copy brought, without the
   error "defined twice".
5. A lookup with the name of a built-in function takes the calls of that function in a
   macro and in a module made from a library model.
6. Checking macros takes time that grows with the square of their number: 4000 macros of
   five lines take 39 s.
7. Reading the members of a module takes time that grows with the square of their number:
   20,000 members take 13 s, and 0.4 s outside a module.
8. The trees of a macro in an IR document are used unchecked: an unknown operator runs as
   `+` or raises a raw `KeyError`, and the end of a flow that is no name is written into
   saved text as an equation.
9. `__result` in a macro passes the check and fails when the model starts.
10. An IR document may hold a module `plant.line1` and a variable `plant__line1`.

The decisions for the fixes:

- A module cannot hold a copy of itself, and the `from` lines of one document add at most
  100,000 elements.
- The macro calls of one model add at most 100,000 hidden elements.
- A later block of a module made with `from` knows every member of the copy, and defining
  one of them again is the error "defined twice".
- A macro that calls a function whose name is a lookup of the model is an error, and so
  is a document in which a module made from a library model would find a lookup under
  the name of a function that the library model calls. FN-CALL-1 stays as it is for the
  equations that a document writes.
- An IR document is refused when a tree holds an operator outside the lists of the IR, or
  a name, a function or an end of a flow that is no name.

Older than T11 and found by the same review: `m.links()` takes 72 s for 5000 variables
and `m.diagram()` 85 s for 2000, and a unit with an unbalanced parenthesis does not read
back from saved text.
