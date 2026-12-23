# Units

A unit is text in square brackets after a definition ([LANG-DEF-10](language.md#LANG-DEF-10)).
moniac reads it as a product of base units with powers, infers the unit of every equation
and reports where they disagree. Units never change a result and never stop a run: the
unit check reports, and the modeller decides.

## Unit text

**UNIT-1**{ #UNIT-1 } Unit text is a product and quotient of factors: `people/year`,
`USD/(person*year)`, `units/week^2`, `1/year`. A factor is a word, a number or a unit in
parentheses, optionally raised to a power with `^` or `**` and a number in decimal, which
may have a minus sign (`week^2`, `year^-1`, `hour^0.5`). `*`, `·` and `×` multiply, `/`
divides, and two factors next to each other multiply (`person year`). A number on its own
is dimensionless, so `1/year` is the inverse of a year.

**UNIT-2**{ #UNIT-2 } These words are dimensionless: `1`, `dmnl`, `dimensionless`,
`unitless`, `%`, `percent`, `fraction`, `ratio`, `무차원` and `비율`. These words name the
same base unit:

| Base unit | Words |
|---|---|
| `year` | `year`, `yr`, `y`, `annum`, `년`, `연` |
| `quarter` | `quarter`, `qtr`, `분기` |
| `month` | `month`, `mo`, `mon`, `개월`, `월`, `달` |
| `week` | `week`, `wk`, `주` |
| `day` | `day`, `일` |
| `hour` | `hour`, `hr`, `h`, `시간` |
| `minute` | `minute`, `min`, `분` |
| `second` | `second`, `sec`, `초` |
| `period` | `period`, `기` |
| `person` | `person`, `people`, `capita`, `명`, `인` |
| `USD` | `USD`, `usd`, `$`, `dollar`, `달러` |
| `KRW` | `KRW`, `krw`, `won`, `원` |

Words are compared in lower case. A word of more than three ASCII letters that ends in a
single `s` names the same unit as the word without it (`years`, `dollars`, `units`; not
`class`). Any other word is a base unit of its own.

**UNIT-3**{ #UNIT-3 } Unit text that cannot be read by [UNIT-1](#UNIT-1) is a base unit of
its own, named by the whole text. So is a unit with a power that is no finite number
(`m^` and 309 digits), and one with parentheses more than 100 deep.

**UNIT-4**{ #UNIT-4 } Two units are equal when they have the same base units with the same
powers, however they are written: `people/year`, `person/yr` and `명/년` are one unit.

## Unit inference

**UNIT-5**{ #UNIT-5 } moniac infers the unit of every equation from the units of what it
uses. A number takes whatever unit its place requires. A name has its element's declared
unit; `time`, `dt` and the other reserved times have the model's time unit, `PI` is
dimensionless, and `INF`, like a number, takes whatever unit its place requires. Then:

| Expression | Unit |
|---|---|
| `a + b`, `a - b`, `a % b`, `MIN`, `MAX`, `MODULO`, `QUANTUM`, both branches of a conditional | the unit of the operands, which must agree |
| a comparison | dimensionless; its operands must agree |
| `and`, `or`, `not`, `AND`, `OR`, `NOT`, `SIGN`, `PULSE`, `PULSE_TRAIN` | dimensionless |
| `a * b`, `a / b`, `a // b` | the product or quotient |
| `a ** n`, `POWER(a, n)` with a number `n` | the unit raised to `n` |
| `a ** b`, `POWER(a, b)` with any other `b` | dimensionless when `a` is, otherwise unknown |
| `SQRT(a)` | the unit raised to 1/2 |
| `ABS`, `INTEGER`, `ROUND`, `INITIAL` | the unit of the argument |
| `EXP`, `LN`, `LOG`, `LOG10`, `SIN`, `COS`, `TAN`, `ARCSIN`, `ARCCOS`, `ARCTAN`, `TANH` | dimensionless; the argument must be dimensionless |
| `XIDZ(a, b, x)` | the unit of `a / b`, which must agree with `x` |
| `ZIDZ(a, b)` | the unit of `a / b` |
| `STEP(h, t0)` | the unit of `h`; `t0` is a time |
| `RAMP(slope, ...)` | the unit of `slope` times the time unit |
| `SMOOTH...`, `DELAY...` | the unit of the input, which must agree with the initial value; the delay time is a time |
| `DELAY_FIXED(x, τ, init)` | the unit of `x`, which must agree with `init`; `τ` is a time |
| `DELAY_CONVEYOR(x, τ, init[, capacity])` | the unit of `x`, which must agree with `init`; `τ` is a time; the capacity is not checked |
| `QUEUE_FIFO(x, rate[, init])` | the unit of `x`, which must agree with `rate`; `init` is not checked |
| `ACTIVE_INITIAL(active, initial)` | the unit of the arguments, which must agree |
| `TREND(x, τ, g0)` | 1 per time unit; `τ` is a time |
| `FORECAST(x, τ, h)` | the unit of `x`; `τ` is a time |
| `NPV(stream, r, init, factor)` | the unit of `stream` times the time unit, which must agree with `init` |
| `RANDOM_UNIFORM`, `RANDOM_NORMAL`, `PINK_NOISE` | the unit of the bounds or the mean, which must agree |
| the other `RANDOM_` functions | the unit of the bounds `lo` and `hi`, which must agree; the other arguments are not checked |
| `SAMPLE_IF_TRUE(c, x, init)` | the unit of `x`, which must agree with `init` |
| a lookup call, `LOOKUP_FORWARD`, `LOOKUP_BACKWARD` | the lookup's declared unit |
| `LOOKUP_INVERT`, `LOOKUP_AREA` | unknown |
| `GET_DATA_AT_TIME(data, t)` | the unit of the data variable; `t` is a time |
| `VECTOR_SELECT(selection, x, missing, action)` | the unit of `x`, which must agree with `missing` |
| `VECTOR_SORT_ORDER`, `VECTOR_RANK` | dimensionless |
| `ALLOCATE_BY_PRIORITY(request, priority, width, supply)` | the unit of `request`, which must agree with `supply` |
| a call of a Python function | unknown |

An operand without a unit (an element whose unit is not declared) makes the result
unknown, and an unknown unit agrees with every unit.

## The unit check

**UNIT-6**{ #UNIT-6 } `m.check()` reports these issues, each with the element it concerns:

| Code | Level | When |
|---|---|---|
| `unit_mismatch` | warning | The inferred unit of an element differs from its declared unit; for an `INTEG` stock, also when its rate's unit is not the stock's unit per time unit |
| `unit_add` | warning | Units that must agree do not ([UNIT-5](#UNIT-5)) |
| `unit_flow` | warning | A flow's declared unit is not the unit of a stock it fills or drains per time unit |
| `unit_dimensionless` | warning | A function that needs a dimensionless argument gets one with a unit |
| `unit_expect` | warning | An argument that is a time does not have the time unit |
| `unit_missing` | info | A stock, flow, auxiliary or constant has no unit |
| `flow_unconnected` | info | A flow fills and drains no stock |

Checks that need the time unit are made only when the model has one. A model without
issues gives an empty list.

**UNIT-7**{ #UNIT-7 } Units do not change any value, and a model with unit issues runs
like one without.

**UNIT-8**{ #UNIT-8 } A variable with dimensions has one unit for all its elements, and a
subscript does not change it. `SUM`, `VMIN` and `VMAX` have the unit of their argument,
and `ELMCOUNT` is dimensionless; the unit of `PROD` is known only when its argument is
dimensionless. Every part of a variable defined part by part is checked against the
variable's unit.

