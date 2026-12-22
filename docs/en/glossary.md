# Glossary

moniac fixes one English and one Korean term for every concept it teaches and defines each
in both languages. Messages, charts, these pages and the practice notebooks use the terms
below. In a notebook, `mn.glossary("stock")` shows one term in both languages and
`mn.glossary()` lists them all as a table.

The sections follow the chapters of Kwak and Yoo's textbook, as the
[practice guides](guides.md) do. Each term names the guide where it first appears and the
synonyms that moniac avoids. The page is generated from `src/moniac/glossary.yaml` by
`scripts/gen_glossary_docs.py`.

## System dynamics and models { #models }

Textbook chapters 1–3.

### System dynamics { #system_dynamics }

Korean: **시스템 다이내믹스** · First used in: [practice guide 1](guides.md)

A method that describes a system by its stocks, flows, feedback loops and delays, and explains its behaviour over time from that structure. Jay W. Forrester developed it at MIT in the 1950s.

Related: [structure](#structure), [feedback](#feedback), [stock](#stock), [flow](#flow), [systems thinking](#systems_thinking)

### Systems thinking { #systems_thinking }

Korean: **시스템 사고**

Seeing a problem as a whole of interacting parts joined by feedback loops, instead of as a one-way chain of causes and effects. Causal loop diagrams are its usual tool.

Related: [system dynamics](#system_dynamics), [causal loop diagram](#causal_loop_diagram), [mental model](#mental_model)

### Model { #model }

Korean: **모형** · First used in: [practice guide 1](guides.md)

A simplified representation of a system, built to answer a question. In moniac a model is a set of variables and their equations, written in Python or as an SD-Markdown document.

Related: [modelling](#modelling), [mental model](#mental_model), [model boundary](#model_boundary), [variable](#variable)

### Modelling { #modelling }

Korean: **모델링** · First used in: [practice guide 1](guides.md)

The work of building, testing and using a model: setting the question and the boundary, mapping the structure, writing the equations and checking the behaviour against data and theory.

Related: [model](#model), [model boundary](#model_boundary), [validation](#validation)

### Mental model { #mental_model }

Korean: **정신 모형**

The understanding of a system that a person carries in their head and acts on. Writing a mental model as equations lets its assumptions be tested by simulation.

Related: [model](#model), [systems thinking](#systems_thinking)

### Model boundary { #model_boundary }

Korean: **모형 경계**

The line between what a model explains, its endogenous variables, and what it takes as given, its exogenous variables. In a stock-and-flow diagram a flow that crosses the boundary ends in a cloud.

Related: [endogenous variable](#endogenous_variable), [exogenous variable](#exogenous_variable), [cloud](#cloud)

### Endogenous variable { #endogenous_variable }

Korean: **내생 변수**

A variable whose value the model computes from its own structure, such as a stock, a flow or an auxiliary. System dynamics looks for the causes of behaviour in endogenous feedback rather than in outside shocks.

Related: [exogenous variable](#exogenous_variable), [model boundary](#model_boundary), [feedback](#feedback)

### Exogenous variable { #exogenous_variable }

Korean: **외생 변수**

A variable whose values come from outside the model, such as a constant, a data series or a time function. The model uses it as an input and does not explain it.

Related: [endogenous variable](#endogenous_variable), [data variable](#data_variable), [model boundary](#model_boundary)

### Simulation { #simulation }

Korean: **시뮬레이션** · First used in: [practice guide 1](guides.md)

Computing a model's behaviour step by step through time, starting from its initial values and equations. moniac simulates by numerical integration.

Related: [run](#run), [integration](#integration), [time step](#time_step)

### Run { #run }

Korean: **실행** · First used in: [practice guide 1](guides.md)

One simulation of a model from its start time to its stop time with one set of parameter values, or its result. `m.run()` returns the result as a pandas DataFrame with one column per variable.

Related: [simulation](#simulation), [scenario](#scenario), [ensemble](#ensemble), [default run](#default_run)

### Variable { #variable }

Korean: **변수** · First used in: [practice guide 1](guides.md)

A named quantity in a model. moniac has six kinds: stock, flow, auxiliary, constant, lookup and data variable.

Related: [stock](#stock), [flow](#flow), [auxiliary](#auxiliary), [constant](#constant), [lookup](#lookup), [data variable](#data_variable)

### Structure { #structure }

Korean: **구조** · First used in: [practice guide 1](guides.md)

The stocks, flows, feedback loops and delays of a system and the way they are connected. System dynamics explains behaviour from structure.

Related: [behaviour](#behaviour), [stock-and-flow diagram](#stock_and_flow_diagram), [causal loop diagram](#causal_loop_diagram)

### Behaviour { #behaviour }

Korean: **행태** · First used in: [practice guide 2](guides.md)

How the variables of a system change over time, usually shown as graphs over time. Exponential growth, goal seeking, S-shaped growth and oscillation are typical patterns.

Related: [behaviour mode](#behaviour_mode), [structure](#structure), [reference mode](#reference_mode), [dynamics](#dynamics)

### Dynamics { #dynamics }

Korean: **동태** · First used in: [practice guide 2](guides.md)

Change over time and its causes. A dynamic model describes how a system moves from one state to the next, not only where it settles.

Related: [behaviour](#behaviour), [steady state](#steady_state)

### Feedback { #feedback }

Korean: **피드백** · First used in: [practice guide 1](guides.md)

The influence of a variable on itself through a chain of causes: a change travels around a closed path of links and comes back. Growth, goal seeking and oscillation all arise from feedback.

Related: [feedback loop](#feedback_loop), [reinforcing loop](#reinforcing_loop), [balancing loop](#balancing_loop)

### Thought experiment { #thought_experiment }

Korean: **사고실험** · First used in: [practice guide 1](guides.md)

A "what if" question put to a model and answered by running a changed scenario beside the baseline. moniac model files declare their thought experiments in the front matter.

Related: [scenario](#scenario), [baseline](#baseline), [policy experiment](#policy_experiment), [front matter](#front_matter)

### Scenario { #scenario }

Korean: **시나리오** · First used in: [practice guide 1](guides.md)

One set of assumptions for a run: parameter values, inputs and time settings. Comparing scenarios shows how much an assumption changes the result.

Related: [baseline](#baseline), [thought experiment](#thought_experiment), [run](#run)

### Baseline { #baseline }

Korean: **기준 시나리오** · First used in: [practice guide 1](guides.md)

The scenario that other scenarios are compared with. It is usually the default run, but a thought experiment can set its own.

Related: [scenario](#scenario), [default run](#default_run), [thought experiment](#thought_experiment)

### Default run { #default_run }

Korean: **기본값 실행** · First used in: [practice guide 1](guides.md)

A run with every constant at the value written in the model. Sliders and the studio draw it as a grey line behind the current run.

Related: [baseline](#baseline), [run](#run), [constant](#constant)

### Policy experiment { #policy_experiment }

Korean: **정책실험** · First used in: [practice guide 2](guides.md)

A thought experiment that changes a policy, such as a tax rate or an ordering rule, and compares the outcomes. It tests a policy in the model before it is tried in the real system.

Related: [thought experiment](#thought_experiment), [decision rule](#decision_rule), [optimisation](#optimisation), [policy resistance](#policy_resistance)

### Policy resistance { #policy_resistance }

Korean: **정책 저항**

The tendency of a system to defeat a policy, because feedback loops respond to it and offset its effect. Widening a road to cut congestion, only to attract more traffic, is a classic case.

Related: [feedback loop](#feedback_loop), [policy experiment](#policy_experiment), [fixes that fail](#fixes_that_fail)

### Uncertainty { #uncertainty }

Korean: **불확실성** · First used in: [practice guide 3](guides.md)

Not knowing the true value of a parameter, an input or a structural assumption. Monte Carlo runs and sensitivity analysis show how much it changes the results.

Related: [Monte Carlo simulation](#monte_carlo), [sensitivity analysis](#sensitivity_analysis), [fan chart](#fan_chart)

### Backcasting { #backcasting }

Korean: **백캐스팅** · First used in: [practice guide 3](guides.md)

Starting from a target in the future and working back to the policy that reaches it, instead of projecting forward from today. `mn.backcast` searches for such a policy path.

Related: [optimisation](#optimisation), [policy experiment](#policy_experiment)

### Front matter { #front_matter }

Korean: **머리말** · First used in: [practice guide 1](guides.md)

The YAML block between `---` lines at the top of a model file. It holds the title, time settings, labels, references and thought experiments.

Related: [model](#model), [thought experiment](#thought_experiment)

## Causal loop diagrams and feedback { #feedback }

Textbook chapter 4.

### Causal loop diagram { #causal_loop_diagram }

Korean: **인과지도** · First used in: [practice guide 1](guides.md)

A diagram of variables joined by arrows with polarities, drawn to show the feedback loops of a system. moniac reads one written as text, one link per line, with `mn.cld`.

Related: [causal link](#causal_link), [polarity](#polarity), [feedback loop](#feedback_loop), [stock-and-flow diagram](#stock_and_flow_diagram)

### Causal link { #causal_link }

Korean: **인과 연결**

An arrow from a cause to its effect in a causal loop diagram. Its polarity tells whether the effect moves in the same direction as the cause or the opposite one.

Related: [polarity](#polarity), [causal loop diagram](#causal_loop_diagram), [information link](#information_link)

### Polarity { #polarity }

Korean: **극성** · First used in: [practice guide 1](guides.md)

The sign of a link or a loop. Other things being equal, a link is positive (+) when the effect changes in the same direction as the cause and negative (−) when it changes in the opposite direction.

Related: [causal link](#causal_link), [loop polarity](#loop_polarity)

### Loop polarity { #loop_polarity }

Korean: **루프 극성**

Whether a feedback loop reinforces or counteracts change. A loop with an even number of negative links is reinforcing and one with an odd number is balancing; `m.loops()` reports "undetermined" when the sign depends on the state.

Related: [polarity](#polarity), [reinforcing loop](#reinforcing_loop), [balancing loop](#balancing_loop)

### Feedback loop { #feedback_loop }

Korean: **피드백 루프** · First used in: [practice guide 1](guides.md)

A closed path of causal links that leads from a variable back to itself. Every feedback loop is either reinforcing or balancing.

Related: [feedback](#feedback), [reinforcing loop](#reinforcing_loop), [balancing loop](#balancing_loop), [loop polarity](#loop_polarity)

### Reinforcing loop { #reinforcing_loop }

Korean: **강화 루프** · First used in: [practice guide 1](guides.md)

A feedback loop that amplifies change, so that a rise leads to a further rise and a fall to a further fall. Acting alone it gives exponential growth or decline; diagrams mark it R.

Avoid: positive loop, positive feedback loop · Related: [balancing loop](#balancing_loop), [exponential growth](#exponential_growth), [loop polarity](#loop_polarity)

### Balancing loop { #balancing_loop }

Korean: **균형 루프** · First used in: [practice guide 1](guides.md)

A feedback loop that counteracts change and moves a variable towards a goal. Acting alone it gives goal seeking, and with a delay it can oscillate; diagrams mark it B.

Avoid: negative loop, negative feedback loop · Related: [reinforcing loop](#reinforcing_loop), [goal seeking](#goal_seeking), [oscillation](#oscillation), [loop polarity](#loop_polarity)

### Dominant loop { #dominant_loop }

Korean: **지배 루프** · First used in: [practice guide 2](guides.md)

The feedback loop that determines a model's behaviour at a given time. When dominance shifts from one loop to another the pattern of behaviour changes, as in S-shaped growth.

Related: [S-shaped growth](#s_shaped_growth), [nonlinearity](#nonlinearity), [behaviour mode](#behaviour_mode)

### System archetype { #system_archetype }

Korean: **시스템 원형**

A combination of feedback loops that recurs across fields and produces a typical problem. Limits to growth, fixes that fail, shifting the burden, the tragedy of the commons and success to the successful are the best known.

Related: [limits to growth](#limits_to_growth), [fixes that fail](#fixes_that_fail), [shifting the burden](#shifting_the_burden), [tragedy of the commons](#tragedy_of_the_commons), [success to the successful](#success_to_the_successful)

### Limits to growth { #limits_to_growth }

Korean: **성장의 한계**

An archetype in which a reinforcing loop drives growth until a limited resource strengthens a balancing loop that slows it. The result is S-shaped growth or overshoot and collapse.

Related: [system archetype](#system_archetype), [S-shaped growth](#s_shaped_growth), [overshoot and collapse](#overshoot_and_collapse), [carrying capacity](#carrying_capacity)

### Fixes that fail { #fixes_that_fail }

Korean: **단기 처방의 역효과**

An archetype in which a quick fix relieves the symptom of a problem, but after a delay its side effects make the problem worse.

Related: [system archetype](#system_archetype), [policy resistance](#policy_resistance), [shifting the burden](#shifting_the_burden)

### Shifting the burden { #shifting_the_burden }

Korean: **문제 전가**

An archetype in which a symptomatic solution is used again and again instead of a fundamental one, and relying on it weakens the capacity to carry out the fundamental solution.

Related: [system archetype](#system_archetype), [fixes that fail](#fixes_that_fail)

### Tragedy of the commons { #tragedy_of_the_commons }

Korean: **공유지의 비극**

An archetype in which each user of a shared resource gains by using more of it, until total use exceeds what the resource can renew and it is depleted for everyone.

Related: [system archetype](#system_archetype), [overshoot and collapse](#overshoot_and_collapse)

### Success to the successful { #success_to_the_successful }

Korean: **성공의 대물림**

An archetype in which two activities compete for a limited resource and the one that does better at first receives more of it, so the gap keeps widening.

Related: [system archetype](#system_archetype), [reinforcing loop](#reinforcing_loop)

## Stocks and flows { #stocks_flows }

Textbook chapter 5.

### Stock { #stock }

Korean: **저량** · First used in: [practice guide 1](guides.md)

A quantity that accumulates over time, such as water in a tub, capital or debt. It changes only through its flows, and its value at any time is its initial value plus all of its net flow up to then.

Avoid: level, state variable · Related: [flow](#flow), [net flow](#net_flow), [initial value](#initial_value), [integration](#integration)

### Flow { #flow }

Korean: **유량** · First used in: [practice guide 1](guides.md)

A rate that fills or drains a stock, measured in the stock's unit per time unit, such as litres per minute or won per year. Flows are the only way a stock changes.

Avoid: rate variable · Related: [stock](#stock), [inflow](#inflow), [outflow](#outflow), [net flow](#net_flow)

### Inflow { #inflow }

Korean: **유입량** · First used in: [practice guide 1](guides.md)

A flow that adds to a stock, such as births in a population model or investment in a capital model.

Related: [outflow](#outflow), [net flow](#net_flow), [flow](#flow)

### Outflow { #outflow }

Korean: **유출량** · First used in: [practice guide 1](guides.md)

A flow that drains a stock, such as deaths in a population model or depreciation in a capital model.

Related: [inflow](#inflow), [net flow](#net_flow), [flow](#flow)

### Net flow { #net_flow }

Korean: **순유량**

The sum of a stock's inflows minus the sum of its outflows, which is the speed at which the stock changes. When it is zero the stock stays where it is.

Related: [inflow](#inflow), [outflow](#outflow), [steady state](#steady_state), [integration](#integration)

### Auxiliary { #auxiliary }

Korean: **보조변수**

A variable recomputed at every moment from other variables, such as output = productivity × capital. Unlike a stock it keeps no past values; auxiliaries break long equations into readable steps.

Related: [stock](#stock), [constant](#constant), [equation](#equation)

### Constant { #constant }

Korean: **상수** · First used in: [practice guide 1](guides.md)

A variable whose value stays fixed during a run, such as a saving rate or a drain time. Constants are the parameters that you change between runs or with sliders.

Related: [parameter](#parameter), [auxiliary](#auxiliary), [default run](#default_run)

### Parameter { #parameter }

Korean: **매개변수** · First used in: [practice guide 3](guides.md)

A number that sets how strong or how fast a relationship in a model is, such as a growth rate or an adjustment time. In moniac parameters are constants, and calibration estimates them from data.

Related: [constant](#constant), [calibration](#calibration), [sensitivity analysis](#sensitivity_analysis)

### Lookup { #lookup }

Korean: **표 함수**

A nonlinear relationship given as a table of (x, y) points and read by linear interpolation, also called a table function. Define one with `lookup` and call it as `name(x)`.

Avoid: table function, graphical function · Related: [nonlinearity](#nonlinearity), [multiplicative form](#multiplicative_form), [variable](#variable)

### Data variable { #data_variable }

Korean: **자료 변수**

A variable that reads its values from a time series supplied when the model runs, such as observed GDP. It is an exogenous variable: the model reads it but does not compute it.

Related: [time series](#time_series), [exogenous variable](#exogenous_variable)

### Initial value { #initial_value }

Korean: **초기값**

The value of a stock at the start of a run. Together with the flows it determines the whole path of the stock.

Related: [stock](#stock), [integration](#integration)

### Cloud { #cloud }

Korean: **구름**

The symbol drawn where a flow comes from or goes to outside the model boundary: a source or a sink whose contents the model does not track.

Related: [model boundary](#model_boundary), [flow](#flow), [stock-and-flow diagram](#stock_and_flow_diagram)

### Stock-and-flow diagram { #stock_and_flow_diagram }

Korean: **저량-유량도** · First used in: [practice guide 1](guides.md)

A diagram of a model's stocks (boxes), flows (pipes with valves), auxiliaries and information links. Unlike a causal loop diagram it shows where quantities accumulate; `m.diagram()` draws it.

Avoid: stock-flow diagram · Related: [causal loop diagram](#causal_loop_diagram), [stock](#stock), [flow](#flow), [information link](#information_link), [cloud](#cloud)

### Information link { #information_link }

Korean: **정보 연결**

An arrow in a stock-and-flow diagram that carries the value of one variable into the equation of another. Unlike a flow it moves no material.

Related: [causal link](#causal_link), [stock-and-flow diagram](#stock_and_flow_diagram), [flow](#flow)

### Equation { #equation }

Korean: **식** · First used in: [practice guide 1](guides.md)

The rule that gives a variable its value. In Python an equation is an expression of variables; in a model file it follows the `=` sign.

Related: [variable](#variable), [unit](#unit), [algebraic loop](#algebraic_loop)

### Algebraic loop { #algebraic_loop }

Korean: **대수 루프**

A circle of equations in which variables depend on each other at the same moment with no stock in between, so that they cannot be computed one after another. moniac reports it as an error; a stock, a smooth or a delay on the loop resolves it.

Related: [simultaneous equations](#simultaneous_equations), [stock](#stock), [equation](#equation)

### Simultaneous equations { #simultaneous_equations }

Korean: **연립방정식**

Equations that must be solved together because their variables depend on each other at the same time, as in a model of income determination. A model written with them has an algebraic loop.

Related: [algebraic loop](#algebraic_loop), [multiplier](#multiplier)

## Integration { #steady_units }

Textbook chapter 6.

### Integration { #integration }

Korean: **적분** · First used in: [practice guide 1](guides.md)

Adding up a flow over time to find the change in a stock. A stock is the integral of its net flow, written `INTEG(net_flow, initial)` in Vensim notation.

Related: [stock](#stock), [net flow](#net_flow), [integration method](#integration_method)

### Steady state { #steady_state }

Korean: **정상 상태** · First used in: [practice guide 1](guides.md)

A state in which every stock stays constant because its inflows equal its outflows. The flows need not be zero: in a bathtub at steady state, water runs in and out at the same rate.

Related: [equilibrium](#equilibrium), [net flow](#net_flow), [stability](#stability), [golden rule](#golden_rule)

### Equilibrium { #equilibrium }

Korean: **균형점** · First used in: [practice guide 2](guides.md)

The values of the stocks at a steady state. `m.equilibrium()` finds them from the equations and judges their stability from the eigenvalues.

Related: [steady state](#steady_state), [stability](#stability), [eigenvalue](#eigenvalue)

### Stability { #stability }

Korean: **안정성** · First used in: [practice guide 1](guides.md)

Whether a system pushed slightly away from an equilibrium returns to it, which makes the equilibrium stable, or moves further away, which makes it unstable.

Related: [equilibrium](#equilibrium), [eigenvalue](#eigenvalue), [oscillation](#oscillation)

### Eigenvalue { #eigenvalue }

Korean: **고유값**

A number obtained from a model's equations linearised around an equilibrium. If every eigenvalue has a negative real part the equilibrium is stable, and a nonzero imaginary part means oscillation.

Related: [equilibrium](#equilibrium), [stability](#stability)

### Unit { #unit }

Korean: **단위** · First used in: [practice guide 1](guides.md)

The measure attached to a variable, such as people, won/year or 1/year. moniac checks that every equation adds and compares only quantities in the same unit.

Related: [unit check](#unit_check), [dimensionless](#dimensionless), [flow](#flow)

### Dimensionless { #dimensionless }

Korean: **무차원**

Having no unit, like a ratio, a fraction or a multiplier; written `[1]` or `[dmnl]`. Functions such as `EXP` and `LN` take only dimensionless arguments.

Related: [unit](#unit), [multiplicative form](#multiplicative_form)

### Unit check { #unit_check }

Korean: **단위 검사**

Inferring the unit of every equation and reporting where units do not match, such as a flow whose unit is not the stock's unit per time unit. `m.check()` returns an empty list when every unit is consistent.

Related: [unit](#unit), [structural validation](#structural_validation)

### Time constant { #time_constant }

Korean: **시간 상수** · First used in: [practice guide 1](guides.md)

The characteristic time in which a part of a system responds, such as a drain time, an adjustment time or an average delay. A first-order system closes about 63% of a gap in one time constant.

Related: [adjustment time](#adjustment_time), [time step](#time_step), [order](#order), [goal seeking](#goal_seeking)

### Adjustment time { #adjustment_time }

Korean: **조정 시간**

The time a decision maker takes to close the gap between a goal and the current state, as in correction = (goal − stock) / adjustment time. Short adjustment times respond quickly but invite oscillation when there are delays.

Related: [time constant](#time_constant), [goal seeking](#goal_seeking), [stock management structure](#stock_management)

### Order { #order }

Korean: **차수**

The number of stocks in a delay or a system. A first-order delay has one stock and responds at once; a third-order delay has three and responds in an S shape.

Related: [delay](#delay), [material delay](#material_delay), [time constant](#time_constant)

## Time and numerical integration { #time }

Textbook chapter 7.

### Time step { #time_step }

Korean: **타임스텝** · First used in: [practice guide 1](guides.md)

The interval `dt` by which a simulation advances from one calculation to the next. It should be small compared with the shortest time constant, usually a quarter of it or less.

Related: [integration method](#integration_method), [time step test](#time_step_test), [time constant](#time_constant), [integration error](#integration_error)

### Integration method { #integration_method }

Korean: **적분 방법**

The numerical rule that advances the stocks from one time step to the next. moniac offers Euler's method (the default), Runge–Kutta methods and SciPy's adaptive integrators.

Related: [Euler's method](#euler_method), [Runge–Kutta method](#runge_kutta), [adaptive integrator](#adaptive_integrator), [integration](#integration)

### Euler's method { #euler_method }

Korean: **오일러 방법** · First used in: [practice guide 1](guides.md)

The simplest integration method: each stock moves by its net flow times `dt`. It is the convention in system dynamics and is accurate when `dt` is small.

Related: [integration method](#integration_method), [Runge–Kutta method](#runge_kutta), [time step](#time_step)

### Runge–Kutta method { #runge_kutta }

Korean: **룽게-쿠타 방법** · First used in: [practice guide 1](guides.md)

An integration method that evaluates the flows several times within each time step and averages them, with much smaller errors than Euler's method at the same `dt`. moniac has `rk2` and `rk4`.

Related: [integration method](#integration_method), [Euler's method](#euler_method)

### Adaptive integrator { #adaptive_integrator }

Korean: **적응형 적분기** · First used in: [practice guide 2](guides.md)

An integration method that changes its step size as it goes, taking short steps where variables change fast. moniac uses SciPy's (`rk45`, `radau` and others).

Related: [integration method](#integration_method), [Runge–Kutta method](#runge_kutta)

### Integration error { #integration_error }

Korean: **적분 오차** · First used in: [practice guide 1](guides.md)

The difference between a simulated path and the exact solution of the equations, caused by a finite time step. Too large a `dt` can even create oscillations that the real system does not have.

Related: [time step](#time_step), [time step test](#time_step_test), [Euler's method](#euler_method)

### Time step test { #time_step_test }

Korean: **타임스텝 시험**

Running a model again with half the time step and comparing the results. If they change noticeably `dt` is too large; `mn.dt_test` runs this test.

Related: [time step](#time_step), [integration error](#integration_error), [validation](#validation)

### Time function { #time_function }

Korean: **시간 함수**

A built-in function of time used as a test input: `STEP` jumps to a new level, `PULSE` is 1 for a short while and `RAMP` rises at a constant slope. They show how a model responds to a change.

Related: [built-in function](#built_in_function), [exogenous variable](#exogenous_variable)

## Built-in functions and delays { #functions }

Textbook chapter 8.

### Built-in function { #built_in_function }

Korean: **내장 함수** · First used in: [practice guide 2](guides.md)

A function that moniac provides for equations, such as `SMOOTH`, `DELAY3`, `STEP` or `XIDZ`. Their Python names are listed in `mn.functions` and `mn.FUNCTION_GROUPS`.

Related: [stateful function](#stateful_function), [time function](#time_function), [macro](#macro)

### Stateful function { #stateful_function }

Korean: **상태 함수**

A built-in function that keeps hidden stocks of its own, such as the smooths and delays, `TREND` and `NPV`. Its output depends on past inputs, not only on the current one.

Related: [built-in function](#built_in_function), [delay](#delay), [exponential smoothing](#exponential_smoothing)

### Macro { #macro }

Korean: **매크로**

A function that a model defines, with stocks of its own, written once and called in several places. Every call gets its own copy of the stocks. moniac writes a macro as a `macro` block or with `m.macro`; a part of a model with a name and ports is a module (`mn.Module`).

Related: [built-in function](#built_in_function), [subscript](#subscript)

### Delay { #delay }

Korean: **지연** · First used in: [practice guide 1](guides.md)

A process whose output lags behind its input, such as shipping goods or forming expectations. Delays in balancing loops are the most common cause of oscillation; causal loop diagrams mark them with `||`.

Related: [material delay](#material_delay), [information delay](#information_delay), [pipeline delay](#pipeline_delay), [delay time](#delay_time), [oscillation](#oscillation)

### Material delay { #material_delay }

Korean: **물질 지연** · First used in: [practice guide 2](guides.md)

A delay in a flow of physical things, such as goods in transit or people in training, that conserves what passes through it. `DELAY1`, `DELAY3` and `DELAYN` in a model file, `mn.delay` in Python.

Related: [delay](#delay), [information delay](#information_delay), [order](#order), [supply line](#supply_line)

### Information delay { #information_delay }

Korean: **정보 지연** · First used in: [practice guide 2](guides.md)

A delay in perceiving or reporting a value, such as averaging sales before acting on them. Nothing is conserved; it is modelled with exponential smoothing (`SMOOTH`, `mn.smooth`).

Related: [delay](#delay), [exponential smoothing](#exponential_smoothing), [material delay](#material_delay)

### Pipeline delay { #pipeline_delay }

Korean: **파이프라인 지연** · First used in: [practice guide 2](guides.md)

A delay that passes its input on unchanged after exactly a fixed time, like a conveyor belt. `DELAY_FIXED` in a model file, `mn.delay_fixed` in Python.

Related: [delay](#delay), [material delay](#material_delay)

### Exponential smoothing { #exponential_smoothing }

Korean: **지수 평활**

An average that moves towards the latest input by a fixed fraction of the gap per unit of time, so recent values weigh most. It is a first-order information delay, `SMOOTH(x, τ)`.

Related: [information delay](#information_delay), [adaptive expectations](#adaptive_expectations)

### Delay time { #delay_time }

Korean: **지연 시간** · First used in: [practice guide 2](guides.md)

The average time between the input and the output of a delay. First- and third-order delays with the same delay time differ in the shape of their response, not in its average.

Related: [delay](#delay), [order](#order), [time constant](#time_constant)

### Adaptive expectations { #adaptive_expectations }

Korean: **적응적 기대**

Expectations that move towards the latest observation by a fraction of the error each period, computed like exponential smoothing. `TREND` and `FORECAST` apply the same idea to trends.

Related: [exponential smoothing](#exponential_smoothing), [information delay](#information_delay)

### Random number { #random_number }

Korean: **난수**

A value drawn from a probability distribution. `RANDOM_UNIFORM` and `RANDOM_NORMAL` draw a new one at every time step, and a seed makes the draws repeatable.

Related: [random seed](#random_seed), [Monte Carlo simulation](#monte_carlo)

### Random seed { #random_seed }

Korean: **난수 시드**

The starting value of a random number generator. The same seed gives the same draws, so a run with random numbers can be repeated exactly.

Related: [random number](#random_number), [Monte Carlo simulation](#monte_carlo)

## Patterns of behaviour and common structures { #patterns }

Textbook chapter 9.

### Behaviour mode { #behaviour_mode }

Korean: **행태 유형**

A characteristic shape of behaviour over time, such as exponential growth, goal seeking, S-shaped growth, oscillation or overshoot and collapse. Each mode points to a particular feedback structure.

Related: [behaviour](#behaviour), [reference mode](#reference_mode), [dominant loop](#dominant_loop)

### Exponential growth { #exponential_growth }

Korean: **지수 성장** · First used in: [practice guide 2](guides.md)

Growth in proportion to the current size, so that the quantity doubles in equal intervals of time. It appears when a reinforcing loop dominates.

Related: [reinforcing loop](#reinforcing_loop), [doubling time](#doubling_time), [exponential decay](#exponential_decay)

### Exponential decay { #exponential_decay }

Korean: **지수 감소**

Decline in proportion to the current size, so that the quantity halves in equal intervals of time, as when a tub drains with the tap closed.

Related: [exponential growth](#exponential_growth), [goal seeking](#goal_seeking), [balancing loop](#balancing_loop)

### Doubling time { #doubling_time }

Korean: **배가 시간**

The time a quantity in exponential growth takes to double, about 70 divided by the growth rate in percent.

Related: [exponential growth](#exponential_growth)

### Goal seeking { #goal_seeking }

Korean: **목표 추구** · First used in: [practice guide 1](guides.md)

Behaviour in which a variable approaches a goal more and more slowly as the gap shrinks. It appears when a balancing loop without long delays dominates.

Related: [balancing loop](#balancing_loop), [adjustment time](#adjustment_time), [time constant](#time_constant)

### S-shaped growth { #s_shaped_growth }

Korean: **S자 성장** · First used in: [practice guide 2](guides.md)

Growth that starts exponentially and levels off at a limit, as dominance shifts from a reinforcing loop to a balancing loop. Logistic growth and Bass diffusion are examples.

Related: [dominant loop](#dominant_loop), [logistic growth](#logistic_growth), [Bass diffusion model](#bass_diffusion), [limits to growth](#limits_to_growth)

### Logistic growth { #logistic_growth }

Korean: **로지스틱 성장** · First used in: [practice guide 3](guides.md)

S-shaped growth in which the net growth rate falls in a straight line as the stock approaches the carrying capacity: growth = r × N × (1 − N/K).

Related: [S-shaped growth](#s_shaped_growth), [carrying capacity](#carrying_capacity)

### Carrying capacity { #carrying_capacity }

Korean: **수용 한계** · First used in: [practice guide 3](guides.md)

The largest population or stock that an environment can sustain. In the logistic model growth stops when the stock reaches it.

Related: [logistic growth](#logistic_growth), [limits to growth](#limits_to_growth)

### Oscillation { #oscillation }

Korean: **진동** · First used in: [practice guide 2](guides.md)

Behaviour that rises and falls around a goal or an equilibrium. It appears when a balancing loop acts through a delay, so that corrections overshoot.

Related: [balancing loop](#balancing_loop), [delay](#delay), [business cycle](#business_cycle), [eigenvalue](#eigenvalue)

### Overshoot and collapse { #overshoot_and_collapse }

Korean: **과잉 성장과 붕괴**

Growth that passes a limit and then falls steeply because the limit itself is eroded, as when a population depletes a resource it depends on.

Related: [limits to growth](#limits_to_growth), [tragedy of the commons](#tragedy_of_the_commons), [S-shaped growth](#s_shaped_growth)

### Bass diffusion model { #bass_diffusion }

Korean: **배스 확산 모형**

A model of how a new product spreads: people adopt it because of advertising (innovators) or through contact with earlier adopters (imitators), which gives S-shaped adoption.

Related: [S-shaped growth](#s_shaped_growth), [reinforcing loop](#reinforcing_loop)

### Aging chain { #aging_chain }

Korean: **노화 사슬**

A series of stocks that people or things pass through in order, such as age groups or the stages of a project. The outflow of each stock is the inflow of the next.

Related: [stock](#stock), [material delay](#material_delay), [subscript](#subscript), [co-flow](#coflow)

### Co-flow { #coflow }

Korean: **공동 흐름**

A second stock beside a stock that holds the total of an attribute of its members, such as the skill of a staff or the age of machines. What flows into the stock adds its own attribute and what flows out takes the average with it, so the average is the total divided by the stock.

Related: [stock](#stock), [inflow](#inflow), [outflow](#outflow), [aging chain](#aging_chain)

### Trend extrapolation { #trend_extrapolation }

Korean: **추세 외삽**

A forecast that continues the growth rate seen in the recent past. People perceive the trend with a delay, so the forecast is right while growth is steady and misses the turning points.

Related: [adaptive expectations](#adaptive_expectations), [information delay](#information_delay), [exponential growth](#exponential_growth)

### Learning curve { #learning_curve }

Korean: **학습 곡선**

The regularity that unit cost falls by a fixed share each time cumulative production doubles. With a progress ratio of 80% each doubling brings the cost to 80% of what it was.

Related: [stock](#stock), [reinforcing loop](#reinforcing_loop), [market share](#market_share)

### Market share { #market_share }

Korean: **시장 점유율**

The share of a market that one product holds. In a model it follows the attractiveness of the product divided by the attractiveness of all products, with a delay because customers do not switch at once.

Related: [learning curve](#learning_curve), [Bass diffusion model](#bass_diffusion), [reinforcing loop](#reinforcing_loop)

### Supply line { #supply_line }

Korean: **공급선** · First used in: [practice guide 2](guides.md)

The stock of goods ordered but not yet received. Decision makers who neglect it order too much, which explains much of the oscillation in the beer game.

Related: [stock management structure](#stock_management), [beer game](#beer_game), [material delay](#material_delay), [bounded rationality](#bounded_rationality)

### Stock management structure { #stock_management }

Korean: **재고 관리 구조**

A decision structure that keeps a stock near its goal by ordering enough to replace losses and close the gap, taking the supply line into account. It is the core of the beer game.

Related: [supply line](#supply_line), [beer game](#beer_game), [adjustment time](#adjustment_time), [decision rule](#decision_rule)

### Beer game { #beer_game }

Korean: **맥주 게임** · First used in: [practice guide 2](guides.md)

A role-playing simulation of a four-stage supply chain, developed at MIT. Each player orders from the next stage with a delay, and the orders usually oscillate and grow larger upstream.

Related: [supply line](#supply_line), [stock management structure](#stock_management), [decision game](#decision_game), [bounded rationality](#bounded_rationality)

## Connecting variables { #connecting }

Textbook chapter 10.

### Multiplicative form { #multiplicative_form }

Korean: **곱 결합**

Combining several effects on a variable by multiplying a normal value by dimensionless effect multipliers, so that each effect scales the others.

Related: [additive form](#additive_form), [lookup](#lookup), [dimensionless](#dimensionless)

### Additive form { #additive_form }

Korean: **합 결합**

Combining several effects on a variable by adding their contributions, so that each effect acts independently of the others.

Related: [multiplicative form](#multiplicative_form)

### Nonlinearity { #nonlinearity }

Korean: **비선형성**

A relationship in which the effect is not proportional to the cause, such as saturation or a threshold. Lookups and products of variables make a model nonlinear, which lets the dominant loop change over time.

Related: [lookup](#lookup), [dominant loop](#dominant_loop), [multiplicative form](#multiplicative_form)

### Subscript { #subscript }

Korean: **첨자**

An index that turns one variable into an array over a dimension, such as regions or age groups, so that one equation defines every element. In moniac a dimension has a name and named elements, `dim region: seoul, busan`, and `population[seoul]` selects one element.

Related: [aging chain](#aging_chain), [macro](#macro)

### Seasonality { #seasonality }

Korean: **계절 요인**

Variation that repeats within a year, such as higher demand in winter. A model can generate it with `SIN` or read it from a data series.

Related: [data variable](#data_variable), [time series](#time_series)

## Experiments, calibration and optimisation { #experiments }

Textbook chapters 11–12.

### Calibration { #calibration }

Korean: **보정** · First used in: [practice guide 3](guides.md)

Estimating parameter values so that a model's output fits observed data as closely as possible, usually by least squares. `mn.calibrate` does this and reports fit statistics.

Related: [parameter](#parameter), [goodness of fit](#goodness_of_fit), [time series](#time_series)

### Optimisation { #optimisation }

Korean: **최적화** · First used in: [practice guide 2](guides.md)

Searching for the parameter values that minimise or maximise an objective, such as total cost or final consumption. `mn.optimize` finds a policy this way.

Related: [policy experiment](#policy_experiment), [backcasting](#backcasting), [calibration](#calibration)

### Goodness of fit { #goodness_of_fit }

Korean: **적합도** · First used in: [practice guide 3](guides.md)

How closely simulated values match observed data, measured with statistics such as R², the mean absolute percentage error and Theil's statistics.

Related: [calibration](#calibration), [mean absolute percentage error](#mape), [Theil statistics](#theil_statistics), [behaviour reproduction test](#behaviour_reproduction_test)

### Mean absolute percentage error { #mape }

Korean: **평균 절대 백분율 오차** · First used in: [practice guide 3](guides.md)

The average absolute error as a percentage of the observed values (MAPE). A MAPE of 0.4% means that simulated values differ from the data by 0.4% on average.

Related: [goodness of fit](#goodness_of_fit), [Theil statistics](#theil_statistics)

### Theil statistics { #theil_statistics }

Korean: **타일 통계량** · First used in: [practice guide 3](guides.md)

The split of the mean squared error into bias (UM), unequal variation (US) and unequal covariation (UC). When most of the error falls in UC it is unsystematic, which is what a good model shows.

Related: [goodness of fit](#goodness_of_fit), [mean absolute percentage error](#mape), [behaviour reproduction test](#behaviour_reproduction_test)

### Sensitivity analysis { #sensitivity_analysis }

Korean: **민감도 분석** · First used in: [practice guide 3](guides.md)

Studying how much the results change when parameters or assumptions change, one at a time or many at once. `mn.sweep`, `mn.sample` and `mn.monte_carlo` support it.

Related: [uncertainty](#uncertainty), [Monte Carlo simulation](#monte_carlo), [Latin hypercube sampling](#latin_hypercube), [parameter](#parameter)

### Monte Carlo simulation { #monte_carlo }

Korean: **몬테카를로 시뮬레이션** · First used in: [practice guide 3](guides.md)

Running a model many times with parameters drawn from probability distributions, to see the range of possible outcomes. moniac computes all the runs at once as one NumPy ensemble.

Related: [ensemble](#ensemble), [uncertainty](#uncertainty), [fan chart](#fan_chart), [Latin hypercube sampling](#latin_hypercube), [random number](#random_number)

### Latin hypercube sampling { #latin_hypercube }

Korean: **라틴 하이퍼큐브 표본추출**

Drawing parameter sets so that the range of each parameter is covered evenly, with fewer runs than simple random sampling. It is the default of `mn.sample` and `mn.monte_carlo`.

Related: [Monte Carlo simulation](#monte_carlo), [sensitivity analysis](#sensitivity_analysis)

### Ensemble { #ensemble }

Korean: **앙상블**

Many runs of one model computed together, one per parameter set. moniac's `Ensemble` holds them as a time × variable × run array.

Related: [run](#run), [Monte Carlo simulation](#monte_carlo), [fan chart](#fan_chart)

### Fan chart { #fan_chart }

Korean: **팬 차트** · First used in: [practice guide 3](guides.md)

A chart of an ensemble that shades bands around the median, such as the middle 50% and 90% of runs, so that growing uncertainty shows as a widening band.

Related: [ensemble](#ensemble), [Monte Carlo simulation](#monte_carlo), [uncertainty](#uncertainty)

### Decision rule { #decision_rule }

Korean: **의사결정 규칙**

The rule by which a decision maker sets a flow or a policy from the information at hand, such as ordering to cover demand plus a fraction of the inventory gap. In system dynamics policies are written as decision rules.

Related: [policy experiment](#policy_experiment), [decision game](#decision_game), [stock management structure](#stock_management), [bounded rationality](#bounded_rationality)

### Decision game { #decision_game }

Korean: **의사결정 게임** · First used in: [practice guide 2](guides.md)

A simulation in which a person, a rule or a language model makes a decision every period while the model runs, as in the beer game. `mn.DecisionGame` turns any model into one.

Related: [beer game](#beer_game), [decision rule](#decision_rule), [experimental economics](#experimental_economics), [language model](#language_model)

### Bounded rationality { #bounded_rationality }

Korean: **제한된 합리성**

Deciding with limited information and simple rules of thumb instead of full optimisation. It explains why players of the beer game give too little weight to the supply line.

Related: [decision rule](#decision_rule), [supply line](#supply_line), [beer game](#beer_game)

### Experimental economics { #experimental_economics }

Korean: **실험경제학** · First used in: [practice guide 2](guides.md)

The study of economic behaviour through controlled experiments with people. Decision games let experimenters compare people, rules and language models on the same model.

Related: [decision game](#decision_game), [bounded rationality](#bounded_rationality)

### Agent-based model { #agent_based_model }

Korean: **행위자 기반 모형**

A model of many individual agents, each with its own state and rules, whose interactions produce the behaviour of the whole. System dynamics works with aggregate stocks instead.

Related: [system dynamics](#system_dynamics), [model](#model)

### Language model { #language_model }

Korean: **언어 모형** · First used in: [practice guide 2](guides.md)

A model of text, such as Claude, that can draft a model from a description or make the decisions in a game. `moniac.llm` runs and checks the models it writes before accepting them.

Related: [decision game](#decision_game), [model](#model)

## Data and validation { #validation }

Textbook chapters 13–14.

### Time series { #time_series }

Korean: **시계열**

Observations of a variable at successive times, such as yearly population. moniac takes them as pandas Series for data variables, calibration and fit statistics.

Related: [data variable](#data_variable), [calibration](#calibration), [goodness of fit](#goodness_of_fit)

### Reference mode { #reference_mode }

Korean: **기준 행태**

The pattern of behaviour over time that a model should explain, sketched from data or from description before modelling starts.

Related: [behaviour mode](#behaviour_mode), [behaviour reproduction test](#behaviour_reproduction_test), [validation](#validation)

### Validation { #validation }

Korean: **검증** · First used in: [practice guide 3](guides.md)

Building confidence that a model is fit for its purpose by testing its structure and its behaviour. A good fit to data alone does not validate a model.

Related: [structural validation](#structural_validation), [behaviour reproduction test](#behaviour_reproduction_test), [extreme conditions test](#extreme_conditions_test), [time step test](#time_step_test)

### Structural validation { #structural_validation }

Korean: **구조 검증** · First used in: [practice guide 3](guides.md)

Checking that a model's structure agrees with what is known about the real system: units, conservation of material, causal links and behaviour under extreme conditions.

Related: [validation](#validation), [unit check](#unit_check), [extreme conditions test](#extreme_conditions_test)

### Behaviour reproduction test { #behaviour_reproduction_test }

Korean: **행태 재현 시험**

Checking whether a model reproduces the reference mode and historical data, with fit statistics such as R² and Theil's statistics.

Related: [validation](#validation), [reference mode](#reference_mode), [goodness of fit](#goodness_of_fit), [Theil statistics](#theil_statistics)

### Extreme conditions test { #extreme_conditions_test }

Korean: **극단 조건 시험**

Running a model with inputs at extreme values, such as zero or ten times normal, to check that it still behaves plausibly. `mn.extreme_conditions` sets each constant to both extremes in turn.

Related: [structural validation](#structural_validation), [validation](#validation)

## Economics { #economics }

### Capital accumulation { #capital_accumulation }

Korean: **자본 축적** · First used in: [practice guide 1](guides.md)

The growth of the capital stock through investment net of depreciation: dK/dt = investment − depreciation.

Related: [depreciation](#depreciation), [saving rate](#saving_rate), [golden rule](#golden_rule), [stock](#stock)

### Depreciation { #depreciation }

Korean: **감가상각** · First used in: [practice guide 1](guides.md)

The loss of capital through wear and obsolescence, usually a fixed fraction of the capital stock per year. It is an outflow of capital.

Related: [capital accumulation](#capital_accumulation), [outflow](#outflow)

### Saving rate { #saving_rate }

Korean: **저축률** · First used in: [practice guide 1](guides.md)

The fraction of income that is saved. Growth models such as Solow's assume that saving is invested.

Related: [capital accumulation](#capital_accumulation), [golden rule](#golden_rule)

### Diminishing returns { #diminishing_returns }

Korean: **수확 체감** · First used in: [practice guide 1](guides.md)

The property that each additional unit of an input adds less output than the one before, as with capital in Y = A·K^α when α < 1. It makes growth that relies on adding capital slow down.

Related: [capital accumulation](#capital_accumulation), [golden rule](#golden_rule), [nonlinearity](#nonlinearity)

### Golden rule { #golden_rule }

Korean: **황금률** · First used in: [practice guide 2](guides.md)

The saving rate that gives the highest consumption per worker in the steady state. In the Solow model with Cobb–Douglas production it equals the capital share α (Phelps, 1961).

Related: [saving rate](#saving_rate), [capital share](#capital_share), [steady state](#steady_state)

### Capital share { #capital_share }

Korean: **자본소득분배율** · First used in: [practice guide 2](guides.md)

The share of income paid to capital, α in a Cobb–Douglas production function.

Related: [wage share](#wage_share), [golden rule](#golden_rule)

### Wage share { #wage_share }

Korean: **노동소득분배율**

The share of income paid as wages. In the Goodwin model it cycles together with the employment rate.

Related: [employment rate](#employment_rate), [capital share](#capital_share), [Phillips curve](#phillips_curve)

### Employment rate { #employment_rate }

Korean: **고용률** · First used in: [practice guide 2](guides.md)

Employment as a fraction of the labour force, which is one minus the unemployment rate. Statistics Korea's employment rate divides by the population aged 15 and over instead, so the two differ.

Related: [wage share](#wage_share), [Phillips curve](#phillips_curve), [business cycle](#business_cycle)

### Phillips curve { #phillips_curve }

Korean: **필립스 곡선**

The relationship between unemployment and the growth of wages or prices. In the Goodwin model wages grow faster the higher the employment rate.

Related: [employment rate](#employment_rate), [wage share](#wage_share)

### Multiplier { #multiplier }

Korean: **승수** · First used in: [practice guide 1](guides.md)

The ratio of the total change in income to the change in spending that caused it. It exceeds one because spending becomes someone else's income; in a causal loop diagram it is a reinforcing loop through consumption.

Related: [reinforcing loop](#reinforcing_loop), [simultaneous equations](#simultaneous_equations), [business cycle](#business_cycle)

### Business cycle { #business_cycle }

Korean: **경기 순환**

Recurring expansions and contractions of output and employment. System dynamics explains cycles endogenously, through delays in inventories, investment or credit.

Related: [oscillation](#oscillation), [delay](#delay), [employment rate](#employment_rate), [debt ratio](#debt_ratio)

### Debt ratio { #debt_ratio }

Korean: **부채 비율** · First used in: [practice guide 2](guides.md)

Debt divided by output or income. In the Keen–Minsky model a debt ratio that keeps rising ends in a crisis.

Related: [business cycle](#business_cycle), [stock](#stock), [debt dynamics](#debt_dynamics)

### Debt dynamics { #debt_dynamics }

Korean: **부채 동학**

How debt and the debt ratio change over time. Debt grows by new borrowing and by interest on the debt there is, and the ratio settles only when income grows faster than the interest rate.

Related: [debt ratio](#debt_ratio), [exponential growth](#exponential_growth), [reinforcing loop](#reinforcing_loop)

### Stock-flow consistent model { #sfc_model }

Korean: **저량-유량 일관 모형**

A macroeconomic model in which every flow leaves one sector and enters another and every financial asset is another sector's liability, so the accounts always balance. Godley and Lavoie's SIM is the simplest example.

Related: [stock](#stock), [flow](#flow), [simultaneous equations](#simultaneous_equations)
