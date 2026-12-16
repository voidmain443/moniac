"""Model validation helpers.

* :func:`fit_stats` — error statistics and the Theil decomposition of mean
  squared error (Sterman 1984): bias (U^M), unequal variation (U^S) and
  unequal covariation (U^C); the three shares sum to 1.
* :func:`dt_test` — integration-error test: halve ``dt`` and compare.
* :func:`extreme_conditions` — run extreme parameter values and flag NaN,
  infinity and negative stocks.
"""

from __future__ import annotations

import warnings
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, cast

import numpy as np
import pandas as pd

from ..core.frames import output, to_pandas
from ..core.integrator import ADAPTIVE
from ..core.symbolic import plain
from ..core.timeutil import time_values
from ..errors import SimulationError
from ..i18n import msg

if TYPE_CHECKING:
    from numpy.typing import ArrayLike

    from ..core.model import Model


def fit_stats(simulated: ArrayLike, observed: ArrayLike) -> dict:
    """Fit statistics for two equally long sequences (NaN pairs are dropped)."""
    s = np.asarray(simulated, dtype=float)
    a = np.asarray(observed, dtype=float)
    ok = np.isfinite(s) & np.isfinite(a)
    s, a = s[ok], a[ok]
    n = len(s)
    if n == 0:
        return {"n": 0}
    err = s - a
    mse = float(np.mean(err**2))
    sd_s, sd_a = float(np.std(s)), float(np.std(a))
    r = float(np.corrcoef(s, a)[0, 1]) if sd_s > 0 and sd_a > 0 else float("nan")
    sst = float(np.sum((a - a.mean()) ** 2))
    nonzero = a != 0
    out = {
        "n": n,
        "rmse": mse**0.5,
        "mae": float(np.mean(np.abs(err))),
        "mape": float(np.mean(np.abs(err[nonzero] / a[nonzero])) * 100)
        if nonzero.any()
        else float("nan"),
        "bias": float(s.mean() - a.mean()),
        "r": r,
        "R2": 1 - float(np.sum(err**2)) / sst if sst > 0 else float("nan"),
        "theil_u": mse**0.5
        / (float(np.sqrt(np.mean(s**2))) + float(np.sqrt(np.mean(a**2))) or 1.0),
    }
    if mse > 0:
        out["UM"] = (s.mean() - a.mean()) ** 2 / mse
        out["US"] = (sd_s - sd_a) ** 2 / mse
        out["UC"] = 2 * (1 - (r if np.isfinite(r) else 0.0)) * sd_s * sd_a / mse
    else:
        out["UM"] = out["US"] = out["UC"] = 0.0
    return {k: (v if k == "n" else float(v)) for k, v in out.items()}


def _observed_frame(observed) -> pd.DataFrame:
    observed = to_pandas(observed)
    if isinstance(observed, pd.Series):
        observed = observed.to_frame(observed.name or "value")
    return observed


def fit_table(
    simulated: pd.DataFrame,
    observed: pd.DataFrame | pd.Series,
    columns: Sequence[str] | None = None,
) -> pd.DataFrame:
    """Fit statistics per variable: simulation interpolated at the data times.

    Both tables may be pandas, polars or pyarrow.
    """
    columns = plain(columns)
    simulated = to_pandas(simulated)
    obs = _observed_frame(observed)
    cols = (
        list(columns) if columns is not None else [c for c in obs.columns if c in simulated.columns]
    )
    t_sim = simulated.index.to_numpy(dtype=float)
    t_obs = time_values(obs.index)
    rows = {}
    for c in cols:
        inside = (t_obs >= t_sim[0] - 1e-9) & (t_obs <= t_sim[-1] + 1e-9)
        sim = np.interp(t_obs[inside], t_sim, simulated[c].to_numpy(dtype=float))
        rows[c] = fit_stats(sim, obs[c].to_numpy(dtype=float)[inside])
    return output(pd.DataFrame(rows).T)


def dt_test(
    model: Model,
    factor: int = 2,
    columns: Sequence[str] | None = None,
    params: Mapping | None = None,
    tolerance: float = 0.01,
    **run_kwargs,
) -> pd.DataFrame:
    """Integration-error test: rerun with ``dt / factor`` and compare.

    Returns the largest change relative to each variable's range; ``ok`` is
    True when it stays below ``tolerance``.

    The test is for the fixed-step methods (``euler``, ``rk2``, ``rk4``). An adaptive
    method (``rk45`` and the others) chooses its own steps, so a smaller ``dt`` only
    changes the times it reports; the test raises :class:`~moniac.SimulationError` for
    one. Compare two adaptive methods instead.
    """
    method = str(run_kwargs.get("method") or model.method or "euler").lower()
    if method in ADAPTIVE:
        raise SimulationError(msg("dt_test_adaptive", method=method))
    columns = plain(columns)
    params = plain(params)
    base = cast(pd.DataFrame, model.run(params, **run_kwargs))
    dt = base.attrs.get("dt", model.dt)
    fine = model.run(
        params,
        dt=dt / factor,
        saveper=dt / factor,
        **{k: v for k, v in run_kwargs.items() if k not in ("dt", "saveper")},
    )
    fine = cast(pd.DataFrame, fine)
    cols = list(columns) if columns is not None else list(base.columns)
    t = base.index.to_numpy(dtype=float)
    out = {}
    for c in cols:
        b = base[c].to_numpy(dtype=float)
        f = np.interp(t, fine.index.to_numpy(dtype=float), fine[c].to_numpy(dtype=float))
        span = float(np.nanmax(np.abs(b))) or 1.0
        change = float(np.nanmax(np.abs(f - b))) / span
        out[c] = {"max_relative_change": change, "ok": change < tolerance}
    return output(pd.DataFrame(out).T)


def extreme_conditions(
    model: Model, cases: dict | None = None, factor: float = 10.0, **run_kwargs
) -> pd.DataFrame:
    """Run extreme cases and report NaN/infinite values and negative stocks.

    ``cases`` maps a case name to parameter overrides. By default every
    constant is set to 0 and to ``factor`` times its value.
    """
    cases = plain(cases)
    if cases is None:
        cases = {}
        for name, value in model.params.items():
            cases[f"{name}=0"] = {name: 0.0}
            cases[f"{name}×{factor:g}"] = {name: value * factor if value else factor}
    rows = []
    stocks = set(model.stocks)
    for case, params in cases.items():
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            try:
                df = cast(pd.DataFrame, model.run(params, **run_kwargs))
            except Exception as exc:  # report, keep going
                rows.append({"case": case, "variable": "", "problem": f"error: {exc}"})
                continue
        for c in df.columns:
            v = df[c].to_numpy(dtype=float)
            if not np.all(np.isfinite(v)):
                rows.append({"case": case, "variable": c, "problem": "NaN/inf"})
            elif c in stocks and np.nanmin(v) < -1e-9 * max(1.0, float(np.nanmax(np.abs(v)))):
                rows.append(
                    {
                        "case": case,
                        "variable": c,
                        "problem": f"negative stock (min {np.nanmin(v):.4g})",
                    }
                )
    return output(pd.DataFrame(rows, columns=["case", "variable", "problem"]))
