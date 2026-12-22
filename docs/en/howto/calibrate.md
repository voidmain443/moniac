# Load statistics and calibrate a model

This guide fits the constants of a model to an observed series and then judges the fit:
first on the years used for the fit, then on years held back. The example is a logistic
model of Korea's population, fitted to the World Bank series for 1960–1999 and tested on
2000–2024.

```python
import pandas as pd

import moniac as mn
```

## Get the data

The data connectors return pandas objects. The World Bank needs no key. FRED, the Bank of
Korea (ECOS) and Statistics Korea (KOSIS) give each person a free key of their own, and
moniac ships none.

| Source | Function | Returns | Key |
|---|---|---|---|
| FRED | `mn.data.fred(series_id, start, end)` | Series indexed by date | `FRED_API_KEY` |
| World Bank | `mn.data.worldbank(indicator, country, start, end)` | Series indexed by year | none |
| Bank of Korea ECOS | `mn.data.ecos(stat_code, cycle, start, end, *items)` | Series indexed by period | `ECOS_API_KEY` |
| Statistics Korea KOSIS | `mn.data.kosis(org_id, tbl_id, ...)` | DataFrame of the table's rows | `KOSIS_API_KEY` |

```python
population = mn.data.worldbank("SP.POP.TOTL", "KOR", 1960, 2024)   # people, by year
gdp = mn.data.fred("GDPC1", start="1990-01-01")                      # US real GDP, quarterly
```

Set the keys as environment variables before Python starts, for example
`export FRED_API_KEY=...` in the shell, or pass one to the function as `api_key=`.
[Get API keys for the data services](data-keys.md) says where each key comes from, how to
set it on each system and in a notebook, and what moniac does with it. For a first try,
ECOS also accepts `api_key="sample"`, which returns at most ten rows.

```python
base_rate = mn.data.ecos("722Y001", "M", "202001", "202412", "0101000")  # BOK base rate, monthly

rows = mn.data.kosis("101", "DT_1B040A3", itm_id="T20", start="2015", end="2024")
national = rows[rows["C1_NM"] == "전국"].set_index("PRD_DE")["DT"]       # resident population
national.index = national.index.astype(int)
```

