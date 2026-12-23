# Model IR

IR version 0.2. Every way of writing a model, the Python API, SD-Markdown and the Vensim
reader, gives the same intermediate representation (IR): a model's settings and its
elements, whose equations are expression trees. moniac checks and runs the IR, writes it
as JSON (`m.save("model.json")`, `m.to_ir().to_json()`) and reads it back (`mn.read_json`,
`mn.from_ir`). This page defines the JSON form. The Python classes in `moniac.ir` hold the
same fields under the same names ([API reference](../reference/ir.md)).

The JSON Schema of the form is published as [`ir-schema.json`](ir-schema.json)
(JSON Schema 2020-12); it is the file `src/moniac/ir/schema.json` of the package, which
`mn.ir.schema()` returns.

## The document

**IR-DOC-1**{ #IR-DOC-1 } A model in JSON form is one JSON object that validates against
the schema. Every document moniac writes validates, and so does the IR of every model in
moniac's library.

| Key | Required | Meaning |
|---|---|---|
| `moniac_ir` | yes | The IR version, `MAJOR.MINOR` ([IR-VER-1](#IR-VER-1)) |
| `name` | yes | The model's name |
| `settings` | yes | The simulation settings ([Settings](#settings)) |
| `elements` | yes | The elements, in the order they were defined ([Elements](#elements)) |
| `meta` | no | Further information as JSON values: the front matter of a model file (title, description, labels, references, thought experiments), without `id`, `time` and the keys of the settings |
| `dims` | no | The model's named dimensions ([Dimensions](#dimensions)); left out for a model without dimensions |
| `modules` | no | The model's modules ([IR-MOD-1](#IR-MOD-1)); left out for a model without modules |
| `macros` | no | The model's macros ([IR-MOD-3](#IR-MOD-3)); left out for a model without macros |

**IR-DOC-2**{ #IR-DOC-2 } moniac writes the document in one form, so that the text of a
model changes only where the model does: keys sorted, two spaces of indentation, each
equation, list of points and list of names on one line, fields at their default value left
out, text in UTF-8 without escapes, and a line break at the end. Numbers take Python's
shortest form that reads back to the same double, which is the same on every platform.

**IR-DOC-3**{ #IR-DOC-3 } Reading a document that moniac wrote gives the same IR, and the
model built from it runs to the same results as the model that was written. A model read
from SD-Markdown and written back as SD-Markdown has the same IR, within the limits of
[LANG-LIMIT-1](language.md#LANG-LIMIT-1).

**IR-DOC-4**{ #IR-DOC-4 } A number is a JSON number. The values JSON cannot hold are the
strings `"Infinity"`, `"-Infinity"` and `"NaN"`. A value of an element or of a point may be
infinite but not NaN ([LANG-LEX-7](language.md#LANG-LEX-7)): making a model from a document
with such a NaN is an error. An integer literal of an equation is written as an integer (`2`) and a decimal
one with a point (`2.0`); both mean the same value.

**IR-DOC-5**{ #IR-DOC-5 } An equation of a document is nested at most 100 levels deep:
calls, conditionals, signs and operations inside one another. The terms on the way from the
whole equation to any one name or number are at most 250, where the terms of a row
`a + b + c` count one each, a call or a conditional counts two, and a function over a
dimension five. A deeper equation is an error when a model is made from the document, and
`m.save("model.json")` refuses to write one.

### Values

| Value | Form |
|---|---|
| `number` | A JSON number, or one of the strings `"Infinity"`, `"-Infinity"`, `"NaN"` |
| `text` | A string, or an object from language code to string, such as `{"en": "Debt", "ko": "부채"}` |
| `identifier` | The name of an element: a Python identifier, NFKC-normalised ([LANG-LEX-5](language.md#LANG-LEX-5)). Names that start with two underscores belong to hidden elements of the expanded IR |
| `points` | A list of `[x, y]` pairs of numbers |

## Settings

**IR-SET-1**{ #IR-SET-1 } The settings hold the time grid and the integration method, with
the meaning that [LANG-SET-3](language.md#LANG-SET-3) and the
[simulation rules](semantics.md) give them.

| Key | Required | Meaning |
|---|---|---|
| `start` | yes | The first time |
| `stop` | yes | The last time |
| `dt` | yes | The time step |
| `saveper` | no | The interval between saved times; left out to save every step |
| `method` | yes | The integration method: `euler`, `rk2`, `rk4`, or an adaptive method such as `rk45` |
| `time_unit` | no | The unit of time, such as `year` |

## Elements

**IR-ELEM-1**{ #IR-ELEM-1 } An element (`element` in the schema) is an object with a
`name` and a `kind`. Which other fields apply depends on the kind; a field that does not
apply is left out. A flow and an auxiliary have an `equation`, a constant a `value` or an
`equation`, a lookup its `points`.

| Field | Kinds | Meaning |
|---|---|---|
| `name` | all | The element's name, unique in the model |
| `kind` | all | `stock` (a value that integrates its rate), `flow` (a rate that drains one stock and fills another), `aux` (an auxiliary computed at every step), `const` (a constant), `lookup` (a lookup) or `data` (a time series) |
| `equation` | stock, flow, aux, const | The equation of a flow or auxiliary, the initial value of a stock, or the expression of a computed constant |
| `rate` | stock | A stock's net rate of change, when given directly (written `INTEG(rate, initial)`); otherwise its flows define it. In the expanded IR every stock has it |
| `value` | const | A constant's value; runs may override it |
| `unit` | all | The unit as written, such as `people/year` |
| `doc` | all | A description (`text`) |
| `label` | all | A display label (`text`) |
| `source` | flow | The stock a flow drains; left out for a flow from outside the model |
| `target` | flow | The stock a flow fills; left out for a flow that leaves the model |
| `inflows` | stock | Flows that fill this stock, named from the stock's side |
| `outflows` | stock | Flows that drain this stock, named from the stock's side |
| `points` | lookup | A lookup's points, interpolated linearly in between |
| `extrapolate` | lookup | Whether a lookup extends its first and last segments beyond its points; by default it holds the end values |
| `data` | data | The values of a data element that the model carries with it ([Data](#data)) |
| `dims` | all | The names of the element's dimensions ([IR-DIM-2](#IR-DIM-2)); left out for a single value |
| `values` | stock, const | The value of a constant, or the initial value of a stock, for every combination of elements ([IR-DIM-2](#IR-DIM-2)) |
| `cases` | stock, flow, aux, const | The equations of an element defined part by part ([IR-DIM-3](#IR-DIM-3)) |
| `owner` | all | Expanded IR only ([IR-EXP-1](#IR-EXP-1)): for an element that a stateful function added, the element whose equation called the function |

**IR-ELEM-2**{ #IR-ELEM-2 } The names of the elements are unique: reading a document in
which two elements share a name is an error. The order of the elements is the order of
their definitions; it sets the order of the columns of a run and does not change any
result.

**IR-ELEM-3**{ #IR-ELEM-3 } A stock's rate of change is its `rate` when it has one;
otherwise it is the sum of its inflows minus the sum of its outflows. Its inflows are the
flows whose `target` is the stock and the flows in its `inflows`; its outflows are the
flows whose `source` is the stock and those in its `outflows`; a flow counts once for each
stock. It is an error for a stock to have both a `rate` and flows, for a flow's `source`
or `target` not to be a stock, and for `inflows` or `outflows` to name anything but a
flow.

**IR-ELEM-4**{ #IR-ELEM-4 } Reading SD-Markdown gives these fields:

| SD-Markdown | IR |
|---|---|
| `stock NAME = initial` | `kind: stock`, `equation`: the initial value |
| `stock NAME = INTEG(rate, initial)` | `kind: stock`, `rate`, `equation`: the initial value |
| `flow NAME: SOURCE -> TARGET = rate` | `kind: flow`, `equation`, `source`, `target` |
| `const NAME = 0.03` | `kind: const`, `value` |
| `const NAME = a * b` | `kind: const`, `equation` |
| `aux NAME = expression` | `kind: aux`, `equation` |
| `lookup NAME = (x, y), ...` | `kind: lookup`, `points` |
| `data NAME` or `data NAME = value` | `kind: data`, and `data: {value}` when a value is given |
| `[unit]` | `unit` |
| `# comment` | `doc` |
| front matter | `name`, `settings`, `meta` |

### Dimensions

**IR-DIM-1**{ #IR-DIM-1 } The document's `dims` lists the model's dimensions (`dimension`
in the schema) in the order they were defined, each with its `name` and its `elements`,
which are text (`label` in the schema). The rules of
[LANG-DIM-1](language.md#LANG-DIM-1) hold for the names and the elements, and both are
what they are after NFKC ([LANG-LEX-5](language.md#LANG-LEX-5)). Text that cannot be an
element, in `dims` or in the `subs` of a subscript or of a part, and a dimension defined
twice are errors when the document is read; a document that breaks another of these rules
is an error when it is compiled.

| Key | Meaning |
|---|---|
| `name` | The dimension's name |
| `elements` | The names of its elements, in order |

**IR-DIM-2**{ #IR-DIM-2 } An element's `dims` names its dimensions in order, each a
dimension of the model and each once; a stock, a flow, an auxiliary and a constant may
have them. `values` holds a number for every combination of the elements of these
dimensions, the last dimension changing fastest: the value of a constant, or the initial
value of a stock, in place of `value` or `equation`. The IR always states an element's
dimensions: a model built in Python without them gets the dimensions of its equations
when it is lowered.

**IR-DIM-3**{ #IR-DIM-3 } `cases` holds the parts of an element that is defined part by
part (`case` in the schema), in place of `equation`: each has `subs`, one subscript for
each dimension of the element in their order, which is an element of that dimension or
the dimension's name for all of its elements, and the `equation` of the part. Every
combination of elements belongs to exactly one part.

| Key | Meaning |
|---|---|
| `subs` | One subscript for each dimension of the element |
| `equation` | The equation of the part; for a stock, its initial value |

| SD-Markdown | IR |
|---|---|
| `dim region: seoul, busan` | `dims` of the document: `{name, elements}` |
| `stock population[region] = 100` | `dims`, `equation` |
| `const mortality[age] = 0.001, 0.002, 0.05` | `dims`, `values` |
| `aux weight[seoul] = 1` and `aux weight[busan] = 0.5` | `dims`, `cases` |
| `population[seoul]`, `population[region!]` | a `subscript` node |

### Data

| Key | Meaning |
|---|---|
| `value` | One value for every time |
| `points` | `(time, value)` pairs, sorted by time and interpolated linearly in between |

A data element without `data` gets its values when the model runs.

## Modules and macros

**IR-MOD-1**{ #IR-MOD-1 } The document's `modules` lists the model's modules (`module` in
the schema), in the order they were defined; a model without modules leaves it out. The
elements of a module are the elements of the model whose names are the module's path, a
dot and a name, so the list of elements stays one flat list. A module inside a module
has the path of that module, a dot and its own name, and stands after it in the list.

| Field | Required | Meaning |
|---|---|---|
| `name` | yes | The module's path, such as `retailer` or `plant.line1` |
| `inputs` | no | The names, inside the module, of its input ports: auxiliaries of the module |
| `outputs` | no | The names, inside the module, of its output ports: elements of the module |
| `doc` | no | A description (`text`) |

**IR-MOD-2**{ #IR-MOD-2 } A name with dots is the path of an element or of a module
([LANG-MOD-4](language.md#LANG-MOD-4)); a `name` node holds a path as one name, and no
node reads an attribute. Two names that are the same when each dot is written as two
underscores, after NFKC, are one name ([LANG-MOD-5](language.md#LANG-MOD-5)): a document
in which two elements, two modules, or an element and a module share a name in this way
is an error, as is a module whose outer module is missing or comes later, a port that
the module does not have and an input that is not an auxiliary.

**IR-MOD-3**{ #IR-MOD-3 } The document's `macros` lists the model's macros (`macro` in
the schema); a model without macros leaves it out. The elements of a macro are objects
of the same form as the model's elements, and its `result` is an expression. A `call`
node whose `func` is the name of a macro calls it. The rules of
[LANG-MACRO-1](language.md#LANG-MACRO-1) hold for a macro in a document, and one that
breaks them is an error.

| Field | Required | Meaning |
|---|---|---|
| `name` | yes | The macro's name, as equations call it |
| `params` | yes | The names of its parameters, in order |
| `elements` | yes | Its own elements: stocks, flows, auxiliaries and constants without dimensions |
| `result` | yes | The expression that a call stands for |
| `doc` | no | A description (`text`) |

## Expressions

**IR-EXPR-1**{ #IR-EXPR-1 } An equation (`expression` in the schema) is a tree of nine
node types and no others. Each node is an object whose `type` says which:

| `type` | Fields | Meaning |
|---|---|---|
| `number` | `value` | A number literal. A minus sign in an equation is a `unary` node |
| `name` | `id` | A reference to an element, or to a reserved name ([LANG-EXPR-6](language.md#LANG-EXPR-6)), as written |
| `subscript` | `value`, `subs`, `reduce` | A variable with subscripts ([LANG-DIM-6](language.md#LANG-DIM-6)): `value` is the `name` node of the variable, `subs` the subscripts as written, and `reduce` those among them that are marked with `!`; left out when none is |
| `call` | `func`, `args`, `site` | A call of a built-in function, a lookup or a Python function of the model: `func` is the name as written, `args` the arguments in order. `site` belongs to the expanded IR ([IR-EXP-1](#IR-EXP-1)) |
| `unary` | `op`, `operand` | `+`, `-` or `not` |
| `binary` | `op`, `left`, `right` | `+`, `-`, `*`, `/`, `//` (floor division), `%` (remainder), `**` (power), or the logical `and` and `or`. A chain such as `a and b and c` nests to the left |
| `compare` | `ops`, `operands` | A comparison, possibly chained: `ops` from `==`, `!=`, `<`, `<=`, `>`, `>=`, and one more operand than operators ([LANG-EXPR-3](language.md#LANG-EXPR-3)) |
| `conditional` | `test`, `then`, `else` | `then` where `test` is true and `else` elsewhere, the inline form of `IF_THEN_ELSE(test, then, else)` |
| `points` | `points` | A table of points: the second argument of `WITH_LOOKUP`, and nowhere else |

**IR-EXPR-2**{ #IR-EXPR-2 } Every tree has a text in SD-Markdown that reads back to the same
tree, and every spelling of an operator ([LANG-EXPR-2](language.md#LANG-EXPR-2)) gives the
same tree. Two trees are equal when they have the same structure.

**IR-EXPR-3**{ #IR-EXPR-3 } A reader takes a tree for nothing but what it is. The operator
of a `unary`, a `binary` or a `compare` node is one of those that the table lists for it,
a comparison has one operand more than it has operators, and `points` are pairs of
numbers. The `id` of a `name` node and the `func` of a call are names or paths
([LANG-MOD-4](language.md#LANG-MOD-4)), and so are the name of an element, the `source` and
`target` of a flow and the flows of a stock, in the elements of the model, of a module and
of a macro alike. A document that breaks one of these, or that is malformed in any other
way, is an error when it is read, and never runs or is written as something else. The
compiler and the SD-Markdown writer refuse such a tree too, when a program hands them one.

## The expanded IR

**IR-EXP-1**{ #IR-EXP-1 } Before it runs a model, the compiler expands its IR: every
stateful function call becomes hidden elements ([FN-STATE-1](functions.md#FN-STATE-1)),
each with an `owner`, the element whose equation made it; every call of a random function
and of `DELAY_FIXED` gets a `site`, the number of its random stream or history, counted
from 1; so does every call of `SAMPLE_IF_TRUE`, for its held value, of `DELAY_CONVEYOR`
and `QUEUE_FIFO`, for what they hold, and of `ACTIVE_INITIAL`; and every stock gets
its `rate`. A call of a macro becomes hidden elements in the same way
([SEM-MACRO-1](semantics.md#SEM-MACRO-1)), and the expanded IR has no macros. Hidden names start with two underscores. `m.explain(stage="expanded")` shows
the result. An expanded IR describes one compiled
model; it is not a model to read back, and `mn.from_ir` refuses it.

## Versions

**IR-VER-1**{ #IR-VER-1 } A document carries the IR version as `"moniac_ir": "MAJOR.MINOR"`.
moniac 0.3 writes `"0.2"`; moniac 0.2 wrote `"0.1"`.

**IR-VER-2**{ #IR-VER-2 } A reader accepts a document of its own major version with a
minor version up to its own, and refuses any other version, and a version it cannot read,
with an error that names it.

A minor version may add optional fields and node types whose absence keeps the meaning of
version 0.1; a document that uses none of them reads the same in both versions. Any other
change makes a new major version. Version 0.2 adds the document's `dims`, `modules` and
`macros`, the fields `values` and `cases` of an element, the `subscript` node and names
with dots.

## Limits of version 0.2

A model that calls a Python function (`@mn.vectorize`) has an IR whose `call` node names
the function, but the function's code is not part of the model: saving such a model to a
file is an error. The IR holds some parts of a model that SD-Markdown 0.2 cannot write
([LANG-LIMIT-1](language.md#LANG-LIMIT-1)).
