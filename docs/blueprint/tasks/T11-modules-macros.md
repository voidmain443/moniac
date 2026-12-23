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

- XMILE: `to_xmile()` refuses a model with modules or macros, and the reader reads none.
- The studio draws the variables of a module one by one, without the module's box.
- The prompt of `mn.llm` does not mention modules and macros.

## What the security review of the merge found

A review of the merge on 22 December 2026 found no code execution, no file access and no
HTML injection. It confirmed ten problems, each with a reproduction. A follow-up of this
task fixed them that day; the section after this one says how.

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

The decisions for the fixes, as they stood before the work:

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

## The fixes of the review, merged on 22 December 2026

The follow-up fixed the ten problems, each with a rule and tests, and the smaller things
the review listed. `tests/test_hardening.py` gained tests and lost none.

| Problem | Rule | What happens now |
|---|---|---|
| 1 | LANG-MOD-8, new | A module cannot hold a copy of itself. The `from` lines of a document add at most 100,000 elements and modules, with paths of at most 5,000,000 characters. Modules nest at most 20 deep and the path of a module has at most 200 characters, in every model. Each is an error, with the line in a document, found before the copy is made |
| 2 | SEM-MACRO-3 | The macro calls of one model copy at most 100,000 elements, counted from the definitions and the calls before anything is expanded |
| 3 | LANG-MOD-6 | A later block of a module made with `from` knows every member that the copy brought |
| 4 | LANG-MOD-6, LANG-DEF-1 | Defining such a member again is "defined twice", with both lines |
| 5 | LANG-MACRO-1, LANG-MOD-6 | A macro that calls a function whose name is a lookup of the model is an error, and so is a module made from a library model that would find a lookup of the document under the name of a function the library model calls |
| 6 | | A macro is checked with the macros it calls: 2000 macros take 0.03 s |
| 7 | | The model keeps a table of the names that code gives its variables: 20,000 members take 0.8 s |
| 8 | IR-EXPR-3, new | An IR document is checked when it is read: operators, the operands of a comparison, points, and the names in equations, of elements and at the ends of flows. Whatever the text holds, the error is `ModelError`. The compiler and the writer refuse such a tree too |
| 9 | LANG-MACRO-1 | `__result` in a macro is an undefined name |
| 10 | IR-MOD-2, LANG-MOD-5 | A module path and a variable with its flat name are refused in an IR document as in text |

A sum of hundreds of terms and calls nested hundreds deep are `EquationError`; a sum of
300 terms reads and runs as before. `m.diagram(expand=5)` is the error of a wrong argument.

What the merge added, found by reading and probing the fixes:

- The limit of copies counted elements only. Two modules that hold nothing but modules,
  each given a copy of the other in turn, made 2,692,538 modules from 60 lines in 78 s and
  1.8 GB, and four more pairs of lines took 18 GB. The limit counts modules too.
- Copies that stand one module deeper each time made names that grow with the depth: 200
  such lines took 1.3 s and 64 MB. Modules nest at most 20 deep.
- The path of a module stands in the path of everything inside it and in every name that
  an equation there writes. A module with a name of 10,000 characters took 318 MB for
  10,000 members, from a document of 189 KB, and 122 s and 407 MB for one equation of
  8000 names, from a document of 58 KB. The path of a module has at most 200 characters.
  This limit and that of nesting are rules of every model, checked where a model adds a
  module, so that a program or an IR document cannot make a model whose saved text does
  not read back. A model that a program adds as a module is checked with its modules
  before the model that takes it changes.
- A copy writes the name of every element again. Ten levels of two copies of an element
  with a name of 10,000 characters made 2047 elements from 10.6 KB and took 90 MB to read.
  The paths of what copies add have at most 5,000,000 characters in all.
- The worker's computer ran Python 3.14 only. Under Python 3.11 and 3.12 the parser of
  Python itself raises `RecursionError` for a long sum, before the code that the fix had
  wrapped: the equation reader catches that one too.
- The error for `__result` named 'return' as the missing name; it names `__result` and the
  element that uses it.
- Korean wording of three messages and of LANG-MOD-8.

Found while probing the merge, and fixed in the second follow-up. The limits counted
elements, modules and the characters of paths, and not what comes with them.

