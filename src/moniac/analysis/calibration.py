"""Calibration: fit constants so the simulation reproduces observed data."""

from __future__ import annotations

import html
import warnings
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from ..core.symbolic import plain
from ..data.timeutil import time_values
from ..errors import ModelError
from .validation import fit_table

_PENALTY = 1e6


@dataclass
class CalibrationResult:
    """What :func:`calibrate` found.

    Attributes
    ----------
    params:
        The estimates, ``{name: value}``.
    success, message, nfev:
        Whether the optimiser converged, its message and the number of model runs.
    cost:
        The final value of the (normalised) sum of squared errors.
    stats:
        Fit statistics per target variable (``fit_table``).
    simulated, observed:
        The run with the estimates and the data it was fitted to.
    model, method, bounds:
        The model, the optimiser and the bounds used.
    """

    params: dict
    success: bool
    cost: float
    stats: pd.DataFrame
    simulated: pd.DataFrame
    observed: pd.DataFrame
    model: object
    method: str
    nfev: int
    message: str = ""
    bounds: dict = field(default_factory=dict)

    def plot(self, **kwargs):
        """Simulated lines against the data points, one panel per target."""
        from ..viz.plot import plot_fit

        return plot_fit(self.simulated, self.observed, list(self.stats.index), **kwargs)

    def __repr__(self) -> str:
        p = ", ".join(f"{k}={v:.6g}" for k, v in self.params.items())
        return f"<Calibration {'ok' if self.success else 'not converged'} ({self.method}, {self.nfev} runs): {p}>"

    def _repr_html_(self) -> str:
        p = pd.Series(self.params, name="estimate").to_frame()
        p["lower"] = [self.bounds.get(k, (np.nan, np.nan))[0] for k in p.index]
        p["upper"] = [self.bounds.get(k, (np.nan, np.nan))[1] for k in p.index]
        cols = [c for c in ("n", "rmse", "mape", "R2", "UM", "US", "UC") if c in self.stats.columns]
        return (
            f"<div><p><b>{html.escape(repr(self))}</b></p>{p._repr_html_()}"
            f"{self.stats[cols].astype(float).round(4)._repr_html_()}</div>"
        )


def _bounds(params: dict) -> tuple[list[str], np.ndarray, np.ndarray, np.ndarray | None]:
    names, lo, hi, x0 = [], [], [], []
    has_x0 = False
    for name, spec in params.items():
        spec = tuple(spec)
        if len(spec) not in (2, 3):
            raise ModelError(f"bounds for '{name}' must be (low, high) or (low, high, start)")
        names.append(name)
        lo.append(float(spec[0]))
        hi.append(float(spec[1]))
        if len(spec) == 3:
            x0.append(float(spec[2]))
            has_x0 = True
        else:
            x0.append(np.nan)
    return names, np.array(lo), np.array(hi), (np.array(x0) if has_x0 else None)


