# Gallery

moniac draws simulation results with matplotlib and model structure as SVG diagrams in
system dynamics notation. Every picture on this page is what the code above it draws:
`scripts/make_gallery.py` runs the examples and saves the images, so the page and the
package cannot drift apart. The last section shows the studio, where the same diagram
carries sliders and a time player.

| Picture | Function | Example |
|---|---|---|
| Variables over time, with reference lines | `df.sd.plot()` | 1 |
| Runs compared, one line per parameter value | `Ensemble.plot()` | 2, 7, 9, 12 |
| Sliders that redraw the run against the default one | `Model.explore()` | 3 |
| Stock-and-flow diagram | `Model.diagram()` | 4 |
| Graphs of a run inside the diagram | `Model.diagram(run=...)` | 5 |
| Causal loop diagram | `mn.cld(...).diagram()` | 6 |
| Phase plot | `df.sd.phase()` | 8 |
| Simulation against data | `mn.calibrate(...).plot()` | 10 |
| Fan chart of a Monte Carlo ensemble | `Ensemble.plot()` | 11 |
| The model in the browser, with sliders and a time player | `Model.studio()` | studio |

Variables with different units get separate panels instead of a second y-axis. Labels,
units and legends follow the language set with `mn.set_lang`. Every example starts with
the two lines below, and later examples reuse the models made earlier (`debt`, `pop`).

```python
import moniac as mn
mn.set_lang("en")
```

## 1. A run over time and its equilibrium

One run of the household debt model. Debt approaches 400, the equilibrium that `equilibrium()` finds, drawn as the dashed line. The axis label carries the unit written in the model.

```python
debt = mn.parse("""
stock debt = 100 [USD]
flow borrowing: -> debt = new_loans [USD/year]
flow interest: -> debt = debt * interest_rate [USD/year]
flow repayment: debt -> = debt / maturity [USD/year]
const new_loans = 20 [USD/year]
const interest_rate = 0.05 [1/year]
const maturity = 10 [year]
@sim stop=50 dt=0.25 time_unit=year
""")
eq = debt.equilibrium()
debt.run().sd.plot(reference={"equilibrium": eq.stocks["debt"]})
```

![A run over time and its equilibrium](assets/gallery/01_debt_run.png)

## 2. Thought experiment: four interest rates

A list of values runs the model once per value, in one vectorised pass. Below the repayment rate (1/maturity = 0.1) debt approaches an equilibrium, which is higher and further away the higher the rate. At 12% the reinforcing loop through interest dominates and debt keeps growing.

```python
runs = debt.run({"interest_rate": [0.03, 0.06, 0.09, 0.12]})
runs.plot("debt")
```

![Thought experiment: four interest rates](assets/gallery/02_debt_rates.png)

## 3. Sliders for thought experiments

`explore()` puts each constant on a slider. In Jupyter, moving a slider re-runs the model and draws the new run over the default one, which stays in grey. The picture shows the chart after the interest rate slider moves to 0.12; `set()` does the same from code.

```python
ex = debt.explore(watch=["debt", "interest"])
ex                          # in Jupyter: the sliders and the chart
ex.set(interest_rate=0.12)  # the same as moving the slider to 0.12
```

![Sliders for thought experiments](assets/gallery/03_debt_explore.png)

## 4. Stock-and-flow diagram

`diagram()` draws the model in the notation of Vensim and Stella. Stocks are boxes, flows are pipes with a valve, and a cloud marks where a flow crosses the model boundary. Information links are curved arrows marked + or −, and every feedback loop gets an R (reinforcing) or B (balancing) marker whose arrow turns the way the loop runs. The diagram is SVG: Jupyter and VS Code show it directly and `save()` writes it to a file. `style="mermaid"` still gives the Mermaid text of earlier versions.

```python
debt.diagram()
```

![Stock-and-flow diagram](assets/gallery/04_debt_diagram.svg)

## 5. A run drawn inside the diagram

With `run=`, every stock and flow carries a small graph of its behaviour, so the structure and the behaviour it produces sit in one picture; `baseline=` adds the default run in grey. At an interest rate of 0.08 the equilibrium rises to 1,000, but with the rate this close to the repayment rate (0.1) debt approaches it slowly and is still near 670 after 50 years.

```python
debt.diagram(run=debt.run({"interest_rate": 0.08}), baseline=debt.run())
```

![A run drawn inside the diagram](assets/gallery/05_debt_diagram_run.svg)

## 6. Causal loop diagram

`mn.cld()` reads a qualitative diagram written as arrows with polarities. `loops()` finds the reinforcing loop R1 between income and consumption and the balancing loop B1 that comes back through the interest rate with a delay. `diagram()` puts the variables on a circle, keeps each loop together and marks the delayed link with two strokes.