- A copy brought the equations of its elements, written again with the paths of their
  names and read through the whitelist again. Ten levels of two copies of a module with
  one equation of 2000 terms made 4094 elements from a document of 12.6 KB: 556 s to
  read, 541 s to compile and 999 MB. Now the `from` lines of a document bring equations
  of at most 300,000 nodes (LANG-MOD-8; a point of a lookup and a value of an array count
  as a node), counted before a copy is made, and that document is an error after 0.05 s.
  An element remembers the tree of its equation, so a copy gives the checked tree other
  names and writes its text, and the compiler takes the tree without reading the text
  again (`core/expr.py::element_ir`, `core/modules.py::rename_element`). Five levels
  (126 elements, 248,000 nodes) take 0.6 s to read and 0.4 s to compile, where they took
  12.6 s and 12.3 s.
- One call of a macro copies the equations of the macro and the names of its elements.
  4000 copies of an element with a name of 10,000 characters took 94 MB from a document
  of 21 KB, and 400 copies of an equation of 2000 terms took 7.6 s to compile and 47 MB.
  Now the macro calls of a model copy equations of at most 300,000 nodes and names of at
  most 5,000,000 characters (SEM-MACRO-3), counted from the definitions and the calls;
  both documents are errors after 0.03 s.
- At the limit of 200 characters, an equation of 8000 names in a module took 3.4 s to
  read and compile. The time went into reading the long text twice more; with the
  remembered tree it takes 0.6 s to read and 0.1 s to compile, as with a short path.
- At the limit of copies with equations of one term (32,767 elements and 65,519 modules
  from 838 characters), reading took 5.4 s and compiling 1.9 s. A copy no longer checks
  each part of each path again, copies an element without its texts and looks at the
  members of its source only: 0.7 s and 0.6 s. 20,000 lines that each copy a small module
  read in 0.4 s; the time grew with the square of their number.
- The characters that LANG-MOD-8 limits include the names in the equations of a copy: a
  long name outside the module is written again in every copy that reads it.

Found while probing the second follow-up, and fixed in its merge of 23 December 2026.
Each was a count that fell short of what the copies hold, so a document passed a limit
that it should have met. A test now sets each of the three limits to what the copies of
nine documents hold, counted from the model node by node, and one less is an error
(`test_the_counts_of_copies_are_never_less_than_what_the_copies_hold`). On the branch of
the follow-up the characters fell short in all nine documents and the nodes in three.
The times below are with tracing of memory.

- A module that a copy brought counted as empty when a later line copied it
  (`module a from "c.inner"`, where `c` is a copy). Seven levels of two such copies took
  10.7 s to read, 5.8 s to compile and 118 MB from 12.5 KB, each level twice the one
  before. Now six levels are an error after 0.14 s.
- The argument of a `from` line was not counted, so a copy of a module around that line
  brought it uncounted. Eight levels took 10.0 s, 5.8 s and 82 MB from 16.5 KB, doubling
  as well. Now seven levels are an error after 0.17 s.
- A name in a copied equation counted as the line spells it, and the model writes it with
  the path of what it means. 70 copies of an equation of 2000 names under a path of 190
  characters wrote 27,000,000 characters and counted 180,000: 3.0 s, 1.5 s and 83 MB from
  40 KB. Now the fourteenth copy is an error.
- The characters did not count subscripts, whole numbers, units, descriptions and the
  names of ports. 2000 copies of a subscript with a label of 10,000 characters took 48 MB
  from 63 KB, and 2000 copies of a whole number of 4000 digits 13 MB from 47 KB. 400
  copies of a description of 100,000 characters took 1 MB to read, since the copies share
  the text, and 40 MB to save as Markdown, from 108 KB: at the limit of copies the saved
  file would have had gigabytes. All three are errors now, after at most 0.1 s.
- A number that a macro is given stands wherever the macro writes its parameter, as a
  name does, and was not counted there (SEM-MACRO-3). No cost was measured, since the
  copies share the number.

LANG-MOD-8 and SEM-MACRO-3 now say what the characters are. LANG-MOD-8 also says that
none of the three numbers is less than what the copies hold: a name counts with the path
of the module around it, also where it means a variable further out or a function, so
the count may be more than the text. In the nine documents it is exact where every name
is a variable of the copied module, and at most 2.4 times the text elsewhere.

What a document at a limit costs on the maintainer's computer, without tracing of
memory (with it, three to four times the seconds): 100,000 elements and modules, 1.3 s
and 76 MB; 300,000 nodes in 42,000 small equations, 2.2 s and 110 MB; 300,000 nodes in
62 long equations, 1.0 s and 29 MB; macro calls of 300,000 nodes, 0.8 s and 65 MB. That
last pair of numbers is the compiling alone, without the first run and as `tracemalloc`
sees it; the peak of the process is in M05 below.

