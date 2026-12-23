# Import a Vensim, Stella or XMILE model

Most models in textbooks and papers were built in Vensim or Stella. moniac reads Vensim's
`.mdl` files and XMILE files (`.xmile`, and Stella's `.stmx` and `.itmx`), so that such a
model can be studied, tested and extended in Python. Once imported, the model lives on as
an SD-Markdown file, and moniac's own specification, not the behaviour of the other tool,
defines what it means.

Vensim files go one way: moniac does not write `.mdl` files. XMILE, the exchange format
that Stella and other tools read, goes both ways: [`m.to_xmile`](#to-xmile) writes it, and
through it [`m.to_pysd`](#pysd) gives a model to PySD.

## Read the file

To follow along, save this small Vensim model as `population.mdl`. It has one stock, two
rates, a quoted name, a table function and the control section:

```python
from pathlib import Path

Path("population.mdl").write_text(r"""{UTF-8}
Population= INTEG (births-deaths, 1000)
	~	people
	~	The stock.	|
births= Population*"birth rate"*effect of crowding(Population/1000)
	~	people/Year
	~		|
deaths= Population/average lifetime
	~	people/Year
	~		|
"birth rate"= 0.03
	~	1/Year
	~		|
average lifetime= 50
	~	Year
	~		|
effect of crowding([(0,0)-(4,2)],(0,1),(1,1),(4,0.5))
	~	Dmnl
	~		|
INITIAL TIME = 0
	~	Year
	~		|
FINAL TIME = 50
	~	Year
	~		|
TIME STEP = 0.25
	~	Year
	~		|
SAVEPER = TIME STEP
	~	Year
	~		|
\\\---/// Sketch information - do not modify anything except names
V300  Do not put anything below this section - it will be ignored
""", encoding="utf-8")
```

`mn.load` reads it like any model file, and `mn.read_vensim` does the same with a name for
the model:

```python
import moniac as mn

m = mn.load("population.mdl")
m = mn.read_vensim("population.mdl", name="population")
m.stocks, m.flows                # (['Population'], ['births', 'deaths'])
df = m.run()
```

`mn.read_vensim(text=...)` reads the text of a model instead of a file. A string of several
lines in the place of the path is read as text too. A string of one line is always a path,
whatever files exist, so text that someone else wrote cannot name a file to read. Files may
be in UTF-8 or in CP949, the encoding that Korean Windows uses.

## What is read and what is not

| Read | Not read |
|---|---|
| Stocks (`INTEG`), constants and auxiliaries; [macros](#macros) with the calls of them | Macros with subscripts, and calls of a macro in the initial value of a stock |
| Table functions, on their own or as `WITH LOOKUP`, with or without a range | Table functions with subscripts |
| [Subscripts](#subscripts): ranges, subscripted constants and equations, `SUM`, `PROD`, `VMIN`, `VMAX`, `ELMCOUNT` | Subscripts that a model of moniac cannot hold; the report lists them |
| The functions in the [function table](../python.md#equations-are-expressions), with their Vensim names | Data equations (`:=`, `GET XLS DATA` and the other `GET` functions) |
| Names with spaces or quotes, and Korean names | Functions moniac does not have, such as `ALLOCATE AVAILABLE` or `VECTOR REORDER`, and [functions that mean something else in Vensim](#vensim-functions) |
| Units, and comments as descriptions | The sketch: positions, views and colours |
| `INITIAL TIME`, `FINAL TIME`, `TIME STEP`, `SAVEPER`, as numbers or as constants of the model | Time settings that an equation computes; the integration method and other settings chosen in Vensim's dialogs |

Names become identifiers: spaces turn into underscores and quotes go away, so
`"birth rate"` becomes `birth_rate` and `effect of crowding` becomes `effect_of_crowding`.
The range in front of a table's points, `[(0,0)-(4,2)]`, and the range after a unit are
dropped. The model runs with Euler, Vensim's default.

A name in quotes is that name only where an equation writes it in quotes: with a variable
`"x-y"` in the file, `x-y` in an equation is still `x` minus `y`. A name with a character
that Vensim does not read as part of a name has to stand in quotes where it is defined;
without them the import stops with a `ParseError` that shows the name. A table function
never gets the name of a function: a table `"ABS+"` becomes `ABS_`, with an entry in the
report, and `ABS(x)` stays the function. Another variable may have the name of a function,
and a call of that name is still the function.

A character that an identifier cannot hold becomes an underscore, a character that only
looks like a letter or a digit as well (the Tamil number `௰`). An equation that is no
equation, such as `y = 1 +`, stops the import with a `ParseError` that names its line.

A comment `{…}` may stand anywhere and hold other comments. One that nothing closes is a
`ParseError` with its line in an equation, and ends with its field in a unit or a
description (the entry `comment_open`). One that opens there and closes behind the end of
the equation hides equations, and is the entry `comment_long`. A time setting may stand in
quotes, `"FINAL TIME" = 4`. Defined twice with two values it is the entry `control_twice`,
and the last one counts. A text without an equation is an empty model, with a run from 0
to 100 by steps of 1.

`DELAY N` and `SMOOTH N` are read as `DELAYN` and `SMOOTHN`. `GAME(x)` is read as `x`,
because moniac has no gaming mode.

Comparisons in a row, such as `a > b > c` or `a = b > c`, need parentheses. Vensim's
[documentation of its operators](https://www.vensim.com/documentation/operators.html)
gives the comparisons one level and does not say how a row of them is grouped, and in
moniac the same text is a chain, `a > b and b > c`. The reader therefore makes no choice:
the import stops with a `ParseError` that names the line and the variable. Write
`(a > b) > c`, or `a > b :AND: b > c`.

### Functions with Vensim's names { #vensim-functions }

moniac has functions with Vensim's names, and the reader takes a call as moniac's function
only where the two mean the same:

- `VECTOR SORT ORDER`, `VECTOR RANK` and `ALLOCATE BY PRIORITY` work along the last
  subscript of their first argument, as in Vensim. That argument is a variable, and its
  last subscript a whole range that the left side has too.
- `VECTOR SELECT` is read where its action is a number written in the call. Vensim's
  actions 0 to 4 multiply every selected value by its selection, so
  `VECTOR SELECT(s[r!], x[r!], m, 0, 0)` becomes `VECTOR_SELECT(s[r!], s[r!] * x[r!], m, 0)`.
  Its actions 6 to 10 are the same five without the weights: moniac's 0 to 4. A variable
  with action 5, with an action that is computed, or with an error action other than 0 is
  left out.
- `DELAY CONVEYOR` and `QUEUE FIFO` are left out. Vensim's functions of these names belong
  to its conveyor and queue variables and take other arguments than
  [moniac's functions](../spec/differences.md).
- The random functions hold a draw inside its bounds by clipping it, where Vensim draws
  from the distribution cut off at the bounds.

A call with another number of arguments than Vensim's function takes is left out as well.
Each of these is an entry in the import report. A variable of the file that has the name
of one of these functions changes nothing of this: only a table function of the file is
called in place of a function, and a table never gets a function's name.

Data equations and time settings that are not constants stop the import with a
`ParseError` that names the line, and so does a function that gets a text in quotes. An
unknown function passes the import, also with a name of several words
(`ALLOCATE AVAILABLE`), and stops the first run with an error that names the function and
the variable. The name of a function has at most six words; more words in front of a
parenthesis are an equation without its operators, a `ParseError`. For a model that needs
these features, PySD, a separate package, runs the full Vensim language. Modules are
planned.

## Macros { #macros }

A block `:MACRO: NAME(in1, in2 : out1)` … `:END OF MACRO:` becomes a
[macro](../python.md#modules-and-macros) of the model, wherever the block stands in the
file, and every call of it gets its own copy of the macro's stocks, as in Vensim:

```python
macros = mn.read_vensim(text="""
:MACRO: ADJUST(goal, tau : gap)
ADJUST = INTEG(gap / tau, 0) ~~|
gap = goal - ADJUST + shift$ ~~|
:END OF MACRO:
shift = 2 ~~|
level = ADJUST(10, 4 : distance) ~~|
INITIAL TIME = 0 ~~|
FINAL TIME = 8 ~~|
TIME STEP = 1 ~~|
SAVEPER = TIME STEP ~~|
""")
list(macros.macros)                          # ['ADJUST', 'ADJUST_gap']
str(macros["level"].equation)                # 'ADJUST(10, 4, shift)'
str(macros["distance"].equation)             # 'ADJUST_gap(10, 4, shift)'
```

| In the Vensim file | In the model |
|---|---|
| The equation of the variable with the macro's name | The element `result` of the macro, which is the value of a call |
| Outputs after the colon, `ADJUST(goal, tau : gap)` | A macro of moniac returns one value, so there is one macro more for each output (`ADJUST_gap`), and the variable that the call names is a variable with a call of that macro |
| `Time$`, `TIME STEP$`, `INITIAL TIME$`, `FINAL TIME$`, `SAVEPER$` | The time and its settings. Inside a macro, moniac reads them without the `$` too |
| Another name with `$`, a variable of the model | One more parameter of the macro, which every call fills with that variable |
| A table function defined in the macro | A table function of the model, handed to the macro in the same way |

A name followed by a parenthesis means the macro of the file, also where a function or a
variable has the same name; the macro then gets another name in the model
(`SMOOTH` becomes `SMOOTH_`), and the report says so. `GAME(x)` is `x`, except in a file
that has a macro or a table function named `GAME`.

Two things that a macro can call may have one name. A call then means one of them by this
table, or it is an error or an entry in the report; it never changes its meaning without
a word. Vensim's names ignore case, blanks and underscores, so `my tab` and `MY_TAB` are
one name.

| One name for | A call `name(…)` in the macro |
|---|---|
| A macro of the file and a function | The macro |
| A macro of the file and a variable or an output of the macro | The macro. Without a parenthesis the name is the variable |
| A macro of the file and an input of the macro | A `ParseError` with the line of the header. An input that the macro does not call may have the name of a macro |
| A macro of the file and a table function, of the macro or of the model | A `ParseError`, whether something calls it or not |
| A function and a table function of the macro | The table function |
| A function and a variable or an output of the macro | The function. Without a parenthesis the name is the variable |
| A function and an input of the macro | The macro is left out, with the entry `macro_parameter_function` |
| Two of the inputs, outputs, table functions and variables of the macro | A `ParseError`: the name is defined twice |
| A name in the macro and a variable or a table function of the model | What the macro has. The one of the model is `name$` |

An output that a call names becomes a variable of the model, so it cannot be `Time` or a
setting of the time (`INITIAL TIME`, `FINAL TIME`, `TIME STEP`, `SAVEPER`), and it takes
no `:EXCEPT:`. Both are a `ParseError`.

What moniac's macros cannot hold is left out with an entry in the report, together with
every macro and variable that calls it:

| Entry | What the file has |
|---|---|
| `macro_subscript` | A macro with subscripts, with a function over subscripts such as `SUM`, or with the name of a subscript range or of an element of the model. A call with subscripted arguments, `y[region] = ADJUST(x[region], 4 : gap[region])`, is read |
| `macro_outside` | `name$` for a variable with subscripts, for a subscript range or for an element |
| `macro_initial` | A call of a macro in the initial value of a stock |
| `macro_sum` | A call of a macro with a marked subscript, `SUM(ADJUST(x[region!], 4))` |
| `macro_random`, `macro_random_argument` | A random function in a macro with outputs, or in an argument of one. Each output is computed in a copy, which would draw other numbers |
| `macro_parameter_function` | An input of the macro with the name of a function that the macro calls |
| `macro_order` | `SMOOTH N` or `DELAY N` in a macro with an order that a variable of the macro gives. A number or an input of the macro is read |
| `macro_left_out`, `macro_call` | The macro that holds, or the macro or variable that calls, what was left out |

A macro that is defined twice or inside another, a block without an end, a name in it that
means nothing there, a macro that calls itself, and a call with another number of inputs or
outputs are a `ParseError` with the line.

## Text that is not Vensim { #not-vensim }

moniac's own equations take some text that Vensim does not, and a file that holds it is a
`ParseError` with the line and with what Vensim writes instead: `#` outside quotes, a
comma in front of `)`, `1_000`, `**` (`^` in Vensim), `//`, `%`, `==` (`=`), `!=` (`<>`),
and the words `if`, `else`, `and`, `or` and `not` where they name no variable of the file
(`IF THEN ELSE`, `:AND:`, `:OR:`, `:NOT:`). The character U+0000 is an error wherever it
stands in the file.

## Subscripts become dimensions { #subscripts }

A subscript range of a Vensim file becomes a [dimension](../language.md#dimensions) of the
model, and a variable with subscripts one variable with `dims`:

```python
regions = mn.read_vensim(text="""
region: north, south ~~|
age: (age1-age3) ~~|
grown: age2, age3 ~~|
population[region, age] = INTEG(growth[region, age], 100) ~ people ~ |
growth[region, age1] = 3 ~ people/Year ~ |
growth[region, grown] = population[region, grown] * rate[grown] ~ people/Year ~ |
rate[age] = 0, 0.01, -0.02 ~ 1/Year ~ |
total = SUM(population[region!, age!]) ~ people ~ |
INITIAL TIME = 0 ~ Year ~ |
FINAL TIME = 10 ~ Year ~ |
TIME STEP = 1 ~ Year ~ |
SAVEPER = TIME STEP ~ Year ~ |
""")
regions.dims["age"].elements             # ('age1', 'age2', 'age3')
regions["population"].dims               # ('region', 'age')
regions.run()["population[north,age3]"].iloc[-1]    # 81.7...
```

| In the Vensim file | In the model |
|---|---|
| `region: north, south`, a numbered range `(age1-age3)`, a range inside a range | A dimension, when a variable has the range as a subscript. Its name becomes an identifier; the names of its elements stay as they are, and `(a01-a03)` keeps its zeros: `a01`, `a02`, `a03` |
| `rate[age] = 0, 0.01, -0.02`, with `;` between the rows of a table | A constant with one value for each element |
| An equation whose subscripts are the ranges of its variables, `births[region] = population[region] * rate` | One equation for all elements, without the subscripts |
| An equation for one element or for a subrange, `growth[region, grown] = …` | A part of the variable for each element that the equation stands for |
| `x[region!]` in `SUM`, `PROD`, `VMIN` and `VMAX`; `ELMCOUNT(region)` | The same in moniac. Over a subrange the function is written out: `SUM(x[grown!])` becomes `x[age2] + x[age3]` |
| A marked subscript beside the same range on the left side, `x[r] = v[r] * SUM(w[r!])` | The marked one belongs to its function and runs over the whole range, whichever element the equation is for |
| A mapping by position, `from: f1, f2 -> to` or `a <-> b` | In each part, the element at the same place |
| `:EXCEPT:` | The parts that are left. An exception has one subscript for each subscript of the left side, each inside that subscript; any other is a `ParseError` |
| A range or an element as a number, `IF THEN ELSE(region = south, 1, 0)` | The number of the element: its place in the largest range that holds it |
| A stock defined part by part | A stock and a flow named `<stock>_net_flow` for its rates |

A model of moniac has every variable defined for all elements of its dimensions, and picks
an element by its name. What does not fit is left out with an entry in the report, and
with `strict=True` it stops the import:

| Entry | What the file has |
|---|---|
| `subscript_cover` | A variable that is defined for a part of a range only |
| `subscript_twice` | One range twice on a variable, `matrix[dim, dim]` |
| `subscript_shared` | An element picked by a name that two dimensions of the variable share |
| `subscript_use` | A subscript that names no dimension of the equation's left side, or a variable that was left out |
| `subscript_value` | A range used as a number where no element stands for it |
| `element_reserved` | An element with a name that has a meaning of its own, such as `Time`, `FINAL TIME` or `PI`. In an equation the name keeps that meaning; as a subscript, `x[Time]`, it is the element |
| `subscript_lookup` | A table function with subscripts |
| `mapping` | A mapping that lists its elements, `from: f1, f2 -> (to: t2, t1)` |

The name of an element has to be a name that moniac's language accepts: words with one
blank between them, without a comma, a square bracket, a quote, a backslash or one of
`! # ; : =`. A file with another name, or with a line break or a tab inside a name of a
range, ends in a `ParseError` that shows the name; the reader never puts another name in
its place. A subscript in an equation is an element or a range of the file, read as it is
written, quotes included; any other text between the brackets is a `ParseError`.

Sizes have [limits](#limits).

moniac orders variables, not their elements. A variable whose elements depend on each
other (`x[south] = 2 * x[north]`) is read, and the run reports a loop without a stock;
give the part a variable of its own.

## The import report { #report }

Both readers record what they left out or changed, in `m.meta["import"]`. Each entry has
an action, the place in the file (a line of a `.mdl` file, a path in an XMILE document),
the name it concerns and a message in English and Korean:

```python
for entry in m.meta["import"]["entries"]:
    print(entry["action"], entry["where"], entry["message"]["en"])
# ignored line 32 the diagram of the file is not read; moniac draws its own
# changed line 11 'birth rate' is called birth_rate in moniac
# changed line 14 'average lifetime' is called average_lifetime in moniac
# changed line 17 'effect of crowding' is called effect_of_crowding in moniac
```

| Action | Meaning |
|---|---|
| `skipped` | A part of the model was left out, or a behaviour of the file is not reproduced. The results may differ from the other tool's |
| `changed` | The reader wrote something another way with the same meaning: a new name, `MAX(…, 0)` for a one-way flow, the limit of a non-negative stock in its outflows |
| `ignored` | Something that does not affect the results was not kept: the diagram, a range of values |

`strict=True` turns the `skipped` entries into a `ParseError`, so a model that loads with
it has all of its equations. The error shows the first three entries and the number of
the others:

```python
m = mn.read_vensim("population.mdl", strict=True)
```

An entry holds a name as the file has it up to 400 characters, the most that a message
shows of a name; a longer name is shortened there and in the XML path of its place, so
that a file cannot make the report hold one long name many times. The report is saved
with the model in the JSON form (`m.save("population.json")`), not in
SD-Markdown.

## Stella and XMILE { #xmile }

Stella saves models as XMILE, and Vensim, Simlin, Insight Maker and other tools export it.
Save this model as `teacup.xmile`:

```python
Path("teacup.xmile").write_text("""<?xml version="1.0" encoding="utf-8"?>
<xmile version="1.0" xmlns="http://docs.oasis-open.org/xmile/ns/XMILE/v1.0">
  <header><name>Teacup</name><vendor>example</vendor><product version="1.0">by hand</product></header>
  <sim_specs method="Euler" time_units="Minute">
    <start>0</start><stop>30</stop><dt reciprocal="true">8</dt>
  </sim_specs>
  <model>
    <variables>
      <stock name="Teacup Temperature">
        <eqn>180</eqn>
        <outflow>Heat_Loss_to_Room</outflow>
        <units>Degrees</units>
      </stock>
      <flow name="Heat Loss to Room">
        <eqn>(Teacup_Temperature - Room_Temperature) / Characteristic_Time</eqn>
        <non_negative/>
        <units>Degrees/Minute</units>
      </flow>
      <aux name="Room Temperature"><eqn>70</eqn><units>Degrees</units></aux>
      <aux name="Characteristic Time"><eqn>10</eqn><units>Minute</units></aux>
    </variables>
  </model>
</xmile>
""", encoding="utf-8")

tea = mn.load("teacup.xmile")                      # or mn.read_xmile("teacup.xmile")
tea.stocks, tea.flows, tea.dt, tea.method          # (['Teacup_Temperature'], ['Heat_Loss_to_Room'], 0.125, 'euler')
tea.run()["Teacup_Temperature"].iloc[-1]           # 75.37...
```

`mn.read_xmile` takes a path or the text of a document, a `name` and `strict`. The model
is named after the file; the name in the header becomes its title. A string with a tag
(`<`) is the text of a document and any other string is a path, whatever files exist;
`mn.read_xmile(text=...)` always reads text. A document with a document type
(`<!DOCTYPE`) or an entity declaration is refused: a model needs neither.

A file is read in UTF-8, UTF-16 or UTF-32, with or without a byte-order mark. moniac
decodes the bytes itself, and an encoding named in the first line has to be the one that
the file is in: a declaration whose `encoding` cannot be read, or that names another
encoding or byte order than the bytes have, is a `ParseError`. A file in another encoding, such as EUC-KR or Shift JIS, ends in a
`ParseError`: save it as UTF-8. A number is written with the digits 0 to 9, as XMILE
writes numbers; `1_0` and digits of other scripts are not numbers.

| Read | Skipped, with an entry in the report |
|---|---|
| Stocks with their inflows and outflows, flows, auxiliaries | Graphical functions with dimensions, and subscripts that are expressions (`x[i + 1]`) |
| [Arrays](#xmile-arrays): `<dimensions>`, arrayed variables, `<element>`, subscripts and the array functions | A variable with a dimension that the file does not define, or with several `<eqn>`; the second `<eqn>` of a variable without dimensions (the entry `twice`) |
| Graphical functions (`<gf>`), on their own or inside a variable, with `<xpts>` or `<xscale>`; the types `continuous` and, on their own, `extrapolate` | Graphical functions of the type `discrete` |
| One-way flows (`<non_negative/>`), as `MAX(equation, 0)`, and [non-negative stocks](#xmile-non-negative), whose outflows are limited | An inflow that can be negative into a non-negative stock, which XMILE does not limit: through it the stock can go below zero. A non-negative stock with an outflow of other dimensions, none of whose outflows is limited. A `<non_negative>` with another text than `true` or `false` |
| Units, documentation, the simulation settings and the method. The root model's own `<sim_specs>` replace those of the file, setting by setting | The data section (`<data>`): moniac reads no other file for a model |
| [Modules](#xmile-modules): `<module>`, `<connect>`, the named `<model>` of the same file, `access="input"` and `"output"`, qualified names (`.x`, `m.x`) | A module of another file (`resource=`) or whose model the file lacks; the own `<sim_specs>` of a module's model (the module is read and runs with the settings of the whole model); a connection to a graphical function, to a stock with flows or between other dimensions; a second model without a name. A named model of no module is ignored |
| [Macros](#xmile-macros): `<macro>` with `<parm>`, `<eqn>`, `<doc>`, and stocks, flows and auxiliaries in `<variables>` | Option filters (`filter=`), a macro in a namespace or with its own `<sim_specs>`, a name with several definitions, a macro that calls itself, graphical functions, arrays and modules in a macro, and a call that needs the default value of a parameter |
| XMILE's equation syntax: `IF … THEN … ELSE`, `=`, `<>`, `^`, `MOD`, `AND`, `OR`, `NOT`, quoted names, comments in braces | The `<multiplier>` of a flow: the flow is read, with the same amount on both sides. Conveyors, queues and variables without an equation |

A comparison of a comparison is grouped as the standard says (section 3.3.1): operators
of one level join to the left, and `=` and `<>` are a level below `<`, `<=`, `>` and `>=`.
`a > b > c` is read as `(a > b) > c`, which compares the 0 or 1 of the first comparison
with `c`, and `a = b < c` as `a = (b < c)`. In moniac the same text would be a chain, so
the reader writes the parentheses and the report has a `changed` entry for the variable.

A variable with a graphical function of its own, called by another equation as `g(x)`,
gets a lookup of its points, named `g_table`, which the calls name. The report has a
`changed` entry for it. The variable itself is read as before.

A function that moniac does not have (`LOGNORMAL`, `PREVIOUS`, `SELF`, or a
vendor's own) is an error that names the function and the variable. A name that no variable of the file has is an error that shows the name as the
equation writes it. A graphical function with the name of a function gets another name,
`ABS_` for `ABS`, with an entry in the report: `ABS(x)` is the function and `"ABS"(x)`,
in quotes, the graphical function. The diagram (`<views>`) is ignored.

XMILE's functions map to moniac's:

| XMILE | moniac |
|---|---|
| `SMTH1(x, t)`, `SMTH1(x, t, initial)`, `SMTH3`, `SMTHN(x, t, n)` | `SMOOTH(x, t)`, `SMOOTHI(x, t, initial)`, `SMOOTH3`, `SMOOTHN(x, t, x, n)` |
| `DELAY1`, `DELAY3`, `DELAYN(x, t, n)`, with or without an initial value | `DELAY1`, `DELAY1I`, `DELAY3`, `DELAY3I`, `DELAYN(x, t, x, n)` |
| `DELAY(x, t)`, `DELAY(x, t, initial)` | `DELAY_FIXED(x, t, INITIAL(x))`, `DELAY_FIXED(x, t, initial)` |
| `FORCST(x, t, horizon)`, `TREND(x, t)`, `INIT(x)` | `FORECAST(x, t, horizon)`, `TREND(x, t, 0)`, `INITIAL(x)` |
| `PULSE(volume, time)`, `PULSE(volume, time, interval)` | `volume / dt * PULSE(time, dt)`, `volume / dt * PULSE_TRAIN(time, dt, interval, INF)`: XMILE's pulse delivers a volume within one step |
| `RANDOM(low, high)`, `NORMAL(mean, sd)` | `RANDOM_UNIFORM(low, high)`, `RANDOM_NORMAL(-INF, INF, mean, sd)` |
| `EXPRND(mean)`, `POISSON(mean)` | `RANDOM_EXPONENTIAL(-INF, INF, 0, mean)`, `RANDOM_POISSON(-INF, INF, mean, 0, 1)` |
| `INT(x)`, `a MOD b`, `SAFEDIV(a, b)` | `x // 1` (the next integer below), `MODULO(a, b)`, `ZIDZ(a, b)` |
| `TIME`, `DT`, `STARTTIME`, `STOPTIME`, `PI` | `time`, `dt`, `initial_time`, `final_time`, `PI` |

`STEP`, `RAMP`, `MIN`, `MAX`, `ABS`, `EXP`, `LN`, `LOG10`, `SQRT` and the trigonometric
functions keep their names. Files that Vensim exported to XMILE often repeat the time
settings as variables (`TIME STEP`, `FINAL TIME`); the reader drops them and reads those
names as the settings. A variable of such a name with another value than the setting's,
`SAVEPER = FINAL_TIME`, is dropped as well, with the `skipped` entry `control_value`.

### Non-negative stocks { #xmile-non-negative }

A stock marked `<non_negative/>`, or made non-negative by the `<behavior>` of its model or
of the file (section 2.6), stays at zero or above as XMILE defines it (sections 4.2 and
4.8.4): in the order in which the stock lists them, each outflow takes at most what the
stock holds for one time step, less what the outflows before it take. The reader writes
this limit into the equations of the outflows, `MIN(equation, stock / DT - earlier
outflows)`, with a `changed` entry for each, so that the model shows what it computes,
and `m.to_xmile()` writes the limit as it is, without `<non_negative/>`. A
`<non_negative>false</non_negative>` turns the default of `<behavior>` off for one stock or
flow. Another text than `true` or `false`, such as `0` or `no`, counts as the mark, with
the `skipped` entry `non_negative_text`: the file may mean the opposite.

- Inflows are not counted: what flows in during the same step does not raise the limit
  (Stella counts it). An inflow that can be negative is not limited at all, so the stock
  can go below zero through it; the entry is `skipped`, and `strict=True` refuses the
  file. The reader judges by the equation as the file writes it: every inflow counts as
  one that can be negative unless it goes one way only or is a number of zero or more,
  so `2 + TIME` and the name of a constant count.
- In a stock that starts below zero, the limit as XMILE writes it makes each outflow in
  both directions negative: it flows back in until the stock is at zero. A non-negative
  stock that such a flow fills goes down, and gets the same `skipped` entry. The reader
  takes every initial value for one that can be below zero unless it is a number of zero
  or more. An outflow that goes one way only stays at zero.
- An outflow that is non-negative itself is written `MAX(MIN(equation, limit), 0)`.
- A flow out of two non-negative stocks is limited by both. A flow between two of them is
  limited by the one that it drains.
- A stock with dimensions limits each element of its outflows. If one of its outflows
  has other dimensions than the stock, none of them is limited, with a `skipped` entry.
- An outflow that the stock names and the file lacks is not counted among the earlier
  outflows.
- Euler, RK2 and RK4 apply the limit at every stage, with the same `DT`. The methods that
  take steps of their own (`rk45`, `rk23`, `dop853`, `radau`, `bdf`, `lsoda`) refuse to
  run a model whose equations hold `DT`, and their error names the way out. A file that
  names one of them gets the `changed` entry `non_negative_method`, and
  `m.run(method="rk4")` runs it.
- Where no flow can lower the stock, the mark changes nothing, and the report says so.

PySD keeps such a stock at zero and leaves its flows as they are, so its results differ
from moniac's where an outflow is limited; the [conformance page](../conformance.md) shows
two such models.

### Modules { #xmile-modules }

A `<module>` names a `<model>` of the same file, which becomes a
[module of moniac](../language.md#modules-and-macros) in the place of the `<module>`
(sections 3.7.4 and 4.7). Its variables get the path of the module: `hares.births`. A
`<connect to="area" from=".area"/>` gives an input of the module the value of a variable
of the model that holds the module (`area`), of the root (`.area`) or of another module
(`lynxes.lynxes`), and the input becomes an auxiliary with that name as its equation. A
flow that a connection gives its value stays a flow; one that goes one way only stays at
zero or above, `MAX(area, 0)`, with the entry `non_negative_flow`.

An auxiliary with `access="input"` or a connection is an input of the module, and a
variable with `access="output"` an output; a flow with a connection is no input. An
equation reads a variable of another model by a qualified name, `.x` for the root and
`m.x` for the model `m`. An equation of nothing but comments, as Stella writes for an
input that waits for a connection, is no equation.

In a file with modules no name gets two underscores in a row, since moniac writes the path
of a module with them: `a__b` would be the element `b` of the module `a`. A named model
that no module uses is not read, with an `ignored` entry. A file has one root model: of
several models without a name the first is read, and each other one is left out with the
`skipped` entry `model_unnamed`.

| Entry | What the file has |
|---|---|
| `module_resource` | A module of another file, `resource="other.stmx"`, which moniac never opens. Copy the `<model>` of that file into this one, with the name of the module, and read the file again |
| `module_missing` | A module whose model the file lacks |
| `module_sim_specs` | A model of a module with simulation settings of its own. moniac runs every module with the settings of the whole model |
| `connect_missing`, `connect_kind` | A connection with an end that the file lacks, or to a graphical function, to a stock with flows or between variables of other dimensions. The input keeps its own equation |
| `input_stock` (`changed`) | A stock that stands for an input and takes the value of a connection: it is read as an auxiliary |
| `module_reference` | A qualified name that names no variable of the file, or one of a module that was left out |

A model that two modules use, a module inside its own model and a second connection of one
input are a `ParseError` that names the place. Modules nest at most 20 deep, as in moniac.

### Macros { #xmile-macros }

A `<macro>` becomes a [macro of moniac](../language.md#modules-and-macros) (sections 3.6.1
and 4.8): its `<parm>`s are the parameters, its `<eqn>` the result, its `<doc>` the
description, and the stocks, flows and auxiliaries of its `<variables>` its elements,
which every call copies. A call in an equation means the macro before a function of the
same name.

The names in a macro are its own: it reads its parameters and its variables
only, and any other name in it is an error. No macro gets the name of a function or of a
variable of the root, and no parameter or variable of a macro the name of a function, a
dimension or a macro: the reader renames them, with an entry for each. A non-negative
stock in a macro limits its outflows as in a model. The macros have the
[limits](#limits) of Vensim's.

What a macro of moniac cannot hold leaves the macro out, with an entry, and every variable
and macro that calls it, with the entry `macro_call`:

| Entry | What the file has |
|---|---|
| `macro_filter` | An option filter, `filter="stock"`, which would change every stock or flow of the model |
| `macro_namespace` | A macro in a namespace of its own |
| `macro_sim_specs` | A macro with simulation settings of its own |
| `macro_overload` | A name with several definitions. XMILE allows one for each number of parameters; every definition is left out |
| `macro_recursive` | A macro that calls itself, directly or through other macros |
| `macro_graphical`, `macro_subscript`, `element` | A graphical function, an array or a module in a macro |
| `macro_default` | A call that leaves out a parameter with a default value. A macro of moniac has no default values: a call that gives every parameter is read, and the macro has the `ignored` entry `macro_default_value` |
| `macro_initial` | A call of a macro in the initial value of a stock, where moniac allows none. A constant that calls a macro becomes an auxiliary |

A call with another number of arguments, and a call that could mean a graphical function
of the same name, are a `ParseError`.

### Arrays { #xmile-arrays }

`<dimensions>` at the top of the document gives the dimensions: `<dim name="region">` with
an `<elem name="…"/>` for each element, or `<dim name="age" size="3"/>` for the elements
`1`, `2` and `3`. A stock, a flow or an auxiliary with `<dimensions>` becomes a variable
with `dims`. It has one `<eqn>` for all its elements, or an
`<element subscript="north, 2">` with an equation for each of them; auxiliaries with a
number for every element become a constant.

Subscripts in an equation stand in the order of the variable's dimensions. The name of a
dimension keeps the dimension, the name of an element picks it, and `*` or a name with `!`
marks the dimension for a function over the array:

| XMILE | moniac |
|---|---|
| `SUM(x[*])`, `SUM(x)`, `PROD(x[*])` | `SUM(x[region!])`, `PROD(x[region!])` |
| `MIN(x[*])`, `MAX(x[*])` with one argument | `VMIN(x[region!])`, `VMAX(x[region!])` |
| `MEAN(x[*])`, `SIZE(x[*])` | `SUM(x[region!]) / ELMCOUNT(region)`, `ELMCOUNT(region)` |

`MEAN` and `SIZE` count the elements of the dimensions that they remove themselves: with
2 elements in `x` and 3 in `y`, `MEAN(x[*] * SUM(y[*]))` divides by 2. An equation that
has a marked dimension of the function and the same dimension of the left side,
`SUM(x[*] * y[region])`, is left out: moniac has one name for both.

The names of elements are those of the [Vensim reader](#subscripts), and the
[limits](#limits) are the same. An element that two dimensions of one variable share cannot
be picked by its name, and the variable is left out with the entry `subscript_shared`.

moniac writes a part for a whole dimension with the attributes `moniac:part` and
`moniac:eqn` ([below](#to-xmile)). The reader uses them only where each element's own
`<eqn>` is that part for the element. Otherwise it reads every element with its own
equation, as other tools do, and the report has the entry `moniac_part`.

The [checklist](#checklist) below applies to an XMILE model too. Compare with a run that
Stella exported as a CSV file.

## Limits { #limits }

Whatever a file holds, reading it ends in a model that computes what the file says or in
a `ParseError` that names what is wrong. Both readers count with the same numbers, and a
file that asks for more than one of them is refused before anything of that size is built:

| Limit | What is counted |
|---|---|
| 100,000 | The elements of one dimension |
| 200,000 | The elements of all dimensions of one file together |
| 20,000 | The parts of one variable of a Vensim file, over all its definitions: its equations for single elements, and each term of a function that the reader writes out over a subrange |
| 100,000 | The numbers in the lists of one variable of a Vensim file, and the `<element>`s of one variable of an XMILE file |
| 1,000,000 | The elements of one variable over all its dimensions |
| 16 | The dimensions of one variable, and the subscripts that an equation writes on one variable |
| 50,000 | What the reader of Vensim writes out for single elements, over the whole file: the names, numbers, signs and calls of the equations and terms in the row above, one more for each of these, three more for each hidden stock of a function such as `SMOOTH` (one) or `DELAY3` (three) and for each call of a macro, and what the macro holds |
| 2,000,000 | The numbers that the lists of a Vensim file give its variables, over the whole file |
| 5,000,000 | The characters that the reader writes beyond what the file holds, over the whole file. Of a name, the characters after its first 32 count, each time that the reader writes the name for one more element, a second time (the last row) or for a macro; a name of up to 32 characters costs nothing here. For macros the reader also counts the arguments of a call once more for each output, and, for each output of a macro, the units and descriptions in the macro and the digits of a number after the first 32. The description of the variable with the macro's name counts twice, since it is the macro's as well: with 99 outputs it may have 25,000 characters. Shorten the name, the unit or the description, or give the macro fewer outputs |
| 11 | The digits of a number in a numbered range, `(a1-a99999999999)` |
| 100 | Ranges inside one another. A range inside itself is an error as well |
| 1000 | The macros of a file. In a Vensim file every output after a colon counts as one more macro |
| 100 | The parameters of a macro: the `<parm>`s of an XMILE macro, and the inputs and outputs in the header of a Vensim macro together with the parameters that the reader adds |
| 20 | Macros that call one another, one inside the other |
| 300,000 | The variables, names, numbers and operators that the reader of Vensim writes for macros beyond those of the file: in the macros that it makes for outputs, in the arguments of a call once more for each output, and the variables of the model that it adds to calls. An XMILE macro has one result, so the reader of XMILE writes no such copies |
| 80 and 250 | The levels that one equation is nested (calls, `IF` inside `IF`, operators inside operators, signs in front of a value; parentheses that change nothing do not count), and the terms that it joins in a row, `a + b + c + …`. The levels and the terms on the way from the whole equation to any one name or number are together no more than 250, where a level inside a function counts as two terms and one inside a function over a dimension (`SUM`, `VECTOR SELECT`) as five. Split a longer equation into several variables |
| 20,000 | The terms that the reader writes a second time, over the whole file, for a function that moniac writes with an argument twice: `DELAY`, `DELAYN` and `SMTHN` of XMILE without an initial value (`DELAY(x, t)` is `DELAY_FIXED(x, t, INITIAL(x))`), and `VECTOR SELECT` of Vensim that weights its values. An argument of up to seven terms is not counted. Give a long argument a variable of its own |

With the numbers of the last but one row, a file that a reader accepts also compiles and
runs when the program that calls moniac is itself 150 calls deep, in every supported
version of Python. From a caller that is deeper still, reading, writing or running such
a model ends in an error of moniac's that says so, and never in Python's
`RecursionError`.

`m.to_xmile()` has a limit of its own. XMILE has no function for `INTEGER`, `XIDZ`,
`ZIDZ`, `PULSE(start, width)` or a chain of comparisons (`a < b < c`) that names the
argument once, so each is written with an argument twice or three times. A document
repeats at most 1,000,000 characters in this way; above that `to_xmile()` raises a
`ModelError`. Give the repeated argument a variable of its own, or save the model as JSON.

The macros themselves have the limits of the model on what their calls copy
([SEM-MACRO-3](../spec/semantics.md#SEM-MACRO-3)), and a Vensim file that passes one is a
`ParseError` when it is read. The smooths and delays of a model add at most 20,000 hidden
elements ([FN-STATE-2](../spec/functions.md#FN-STATE-2)). A `DELAY3` adds seven for each
part, so a file with 2900 such parts is read, and its first run stops with a `ModelError`
that names the variable and the function.

A small file can reach these limits, and reading it is then the smaller part of the work.
Measured on an Apple laptop, with a file of 2 to 50 KB at one limit each:

| At the limit | Reading | First run |
|---|---|---|
| 50,000 written out: 8000 parts with a range as a number | 0.2 s | 1.5 s and 340 MB |
| 50,000 written out: 16,000 parts of a stock | 0.4 s | 2.2 s and 600 MB |
| 20,000 hidden elements (FN-STATE-2): 2800 parts with a `DELAY3` each | 0.1 s | 1.3 s and 530 MB |
| 50,000 written out: 2300 parts with a long equation | 0.5 s | 2.8 s and 360 MB |
| 20,000 terms of one sum over a subrange | 0.4 s | 2.6 s and 240 MB |
| 1,000,000 numbers in lists | 0.8 s | 0.3 s and 310 MB |
| 300,000 names, numbers and operators that calls copy (SEM-MACRO-3), in 58,000 small equations | 0.01 s | 1.8 s and 500 MB |
| The same in 620 long equations | 0.04 s | 5.0 s and 280 MB |
| 100,000 variables that calls copy (SEM-MACRO-3) | 0.03 s | 2.4 s and 910 MB |
| 300,000 in the macros for outputs | 0.6 s and 1 MB | nothing more; the model is 12 MB of JSON |
| 300,000 in repeated arguments | 2.9 s and 20 MB | 4.9 s and 300 MB |
| 300,000 in arguments added to calls | 0.3 s and 3 MB | 2.5 s and 190 MB |
| 1000 macros with 99 added parameters each | 0.7 s and 50 MB | nothing more |
| 5,000,000 characters of descriptions | 0.06 s and 1 MB | nothing more; the model is 5 MB of SD-Markdown and 6 MB of JSON |

A document in SD-Markdown can ask for as much: 1.1 KB of `module NAME from "ID"` lines, one
copy inside another, make some 80,000 elements within
[LANG-MOD-8](../spec/language.md#LANG-MOD-8). It takes 1.1 s and 110 MB to read, and 3 to 4 s
and up to 860 MB at its first run.

Most of the memory of a first run belongs to Python's compiler and is free again after it.
A server that runs models of strangers should give each run a process with a limit of its
own on memory.

The model itself has four more limits, whatever it was read from. Its variables with
dimensions hold at most 2,000,000 values in all, one for each element of each variable
([SEM-DIM-8](../spec/semantics.md#SEM-DIM-8)): a file whose variables are each under the
limit above can still pass this one, and the error then comes when the model is first
run. A variable has at most 16 dimensions, and an expression brings at most 16 together
([SEM-DIM-9](../spec/semantics.md#SEM-DIM-9)). An equation computes at most 10,000,000
numbers at a time
([SEM-DIM-7](../spec/semantics.md#SEM-DIM-7)), and a run saves at most 100,000,000 values
([SEM-RUN-5](../spec/semantics.md#SEM-RUN-5)); for a run above that, raise `saveper`.

A time setting that a run cannot count with, such as `SAVEPER = INF`, is an error of the run
that names the setting
([SEM-TIME-7](../spec/semantics.md#SEM-TIME-7)). `TIME STEP = 0` is read as it is written,
and the run reports it.

## Write XMILE { #to-xmile }

`m.to_xmile` writes a model as XMILE 1.0, for Stella and other tools:

```python
m.to_xmile("population.xmile")          # writes the file and returns the text
print(m.to_xmile()[:38])                # <?xml version="1.0" encoding="utf-8"?>

back = mn.read_xmile("population.xmile", strict=True)
(back.run() - df).abs().max().max()     # 0.0
```

The same model always gives the same text, so the file can be kept under version control.
A document that `to_xmile()` writes reads back with the same results, or `to_xmile()`
raises a `ModelError` that says what to change. A model with dimensions comes back with the
same variables, equations and values. XMILE holds less than a moniac model, and this is what happens to the rest:

| In the model | In the XMILE file |
|---|---|
| Functions XMILE lacks, such as `TANH`, `QUANTUM`, `PULSE_TRAIN`, `NPV`, `SAMPLE_IF_TRUE`, or `RANDOM_NORMAL` with bounds | Written in moniac's own namespace, as `moniac.TANH(x)`. The header declares `<options namespace="std, moniac"/>`. moniac reads them back; another tool reports an unknown function |
| `PULSE`, `XIDZ`, `ZIDZ`, `LOG(x, base)`, `INTEGER` | Written out with `IF … THEN … ELSE` and standard functions, so that every tool computes the same. Some of them hold an argument twice; a document repeats at most 1,000,000 characters ([Limits](#limits)) |
| A chain of comparisons, `a < b < c` | `(a < b) AND (b < c)`: XMILE reads `a < b < c` as `(a < b) < c` |
| A model that does not compile: a name that nothing defines, a function with the wrong number of arguments | The error of the compiler, before anything is written |
| A table inside an equation (`WITH_LOOKUP`) | A graphical function; one inside a longer equation gets a name of its own, `<variable>_table` |
| A stock written with `INTEG(rate, initial)` | A stock and a flow named `<stock>_net_flow` |
| A constant that an expression computes | An auxiliary with the attribute `moniac:kind="const"`, which other tools ignore |
| A data variable with values | An auxiliary: a number, or a graphical function of time. A data variable that gets its values at run time is an error |
| The save interval | The attribute `moniac:saveper` of `<sim_specs>` |
| Labels, references, thought experiments, the layout of the diagram | Not written. XMILE has no place for them, and the file has no `<views>`: the other tool draws its own diagram |
| Python functions (`mn.vectorize`) | An error: only the SD-Markdown language is written |
| [Dimensions](../language.md#dimensions) | `<dimensions>` and arrayed variables. A variable with dimensions is written with its subscripts, `population[region]`, and a marked subscript as `*`: `SUM(population[*])`. `VMIN` and `VMAX` are `MIN` and `MAX` with one argument |
| Values and equations for the parts of a variable | An `<element>` for each element. A part for a whole dimension is written out for every element; the first carries the part as moniac holds it (`moniac:part`, `moniac:eqn`), which other tools ignore |
| A character that no XML document may hold, such as a control character other than a tab or a line break | An error that names the character. JSON (`m.save("model.json")`) holds every character |
| `ELMCOUNT` | `moniac.ELMCOUNT(region)` |
| Two names that differ only in case, or in blanks and underscores (`a_b` and `a__b`) | An error: XMILE does not tell them apart |
| A variable with a name that XMILE has itself, `pi`, `dt`, `starttime`, `time_` | Written, unless an equation uses that name of XMILE too: a reader would take one for the other, so this is an error that says to rename the variable. A name of a time setting, `time__step`, is always an error. The root, the model of each module and each macro are checked apart, each with the names and the equations written in it; a name of the root is checked with every equation |
| A macro with the name of a function or a word of XMILE, `MIN_`, `ABS_`, `THEN`, `MOD` | An error that says to rename the macro: a reader calls the macro of a document before a function of its name, and `MIN_` and `MIN` are one name in XMILE |
| `MIN` and `MAX` of more than two values, two signs in a row, `not` beside an operator | `MIN(a, MIN(b, c))`, `-(-a)`, `(NOT (a > b)) * c`: every reader of XMILE groups these alike |
| `SUM(x[r!] * SUM(m[r, k!]))`, where the inner function uses the dimension that the outer one removes | An error: XMILE cannot say which function it belongs to. Give the inner one a variable of its own |
| An equation that is nested deeper in XMILE than the [readers](#limits) take | An error. Give a part of it a variable of its own |
| [Modules](../language.md#modules-and-macros) | A `<model>` for each module, with a name that no other model of the file has, and a `<module>` of that name where the module's first element stands. `moniac:name` keeps the name of the module where its model needs another, and `moniac:inputs` and `moniac:outputs` the order of its ports. Inputs and outputs carry `access`; an input whose equation is one variable of another model gets a `<connect>`, any other input keeps its equation, also one that is the time or `PI`. A variable of another model is written with a qualified name, `.x` or `m.x` |
| A flow between a stock of one module and another module | An error: a stock of XMILE has flows of its own model only |
| [Macros](../language.md#modules-and-macros) | A `<macro>` with its `<parm>`s, the result as `<eqn>`, and its stocks, flows and auxiliaries in `<variables>`. A macro with a table of its own (`WITH_LOOKUP`), or that calls a parameter as a lookup, `f(x)`, is an error: a macro of XMILE holds no graphical function that moniac reads back. A parameter that the macro hands on to a function, `LOOKUP_INVERT(f, x)`, is written |

## Give the model to PySD { #pysd }

[PySD](https://pysd.readthedocs.io/) runs Vensim and XMILE models in Python. `m.to_pysd()`
writes the model as XMILE and has PySD read it, which gives a second implementation to
compare results with, for the models that PySD's reader of XMILE can run. It needs the extra `interop`:

```bash
pip install "moniac[interop]"
```

```python
theirs = m.to_pysd().run()
ours = m.run(method="euler")            # PySD integrates with Euler's method
(theirs[ours.columns] - ours).abs().max().max()    # 0.0
```

PySD's reader of XMILE runs a part of XMILE's functions. It has none of the functions in
moniac's namespace, and PySD 3.15 lacks these functions of XMILE as well: `LOG10`, `MOD`
(`MODULO` and `%`), `RANDOM` (`RANDOM_UNIFORM`), `NORMAL` (`RANDOM_NORMAL`), `EXPRND`
(`RANDOM_EXPONENTIAL`) and `POISSON` (`RANDOM_POISSON`), and the name `INF`. A model that
uses one of them raises a `ModelError` that names them, before PySD is called; so does one
with a `VMIN` or `VMAX` that leaves a dimension, `VMAX(m[r, k!])`, of which PySD makes one
number. PySD calls
the time step `time_step`, the first time `initial_time` and the last `final_time` where
XMILE has `DT`, `STARTTIME` and `STOPTIME`, so `m.to_pysd()` writes PySD's names, and pi
as a number.

What both can run has the same numbers, with two exceptions that lie in Python's
arithmetic. PySD stops with a `ZeroDivisionError` or an `OverflowError` where moniac
computes an infinity (`1 / x` and `x ** -1` at `x = 0`), and a negative number to a power
that is no whole number is a complex number in PySD and no number (NaN) in moniac.
To get there, `m.to_pysd()` writes some equations in another form than `m.to_xmile()`: a
comparison that stands as a number is `IF … THEN 1 ELSE 0`, a `VMIN` or `VMAX` inside an
equation is a variable of its own (`<variable>_vmax`), and a lookup with the name of a
function of PySD, such as `ramp` or `int`, is called `<name>_table`. PySD's result may
therefore have more columns than moniac's. A variable that PySD would take for a setting of
the time (`time__step`) is a `ModelError`.

A model with dimensions goes to PySD as well, with the same names for its columns
(`population[north]`). PySD writes the names of dimensions and elements into the Python
program that it generates, and the name of a dimension without escaping it. moniac
therefore gives PySD only names of ASCII letters, digits and underscores that do not begin
with a digit; for a model with another name, such as the element `0-14`, `m.to_pysd()`
raises a `ModelError` that lists the names. PySD 3.15 reads an underscore in the name of a
dimension as a blank and then does not find the dimension, so the name of a dimension has
letters and digits only (`AgeGroup`, not `age_group`). Whatever error PySD raises while it reads the document,
for instance because a variable is named `component`, as a part of PySD's own program,
`m.to_pysd()` raises a `ModelError` with its kind and its first line; PySD's error is the
cause (`__cause__`). PySD reads the equation of an arrayed stock
from the stock itself, so the initial values of such a stock go to PySD in a variable
named `<stock>_initial`.

An equation that is too deep or too long for a model in JSON
([IR-DOC-5](../spec/ir.md#IR-DOC-5)), more than 100 levels or 250 terms, is a `ModelError`
before PySD gets the document.

PySD gets no model with modules or macros. Its reader of XMILE (3.15) puts every
`<model>` of a file into one, ignores `<module>` and `<connect>` and reads no `<macro>`:
an input of a module keeps its own equation, so PySD runs another model without saying
so, and a qualified name (`a.x`) or a call of a macro is an error of PySD.
`m.to_pysd()` raises a `ModelError` that names the modules and macros; run such a model
with moniac, or write it with `m.to_xmile()` for another tool.

How long PySD takes to read a document is PySD's matter. With PySD 3.15 the time more than
doubles with each `SMOOTH`, `SMOOTH3`, `DELAY1` or `DELAY3` that stands inside another one:
twelve levels took 5.5 s and 0.4 GB, and fifteen took more than 2 GB. moniac runs such an
equation at once. With a variable for each level, PySD reads 60 levels in 0.1 s.

PySD translates the document into a Python program. A model is text that people share,
so moniac gives PySD the variables, the equations and the units only, and leaves out the
descriptions, the labels and the title: text that people wrote stays out of the program.
`m.to_xmile()` still writes them.

## Check the imported model { #checklist }

An import that runs is not yet a checked model. Go through these steps before you use the
results.

**1. Time settings.** Compare them with Vensim's control panel. A `.mdl` file does not
hold the method: set it if the Vensim model used another one (`m.method = "rk4"`, or
`m.run(method="rk4")`). An XMILE file names its method, and moniac uses it.

```python
m.start, m.stop, m.dt, m.saveper, m.time_unit, m.method   # (0.0, 50.0, 0.25, 0.25, 'Year', 'euler')
```

**2. Units.** `m.check()` returns a list of problems; `[]` means the units are consistent.
Vensim unit names such as `Year` and `Dmnl` stay as they were written.

```python
m.check()                        # []
```

**3. Stocks and flows.** moniac turns the rates in `INTEG(births - deaths, ...)` into
flows when the first argument is a sum or difference of named variables and each of those
variables feeds at most one stock in each direction. A stock whose `INTEG` holds a longer
expression keeps it as an equation: it still runs, but diagrams show the stock without flow
pipes. Give such a rate a name of its own, in Vensim before the import or with `m.flow` in
moniac, if you want to see it as a flow.

A stock of an XMILE file names its flows (`<inflow>`, `<outflow>`), and the model keeps
them so. Saved as SD-Markdown, each is written as an end of its flow, `flow out: a -> b`,
and the model reads back with the same wiring. Three things have no form in SD-Markdown
and would change the numbers: a flow that two stocks name on the same side, a graphical
function of the type `extrapolate`, and a variable defined for an element that two ranges
hold (a variable given for a subrange, `z[sub] = …`). For a model with one of them
`m.to_markdown()` and `m.save("model.md")` raise a `ModelError` that names the element.
Save such a model as JSON, `m.save("model.json")`, which keeps everything.

**4. Feedback loops.** Compare the loops with the ones the model is known for:

```python
m.loops()[["type", "path"]]      # R1 through births, B1 through deaths
```

**5. Numbers.** Export a run from Vensim as a tab-separated file with time running down,
and compare it with moniac's run of the same model. With the same method and `dt` the two
should agree to rounding:

```python
import re

import pandas as pd


def compare_with_vensim(model, path):
    """Fit statistics of a moniac run against a Vensim export (tab-separated, time down)."""
    vensim = pd.read_csv(path, sep="\t", index_col=0)
    vensim.columns = [re.sub(r"\W+", "_", c.strip().strip('"')).strip("_") for c in vensim.columns]
    return mn.fit_table(model.run(), vensim)[["n", "rmse", "mape"]]
```

`compare_with_vensim(m, "population.tab")` gives one row per variable found in both. Random
functions are the exception: moniac and Vensim draw different numbers, so compare their
averages over many runs instead of single runs.

**6. A model file.** Save the model as SD-Markdown. From here on the `.md` file is the
model:

```python
m.save("population.md")
```

A model that SD-Markdown cannot hold is not saved: `save()` raises a `ModelError` that
names the element and says what to do. One case is a unit that would not read back as
the same unit, such as `#/year` or `1/(year`: inside the brackets of a unit the language
cannot write `[`, `]` or `#`, and the parentheses of a unit must close. Change the unit,
or save the model as JSON (`m.save("population.json")`), which keeps it; `m.to_xmile()`
keeps it as well.

Read it back and check that it gives the same run:

```python
again = mn.load("population.md")
(again.run() - df).abs().max().max()    # 0.0
```

Then fill in what Vensim did not have: a `title` and a `description`, `labels` in English
and Korean, `references`, and thought experiments (see the
[SD-Markdown reference](../language.md#front-matter)). Vensim's diagram layout is not
imported; arrange the variables in the [studio](studio.md) and save the layout next to the
model file.
