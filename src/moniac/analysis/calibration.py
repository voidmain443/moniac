"""Calibration: fit constants so the simulation reproduces observed data."""

from __future__ import annotations

import warnings
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, cast

import numpy as np
import pandas as pd

from ..core.frames import to_pandas
from ..core.model import resolve_time
from ..core.results import Ensemble
from ..core.seeding import UNSET, Unset, resolve_rng, scipy_seed
from ..core.symbolic import plain
from ..core.timeutil import time_values
from ..errors import ModelError, SimulationWarning, shown_text
from ..i18n import msg
from ._facade import CalibrationResultFacade
from .protocol import Summary
from .validation import fit_table

if TYPE_CHECKING:
    from ..core.frames import TableLike
    from ..core.model import Model

_PENALTY = 1e6


@dataclass
class CalibrationResult(CalibrationResultFacade):
    """What :func:`calibrate` found.

    It answers the calls of every analysis result
    (:class:`~moniac.analysis.protocol.AnalysisResult`): :meth:`summary`,
    :meth:`to_frame`, :meth:`plot` and ``model``.

    Attributes
    ----------
    params:
        The estimates, ``{name: value}``; ``m.with_params(fit.params)`` gives the
        fitted model.
    success, message, nfev:
        Whether the optimiser converged, its message and the number of model runs.
    cost:
        The final value of the (normalised) sum of squared errors.
    stats:
        Fit statistics per target variable (``fit_table``).
    simulated, observed:
        The run with the estimates and the data it was fitted to. ``run`` is another
        name for ``simulated``, as in the other results.
    model:
        A copy of the model with the estimates; the model passed in is unchanged.
    method, bounds:
        The optimiser and the bounds used.
    """

    params: dict
    success: bool
    cost: float
    stats: pd.DataFrame
    simulated: pd.DataFrame
    observed: pd.DataFrame
    model: Model
    method: str
    nfev: int
    message: str = ""
    bounds: dict = field(default_factory=dict)

    def __repr__(self) -> str:
        p = ", ".join(f"{k}={v:.6g}" for k, v in self.params.items())
        return f"<Calibration {'ok' if self.success else 'not converged'} ({self.method}, {self.nfev} runs): {p}>"

    @property
    def run(self) -> pd.DataFrame:
        """The run with the estimates: another name for ``simulated``."""
        return self.simulated

    def to_frame(self) -> pd.DataFrame:
        """The estimates, one row per constant: ``value``, ``lower`` and ``upper`` bound."""
        nan = (np.nan, np.nan)
        return pd.DataFrame(
            {
                "value": [float(v) for v in self.params.values()],
                "lower": [self.bounds.get(k, nan)[0] for k in self.params],
                "upper": [self.bounds.get(k, nan)[1] for k in self.params],
            },
            index=pd.Index(list(self.params), name="name"),
        )

    def summary(self) -> Summary:
        """The estimates and the fit statistics (RMSE, MAPE, R² and Theil's U shares)."""
        status = msg("converged" if self.success else "not_converged")
        title = msg(
            "summary_calibration", method=self.method, nfev=self.nfev, status=status, cost=self.cost
        )
        cols = [c for c in ("n", "rmse", "mape", "R2", "UM", "US", "UC") if c in self.stats.columns]
        fit = cast(pd.DataFrame, self.stats[cols]).astype(float).round(4)
        return Summary(title, {"values": self.to_frame(), "fit": fit})

    def _repr_html_(self) -> str:
        return self.summary()._repr_html_()


def _bounds(params: dict) -> tuple[list[str], np.ndarray, np.ndarray, np.ndarray | None]:
    names, lo, hi, x0 = [], [], [], []
    has_x0 = False
    for name, spec in params.items():
        spec = tuple(spec)
        if len(spec) not in (2, 3):
            raise ModelError(
                f"bounds for '{shown_text(name)}' must be (low, high) or (low, high, start)"
            )
        names.append(name)
        lo.append(float(spec[0]))
        hi.append(float(spec[1]))
        if len(spec) == 3:
            x0.append(float(spec[2]))
            has_x0 = True
        else:
            x0.append(np.nan)
    return names, np.array(lo), np.array(hi), (np.array(x0) if has_x0 else None)