Left as it is, and for the maintainer to confirm:

- The limits of LANG-MOD-8 and of SEM-MACRO-3 are not provisional rules, as the 1000
  copies and the 20 levels of SEM-MACRO-3 were not.
- The limits bound what copies add. A document without copies costs time in proportion
  to its own size (about 13 microseconds for each node of an equation to read and 5 to
  compile), and nothing limits the size of a document.
- A later block may define, inside a module made with `from`, a lookup with the name of a
  function that the copy calls. The copy keeps its function, the block's own equations
  call the lookup, and such a model cannot be written as text: the writer names both
  (LANG-MOD-7). A copy of a module of the document behaves the same way.
- A later block may add ports to a module made with `from`.
- `m.diagram("cld", expand=...)` ignores `expand` without a word.

## Item 5: Vensim's `:MACRO:`, 23 December 2026

`mn.read_vensim` reads the macros of a file (`src/moniac/io/vensim_macros.py`, with the
text of a header in `io/vensim_text.py`). The six `macro_*` models of the test suite in
Vensim's format pass. The guide `docs/en/howto/import-vensim.md` lists what is read, what
is left out and the limits. The rules of the language did not change.

The decisions:

- **Outputs after the colon.** A macro of moniac for each output, with the same elements
  and another result. The reader writes `y = NAME(a, b : x)` as the two equations
  `y = NAME(a, b)` and `x = NAME_out(a, b)` before it reads any equation, so `x` may have
  subscripts and be a flow as any variable may. The copies compute the same numbers,
  at the cost of a copy of the macro's stocks for each output. A random function would draw
  other numbers in each copy, so such a macro, and a call with one in an argument, is left
  out. A call names all outputs; another number is an error.
- **`name$`.** The time settings are moniac's reserved names. A variable or a table of the
  model becomes one more parameter, also of every macro that calls the macro. A variable
  with subscripts is not handed on: the macro is left out. A bare `Time` in a macro is read
  as the time too, since it can mean nothing else.
- **A table function inside a macro** becomes a table of the model and a parameter, because
  LANG-MACRO-1 allows no lookup in a macro.
- **Names.** A name before a parenthesis is the macro of the file, then a function. A macro
  never gets a function's name, and a macro and a table of one name are an error. An input
  with the name of a function that its macro calls leaves the macro out, since the call may
  mean either. A macro and a variable that is no table may share a name.
- **A name that means nothing in a macro** is an error when the file is read, not at the
  first run as in an equation of the model: left as written it could be the identifier that
  the reader gave something else.
- **Subscripts.** A call takes subscripted arguments; a macro with subscripts of its own is
  left out, and so is a call with a marked subscript (`SUM(NAME(x[r!]))`), which the engine
  refuses.
- **Limits** on the macros of a file, their parameters, the nesting of their calls and what
  the reader writes beyond the file, asked before the work. SEM-MACRO-3 is checked when the
  file is read, so that the error has a line. The numbers are the maintainer's to confirm.

One case of an older test had a file with a macro as a thing that the reader cannot read
(`tests/test_vensim_report.py`). It now has a macro that never ends.

## What the review of item 5 found

An independent reviewer read item 5 (`4692fc2`) on 23 December 2026 and confirmed
seventeen findings, each with a reproduction. It found no code execution and no file or
pattern made from text. M04, M05, M14, M17 and a part of M12 are older than item 5. The
list says what was found and, after "Now:", what happens since the follow-up.

- M01. A macro named `GAME` was never called: the reader took `GAME(x)` away before it
  looked for the macro, so `y = GAME(1)` was 1 without a word.
  Now: `GAME(x)` is `x` only in a file that has no macro and no table named `GAME`. The
  identifier of such a macro or table is never `GAME`, so the two cannot meet later
  either.
- M02. A table of a macro with the name of another macro was read, and a call of that
  name was the macro, where the guide says that such a pair is a `ParseError`.
  Now: Such a pair is a `ParseError` with the line of the table. The guide has a table of
  every pair of names that can meet in a macro and what a call then means, and
  `test_what_a_name_means_in_a_macro_where_two_things_have_it` holds each row.
- M03. The reader writes the call of an output as a name in quotes that starts with
  U+0000. A file could write that form where a lookup range with one quote moves the pairs
  of quotes: `IndexError`, `ValueError`, or a call that the file does not have.
  Now: The character U+0000 anywhere in a file is a `ParseError` with its line, before
  anything is read. The place that uses the number of an output checks it as well.