def calibrate(
    model,
    data,
    params: dict,
    *,
    targets: dict | None = None,
    weights: dict | None = None,
    normalize: bool = True,
    method: str = "least_squares",
    seed: int | None = 0,
    maxiter: int | None = None,
    popsize: int = 15,
    run_kwargs: dict | None = None,
) -> CalibrationResult:
    """Estimate constants by fitting the model to data.

    Parameters
    ----------
    data:
        DataFrame (or Series) indexed by time — numbers in model time or dates
        (converted to decimal years).
    params:
        ``{"name": (low, high)}`` or ``(low, high, start)``.
    targets:
        ``{"model_variable": "data_column"}``; by default every data column
        that is also a model variable.
    weights:
        Relative weight per target variable.
    normalize:
        Divide each target's errors by the standard deviation of its data so
        series of different scale count equally.
    method:
        ``"least_squares"`` (local, fast), ``"differential_evolution"``
        (global; all candidates of a generation run as one ensemble) or
        ``"nelder-mead"``.
    """
    params = plain(params)
    targets = plain(targets)
    weights = plain(weights)
    from scipy import optimize

    obs = data.to_frame(data.name or "value") if isinstance(data, pd.Series) else data.copy()
    obs.index = pd.Index(time_values(obs.index), name="time")
    targets = dict(targets or {c: c for c in obs.columns if c in model.elements})
    if not targets:
        raise ModelError(
            "no data column matches a model variable; pass targets={'model_var': 'column'}"
        )
    run_kwargs = dict(run_kwargs or {})
    names, lo, hi, x0 = _bounds(params)
    defaults = model.params
    start = np.array([defaults.get(n, np.nan) for n in names])
    if x0 is not None:
        start = np.where(np.isnan(x0), start, x0)
    start = np.where(np.isnan(start) | (start < lo) | (start > hi), (lo + hi) / 2, start)

    series = []
    for var, col in targets.items():
        frame = obs[[col]].dropna()
        t = frame.index.to_numpy(dtype=float)
        y = frame[col].to_numpy(dtype=float)
        scale = float(np.std(y)) if normalize else 1.0
        if not scale:
            scale = float(np.mean(np.abs(y))) or 1.0
        w = float((weights or {}).get(var, 1.0)) ** 0.5
        series.append((var, t, y, scale, w))

    def residuals_from(df) -> np.ndarray:
        parts = []
        tt = df.index.to_numpy(dtype=float)
        for var, t, y, scale, w in series:
            sim = np.interp(t, tt, df[var].to_numpy(dtype=float))
            r = (sim - y) / scale * w
            parts.append(np.where(np.isfinite(r), r, _PENALTY))
        return np.concatenate(parts)

    nfev = 0

    def residuals(theta) -> np.ndarray:
        nonlocal nfev
        nfev += 1
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            df = model.run(dict(zip(names, theta)), **run_kwargs)
        return residuals_from(df)

    def sse(theta) -> float:
        r = residuals(theta)
        return float(r @ r)

    method_l = method.lower()
    if method_l == "least_squares":
        sol = optimize.least_squares(
            residuals, start, bounds=(lo, hi), x_scale="jac", max_nfev=maxiter
        )
        best, success, message = sol.x, bool(sol.success), str(sol.message)
    elif method_l in ("differential_evolution", "de", "global"):

        def cost_vectorized(thetas):
            nonlocal nfev
            thetas = np.atleast_2d(thetas)
            nfev += thetas.shape[1]
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                ens = model.run({n: thetas[i] for i, n in enumerate(names)}, **run_kwargs)
            costs = np.zeros(ens.n_runs)
            for var, t, y, scale, w in series:
                data = ens.values[:, ens._index(var), :]
                sim = np.stack(
                    [np.interp(t, ens.times, data[:, j]) for j in range(ens.n_runs)], axis=1
                )
                r = (sim - y[:, None]) / scale * w
                r = np.where(np.isfinite(r), r, _PENALTY)
                costs += np.sum(r**2, axis=0)
            return costs

        sol = optimize.differential_evolution(
            cost_vectorized,
            list(zip(lo, hi)),
            seed=seed,
            maxiter=maxiter or 200,
            popsize=popsize,
            vectorized=True,
            updating="deferred",
            polish=False,
            tol=1e-8,
        )
        local = optimize.least_squares(residuals, sol.x, bounds=(lo, hi), x_scale="jac")
        best = local.x if float(local.cost * 2) <= float(sol.fun) else sol.x
        success, message = bool(sol.success), str(sol.message)
    elif method_l in ("nelder-mead", "nelder_mead", "simplex"):
        sol = optimize.minimize(
            sse,
            start,
            method="Nelder-Mead",
            bounds=list(zip(lo, hi)),
            options={"maxiter": maxiter or 2000, "xatol": 1e-8, "fatol": 1e-12},
        )
        best, success, message = sol.x, bool(sol.success), str(sol.message)
    else:
        raise ValueError(f"unknown method {method!r}")
    best = np.clip(best, lo, hi)
    fitted = model.copy()
    fitted.set(**{n: float(v) for n, v in zip(names, best)})
    simulated = fitted.run(**run_kwargs)
    observed = obs.rename(columns={col: var for var, col in targets.items()})
    stats = fit_table(simulated, observed[list(targets)], list(targets))
    return CalibrationResult(
        params={n: float(v) for n, v in zip(names, best)},
        success=success,
        cost=sse(best),
        stats=stats,
        simulated=simulated,
        observed=observed[list(targets)],
        model=fitted,
        method=method_l,
        nfev=nfev,
        message=message,
        bounds={n: (float(a), float(b)) for n, a, b in zip(names, lo, hi)},
    )
