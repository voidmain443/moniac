# SD-Markdown

Language version 0.2. This page defines the text form of a moniac model: which parts of a
document are model code, how model code splits into lines, and what each line means. The
[SD-Markdown reference](../language.md) shows the same language with examples. What the
definitions compute is on the pages [Simulation](semantics.md) and
[Built-in functions](functions.md).

## Documents

**LANG-DOC-1**{ #LANG-DOC-1 } A document is Unicode text, read from a file as UTF-8. It
consists of lines separated by line breaks (LF, CR LF or CR). Lines are numbered from 1 at
the top of the document, and every error about a line names its number.

**LANG-DOC-2**{ #LANG-DOC-2 } If the first line that is not blank is `---`, the lines up to
the next line that is `---` or `...` are the front matter, in YAML. Blanks around the
opening line are ignored. The closing line starts with its three characters, and only
blanks and tabs may follow them: an indented `---` is a line of the front matter, as it
is in YAML, where it continues a value. The front matter must be a YAML mapping; anything
else is an error. It is plain YAML: an anchor or an alias (`&name`, `*name`) is an error,
because an alias stands for its whole value wherever it is written. Text that is not
YAML, and a time setting that is no number, are errors that name the line or the setting.
Without such a closing line the document has no front matter. A model
that is saved writes every value of the front matter on the line of its key, and a text
with a line break in double quotes with the break as an escape, so that no text of the
model can write a closing line.

**LANG-DOC-3**{ #LANG-DOC-3 } After the front matter, a line that starts with at most three
spaces or tabs followed by at least three backticks or at least three tildes opens a fenced
block. The first word after the fence, in lower case, is the block's language. The block
ends at the next line that has a fence of the same character, at least as long as the
opening one, and nothing after it but blanks. A block that is never closed runs to the end
of the document.

**LANG-DOC-4**{ #LANG-DOC-4 } A block whose language is `sd`, `moniac` or `stockflow` holds
model code, and a block whose language is `cld` holds a causal loop diagram. Other blocks
and the text outside blocks are prose: they do not change the model. The model code of a
document is the text of its model blocks, in order, read as one.

**LANG-DOC-5**{ #LANG-DOC-5 } A document without any fenced block is model code from the
line after the front matter to the end. A document that has fenced blocks but no model
block is not a model: reading it as one is an error.

**LANG-DOC-6**{ #LANG-DOC-6 } The model's name is the name the reader is given; otherwise
the front matter's `id`, then its `name`; otherwise, for a file, the part of the file name
before its first dot; otherwise `model`.

## Lines

**LANG-LEX-1**{ #LANG-LEX-1 } In model code, `#` and the rest of its line are a comment.
The language has no strings, so a `#` always starts a comment.

**LANG-LEX-2**{ #LANG-LEX-2 } Model code is read in logical lines. A logical line starts at
a line that is not blank (after removing its comment) and continues onto the next line
while, after removing comments,

- the line ends with `\`, which is removed,
- the line ends with `,`, or
- more `(` and `[` than `)` and `]` have been opened since the logical line started.

The lines of a logical line are joined with one space between them. Blank lines between
logical lines are skipped.

**LANG-LEX-3**{ #LANG-LEX-3 } The first comment within a logical line becomes the
documentation (`doc`) of the element that the line defines.

**LANG-LEX-4**{ #LANG-LEX-4 } Every logical line is a directive, a control line, the
definition of a dimension, a line of a block ([LANG-MOD-1](#LANG-MOD-1),
[LANG-MACRO-1](#LANG-MACRO-1)) or a definition, as the start symbol `line` of the [grammar](#grammar) reads it. A line that
the grammar does not accept is an error that names the line's number.

**LANG-LEX-5**{ #LANG-LEX-5 } A name is NFKC-normalised and must then be a Python
identifier (Unicode letters, digits and underscores, not starting with a digit) that is
not a Python keyword. Names are case-sensitive: `Debt` and `debt` are two names. A name
that a definition introduces must also not start with two underscores and must not be
reserved: `time`, `dt`, `time_step`, `initial_time`, `final_time` and `saveper` in any
case, and `PI` and `INF` as written.

**LANG-LEX-6**{ #LANG-LEX-6 } A number is written in decimal with the digits 0 to 9, with
an optional fraction and an optional exponent (`3`, `0.25`, `.5`, `2.`, `1e-3`,
`6.02E23`); an underscore may separate two digits (`1_000`). A digit of another script,
such as `٣` or `３`, is no digit of a number, and a number written with one is an error. Its value is the nearest IEEE 754 double. A sign in front of
a number is an operator, except in lookup points, in settings and on the right of a
definition that consists of the signed number alone ([LANG-DEF-3](#LANG-DEF-3)).

**LANG-LEX-7**{ #LANG-LEX-7 } `INF` is infinity and `-INF` minus infinity. A number too
large for a double is infinity too (`1e309`), which is how lookup points and data values,
where only a number may stand, write it. SD-Markdown writes an infinite constant as `INF`
or `-INF`. NaN has no written form, so it is an error, where the element is defined, in the
value of a constant, in a list of values of a constant or a stock, in a point of a lookup
and in the number of a data variable. The values that a run is given may be NaN.

## Definitions

**LANG-DEF-1**{ #LANG-DEF-1 } A definition introduces one element of the model. Every
element has its own name; a second definition of a name is an error that names both lines,
except for the parts of one variable ([LANG-DIM-5](#LANG-DIM-5)).
The elements keep the order of their definitions.

**LANG-DEF-2**{ #LANG-DEF-2 } A definition may start with a keyword that gives the kind of
the element. Keywords are written in lower case and followed by a blank; English and
Korean keywords may be mixed in one model.

| Kind | Keywords |
|---|---|
| stock | `stock`, `저량` |
| flow | `flow`, `유량` |
| auxiliary | `aux`, `보조`, `보조변수` |
| constant | `const`, `constant`, `상수` |
| lookup | `lookup`, `table`, `표` |
| data | `data`, `자료` |

**LANG-DEF-3**{ #LANG-DEF-3 } Without a keyword, the kind follows from the definition: a
definition with flow ends defines a flow; one whose right side is `INTEG(...)` as a whole
defines a stock; one whose right side is a number or `INF`, with at most a sign directly in
front of it, defines a constant; one whose right side is a list of points defines a lookup; any
other defines an auxiliary.

**LANG-DEF-4**{ #LANG-DEF-4 } `stock NAME = initial` defines a stock with an initial value,
an expression. Its rate of change is the sum of the flows that fill it minus the sum of the
flows that drain it. `stock NAME = INTEG(rate, initial)`, or `NAME = INTEG(rate, initial)`,
gives the rate of change directly; no flow may then name the stock, which would be an
error.

**LANG-DEF-5**{ #LANG-DEF-5 } `flow NAME: SOURCE -> TARGET = rate` defines a flow that
drains the stock `SOURCE` and fills the stock `TARGET`; `→` may be written for `->`. Either
end may be left out, for a flow from or to outside the model, and `flow NAME = rate` is a
flow that names no stock. Both ends must be stocks of the model; anything else is an error.

**LANG-DEF-6**{ #LANG-DEF-6 } `const NAME = value` defines a constant. A number or `INF`
gives its value. Any other expression makes it a computed constant, which may use numbers,
other constants, `dt`, `initial_time`, `final_time`, `saveper`, `PI`, `INF`, lookups,
pure functions, the functions of a lookup and the functions over dimensions
([FN-CALL-3](functions.md#FN-CALL-3)), and nothing else; using `time` or any other element is an error.

**LANG-DEF-7**{ #LANG-DEF-7 } `aux NAME = expression` defines an auxiliary, computed at
every step from the values it uses.

**LANG-DEF-8**{ #LANG-DEF-8 } `lookup NAME = (x1, y1), (x2, y2), ...` defines a lookup with
at least one point. A Vensim range `[(x0, y0)-(x1, y1)]` may come before the points and is
ignored. A lookup is called with one argument, `NAME(x)`; using its name as a value is an
error.

**LANG-DEF-9**{ #LANG-DEF-9 } `data NAME` defines a data variable, an input series that the
run supplies ([SEM-RUN-4](semantics.md#SEM-RUN-4)). `data NAME = number` gives it one value
for all times. Running a model whose data variable has no values is an error.

**LANG-DEF-10**{ #LANG-DEF-10 } A unit in square brackets may come before the `=` (after the
name, or after the flow ends) or at the end of the line after a blank. Its text is the
element's unit ([UNIT-1](units.md#UNIT-1)). A definition has at most one unit.

## Dimensions

A dimension is a named list of elements, such as the regions of a country or age groups. A
variable with dimensions holds one value for every combination of their elements
([SEM-DIM-1](semantics.md#SEM-DIM-1)).

```sd
dim region: seoul, busan
dim age: "0-14", "15-64", "65+"

stock population[region, age] = 10, 60, 30; 5, 30, 15
flow deaths[region, age]: population -> = population * mortality
const mortality[age] = 0.001, 0.002, 0.05
aux total = SUM(population[region!, age!])
aux elderly[region] = population["65+"]
```

**LANG-DIM-1**{ #LANG-DIM-1 } `dim NAME: a, b, c` defines a dimension with its elements in
order; `차원` may be written for `dim`. An element is a name, or text in quotes when it is
not a name: words with one blank between them, without a comma, a square bracket, a
quote, a backslash or one of `! # ; : =`. Every character of a word is a letter, a mark,
a number, a punctuation mark or a symbol (the Unicode categories L, M, N, P and S). A
tab, a line break, a zero-width space and a mark that turns the direction of the text
are none of these, and neither is a character that Unicode keeps for private use or has
not assigned. An element is what it is after NFKC, as a name is
([LANG-LEX-5](#LANG-LEX-5)), so text that reads the same is one element. A dimension has
at least one element and each element once.
Its name is not the name of an element of the model, and no element of a dimension has
the name of a dimension; each is an error, as is a second definition of a dimension. A
dimension may be defined before or after the definitions that use it.

**LANG-DIM-2**{ #LANG-DIM-2 } In a model with at least one dimension, a square bracket
directly after the name of a definition, without a blank, holds its subscripts, and a
unit before the `=` follows a blank: `stock population[region] [person] = 100`. Subscripts
that are all names of dimensions give the variable those dimensions, in that order; each
dimension at most once. A definition without subscripts defines a single value. A
subscript that is neither a dimension nor an element of one is an error that names the
line. Lookups and data variables have no dimensions. In a model without dimensions the
bracket is a unit, as in version 0.1.

**LANG-DIM-3**{ #LANG-DIM-3 } The equation of a variable with dimensions is one equation
for all its elements. It may use single values and variables whose dimensions the
variable has; a dimension that the variable does not have is an error that names the
variable and its line, unless the equation selects an element or removes the dimension
([LANG-DIM-6](#LANG-DIM-6)). The same holds for the initial value of a stock, the rate of
`INTEG` and a computed constant.

**LANG-DIM-4**{ #LANG-DIM-4 } A constant, and the initial value of a stock, may be a list
of two or more numbers, separated by commas or semicolons, one for each combination of
elements; the last dimension changes fastest. A semicolon means the same as a comma and
may end each run of the last dimension. `INTEG(rate, n1, n2, ...)` gives a stock's initial
values in the same way. A list whose length is not the number of combinations is an
error, and so is a list for a definition without subscripts.

**LANG-DIM-5**{ #LANG-DIM-5 } A variable may be defined part by part: a definition whose
subscripts name an element in place of a dimension defines the part with that element,
`aux weight[seoul] = 1`. All definitions of one name must then be parts, with the same
kind, the same dimensions, the same flow ends and at most one unit; together they cover
every combination of elements exactly once. A part that is missing or covered twice is
an error. When every part of a constant, or of a stock's initial value, is a number or a
list of numbers, the variable has these values as in [LANG-DIM-4](#LANG-DIM-4). A part may
not be written with `INTEG`. An element that belongs to more than one dimension cannot
stand for its dimension in a definition.

**LANG-DIM-6**{ #LANG-DIM-6 } In an expression, a square bracket directly after a name
holds subscripts: `population[seoul, age]`. Each subscript is the name of one of the
variable's dimensions, which stays, or an element of exactly one of them, which selects
that element and removes the dimension; a dimension that is not named stays. A dimension
followed by `!` is marked for the innermost enclosing `SUM`, `PROD`, `VMIN` or `VMAX`,
which removes it ([FN-DIM-1](functions.md#FN-DIM-1)). A subscript on a variable without
dimensions, an unknown or ambiguous subscript, a dimension named twice, a `!` on an
element and a `!` outside these functions are errors. A subscript is never a number or an
expression.

**LANG-DIM-7**{ #LANG-DIM-7 } moniac writes a model with dimensions as its `dim` lines
followed by its definitions, each variable with all its dimensions as subscripts, values
as lists and parts on their own lines. The text reads back to the same model.

## Modules

A module is a part of a model with a name of its own. Its elements are elements of the
model, named by a path: the module's name, a dot and the element's name. The same
structure can stand in a model several times, each time under another name.

```sd
aux customer_demand = 4 + STEP(4, 5) [cases/week]

module retailer:                                   # one stage of a supply chain
  input demand = customer_demand [cases/week]
  stock inventory = 12 [cases]
  flow arrivals: -> inventory = orders [cases/week]
  flow shipments: inventory -> = MIN(demand, inventory) [cases/week]
  aux orders = MAX(0, demand + (12 - inventory) / 4) [cases/week]
  output orders, inventory
end

module wholesaler from "retailer" (demand = retailer.orders)
aux total_inventory = retailer.inventory + wholesaler.inventory [cases]
```

**LANG-MOD-1**{ #LANG-MOD-1 } `module NAME:` opens a block and `end` closes it; `모듈` may
be written for `module` and `끝` for `end`. A definition inside the block defines an
element of the module, whose name in the model is the module's path, a dot and the name
written: `retailer.inventory`. A block inside a block is a module of the module, with the
path `plant.line1`. The name of a module is a name ([LANG-LEX-5](#LANG-LEX-5)) without
two underscores in a row, and it is not the name of an element or a dimension that
stands where the module stands. A later block with the same name goes on with the
module. A block without its `end`, and an `end` without a block, are errors that name the
line. Directives, control lines and `dim` lines mean inside a block what they mean
outside it.

**LANG-MOD-2**{ #LANG-MOD-2 } Inside a module, `input NAME = expression` defines an
auxiliary of the module that is an input port (`입력`), and `output NAME, NAME, ...` lists
its output ports (`출력`), which are elements of the module. The equation of an input is
read outside the module, where the block stands: it is how the module is given what it
needs. An input may have a unit and a note as any definition has. Ports say what a
module is meant to take and to give, and a diagram draws them; every element of a module
can be read from outside it by its path. Both lines are errors outside a module, as is a
port that the module does not define, and an input that is not an auxiliary.

**LANG-MOD-3**{ #LANG-MOD-3 } A name in an equation of a module is looked up in the
module first, then in the module around it, and so on out to the model; the first of them
that defines it is meant. For a path, the first part is looked up in this way. The same
holds for the stocks that a flow of the module names. A name that none of them defines
is read as written, and is an error when the model is compiled.

**LANG-MOD-4**{ #LANG-MOD-4 } In an expression, names with dots between them are the path
of one variable: `labour.population` is the element `population` of the module
`labour`, and `plant.line1.buffer` one of a module in a module. A lookup of a module is
called by its path, and a flow names a stock of a module by its path. Blanks may stand around a dot. A dot after anything but a name, and
a part that starts with two underscores (`x.__class__`), are errors
([LANG-EXPR-8](#LANG-EXPR-8)): a path names a variable and reads no attribute of
anything.

**LANG-MOD-5**{ #LANG-MOD-5 } The code that moniac generates writes a path with two
underscores for each dot, `retailer__inventory`. A path and a name that are the same
written in this way are one name, after NFKC ([LANG-LEX-5](#LANG-LEX-5)): defining both
`retailer.inventory` and `retailer__inventory` is an error that names both lines, as a
second definition of a name is ([LANG-DEF-1](#LANG-DEF-1)).

**LANG-MOD-6**{ #LANG-MOD-6 } `module NAME from "ID"` adds a module that is defined
elsewhere. `ID`, looked up as a name is ([LANG-MOD-3](#LANG-MOD-3)), is a module that the
document defines above the line: the new module is a copy of it, in which the names that
pointed into the module point into the copy. Otherwise `ID` is the id of a model of
moniac's library, whose elements, modules, dimensions, macros and labels the new module
takes; the settings, the title and the thought experiments of that model are not used.
`ID` is never the path of a file: text that is neither is an error that names the line,
and so are library models that include each other, with the chain of their names.
Arguments may follow in parentheses, `(name = expression, ...)`: each names a constant
or an auxiliary of the new module and replaces it with an auxiliary that has the
expression, read where the line stands, as its equation, and that is an input of the
module. An argument that names anything else is an error.
A module made with `from` is a module like any other: a later block with its name goes on
with it ([LANG-MOD-1](#LANG-MOD-1)), and every member that the copy brought is known
there, to equations, to the ends of flows, to calls of lookups and to the tables and data
that functions name ([LANG-MOD-3](#LANG-MOD-3)). Only the arguments replace a member of
the copy: a line that defines a name that the copy brought is the error of
[LANG-DEF-1](#LANG-DEF-1), with the line of the `from` and the line of the definition.
A dimension or a macro of a library model that has the name of one of the model's is that
dimension or macro when the two are equal, and an error that names the line when they
differ. A function that a library model calls is the function that it called in the
library: a lookup of the document that has the name of such a function and stands where
the new module would look for it ([LANG-MOD-3](#LANG-MOD-3)), in a module around the new
module or in the model, before or after the line, is an error that names the line, the
function and the lookup. A copy of a module of the document is not checked in this way.

**LANG-MOD-7**{ #LANG-MOD-7 } moniac writes a module as a block, with its inputs as
`input` lines, its other elements as their definitions and its outputs in one `output`
line; a module made with `from` is written as a block too, so the text names no model
and no file. The elements keep their order: a module whose elements are not all together
is written as several blocks. Names are written as short as [LANG-MOD-3](#LANG-MOD-3)
reads them back, and the text reads back to the same model. A name that a nearer element
of the same name hides cannot be written, which is an error that names both.

**LANG-MOD-8**{ #LANG-MOD-8 } A module cannot hold a copy of itself: `module NAME from "ID"`
in which the new module stands inside the module `ID`, at any depth, is an error that names
the line. The `from` lines of one document add at most 100,000 elements and modules in
all, the new modules counted. The equations of those elements have at most 300,000
nodes in all ([IR-EXPR-1](ir.md#IR-EXPR-1)), where a point of a lookup and a value of an
array count as a node each. The text of what the lines add has at most 5,000,000
characters in all: the paths of the elements and the modules, their units, descriptions
and labels, the names of their ports, and the names, subscripts and numbers in those
equations, a name with its path. The three numbers are counted from the lines, before a
copy is made, and none is less than what the copies hold: a name in an equation counts
with the path of the module around it, also where it means a variable further out. The
line that passes one of the three is an error that names the line, the limit and the
number counted. A program that adds modules with `Model.module` is
not limited in these three ways. Modules nest at most 20 deep, the outermost counted, and the
path of a module has at most 200 characters, in a document, in a program and in an IR
document, whether a block, a copy or a call puts the module there: a module that would
stand deeper or have a longer path is an error, which in a document names the line.

## Macros

A macro is a function that the model defines. It has elements of its own, and every call
gets a copy of them, as every call of `SMOOTH` gets a stock of its own
([SEM-MACRO-1](semantics.md#SEM-MACRO-1)).

```sd
macro ADJUST(x, tau):                    # a first-order smooth, written out
  stock level = x
  flow change: -> level = (x - level) / tau
  return level
end

aux demand = 100 + STEP(20, 10)
aux expected = ADJUST(demand, 4)
aux slow = ADJUST(demand, 12)
```

**LANG-MACRO-1**{ #LANG-MACRO-1 } `macro NAME(a, b, ...):` opens the block of a macro and
`end` closes it; `매크로` may be written for `macro`. The lines of the block define the
macro's own elements, which are stocks, flows, auxiliaries and constants without
subscripts, and the last line is `return expression` (`반환`), the value of a call. The
equations of a macro use its parameters, its own elements, the reserved names, the
built-in functions and other macros, and nothing else of the model; the equation of a
constant uses only numbers and other constants of the macro
([SEM-MACRO-2](semantics.md#SEM-MACRO-2)). A function that a
macro calls, other than through a parameter, is therefore never a lookup of the model: a
model with a lookup that has the name of such a function
([FN-CALL-1](functions.md#FN-CALL-1)) is an error that names the macro and the lookup. The names of the
macro, of its parameters and of its elements are names without two underscores in a row;
a macro has no two of them alike, and its name is not the name of a built-in function in
any case, of another macro or of an element. A macro stands outside every module and may
be defined before or after the lines that call it. A macro without `return`, a line after
it, a block inside a macro and a subscript in a macro are errors.

**LANG-MACRO-2**{ #LANG-MACRO-2 } A macro is called by its name as written, with as many
arguments as it has parameters; another number is an error that names the macro and the
variable. Like a function with memory, a macro is called in the equation of an auxiliary
or a flow and in the rate of a stock, and not in a constant or an initial value. A
parameter that the macro calls, or names as the table of a function such as
`LOOKUP_INVERT` ([FN-CALL-1](functions.md#FN-CALL-1)), stands for a lookup, and one that it
names as the data of `GET_DATA_AT_TIME` for a data variable: a call gives the name of a
lookup or of a data variable there, and anything else is the error of that function. moniac
writes a model's macros before its definitions, each as its block, and the text reads
back to the same model.

## Expressions

**LANG-EXPR-1**{ #LANG-EXPR-1 } Expressions use these operators, from the loosest binding to
the tightest:

| Operators | Meaning | Grouping |
|---|---|---|
| `a if c else b` | `a` where `c` is true, `b` elsewhere | right |
| `or` | either is true | left |
| `and` | both are true | left |
| `not` | is false | (prefix) |
| `== != < <= > >=` | comparison | chained |
| `+ -` | addition, subtraction | left |
| `* / // %` | multiplication, division, floor division, remainder | left |
| `+ -` | sign | (prefix) |
| `**` | power | right |

The power binds tighter than a sign on its left and looser than one on its right: `-2**2`
is −4 and `2**-1` is 0.5. Parentheses group as usual.

**LANG-EXPR-2**{ #LANG-EXPR-2 } Other spellings of the operators mean the same:

| Written | Means |
|---|---|
| `^` | `**` |
| `×`, `·` | `*` |
| `÷` | `/` |
| `−` (minus sign) | `-` |
| `=` (a single one, inside an expression) | `==` |
| `<>`, `≠` | `!=` |
| `≤`, `≥` | `<=`, `>=` |
| `:AND:`, `:OR:`, `:NOT:` (any case) | `and`, `or`, `not` |

**LANG-EXPR-3**{ #LANG-EXPR-3 } A chained comparison `a < b <= c` holds when every
neighbouring pair holds; each operand is computed once.

**LANG-EXPR-4**{ #LANG-EXPR-4 } A call is a name followed by arguments in parentheses,
separated by commas, with no names for the arguments. What the name refers to is given by
[FN-CALL-1](functions.md#FN-CALL-1).

**LANG-EXPR-5**{ #LANG-EXPR-5 } A table of points appears only as the second argument of
`WITH_LOOKUP`: a list of `(x, y)` pairs of numbers in parentheses or square brackets, with an
optional Vensim range first. In parentheses, a table of one point ends with a comma,
`((3, 7),)`.

**LANG-EXPR-6**{ #LANG-EXPR-6 } These names are reserved and refer to the run
([SEM-TIME-4](semantics.md#SEM-TIME-4)): `time`; `dt`, `time_step` and `TIME STEP`;
`initial_time` and `INITIAL TIME`; `final_time` and `FINAL TIME`; `saveper`; all in any
case; `PI`, the number π; and `INF`, infinity ([LANG-LEX-7](#LANG-LEX-7)).

**LANG-EXPR-7**{ #LANG-EXPR-7 } Function names are case-insensitive. A Vensim name written
with blanks is the same as the name with underscores: `IF THEN ELSE`, `DELAY FIXED`,
`RANDOM NORMAL`, `RANDOM UNIFORM`, `PULSE TRAIN`, `SAMPLE IF TRUE`, `PINK NOISE`,
`WITH LOOKUP` and the other names with blanks in the table under
[Function names](#function-names). The names of the built-in functions are listed under
[Function names](#function-names).

**LANG-EXPR-8**{ #LANG-EXPR-8 } Nothing else is an expression. Strings, attributes other
than the paths of [LANG-MOD-4](#LANG-MOD-4), indexing other than the subscripts of
[LANG-DIM-6](#LANG-DIM-6), named arguments, functions defined in the model text other
than macros ([LANG-MACRO-1](#LANG-MACRO-1)) and every other construct of a programming
language are errors, reported before the model runs.

## Simulation settings

**LANG-SET-1**{ #LANG-SET-1 } A directive starts with `@` and a name in any case.
`@sim key=value ...` (or `@time`, `@settings`) sets the keys it lists:

| Key (any case) | Value |
|---|---|
| `start`, `stop`, `dt`, `saveper` | a number |
| `method`, `integration` | an integration method ([LANG-SET-4](#LANG-SET-4)) |
| `unit`, `time_unit`, `units` | the time unit; quotes allow blanks |

`@method NAME` sets the method and `@title TEXT` the model's title. Another directive or
another key is an error.

**LANG-SET-2**{ #LANG-SET-2 } A Vensim control line sets one value: `INITIAL TIME = n`
(start), `FINAL TIME = n` (stop), `TIME STEP = n` (dt) or `SAVEPER = n`, in any case and
with a blank or an underscore between the words. The value is a number, or `TIME STEP` or
`DT`, which mean the time step set so far (1 if none). A unit in brackets after the start,
the stop or the time step sets the time unit, unless one is set already.

**LANG-SET-3**{ #LANG-SET-3 } Without settings a model runs from 0 to 100 with `dt` 1,
saves every step and uses `euler`; it has no time unit. The front matter's settings
([LANG-FM-1](#LANG-FM-1)) apply first, then the directives and control lines in the order
they are written, a later one replacing an earlier one. Arguments of a run replace them
for that run.

**LANG-SET-4**{ #LANG-SET-4 } The integration methods are `euler`, `rk2`, `rk4`, `rk45`,
`rk23`, `dop853`, `radau`, `bdf` and `lsoda`, in any case
([SEM-INT-1](semantics.md#SEM-INT-1) to [SEM-INT-6](semantics.md#SEM-INT-6)). Running with
another name is an error.

## Front matter

**LANG-FM-1**{ #LANG-FM-1 } These front matter keys have a meaning; every other key is kept
as metadata of the model and changes nothing.

| Key | Value | Meaning |
|---|---|---|
| `id`, `name` | text | The model's name ([LANG-DOC-6](#LANG-DOC-6)) |
| `title`, `description` | text, or a mapping from language code to text | Shown to readers |
| `summary` | as `description` | Shown to readers when there is no `description` |
| `time` | mapping with `start`, `stop`, `dt`, `saveper`, `unit` (or `time_unit`), `method` | Simulation settings |
| `start`, `stop`, `dt`, `saveper`, `time_unit`, `method` | as in `time` | The same settings; `time` wins when both are given |
| `labels` | mapping from language code to a mapping from name to label | Display names of elements |
| `references` | list of text | Citations |
| `experiments` | list of thought experiments ([LANG-FM-3](#LANG-FM-3)) | |
| `game` | mapping ([LANG-FM-4](#LANG-FM-4)) | A decision game |
| `domain`, `pattern` | text or list | Keywords for the library |
| `layout` | mapping from name to position ([LANG-FM-5](#LANG-FM-5)) | Where a diagram draws a variable; it changes no number of a run |

**LANG-FM-2**{ #LANG-FM-2 } `time`, when given, must be a mapping; anything else is an
error.

**LANG-FM-3**{ #LANG-FM-3 } `experiments` is a list, and each thought experiment in it a
mapping with these keys. `id` is required, and any other key is kept and changes nothing.
Running an experiment runs the baseline and the scenario with the same settings.

- `id`: text. A whole number or a date that YAML reads becomes its text (`2030`,
  `2030-01-01`); any other value is an error, and so are two experiments with
  the same `id` and the `id` `baseline`, the name of the baseline run.
- `question`: text, or a mapping from language code to text.
- `params`: the constants, lookups and data variables of the model that the scenario
  changes, and their values. A constant with dimensions may be named with the elements to
  change in brackets, as in `capacity[provinces]`. The value of a constant or a data
  variable is a finite number, or text that is a number of the language
  ([LANG-LEX-6](#LANG-LEX-6)). The value of a lookup is the list of its points, at least
  one pair of such numbers, as in `[[0, 0], [1, 3]]`, and replaces all its points.
- `baseline`: what the baseline run changes, written as `params`.
- `run`: the settings of both runs: `start`, `stop`, `dt`, `saveper` and `method` as in
  `time` ([LANG-FM-1](#LANG-FM-1)); `seed`, the whole number from which the random
  numbers come, or `rng`, another name for it (both with different values is an error);
  and `data`, a mapping from data variables to finite numbers, over which `params` and
  `baseline` win. The unit of time and the constants belong to the model and are no
  settings of a run: a constant to change in both runs stands under `baseline` and under
  `params`.
- `watch`: a list of the variables to compare: stocks, flows, auxiliaries and data. The
  name of a variable with dimensions stands for all its elements, and `people[seoul]` for
  one of them.

Anything else, a constant or a variable that the model does not have included, is an error
that names the experiment and the key. A document is checked when it is read, and a model
that a program builds when its experiments are asked for.

**LANG-FM-4**{ #LANG-FM-4 } `game` is a mapping with these keys and no others. `decision` is
required.

- `decision`: the constant the player sets.
- `switch`: a constant set to 1 while a person plays.
- `observe`: a list of the variables the player sees.
- `period`: the time between decisions, a number of at least one time step (`dt`) of the
  model. A round lasts a whole number of steps: the number nearest to the period.
- `horizon`: the time the game ends, a finite number.
- `score`: a variable whose final value is the score.
- `minimize`: whether a lower score is better, `true` or `false`; `true` by default.

`observe` and `score` name one element of a variable with dimensions, as in
`people[seoul]`. Anything else is an error that names the key, found when a document is
read, and for a model that a program builds when the game is made. A period shorter than
one step, and a horizon at which the game would keep more values than a run saves
([SEM-RUN-5](semantics.md#SEM-RUN-5)), are errors when the game is made: a game keeps every
step.

**LANG-FM-5**{ #LANG-FM-5 } A position is a list of two finite numbers, the place of the
middle of a variable in a diagram: to the right and down, in units of the drawing. Each is
from -500,000 to 500,000, which holds the diagram of ten thousand variables that the
library lays out itself. Positions come from `layout` in the front matter and, with
precedence, from `positions` in the file `<model>.layout.json` beside the model. A value
that is no position is ignored, and the diagram places that variable itself; a `layout`
that is no mapping, and a file that cannot be read as such a table, give no positions.

## Causal loop diagrams

**LANG-CLD-1**{ #LANG-CLD-1 } A causal loop diagram has one link per line: a source, an
arrow, a target and an optional annotation, as `cld_line` of the [grammar](#grammar)
reads it. The arrows are `->` (one or more `-` followed by `>`), `→` and `⟶`. Names may
contain blanks and any letters but no arrow, bracket, `#`, `:` or `|`. `#` starts a
comment, and blank lines are skipped. The diagram of a document is the text of its `cld`
blocks; a document without fenced blocks is a diagram from the line after the front matter
to the end, and reading a diagram from a document whose fenced blocks include no `cld`
block is an error.

**LANG-CLD-2**{ #LANG-CLD-2 } The annotation is text in parentheses, text after a colon, or
a sign after a blank. The link's polarity is `±` when the annotation starts with `+/-` or
`±`; otherwise it is the first of `+`, `-` (or `−`) and `?` in the annotation; without one
it is `+`.

**LANG-CLD-3**{ #LANG-CLD-3 } A link is delayed when `||`, `delay` (any case) or `지연`
appears in its annotation or after it.

## Keywords

The words with a meaning in SD-Markdown 0.2, in both languages:

| Where | Words |
|---|---|
| Element kinds ([LANG-DEF-2](#LANG-DEF-2)) | `stock` `저량` · `flow` `유량` · `aux` `보조` `보조변수` · `const` `constant` `상수` · `lookup` `table` `표` · `data` `자료` |
| Dimensions ([LANG-DIM-1](#LANG-DIM-1)) | `dim` `차원` |
| Modules ([LANG-MOD-1](#LANG-MOD-1), [LANG-MOD-2](#LANG-MOD-2), [LANG-MOD-6](#LANG-MOD-6)) | `module` `모듈` · `input` `입력` · `output` `출력` · `from` · `end` `끝` |
| Macros ([LANG-MACRO-1](#LANG-MACRO-1)) | `macro` `매크로` · `return` `반환` · `end` `끝` |
| Stock form ([LANG-DEF-4](#LANG-DEF-4)) | `INTEG` |
| Operators ([LANG-EXPR-1](#LANG-EXPR-1)) | `and` `or` `not` `if` `else` · `:AND:` `:OR:` `:NOT:` |
| Reserved names ([LANG-EXPR-6](#LANG-EXPR-6)) | `time` `dt` `time_step` `initial_time` `final_time` `saveper` `PI` `INF` |
| Directives ([LANG-SET-1](#LANG-SET-1)) | `@sim` `@time` `@settings` `@method` `@title` |
| Control lines ([LANG-SET-2](#LANG-SET-2)) | `INITIAL TIME` `FINAL TIME` `TIME STEP` `SAVEPER` |
| Fenced blocks ([LANG-DOC-4](#LANG-DOC-4)) | `sd` `moniac` `stockflow` · `cld` |
| Diagram delays ([LANG-CLD-3](#LANG-CLD-3)) | `delay` `지연` `\|\|` |

## Function names

The built-in functions of version 0.2, by the name moniac lists in `mn.functions`, with the
other spellings that mean the same function ([LANG-EXPR-7](#LANG-EXPR-7)). Every name may
also be written in any case. [Built-in functions](functions.md) defines each one.

| Name | Also written |
|---|---|
| `ABS`, `EXP`, `LN`, `LOG`, `LOG10`, `SQRT`, `SIN`, `COS`, `TAN`, `ARCSIN`, `ARCCOS`, `ARCTAN`, `TANH`, `SIGN` | |
| `MIN`, `MAX`, `POWER`, `MODULO`, `INTEGER`, `ROUND`, `QUANTUM`, `XIDZ`, `ZIDZ` | |
| `IF_THEN_ELSE` | `IF THEN ELSE` |
| `AND`, `OR`, `NOT` | |
| `STEP`, `PULSE`, `RAMP` | |
| `PULSE_TRAIN` | `PULSE TRAIN` |
| `SMOOTH`, `SMOOTHI`, `SMOOTH3`, `SMOOTH3I`, `SMOOTHN` | |
| `DELAY1`, `DELAY1I`, `DELAY3`, `DELAY3I`, `DELAYN` | |
| `DELAY_FIXED` | `DELAY FIXED` |
| `DELAY_CONVEYOR` | `DELAY CONVEYOR` |
| `QUEUE_FIFO` | `QUEUE FIFO` |
| `ACTIVE_INITIAL` | `ACTIVE INITIAL` |
| `TREND`, `FORECAST`, `INITIAL`, `NPV` | |
| `SAMPLE_IF_TRUE` | `SAMPLE IF TRUE` |
| `RANDOM_UNIFORM` | `RANDOM UNIFORM` |
| `RANDOM_NORMAL` | `RANDOM NORMAL` |
| `RANDOM_POISSON` | `RANDOM POISSON` |
| `RANDOM_EXPONENTIAL` | `RANDOM EXPONENTIAL` |
| `RANDOM_GAMMA` | `RANDOM GAMMA` |
| `RANDOM_BETA` | `RANDOM BETA` |
| `RANDOM_TRIANGULAR` | `RANDOM TRIANGULAR` |
| `RANDOM_BINOMIAL` | `RANDOM BINOMIAL` |
| `RANDOM_WEIBULL` | `RANDOM WEIBULL` |
| `PINK_NOISE` | `PINK NOISE` |
| `WITH_LOOKUP` | `WITH LOOKUP` |
| `LOOKUP_FORWARD` | `LOOKUP FORWARD` |
| `LOOKUP_BACKWARD` | `LOOKUP BACKWARD` |
| `LOOKUP_INVERT` | `LOOKUP INVERT` |
| `LOOKUP_AREA` | `LOOKUP AREA` |
| `GET_DATA_AT_TIME` | `GET DATA AT TIME` |
| `SUM`, `PROD`, `VMIN`, `VMAX`, `ELMCOUNT` | |
| `ALLOCATE_BY_PRIORITY` | `ALLOCATE BY PRIORITY` |
| `VECTOR_SELECT` | `VECTOR SELECT` |
| `VECTOR_SORT_ORDER` | `VECTOR SORT ORDER` |
| `VECTOR_RANK` | `VECTOR RANK` |
| `INTEG` | (only as a whole stock definition, [LANG-DEF-4](#LANG-DEF-4)) |

## Grammar

The grammar below is also published as the file [`sd-markdown.lark`](sd-markdown.lark),
in the notation of the [Lark](https://github.com/lark-parser/lark) parser, a form of EBNF
that the file's first lines explain. moniac's tests read every example with it.

**LANG-GRAM-1**{ #LANG-GRAM-1 } Model code conforms to SD-Markdown 0.2 when the grammar
accepts each of its logical lines from `line`, each line of its diagrams from `cld_line`,
and the code meets the rules of this page. Every SD-Markdown example in moniac's
documentation conforms: the fenced `sd`, `cld` and `markdown` blocks of the pages under
`docs/en` and `docs/ko` and of the READMEs, the text given to `mn.parse` and `mn.cld` in
their Python examples (except examples of errors, in `try` blocks), the `%%sd` cells
shown, and every model of the library and of `examples/`.

**LANG-GRAM-2**{ #LANG-GRAM-2 } moniac reads every conforming document.

````text
// SD-Markdown, language version 0.2: the grammar of model code and of causal loop
// diagram lines.
//
// Part of the moniac specification (https://voidmain443.github.io/moniac/spec/), under
// CC BY 4.0. The rules LANG-DOC-1 to LANG-DOC-6 say which parts of a document are model
// code, and LANG-LEX-1 to LANG-LEX-4 turn model code into logical lines: comments are
// removed and continued lines joined before this grammar reads a line. Rules of the
// specification that depend on meaning (which names exist, how many arguments a
// function takes) are not part of the grammar.
//
// The notation is Lark's (https://github.com/lark-parser/lark), a form of EBNF:
//
//   a b       a, then b                 a | b      a or b
//   a?        a, optional               [a]        a, optional
//   a*        zero or more a            a+         one or more a
//   "x"       the text x                /re/       a Python regular expression
//   ?rule     a rule that stands for its only part (no effect on what is accepted)
//   _name     a part left out of the parse tree (no effect on what is accepted)
//   r{x}      the template r with x filled in
//
// Rule names are lower case, token names upper case. Blanks (spaces and tabs) may
// separate any two tokens and are otherwise ignored. A logical line of model code is
// read from the start symbol `line`, a line of a causal loop diagram from `cld_line`.

line: directive
    | control_line
    | dimension
    | block_line
    | definition

// ---------------------------------------------------------------------------------
// Modules and macros (LANG-MOD-1 to LANG-MOD-7, LANG-MACRO-1 and LANG-MACRO-2)
// ---------------------------------------------------------------------------------

// The lines that open and close a block, and the lines that stand only inside one. The
// lines between "module NAME:" or "macro NAME(...):" and "end" are lines of this
// grammar themselves; which of them a block may hold is said by the rules.
?block_line: module_open
           | module_from
           | input
           | output
           | macro_open
           | result
           | END

module_open: MODULE BLOCK_NAME ":"
// A copy of a module of the document, or a model of the library, with arguments.
module_from: MODULE BLOCK_NAME FROM SOURCE ("(" [argument ("," argument)* ","?] ")")?
argument: member "=" expr
member: BLOCK_NAME ("." DEF_NAME)*
input: INPUT DEF_NAME subscripts? _rhs{expr}
output: OUTPUT BLOCK_NAME ("," BLOCK_NAME)* ","?
macro_open: MACRO BLOCK_NAME "(" [BLOCK_NAME ("," BLOCK_NAME)* ","?] ")" ":"
result: RETURN expr

// ---------------------------------------------------------------------------------
// Dimensions (LANG-DIM-1 to LANG-DIM-6)
// ---------------------------------------------------------------------------------

// A dimension and its elements. An element that is not a name is written in quotes.
dimension: DIM DEF_NAME ":" element ("," element)* ","?
element: NAME | STRING

// The subscripts of a variable: its dimensions or their elements. The bracket follows
// the name without a blank. In an expression a dimension may be marked with "!" for
// SUM, PROD, VMIN or VMAX to remove it (LANG-DIM-6).
subscripts: _SUB_OPEN element ("," element)* ","? "]"
marked_subscripts: _SUB_OPEN _marked ("," _marked)* ","? "]"
_marked: element | marked
marked: NAME "!"

// A list of numbers, one for each element (LANG-DIM-4). A ";" separates like a ",".
values: signed_number (_VALUE_SEP signed_number)+ _VALUE_SEP?

// ---------------------------------------------------------------------------------
// Definitions (LANG-DEF-1 to LANG-DEF-10)
// ---------------------------------------------------------------------------------

?definition: stock
           | flow
           | const
           | aux
           | lookup
           | data
           | plain

stock: STOCK _defined{_stock_body, _stock_values}
flow: FLOW DEF_NAME subscripts? ends? _rhs{expr}
    | DEF_NAME subscripts? ends _rhs{expr}
const: CONST _defined{expr, _const_values}
aux: AUX DEF_NAME subscripts? _rhs{expr}
lookup: LOOKUP DEF_NAME _rhs{points}
data: DATA DEF_NAME UNIT?
    | DATA DEF_NAME _rhs{signed_number}
plain: _defined{_plain_body, _stock_values}

// A name and what defines it. Only a name with subscripts takes a list of values.
_defined{body, listed}: DEF_NAME _rhs{body}
                      | DEF_NAME subscripts _rhs{listed}

_stock_body: integ | expr
_plain_body: integ | expr | points
_stock_values: integ | integ_values | expr | values
_const_values: expr | values

// The unit goes before the "=" or at the end of the line, not in both places; at the
// end it follows a blank.
_rhs{body}: UNIT? "=" body
          | "=" body UNIT_AFTER

// A flow's ends: the stock it drains, an arrow, the stock it fills. Either may be empty.
ends: ":" end? ARROW end?
?end: NAME | path

// A stock written in Vensim's style: INTEG(rate, initial value).
integ: INTEG "(" expr "," expr ")"
integ_values: INTEG "(" expr "," values ")"

// The points of a lookup, after an optional Vensim range [(x0,y0)-(x1,y1)].
points: (range ","?)? point ("," point)* ","?
point: "(" signed_number "," signed_number ")"
range: "[" point "-" point "]"

// ---------------------------------------------------------------------------------
// Expressions (LANG-EXPR-1 to LANG-EXPR-8), from the loosest binding to the tightest
// ---------------------------------------------------------------------------------

?expr: conditional

?conditional: or_test
            | or_test IF or_test ELSE conditional

?or_test: and_test (OR and_test)*
?and_test: not_test (AND not_test)*
?not_test: NOT not_test -> negation
         | comparison
?comparison: arith (COMPARE arith)*
?arith: term (ADD term)*
?term: factor (MUL factor)*
?factor: SIGN factor -> signed
       | power
?power: atom (POW factor)?

?atom: NUMBER
     | name
     | subscripted
     | call
     | with_lookup
     | "(" expr ")"

// A name with dots is the path of a member of a module (LANG-MOD-4).
name: NAME | path | RESERVED_PHRASE
path: PATH_PART ("." PATH_PART)+
subscripted: name marked_subscripts
call: (FUNCTION | path) "(" [expr ("," expr)* ","?] ")"

// WITH_LOOKUP(x, table) is the only place where a table of points may appear.
with_lookup: WITH_LOOKUP "(" expr "," table ")"
table: "(" _table_range? point "," ")"
     | "(" _table_range? point ("," _point_any)+ ","? ")"
     | "[" _table_range? _point_any ("," _point_any)* ","? "]"
_table_range: range ","?
_point_any: point | list_point
list_point: "[" signed_number "," signed_number "]"

signed_number: SIGN? NUMBER

// ---------------------------------------------------------------------------------
// Simulation settings (LANG-SET-1 to LANG-SET-4)
// ---------------------------------------------------------------------------------

directive: SIM_DIRECTIVE setting*
         | METHOD_DIRECTIVE METHOD
         | TITLE_DIRECTIVE TITLE_TEXT?
setting: TIME_KEY "=" signed_number
       | METHOD_KEY "=" METHOD
       | UNIT_KEY "=" SETTING_TEXT

control_line: CONTROL_NAME "=" _control_value UNIT?
_control_value: signed_number | DT_NAME

// ---------------------------------------------------------------------------------
// Causal loop diagrams (LANG-CLD-1 to LANG-CLD-3)
// ---------------------------------------------------------------------------------

cld_line: cld_name CLD_ARROW cld_name cld_mark? CLD_DELAY?
cld_name: CLD_WORD+
cld_mark: "(" CLD_TEXT? ")"
        | ":" CLD_TEXT
        | CLD_SIGN

// ---------------------------------------------------------------------------------
// Tokens
// ---------------------------------------------------------------------------------

// Element keywords, English and Korean (LANG-DEF-2). A keyword is followed by a blank.
STOCK: /(?:stock|저량)(?=[ \t])/
FLOW: /(?:flow|유량)(?=[ \t])/
AUX: /(?:aux|보조변수|보조)(?=[ \t])/
CONST: /(?:constant|const|상수)(?=[ \t])/
LOOKUP: /(?:lookup|table|표)(?=[ \t])/
DATA: /(?:data|자료)(?=[ \t])/
DIM: /(?:dim|차원)(?=[ \t])/

// The words of modules and macros, English and Korean. Each is followed by a blank and
// a name, so a variable may still be called "module" or "input".
MODULE: /(?:module|모듈)(?=[ \t]+[^\W\d])/
MACRO: /(?:macro|매크로)(?=[ \t]+[^\W\d])/
INPUT: /(?:input|입력)(?=[ \t]+[^\W\d])/
OUTPUT: /(?:output|출력)(?=[ \t]+[^\W\d])/
RETURN: /(?:return|반환)(?=[ \t]+\S)/
FROM: /from(?!\w)/
END: /(?:end|끝)(?!\w)/
// What "module NAME from" names: a module of the document or a model of the library,
// in quotes. It is a name and never a path of a file (LANG-MOD-6).
SOURCE: /"[^"]*"|'[^']*'/

// Names (LANG-LEX-5). A name is a Unicode identifier that is not a Python keyword.
// A defined name is also not reserved and does not start with two underscores.
NAME: /(?!(?:False|None|True|and|as|assert|async|await|break|class|continue|def|del|elif|else|except|finally|for|from|global|if|import|in|is|lambda|nonlocal|not|or|pass|raise|return|try|while|with|yield)(?!\w))[^\W\d]\w*/
// A part of a path: a name that does not start with two underscores (LANG-MOD-4).
PATH_PART: /(?!(?:False|None|True|and|as|assert|async|await|break|class|continue|def|del|elif|else|except|finally|for|from|global|if|import|in|is|lambda|nonlocal|not|or|pass|raise|return|try|while|with|yield)(?!\w))(?!__)[^\W\d]\w*/
DEF_NAME: /(?!(?:False|None|True|and|as|assert|async|await|break|class|continue|def|del|elif|else|except|finally|for|from|global|if|import|in|is|lambda|nonlocal|not|or|pass|raise|return|try|while|with|yield)(?!\w))(?!(?i:time|dt|time_step|initial_time|final_time|saveper)(?!\w))(?!(?:PI|INF)(?!\w))(?!__)[^\W\d]\w*/
// The name of a module, a port, a macro or a parameter: a defined name without two
// underscores in a row, which join the parts of a path in the model's code.
BLOCK_NAME: /(?!(?:False|None|True|and|as|assert|async|await|break|class|continue|def|del|elif|else|except|finally|for|from|global|if|import|in|is|lambda|nonlocal|not|or|pass|raise|return|try|while|with|yield)(?!\w))(?!(?i:time|dt|time_step|initial_time|final_time|saveper)(?!\w))(?!(?:PI|INF)(?!\w))(?!\w*__)[^\W\d]\w*/

// Reserved names written as two words, as Vensim writes them (LANG-EXPR-6).
RESERVED_PHRASE: /(?i:TIME[ \t]+STEP|INITIAL[ \t]+TIME|FINAL[ \t]+TIME)(?!\w)/

// A function: a name, or a Vensim function name written with blanks (LANG-EXPR-7).
FUNCTION: NAME
        | /(?i:IF[ \t]+THEN[ \t]+ELSE|DELAY[ \t]+FIXED|RANDOM[ \t]+NORMAL|RANDOM[ \t]+UNIFORM|PULSE[ \t]+TRAIN|SAMPLE[ \t]+IF[ \t]+TRUE|PINK[ \t]+NOISE|DELAY[ \t]+CONVEYOR|QUEUE[ \t]+FIFO|ACTIVE[ \t]+INITIAL|LOOKUP[ \t]+FORWARD|LOOKUP[ \t]+BACKWARD|LOOKUP[ \t]+INVERT|LOOKUP[ \t]+AREA|ALLOCATE[ \t]+BY[ \t]+PRIORITY|RANDOM[ \t]+POISSON|RANDOM[ \t]+EXPONENTIAL|RANDOM[ \t]+GAMMA|RANDOM[ \t]+BETA|RANDOM[ \t]+TRIANGULAR|RANDOM[ \t]+BINOMIAL|RANDOM[ \t]+WEIBULL|VECTOR[ \t]+SELECT|VECTOR[ \t]+SORT[ \t]+ORDER|VECTOR[ \t]+RANK|GET[ \t]+DATA[ \t]+AT[ \t]+TIME)(?!\w)/
WITH_LOOKUP: /(?i:WITH(?:[ \t]+|_)LOOKUP)(?!\w)/
INTEG: /(?i:INTEG)(?!\w)/

// Numbers (LANG-LEX-6): decimal, with an optional fraction and exponent; an
// underscore may separate two digits.
NUMBER: /(?:[0-9](?:_?[0-9])*(?:\.(?:[0-9](?:_?[0-9])*)?)?|\.[0-9](?:_?[0-9])*)(?:[eE][+-]?[0-9](?:_?[0-9])*)?(?!\w)/

// Operators (LANG-EXPR-2 to LANG-EXPR-5), with the typographic and Vensim spellings.
OR: /or(?!\w)/ | /:OR:/i
AND: /and(?!\w)/ | /:AND:/i
NOT: /not(?!\w)/ | /:NOT:/i
IF: /if(?!\w)/
ELSE: /else(?!\w)/
COMPARE: "==" | "!=" | "<>" | "<=" | ">=" | "<" | ">" | "=" | "≤" | "≥" | "≠"
ADD: "+" | "-" | "−"
SIGN: "+" | "-" | "−"
MUL: "*" | "/" | "//" | "%" | "×" | "÷" | "·"
POW: "**" | "^"
ARROW: "->" | "→"

// Subscripts (LANG-DIM-2): the bracket directly after a name, and an element in quotes.
// An element is words with one blank between them, without a comma, a square bracket,
// a quote, a backslash, one of ! # ; : = or a control character. LANG-DIM-1 also keeps
// out every character that is not a letter, a mark, a number, punctuation or a symbol.
_SUB_OPEN: /(?<=\w)\[/
STRING: /"[^\s,\[\]!"'#;:=\\\x00-\x1f\x7f-\x9f]+(?: [^\s,\[\]!"'#;:=\\\x00-\x1f\x7f-\x9f]+)*"|'[^\s,\[\]!"'#;:=\\\x00-\x1f\x7f-\x9f]+(?: [^\s,\[\]!"'#;:=\\\x00-\x1f\x7f-\x9f]+)*'/
_VALUE_SEP: "," | ";"

// A unit in square brackets; its text has its own grammar (UNIT-1).
UNIT: /\[[^\[\]]*\]/
UNIT_AFTER: /(?<=[ \t])\[[^\[\]]*\]/

// Settings
SIM_DIRECTIVE: /@(?i:sim|time|settings)(?!\w)/
METHOD_DIRECTIVE: /@(?i:method)(?!\w)/
TITLE_DIRECTIVE: /@(?i:title)(?!\w)/
TITLE_TEXT: /\S.*/
TIME_KEY: /(?i:start|stop|dt|saveper)(?!\w)/
METHOD_KEY: /(?i:method|integration)(?!\w)/
UNIT_KEY: /(?i:unit|time_unit|units)(?!\w)/
METHOD: /(?i:euler|rk2|rk4|rk45|rk23|dop853|radau|bdf|lsoda)(?!\w)/
SETTING_TEXT: /"[^"]*"|'[^']*'|[^\s"']\S*/
CONTROL_NAME: /(?i:INITIAL[ _]TIME|FINAL[ _]TIME|TIME[ _]STEP|SAVEPER)(?!\w)/
DT_NAME: /(?i:TIME[ _]STEP|DT)(?!\w)/

// Causal loop diagrams
CLD_ARROW: /-+>|→|⟶/
CLD_WORD: /(?:(?!-+>)[^\s()#:→⟶|>+\-−±?])(?:(?!-+>)[^\s()#:→⟶|>])*/
CLD_TEXT: /[^)]+/
CLD_SIGN: /[+\-−±?]/
CLD_DELAY: /\|\||(?i:delay)(?!\w)|지연/

%ignore /[ \t]+/
````

moniac's parser accepts exactly the lines that this grammar accepts.

## Limits of version 0.2

**LANG-LIMIT-1**{ #LANG-LIMIT-1 } SD-Markdown 0.2 writes the link between a flow and a
stock as an end of the flow (`flow out: a ->`), whichever side named it in the model. A
flow that a stock lists among its `inflows` or `outflows` is written with that stock at
its end, and the model that reads back has the same wiring and the same results.

The language has no form for some parts of a model that the [model IR](ir.md) and the
Python API can hold. The IR's JSON form keeps all of them.

- What changes the numbers of the model is never left out. `to_markdown()`, `to_text()`
  and `save()` to a `.md` file raise `ModelError`, which names the element and says how
  to save the model, for a flow that two stocks name on the same side, for a lookup that
  extends its end segments (`extrapolate`), and for a variable defined for an element
  that more than one dimension holds.
- A dimension whose line does not read back is refused in the same way, with an error
  that names the dimension and the element. A parenthesis in the name of an element must
  close within that name: after `dim r = north, sou(th` the next line would belong to the
  dimension ([LANG-LEX-2](#LANG-LEX-2)). A Vensim or XMILE file can hold such an element.
- A unit that does not read back as the same unit ([UNIT-4](units.md#UNIT-4)) is refused
  in the same way. Inside the brackets of a unit the language has no form for `[`, `]`
  and `#`, and the parentheses of a unit must close. A line break or a run of blanks in a
  unit is written as one blank, which is the same unit.
- A method or a time unit that would read back as something else is refused, with an error
  that names the setting: the text `euler stop=7` would set the stop time on the line of
  `@sim`.
- What is only shown is left out: an element's display label (the front matter's `labels`
  give labels by language instead) and an element's documentation in more than one
  language, of which one is written.
- The values of a data variable over time are left out. The model that reads back has the
  data variable without its values, which is an error when the model runs.

SD-Markdown 0.2 has no subranges of a dimension and no mappings between dimensions: two
dimensions with the same elements are different dimensions, and an element that belongs
to both cannot select one of them by its name alone.