- M04. `check_macros` hashed a called macro whole, once for every call, so n macros with
  999 calls each of a macro of 500·n equations took the square of the file: 12 s for
  224 KB. SD-Markdown has the same check.
  Now: The names of the called macros are made unique before the macros are looked up, in
  the core, so SD-Markdown has it too. The reader keeps its own count beside the core's:
  it names lines of the file, and one check for both would change what an error says.
- M05. At the limits of SEM-MACRO-3 a file of 2.4 KB takes 2 s and 490 MB at its first
  run, where this file and the guide said 0.8 s and 65 MB. The limits are the
  maintainer's to change.
  Now: The limits are as they were. Of 550 MB that the process of the example grew by, 400
  MB are Python's `compile()` of 6 MB of generated source, which is freed after it, and 80
  MB the 58,254 hidden elements with their order, 1.4 KB each. Nothing in them is held per
  element that could be held once, so no code changed. The guide has the cost of a file at
  each limit: the largest are 5.0 s (long equations) and 910 MB (100,000 copied
  variables).
- M06. The macros made for outputs repeat the inputs, the descriptions and the units of
  the macro, and no limit counted these: a file of 100 KB saved as 20 MB.
  Now: Everything in the macro for an output is counted before it is made, against the one
  budget of 5,000,000 characters that T10 has for a file: units and descriptions whole,
  names and numbers after their first 32 characters. `MAX_MACRO_TEXT` is gone. The
  arguments that calls repeat or get count among the 300,000 nodes too, because 5,000,000
  characters of short terms would take half a minute. A file of 100 KB with a description
  of 100,000 characters and 99 outputs is refused in 0.01 s and no memory; one of 21.8 KB
  is still saved as 4.2 MB (a description) or 2.2 MB (a unit), which the maintainer's
  coordinator accepted.
- M07. The patterns for headers, quoted names and words kept memory for every repetition,
  as in G3 of T10: 120 to 300 MB for a run of 600 KB. An equation of the model cost more
  because the file had a macro.
  Now: The repetitions are possessive, a list of names is cut at its separators and
  counted before it is built, and an equation without a call of a macro is returned as it
  stands. A run of 600 KB takes at most 45 MB, and that for 300,000 separate words.
- M08. An input named like the reader's form of M03 took the call of an output, so the
  number was wrong.
  Now: As M03: no file has such a name.
- M09. A table with subscripts, a variable given by element and `ELMCOUNT` of a range in a
  macro were a `ParseError` that pointed away from the cause, where the guide promises
  the entry `macro_subscript`.
  Now: All three, an element or range of the model named in an equation, and `name$` for
  an element leave the macro out with an entry, before a name is looked up.
- M10. After a comment that holds a mark of a macro over line breaks, the lines of errors
  and entries were too small.
  Now: The line breaks of a mark in a comment are counted.
- M11. The list of outputs of a call dropped `:EXCEPT:` and a quote that closes nothing
  without a word, read `:"p[1]"` and not `: "p[1]"`, and took an output named
  `FINAL TIME`, which then stood beside the setting.
  Now: `:EXCEPT:`, a quote that closes nothing, and an output named like the time or a
  setting of the time are a `ParseError` with the line; blanks around an output mean
  nothing.
- M12. The message for a syntax error held the whole equation, and the message for a
  macro that grows too large held the names of the macros whole: 20,000 to 200,000
  characters. The message for an equation of the model is older and did the same.
  Now: A syntax error shows some 60 characters around its place, and a name or a chain of
  macros is shown shortened, in the core as well.
- M13. Four tests passed without what they guard: the numbers of the guide were looked
  for as parts of other numbers, the time test had no large macro called often, the
  memory test had runs too short to tell, and the counts left M06 out on both sides. The
  limits of nodes and of characters were not tested at their numbers.
  Now: The tests look for a limit as a whole cell of the guide's table, have the shape of
  M04, measure the peak of a process of its own for runs of 600 KB, count what the saved
  model holds, and ask 300,000 nodes and 4,950,000 characters at the number and one step
  above.
- M14. The reader took text that is no text of Vensim: `#` started a comment, so
  `y = 5 # + Time` was 5; Python's conditional, `**`, `==` and the like were read; a table
  named `game` lost its calls. An element `sou(th` was read, and the Markdown of the
  model did not read back.
  Now: `#`, the operators, words, numbers and commas of Python are a `ParseError` with the
  line and what Vensim writes. A table named `game` is called. The reader still reads
  `sou(th`, and the writer of SD-Markdown refuses the dimension with an error that says to
  save JSON (LANG-LIMIT-1). Left open: `dt` in an equation of the model is moniac's time
  step; the functions that only moniac has are read under moniac's names; the typographic
  operators that the parser takes (`×`, `÷`, `≤`) are read; and the hint for `0x1F` shows
  `1_000` as a number, which is moniac's spelling.