KOSIS tables differ a lot from one another, so `kosis` returns the rows as they come:
`PRD_DE` is the period, `DT` the value and the `C1_NM`, `C2_NM` ... columns name the
categories. Pick the rows you need and index them by period, as above. A service that does
not answer raises `mn.data.DataSourceError` after three attempts. A service that refuses
the request, for example because it does not know the key, raises it at once: the message
carries the service's explanation, and `error.status` the HTTP status. The
[table of these errors](data-keys.md#errors-and-what-to-do) says what to do about each.

Without a FRED key, download the series as a CSV file from its page on the FRED site with
a browser and read the file with pandas:
`pd.read_csv("GDPC1.csv", index_col=0, parse_dates=True)["GDPC1"]` is also a Series indexed
by date.

This product uses the FRED® API but is not endorsed or certified by the Federal Reserve Bank of St. Louis. Whoever calls `mn.data.fred` uses that API and is bound by the
[FRED® API Terms of Use](https://fred.stlouisfed.org/docs/api/terms_of_use.html). Every service has terms for its data, and FRED's
restrict storing and passing on what its API returns: read the terms of a service before
you keep or share a download.

Save what you downloaded, where the terms of the service allow it, so the analysis runs
offline and gives the same numbers next time:
`population.rename("population").to_csv("korea_population.csv")`. The repository ships
that snapshot of a World Bank series in `examples/data/`, and the rest of this guide
reads it.

## Line the data up with the model

`calibrate` takes a DataFrame indexed by time. Each column named like a model variable is a
target; `targets={"population": "pop_total"}` pairs a variable with a column of another
name. The index holds numbers in model time, or dates, which become decimal years
(1 July 2020 is about 2020.5), so a model fitted to dated data runs in years.

```python
data = pd.read_csv("examples/data/korea_population.csv", index_col="year")
fit_years = data.loc[:1999]      # fit to 1960–1999
test_years = data.loc[2000:]     # keep 2000–2024 to test the fit
```

Keep the data inside the run's time span. `calibrate` compares each data point with the run
at that time, and it leaves out the points before the start or after the stop, with a
warning that gives their number.

## Build the model

```python
korea = mn.Model("korea", start=1960, stop=2024, dt=0.25, time_unit="year")
initial = korea.const("initial_population", 25e6, unit="people")
rate = korea.const("growth_rate", 0.03, unit="1/year")
capacity = korea.const("capacity", 55e6, unit="people")
people = korea.stock("population", initial, unit="people")
korea.flow(
    "net_growth", rate * people * (1 - people / capacity), target=people, unit="people/year"
)
korea.check()                    # [] before fitting: units and structure are consistent
```

The stock is called `population`, like the data column, so it is the target.

## Calibrate

Give each constant to estimate a range, `(low, high)`, or a range and a starting value,
`(low, high, start)`:

```python
fit = mn.calibrate(
    korea, fit_years, {rate: (0.005, 0.1), capacity: (30e6, 100e6), initial: (20e6, 30e6)}
)
fit                  # <Calibration ok (least_squares, 41 runs): growth_rate=0.0516571, ...>
fit.success          # True when the optimiser converged
fit.params           # the estimates
fit.plot()           # the fitted run against the data points
```

The default method, `least_squares`, is a fast local search that starts from the model's
own values. When those are far from the answer, `method="differential_evolution"` searches
the whole range: it runs every generation of candidates as one ensemble and polishes the
best one with a local search. Here it needs about 4,000 runs against 41 and finds the same
estimates. With several targets, each target's errors are divided by the standard deviation
of its data, so series of different size count equally; `weights={"population": 2}`
changes the balance and `normalize=False` turns the scaling off.

## Read the fit statistics

`fit.stats` has one row per target:

```python
fit.stats.round(4)
```

| Column | Meaning |
|---|---|
| `n` | Data points compared |
| `rmse`, `mae` | Root mean square and mean absolute error, in the variable's unit |
| `mape` | Mean absolute percentage error, in percent |
| `bias` | Mean of the run minus mean of the data |
| `r`, `R2` | Correlation, and the share of the data's variance the run explains |
| `theil_u` | Theil's inequality coefficient: 0 is a perfect fit |
| `UM`, `US`, `UC` | Shares of the mean squared error due to bias, unequal variation and unequal covariation; they sum to 1 |

The last three are Theil's decomposition, which Sterman (1984) proposed for judging the
historical fit of system dynamics models. A large `UM` means the run is off on average,
which points to a parameter or a structure that shifts the level. A large `US` means the
run varies more or less than the data, for example a trend that is too steep or a cycle
whose amplitude is wrong. When the error is small and most of it is in `UC`, the run
follows the data and what remains is point-to-point noise that the model is not meant to
reproduce.

For 1960–1999 the fit is close: the mean absolute percentage error is about 0.3%, R² is
above 0.999 and nearly all of the error (`UC` ≈ 0.999) is unsystematic.

## Test the fit on held-back years

`fit.model` is a copy of the model with the estimates set. Run it over the whole period
and compare it with the years the fit did not see:

```python
run = fit.model.run()
run.sd.fit(test_years).round(4)            # the same statistics for 2000–2024
```

Out of sample the percentage error is still small, about 1.3%, but its composition has
changed: about 80% of it is bias (`UM`). The fitted run stays below the data in every year
from 2000 to 2024, by up to 1.2 million people. The logistic curve fitted to 1960–1999
levels off sooner than the population did. A fit that is close in sample and biased out of
sample points to the structure (a constant growth rate and capacity, while fertility and
life expectancy changed), not to the optimiser.

`mn.fit_table(run, data)` gives the same table for any run and any data, and
`fit.model.save("korea_population.md")` keeps the calibrated model as a model file.

## Dated data

Data indexed by dates, such as a FRED series, needs no conversion. This model of US real
GDP runs in years from 1990, and the quarterly dates become 1990.0, 1990.25 and so on:

```python
gdp = mn.data.fred("GDPC1", start="1990-01-01", end="2019-12-31")  # billions of 2017 dollars

us = mn.Model("us_gdp", start=1990, stop=2020, dt=0.25, time_unit="year")
growth = us.const("growth_rate", 0.02, unit="1/year")
start_level = us.const("initial_gdp", 9000, unit="billion_dollars")
output = us.stock("gdp", start_level, unit="billion_dollars")
us.flow("gdp_growth", growth * output, target=output, unit="billion_dollars/year")

us_fit = mn.calibrate(
    us, gdp.rename("gdp").to_frame(), {growth: (0, 0.1), start_level: (5000, 15000)}
)
us_fit.stats
```

The run stops at 2020, after the last quarter of 2019, so every data point lies inside it.

## Reference

Sterman, J. D. (1984). Appropriate summary statistics for evaluating the historical fit of
system dynamics models. *Dynamica*, 10(2), 51–66.

The [Python guide](../python.md#fit-the-model-to-data) shows `calibrate` next to
`optimize` and `backcast`, and practice guide 3 in the [practice guides](../guides.md) uses a
calibrated model to compare policies.