class FitObjective:
    """How far a model's runs are from the observed data: what the solvers minimise.

    Built once per calibration from the targets: for each, the data points, the scale
    that normalises its errors and its weight. ``nfev`` counts the model runs.
    """

    def __init__(
        self,
        model: Model,
        names: list[str],
        series: list[tuple[str, np.ndarray, np.ndarray, float, float]],
        run_kwargs: dict,
    ):
        self.model = model
        self.names = names
        self.series = series
        self.run_kwargs = run_kwargs
        self.nfev = 0

    @classmethod
    def build(
        cls,
        model: Model,
        observed: pd.DataFrame,
        targets: dict[str, str],
        names: list[str],
        *,
        weights: dict | None,
        normalize: bool,
        run_kwargs: dict,
    ) -> FitObjective:
        """The objective for ``targets`` (``{model variable: data column}``)."""
        series = []
        for var, col in targets.items():
            frame = observed[[col]].dropna()
            t = frame.index.to_numpy(dtype=float)
            y = np.asarray(frame[col], dtype=float)
            scale = float(np.std(y)) if normalize else 1.0
            if not scale:
                scale = float(np.mean(np.abs(y))) or 1.0
            w = float((weights or {}).get(var, 1.0)) ** 0.5
            series.append((var, t, y, scale, w))
        return cls(model, names, series, run_kwargs)

    def residuals_from(self, df: pd.DataFrame) -> np.ndarray:
        """Weighted, scaled errors of one run at the data points (non-finite: a penalty)."""
        parts = []
        tt = df.index.to_numpy(dtype=float)
        for var, t, y, scale, w in self.series:
            sim = np.interp(t, tt, df[var].to_numpy(dtype=float))
            r = (sim - y) / scale * w
            parts.append(np.where(np.isfinite(r), r, _PENALTY))
        return np.concatenate(parts)

    def residuals(self, theta) -> np.ndarray:
        """Run the model with the constants ``theta`` and return its residuals."""
        self.nfev += 1
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            df = self.model.run(dict(zip(self.names, theta)), **self.run_kwargs)
        return self.residuals_from(cast(pd.DataFrame, df))  # scalar constants: one run

    def sse(self, theta) -> float:
        """Sum of squared residuals for the constants ``theta``."""
        r = self.residuals(theta)
        return float(r @ r)

    def ensemble_costs(self, thetas) -> np.ndarray:
        """Sum of squared residuals for every column of ``thetas``, all in one ensemble run."""
        thetas = np.atleast_2d(thetas)
        self.nfev += thetas.shape[1]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            ens = self.model.run(
                {n: thetas[i] for i, n in enumerate(self.names)}, **self.run_kwargs
            )
        ens = cast(Ensemble, ens)  # array constants: an ensemble
        costs = np.zeros(ens.n_runs)
        for var, t, y, scale, w in self.series:
            data = ens[var].to_numpy()
            sim = np.stack([np.interp(t, ens.times, data[:, j]) for j in range(ens.n_runs)], axis=1)
            r = (sim - y[:, None]) / scale * w
            r = np.where(np.isfinite(r), r, _PENALTY)
            costs += np.sum(r**2, axis=0)
        return costs


def solve(
    objective: FitObjective,
    method: str,
    start: np.ndarray,
    lo: np.ndarray,
    hi: np.ndarray,
    *,
    seed: int = 0,
    maxiter: int | None = None,
    popsize: int = 15,
) -> tuple[np.ndarray, bool, str]:
    """Minimise ``objective`` within the bounds; returns ``(best, success, message)``.

    ``method`` is ``"least_squares"``, ``"differential_evolution"`` (``"de"``,
    ``"global"``) or ``"nelder-mead"`` (``"nelder_mead"``, ``"simplex"``). ``seed``
    seeds differential evolution (SciPy calls it ``rng`` from 1.15, but moniac also
    supports older SciPy).
    """
    from scipy import optimize

    if method == "least_squares":
        sol = optimize.least_squares(
            objective.residuals, start, bounds=(lo, hi), x_scale="jac", max_nfev=maxiter
        )
        return sol.x, bool(sol.success), str(sol.message)
    if method in ("differential_evolution", "de", "global"):
        sol = optimize.differential_evolution(
            objective.ensemble_costs,
            list(zip(lo, hi)),
            seed=scipy_seed(seed),  # pyright: ignore[reportCallIssue] (SciPy >= 1.15: rng)
            maxiter=maxiter or 200,
            popsize=popsize,
            vectorized=True,
            updating="deferred",
            polish=False,
            tol=1e-8,
        )
        local = optimize.least_squares(objective.residuals, sol.x, bounds=(lo, hi), x_scale="jac")
        best = local.x if float(local.cost * 2) <= float(sol.fun) else sol.x
        return best, bool(sol.success), str(sol.message)
    if method in ("nelder-mead", "nelder_mead", "simplex"):
        sol = optimize.minimize(
            objective.sse,
            start,
            method="Nelder-Mead",
            bounds=list(zip(lo, hi)),
            options={"maxiter": maxiter or 2000, "xatol": 1e-8, "fatol": 1e-12},
        )
        return sol.x, bool(sol.success), str(sol.message)
    raise ValueError(f"unknown method {method!r}")