- M15. An input of a macro with the name of another macro took the call, and an output of
  the same call was the macro's: a number that no reading of the file gives.
  Now: A `ParseError` with the line of the macro's header that names the input and the
  macro. An input that nothing calls may have the name of a macro.
- M16. The reader looked a call up again by its identifier, and an input, an added
  parameter or a table of the calling macro could have the identifier of a macro:
  `KeyError`, or the tests for a call of a macro applied to the call of an input.
  Now: What a call means is decided where its name is read and kept with the equation's
  macro; nothing asks for it again by identifier. The names of a macro's own things are
  chosen apart from the identifiers of all macros of the model.
- M17. The error of `to_xmile()` named every macro and module of the model whole: 31,000
  characters for 200 macros.
  Now: The first five names, each shortened, and the number of the rest. The same for the
  lists of a dimension's elements and for the names that `to_pysd()` refuses.

## After the merge of item 5

Item 5 was merged on 23 December 2026 with the follow-up. On the tree of the merge the
reviewer's reproductions show none of the seventeen findings but M05, M06 and M14, which
are a measurement, a size inside its limit and the refusal that the finding asked for.
The reviewer's mutation script changed a handful of files with macros some 324,000 times:
no exception that is not moniac's in reading and running, and no saved model with other
numbers.

The read of the merge found one thing more. 69 expressions were read as an equation of
the model and as the equation of a macro, and three of them differed, for one cause: in a
macro, a function whose name has several words was refused as text of Python when the
file wrote it in lower case. `M = if then else(a > 1, a, 0)` and `sample if true(...)`
ended in "has 'if', which is no text of Vensim", where the same equation of the model was
read. The check looked at the words as the file has them, and an equation of the model is
checked after the names of functions are joined. The name is checked in the joined form
in a macro too; `test_a_function_of_several_words_is_read_in_any_case_in_a_macro_too`
compares the two places, and `not (x)`, `if (x)` and `or (x)` are still errors.

Left as it is: the entries of the import report hold names whole, in both languages, so
a file of 15 KB with a macro named in 5,000 characters has entries of 50 KB. The entries
grow with the file and no faster.

## State after the studio for modules, 23 December 2026

The branch `p2-studio-dims-modules` gave the studio modules; the guide
(`docs/en/howto/studio.md`) says how a reader uses them.

- The diagram of the studio draws a frame around the variables of each open module, with
  the module's label in its head, at every depth. A button in the head closes the module
  to the box of `m.diagram(expand=...)`, with its ports; the box has a button that opens
  it. The request names the closed modules (`closed` in `api/layout`, `?closed=` in
  `api/state` and in the page's address), and the server checks each against
  `module_records`. Frames and buttons are drawn for the studio only: the diagrams on
  paper, in the gallery and in the catalog are the same byte for byte.
- A closed module stands in the middle of its variables. Moving its box moves its
  variables by as much, and dragging the head of an open module moves all of its
  variables. The layout file is as it was, positions of variables only, so a file saved
  before still loads.
- A model with modules whose layout was never saved starts with each module laid out as
  one block, from the innermost out: the module inside another is a box of the size of
  its block (`moniac.viz.sketch.groups`). `solow_population` gets its two modules one
  above the other, which leaves the diagram tall; the layout prefers no width.
- A thought experiment runs by its id with all that it changes, as
  `run_thought_experiment` does, which now shares `experiment_settings` with the studio.
- Measured after the merge with thousands of modules. The frames looked at every variable
  and every pipe for each open module, the boxes of closed modules at the place of every
  variable, and the first layout at every variable and every link for each module
  (`frames`, `box_positions` and `grouped_positions` of `groups.py`). Each looks once now
  and draws the same diagram: the states of nine models with modules open and closed, 126
  in all, are the same byte for byte. Of 1,600 modules with four variables each, the
  first state took 10.1 s and takes 3.6 s, and each state after it 1.5 s and 0.4 s. What
  is left is the layout of each block, which is not made faster here. The chains of
  stocks of every diagram each looked through all flows (`skeleton.py`, in 0.2.0 too):
  2,000 stocks that each have an inflow took 1.0 s to draw and take 0.4 s.
