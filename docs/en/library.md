# Model library

Every model in the library is a Markdown file in `src/moniac/library/models/`. Each has its
source, labels in English and Korean, and thought experiments declared in its front
matter. A test reproduces a published or analytic result for each model.

```python
import moniac as mn

mn.library.catalog()                    # this list as a DataFrame
m = mn.load("solow_growth")
m.experiments                           # the thought experiments, as written in the file
m.experiment("golden_rule").plot("consumption")
print(mn.library.read("solow_growth"))  # the model document itself
```


## Population growth

`population` · Behaviour: exponential growth

Births form a reinforcing loop and deaths a balancing loop. The difference between the birth rate and the death rate is the exponential growth rate.

Thought experiments:

- `replacement`: What does the population do when the birth rate equals the death rate (1/lifetime)?
- `longer_life`: How much larger is the population after 100 years if the average lifetime rises from 50 to 80 years?

Sources:

- Sterman, J. D. (2000). Business Dynamics: Systems Thinking and Modeling for a Complex World. Irwin/McGraw-Hill.

## Bathtub

`bathtub` · Behaviour: goal seeking (first-order)

A stock accumulates the difference between its inflow and outflow. When the outflow is proportional to the level, the water approaches inflow × drain time exponentially.

Thought experiments:

- `open_faucet`: If the faucet opens from 5 to 8 liters a minute at minute 10, how high does the water rise, and how fast?

Sources:

- Sweeney, L. B., & Sterman, J. D. (2000). Bathtub dynamics: Initial results of a systems thinking inventory. System Dynamics Review, 16(4), 249–286. https://doi.org/10.1002/sdr.198

## Bass diffusion model

`bass_diffusion` · Behaviour: S-shaped growth

Adoption of a new product comes from advertising (innovation coefficient p) and word of mouth (imitation coefficient q). Word of mouth is a reinforcing loop and the shrinking pool of potential adopters a balancing loop, so cumulative adoption follows an S-curve.

Thought experiments:

- `more_advertising`: If advertising effectiveness (p) doubles, how many years earlier do sales peak?
- `weak_word_of_mouth`: How does the diffusion curve change in a market with weak word of mouth (q)?

Sources:

- Bass, F. M. (1969). A new product growth for model consumer durables. Management Science, 15(5), 215–227. https://doi.org/10.1287/mnsc.15.5.215

## Solow growth model

`solow_growth` · Behaviour: convergence (goal seeking)

Capital per worker grows with investment and is diluted by depreciation and population growth. Diminishing returns make it converge to a steady state, so the saving rate changes the level of income but not its long-run growth rate.

Thought experiments:

- `golden_rule`: If the saving rate rises from 20% to the golden-rule level of 30%, what happens to long-run consumption and growth?
- `over_saving`: With a 50% saving rate, is long-run consumption lower than with the default 20%?

Sources:

- Solow, R. M. (1956). A contribution to the theory of economic growth. The Quarterly Journal of Economics, 70(1), 65–94. https://doi.org/10.2307/1884513

## Goodwin growth cycle

`goodwin_cycle` · Behaviour: sustained oscillation (predator-prey)

Rising employment pushes up wages, which squeezes profits and investment; growth slows and employment falls again. The wage share and the employment rate cycle without damping, on an orbit set by the initial values.

Thought experiments:

- `faster_productivity`: If productivity growth rises from 2% to 3% a year, where does the centre of the cycle move?
- `from_the_centre`: Does the economy move at all if it starts at the centre of the cycle (employment 0.84, wage share 0.82)?

Sources:

- Goodwin, R. M. (1967). A growth cycle. In C. H. Feinstein (Ed.), Socialism, Capitalism and Economic Growth (pp. 54–58). Cambridge University Press.

## Keen's Minsky model

`keen_minsky` · Behaviour: damped cycles or debt explosion

Goodwin's model with corporate debt. When the profit share is high, firms invest more than their profits and borrow the difference. Depending on where it starts, the economy either converges to a good equilibrium or the debt ratio grows without bound while the wage share and employment collapse.

Thought experiments:

- `debt_crisis`: If initial employment is 70% instead of 75%, does the economy still return to the good equilibrium?
- `higher_rates`: What happens to the debt ratio and employment if the interest rate rises from 3% to 5%?

Sources:

- Keen, S. (1995). Finance and economic breakdown: Modeling Minsky's 'financial instability hypothesis'. Journal of Post Keynesian Economics, 17(4), 607–635. https://doi.org/10.1080/01603477.1995.11490053
- Grasselli, M. R., & Costa Lima, B. (2012). An analysis of the Keen model for credit expansion, asset price bubbles and financial fragility. Mathematics and Financial Economics, 6(3), 191–210. https://doi.org/10.1007/s11579-012-0071-8
- Minsky, H. P. (1986). Stabilizing an Unstable Economy. Yale University Press.

## Godley–Lavoie model SIM

`godley_lavoie_sim` · Behaviour: convergence (accounting identity)

The simplest stock-flow consistent (SFC) model, with only government spending, taxes and household money. The government deficit equals household saving in every period, and income converges to government spending ÷ tax rate.

Thought experiments:

- `fiscal_expansion`: If government spending rises from 20 to 25 from period 10, how far do income and government debt rise?
- `higher_taxes`: How much do long-run income and consumption fall if the tax rate rises from 20% to 25%?

Sources:

- Godley, W., & Lavoie, M. (2007). Monetary Economics: An Integrated Approach to Credit, Money, Income, Production and Wealth. Palgrave Macmillan. Chapter 3.

## Stock management (one stage of the beer game)

`stock_management` · Behaviour: oscillation (goal seeking with delays)

An inventory manager whose orders arrive weeks later. The less weight the supply line of orders already placed gets, the larger the over-ordering and the inventory oscillation. Play it yourself as a decision game.

Thought experiments:

- `full_pipeline`: If the supply line counts as much as inventory (weight 1), how much do the oscillation and the cost fall?
- `patient_manager`: Does closing inventory gaps over 6 weeks instead of 2 lower the cost?

Sources:

- Sterman, J. D. (1989). Modeling managerial behavior: Misperceptions of feedback in a dynamic decision making experiment. Management Science, 35(3), 321–339. https://doi.org/10.1287/mnsc.35.3.321
- Sterman, J. D. (1989). Misperceptions of feedback in dynamic decision making. Organizational Behavior and Human Decision Processes, 43(3), 301–335. https://doi.org/10.1016/0749-5978(89)90041-1

## Commodity prices and the capital cycle

`commodity_cycle` · Behaviour: damped oscillation (capital cycle)

High prices trigger investment in capacity that arrives only years later. Orders keep piling up on the high price in the meantime, so overcapacity and falling prices follow. How much investors count capacity already under construction (the supply line) sets the size of the cycle.

Thought experiments:

- `ignore_pipeline`: If investors ignore capacity under construction (supply line weight 0), how much larger does the price cycle get?
- `longer_construction`: How does the cycle change if construction takes 5 years instead of 3?

Sources:

- Meadows, D. L. (1970). Dynamics of Commodity Production Cycles. Wright-Allen Press.
- Sterman, J. D. (2000). Business Dynamics: Systems Thinking and Modeling for a Complex World. Irwin/McGraw-Hill.
- Chancellor, E. (Ed.). (2015). Capital Returns: Investing Through the Capital Cycle. Palgrave Macmillan.

## Retirement wealth and the sequence of returns

`retirement_wealth` · Behaviour: accumulation then depletion

With the same average return, a crash and rebound right after retirement empties savings early, while the same crash during the working years leaves more money. Once withdrawals begin, assets sold low miss the rebound.

Thought experiments:

- `crash_after_retirement`: If the same crash and rebound come at 61 instead of 45, at what age does the money run out?
- `spend_less`: Assuming the crash at 61, does cutting spending from 70 to 60 million won a year make the money last to 95?

Sources:

- Bengen, W. P. (1994). Determining withdrawal rates using historical data. Journal of Financial Planning, 7(4), 171–180.

## Market reflexivity (a teaching toy model)

`market_reflexivity` · Behaviour: damped oscillation or boom-bust cycles

A reinforcing loop (rising prices attract trend followers whose buying raises prices further) competes with a balancing loop (value investors close the gap between price and value). Above a threshold strength of trend following, a single piece of news sets off repeated booms and busts.

Thought experiments:

- `momentum_market`: If trend following strengthens from 0.8 to 1.6, what price path follows a single piece of good news?
- `reflexive_boom`: If high prices also lift fundamental value (reflexivity), how do the size and length of the boom change?

Sources:

- Soros, G. (1987). The Alchemy of Finance: Reading the Mind of the Market. Simon & Schuster.

## Migration between two regions

`regional_migration` · Behaviour: goal seeking

Every year a share of each region's people moves, and the movers choose a region by its attractiveness, which falls as the region fills. The population settles where each region keeps as many people as it draws. The model shows named dimensions, with one equation for both regions.

Thought experiments:

- `equal_amenity`: Where does the population settle when both regions are equally pleasant to live in?
- `more_mobile`: If people move twice as often, does the capital end up with a larger share, or does it only get there sooner?
- `build_in_the_provinces`: How far does the capital's share fall when the capacity of the provinces doubles?

Sources:

- Forrester, J. W. (1969). Urban Dynamics. MIT Press.
- Sterman, J. D. (2000). Business Dynamics: Systems Thinking and Modeling for a Complex World. Irwin/McGraw-Hill.

## Solow growth with a population module

`solow_population` · Behaviour: goal seeking

Two library models composed as modules. The population model gives the growth rate of the labour force that the Solow model takes as a constant, so a change in births or lifetimes moves capital and output per worker.

Thought experiments:

- `fewer_births`: The birth rate falls from 3% to 2% a year, so the labour force stops growing. Where does capital per worker settle, and what happens to total output?
- `longer_life`: The average lifetime rises from 50 to 80 years. Why does output per worker fall while total output rises?

Sources:

- Solow, R. M. (1956). A contribution to the theory of economic growth. Quarterly Journal of Economics, 70(1), 65-94.
- Sterman, J. D. (2000). Business Dynamics: Systems Thinking and Modeling for a Complex World. Irwin/McGraw-Hill.