```python
cld = mn.cld("""
income -> consumption (+)
consumption -> income (+)
interest_rate -> investment (-)
investment -> income (+)
income -> interest_rate (+, delay)
""")
cld.loops()    # R1 income → consumption → income, B1 income → interest_rate → investment → income
cld.diagram()
```

![Causal loop diagram](assets/gallery/06_cld.svg)

## 7. Solow: the saving rate and consumption per worker

After 150 years consumption per worker is highest at a saving rate of 30%, equal to the capital share (the golden rule): 1.39 against 1.34 at 20%. Saving 50% leaves less to consume, 1.24.

```python
solow = mn.load("solow_growth")
solow.run({"saving_rate": [0.1, 0.2, 0.3, 0.5]}).plot("consumption")
```

![Solow: the saving rate and consumption per worker](assets/gallery/07_solow_saving.png)

## 8. Goodwin: a phase plot

The wage share and the employment rate move round a closed orbit. High employment raises wages, higher wages cut profits and investment, and employment falls again. The orange dot marks the start and the blue dot the end.

```python
goodwin = mn.load("goodwin_cycle")
goodwin.run().sd.phase("wage_share", "employment_rate")
```

![Goodwin: a phase plot](assets/gallery/08_goodwin_phase.png)

## 9. Keen: the starting point decides the outcome

From 75% employment the economy settles at the good equilibrium, with employment near 97%. From 70% the debt ratio grows without limit and employment collapses to zero. Grasselli and Costa Lima (2012) showed this result.

```python
keen = mn.load("keen_minsky")
keen.run({"initial_employment": [0.75, 0.70]}).plot("employment_rate")
```

![Keen: the starting point decides the outcome](assets/gallery/09_keen_start.png)

## 10. Calibration: Korea's population, 1960–2024

The logistic model's parameters fitted to World Bank data. The line is the simulation and the dots are the observations; R² is 0.9994.

```python
import pandas as pd

data = pd.read_csv("examples/data/korea_population.csv", index_col="year")
pop = mn.parse("""
stock population = initial_population [people]
flow net_growth: -> population = growth_rate * population * (1 - population / capacity) [people/year]
const initial_population = 25e6 [people]
const growth_rate = 0.03 [1/year]
const capacity = 55e6 [people]
@sim start=1960 stop=2024 dt=0.25 time_unit=year
""")
fit = mn.calibrate(pop, data, {
    "growth_rate": (0.005, 0.1),
    "capacity": (30e6, 100e6),
    "initial_population": (20e6, 30e6),
})
fit.plot()
```

![Calibration: Korea's population, 1960–2024](assets/gallery/10_population_fit.png)

## 11. Monte Carlo projection: a fan chart

300 runs to 2060 draw the growth rate and the capacity from normal distributions around the estimates. The line is the median and the bands hold the central 50% and 90% of the runs. The median population in 2060 is 54.3 million.

```python
proj = pop.copy()
proj.set(**fit.params)
ens = proj.monte_carlo({
    "growth_rate": ("normal", fit.params["growth_rate"], 0.004),
    "capacity": ("normal", fit.params["capacity"], 2e6),
}, n=300, stop=2060)
ens.plot("population")
```

![Monte Carlo projection: a fan chart](assets/gallery/11_population_fan.png)

## 12. Retirement wealth: when the crash comes

In both runs the return is −35% in the crash year, and five years of rebound bring the six-year return back to the no-crash path; only the age at the crash differs. With the crash at 45, 156.8 million won (15,679 in units of 10,000 won) is left at 95. With the crash at 61, right after retirement, the money runs out at 89.

```python
retire = mn.load("retirement_wealth")
retire.run({"crash_age": [45, 61]}).plot("wealth")
```

![Retirement wealth: when the crash comes](assets/gallery/12_retirement_crash.png)

## Studio: the model in the browser

`m.studio()`, or `moniac studio <model>` in a terminal, opens the model in a page served
from your own computer (127.0.0.1; nothing leaves the machine). Every constant has a
slider in the diagram, and moving one re-runs the model at once and redraws every small
graph against the default run in grey. The play button fills the stocks and runs the
flows over time. Clicking a variable shows its chart, its equation and the variables
that drive it, and hovering a loop in the list highlights it in the diagram. A run can
be kept for comparison, a thought experiment from the model file set with one click, and
variables dragged to new places and the layout saved next to the model file.

```python
st = mn.load("stock_management").studio()   # opens http://127.0.0.1:8765
st.stop()
```

![moniac studio](assets/studio.png)