def _within_run(
    model: Model, obs: pd.DataFrame, columns: list[str], run_kwargs: dict
) -> pd.DataFrame:
    """The rows of ``obs`` within the run's time span; warns with the number of data
    points left out, and raises :class:`ModelError` when none is left."""
    t0, t1, _, _ = resolve_time(
        model,
        run_kwargs.get("start"),
        run_kwargs.get("stop"),
        run_kwargs.get("dt"),
        run_kwargs.get("saveper"),
    )
    t = obs.index.to_numpy(dtype=float)
    eps = 1e-9 * max(1.0, t1 - t0)
    inside = (t >= t0 - eps) & (t <= t1 + eps)
    present = obs[columns].notna().to_numpy()
    if not present[inside].any():
        times = t[present.any(axis=1)]
        first, last = (f"{times.min():g}", f"{times.max():g}") if len(times) else ("?", "?")
        raise ModelError(
            msg("calibrate_no_data", start=f"{t0:g}", stop=f"{t1:g}", first=first, last=last)
        )
    left_out = int(present[~inside].sum())
    if left_out:
        warnings.warn(
            msg("calibrate_outside", n=left_out, start=f"{t0:g}", stop=f"{t1:g}"),
            SimulationWarning,
            stacklevel=3,
        )
    return cast(pd.DataFrame, obs.loc[inside])


def _start(model: Model, names: list[str], lo, hi, x0) -> np.ndarray:
    """Starting values: given ones, else the model's, else the middle of the bounds."""
    defaults = model.params
    start = np.array([defaults.get(n, np.nan) for n in names])
    if x0 is not None:
        start = np.where(np.isnan(x0), start, x0)
    return np.where(np.isnan(start) | (start < lo) | (start > hi), (lo + hi) / 2, start)


def calibrate(
    model: Model,
    data: TableLike,
    params: dict,
    *,
    targets: dict | None = None,
    weights: dict | None = None,
    normalize: bool = True,
    method: str = "least_squares",
    rng: int | np.random.Generator | None = 0,
    maxiter: int | None = None,
    popsize: int = 15,
    run_kwargs: dict | None = None,
    seed: int | None | Unset = UNSET,
) -> CalibrationResult:
    """Estimate constants by fitting the model to data.

    Parameters
    ----------
    data:
        DataFrame (or Series) indexed by time — numbers in model time or dates
        (converted to decimal years). A polars or pyarrow table works too: its
        ``time`` column, or else its first column, gives the times. Data points
        outside the run's time span are left out with a warning.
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
    rng:
        Random numbers for differential evolution: an int (the same int gives the
        same estimates), a :class:`numpy.random.Generator` or None (fresh ones).
    seed:
        Deprecated: use ``rng``.
    """
    base_seed = resolve_rng(rng, seed)
    table: pd.DataFrame | pd.Series = to_pandas(data)
    params, targets, weights = plain(params), plain(targets), plain(weights)
    obs = table.to_frame(table.name or "value") if isinstance(table, pd.Series) else table.copy()
    obs.index = pd.Index(time_values(obs.index), name="time")
    known = {*model.elements, *model.compiled.columns}  # and the elements of a variable
    targets = dict(targets or {c: c for c in obs.columns if c in known})
    if not targets:
        raise ModelError(
            "no data column matches a model variable; pass targets={'model_var': 'column'}"
        )
    run_kwargs = dict(run_kwargs or {})
    obs = _within_run(model, obs, list(dict.fromkeys(targets.values())), run_kwargs)
    names, lo, hi, x0 = _bounds(params)
    start = _start(model, names, lo, hi, x0)
    objective = FitObjective.build(
        model, obs, targets, names, weights=weights, normalize=normalize, run_kwargs=run_kwargs
    )
    method_l = method.lower()
    best, success, message = solve(
        objective, method_l, start, lo, hi, seed=base_seed, maxiter=maxiter, popsize=popsize
    )
    best = np.clip(best, lo, hi)
    fitted = model.copy()
    fitted.set(**{n: float(v) for n, v in zip(names, best)})
    simulated = cast(pd.DataFrame, fitted.run(**run_kwargs))
    observed = cast(pd.DataFrame, obs.rename(columns={col: var for var, col in targets.items()}))
    observed = cast(pd.DataFrame, observed[list(targets)])
    stats = fit_table(simulated, observed, list(targets))
    cost = objective.sse(best)
    return CalibrationResult(
        params={n: float(v) for n, v in zip(names, best)},
        success=success,
        cost=cost,
        stats=stats,
        simulated=simulated,
        observed=observed,
        model=fitted,
        method=method_l,
        nfev=objective.nfev,
        message=message,
        bounds={n: (float(a), float(b)) for n, a, b in zip(names, lo, hi)},
    )
