# How-to guides

A how-to guide takes one task from start to finish. Each assumes you have done
[Getting started](../getting-started.md), and its code runs as written.

| Guide | Task |
|---|---|
| [Get API keys for the data services](data-keys.md) | Get a free key from FRED, ECOS or KOSIS, hand it to moniac, and read the errors a service can give |
| [Load statistics and calibrate a model](calibrate.md) | Download a series from FRED, the World Bank, ECOS or KOSIS, fit constants to it and read the fit statistics |
| [Choose an integrator and a time step](integrator.md) | Pick Euler, `rk4` or an adaptive solver and a `dt`, and check the choice with `dt_test` |
| [Import a Vensim, Stella or XMILE model](import-vensim.md) | Read a `.mdl` or XMILE file, see what the import covers, check the result step by step, and write XMILE |
| [Run a decision game in class](classroom-game.md) | Let students play the stock management game, collect their logs and compare them with decision rules |
| [Use the studio](studio.md) | Try values with sliders, run thought experiments, keep runs, save the layout and stop the server |
| [Common errors and what they mean](errors.md) | Parse errors, equation errors, algebraic loops, unit problems and NaN warnings, with fixes |

The [Python guide](../python.md) covers the whole API in the order of a study, and the
[explanation pages](../explanation/index.md) say why moniac works the way it does.
