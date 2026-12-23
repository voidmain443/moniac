"""Policy optimisation and backcasting.

* :func:`optimize` — choose constants that maximise or minimise an outcome
  (textbook "policy optimisation").
* :func:`backcast` — start from a desired future and work back to the policy
  that reaches it: a constant policy, or a path through chosen years.
"""

from __future__ import annotations

import warnings
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, cast

import numpy as np
import pandas as pd

from ..core.results import Ensemble
from ..core.seeding import UNSET, Unset, resolve_rng, scipy_seed
from ..core.symbolic import plain
from ..errors import ModelError, shown_text
from ..i18n import msg
from ._facade import BackcastResultFacade, OptimizeResultFacade
from .protocol import Summary

if TYPE_CHECKING:
    from ..core.model import Model


def _parse_objective(
    objective: Callable[[pd.DataFrame], float] | str | Sequence[str],
) -> tuple[Callable[[pd.DataFrame], float], Callable[[Ensemble], np.ndarray] | None]:
    """Return f(df) -> float and, when possible, a vectorised f(ensemble) -> array."""
    if callable(objective):
        return objective, None
    if isinstance(objective, str):
        parts = objective.split(":")
    else:
        parts = list(objective)
    stat = parts[0].lower()
    if stat == "at":
        t, var = float(parts[1]), parts[2]

        def f_at(df: pd.DataFrame) -> float:
            return float(
                np.interp(t, df.index.to_numpy(dtype=float), df[var].to_numpy(dtype=float))
            )

        def fv_at(ens: Ensemble) -> np.ndarray:
            data = ens[var].to_numpy()
            return np.array([np.interp(t, ens.times, data[:, j]) for j in range(ens.n_runs)])

        return f_at, fv_at
    var = parts[1]
    reducers = {
        "final": lambda a, dt: a[-1],
        "mean": lambda a, dt: np.mean(a, axis=0),
        "max": lambda a, dt: np.max(a, axis=0),
        "min": lambda a, dt: np.min(a, axis=0),
        "sum": lambda a, dt: (
            np.trapezoid(a, dx=dt, axis=0)
            if hasattr(np, "trapezoid")
            else np.trapz(a, dx=dt, axis=0)  # pyright: ignore[reportAttributeAccessIssue] (NumPy < 2)
        ),
    }
    if stat not in reducers:
        raise ValueError(
            f"unknown objective {objective!r}; use final:, mean:, max:, min:, sum: or at:<time>:"
        )
    red = reducers[stat]

    def f(df: pd.DataFrame) -> float:
        dt = float(np.diff(df.index.to_numpy(dtype=float)).mean()) if len(df) > 1 else 1.0
        return float(red(df[var].to_numpy(dtype=float), dt))

    def fv(ens: Ensemble) -> np.ndarray:
        dt = float(np.diff(ens.times).mean()) if len(ens.times) > 1 else 1.0
        return np.asarray(red(ens[var].to_numpy(), dt), dtype=float)

    return f, fv


def _objective_text(objective) -> str:
    """The objective as text: ``"final:GDP"``, or the name of a function."""
    if callable(objective):
        return getattr(objective, "__name__", "objective")
    if isinstance(objective, str):
        return objective
    return ":".join(str(part) for part in objective)


def _values_frame(values: dict, bounds: dict) -> pd.DataFrame:
    """One row per constant: its ``value`` and its ``lower`` and ``upper`` bound."""
    nan = (np.nan, np.nan)
    return pd.DataFrame(
        {
            "value": [float(v) for v in values.values()],
            "lower": [float(bounds.get(k, nan)[0]) for k in values],
            "upper": [float(bounds.get(k, nan)[1]) for k in values],
        },
        index=pd.Index(list(values), name="name"),
    )


@dataclass
class OptimizeResult(OptimizeResultFacade):
    """What :func:`optimize` found.

    It answers the calls of every analysis result
    (:class:`~moniac.analysis.protocol.AnalysisResult`): :meth:`summary`,
    :meth:`to_frame`, :meth:`plot` and ``model``.

    Attributes
    ----------
    params, value:
        The best constants and the objective there.
    run:
        The run with those constants.
    success, message, nfev:
        Whether the optimiser converged, its message and the number of model runs.
    model:
        The model the search ran; it is unchanged.
    bounds, objective:
        The bounds searched and the objective as text (``"final:GDP"``, or the name
        of the function).
    """

    params: dict
    value: float
    run: pd.DataFrame
    success: bool
    message: str
    nfev: int
    model: Model | None = None
    bounds: dict = field(default_factory=dict)
    objective: str = ""

    def __repr__(self) -> str:
        p = ", ".join(f"{k}={v:.6g}" for k, v in self.params.items())
        return f"<Optimum {self.value:.6g} at {p}>"

    def to_frame(self) -> pd.DataFrame:
        """The best constants, one row each: ``value``, ``lower`` and ``upper`` bound."""
        return _values_frame(self.params, self.bounds)

    def summary(self) -> Summary:
        """The objective reached and the constants that reach it."""
        title = msg(
            "summary_optimize",
            nfev=self.nfev,
            status=msg("converged" if self.success else "not_converged"),
            objective=self.objective or "objective",
            value=self.value,
        )
        return Summary(title, {"values": self.to_frame()})

    def _repr_html_(self) -> str:
        return self.summary()._repr_html_()


def optimize(
    model: Model,
    objective: Callable[[pd.DataFrame], float] | str | Sequence[str],
    params: dict,
    *,
    maximize: bool = False,
    method: str = "differential_evolution",
    rng: int | np.random.Generator | None = 0,
    maxiter: int = 100,
    popsize: int = 15,
    run_kwargs: dict | None = None,
    seed: int | None | Unset = UNSET,
) -> OptimizeResult:
    """Find constants (within bounds) that minimise — or maximise — an objective.

    ``objective`` is a function of the result table (a pandas DataFrame), or a
    string such as ``"final:GDP"``, ``"mean:unemployment"``, ``"max:debt_ratio"``,
    ``"sum:cost"`` (time integral) or ``"at:2050:CO2"``. ``rng`` seeds differential
    evolution: an int (the same int gives the same result), a
    :class:`numpy.random.Generator` or None (fresh random numbers); ``seed`` is its
    deprecated name.
    """
    de_seed = scipy_seed(resolve_rng(rng, seed))
    params = plain(params)
    from scipy import optimize as so

    f, fv = _parse_objective(objective)
    names = list(params)
    bounds = [tuple(map(float, params[n])) for n in names]
    sign = -1.0 if maximize else 1.0
    run_kwargs = dict(run_kwargs or {})
    nfev = 0

    def scalar(theta):
        nonlocal nfev
        nfev += 1
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            value = f(cast(pd.DataFrame, model.run(dict(zip(names, theta)), **run_kwargs)))
        return sign * value if np.isfinite(value) else 1e300

    if method == "differential_evolution":
        if fv is not None:

            def vectorized(thetas):
                nonlocal nfev
                thetas = np.atleast_2d(thetas)
                nfev += thetas.shape[1]
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    ens = model.run({n: thetas[i] for i, n in enumerate(names)}, **run_kwargs)
                ens = cast(Ensemble, ens)
                vals = sign * fv(ens)
                return np.where(np.isfinite(vals), vals, 1e300)

            sol = so.differential_evolution(
                vectorized,
                bounds,
                seed=de_seed,  # pyright: ignore[reportCallIssue] (SciPy >= 1.15 also calls it rng)
                maxiter=maxiter,
                popsize=popsize,
                vectorized=True,
                updating="deferred",
                polish=False,
            )
        else:
            sol = so.differential_evolution(
                scalar,
                bounds,
                seed=de_seed,  # pyright: ignore[reportCallIssue] (SciPy >= 1.15 also calls it rng)
                maxiter=maxiter,
                popsize=popsize,
                polish=False,
            )
    else:
        x0 = [np.clip(model.params.get(n, (a + b) / 2), a, b) for n, (a, b) in zip(names, bounds)]
        sol = so.minimize(scalar, x0, method=method, bounds=bounds)
    best = dict(zip(names, map(float, sol.x)))
    df = cast(pd.DataFrame, model.run(best, **run_kwargs))
    return OptimizeResult(
        best,
        f(df),
        df,
        bool(sol.success),
        str(sol.message),
        nfev,
        model=model,
        bounds=dict(zip(names, bounds)),
        objective=_objective_text(objective),
    )


@dataclass
class BackcastResult(BackcastResultFacade):
    """What :func:`backcast` found.

    It answers the calls of every analysis result
    (:class:`~moniac.analysis.protocol.AnalysisResult`): :meth:`summary`,
    :meth:`to_frame`, :meth:`plot` and ``model``.

    Attributes
    ----------
    controls:
        ``{name: value}`` for a constant policy, or a table of values at the knots.
        ``params`` is another name for it, as in the other results.
    run:
        The run with that policy.
    achieved:
        One row per target: variable, time, target, value reached and the gap.
    success, message:
        Whether the optimiser converged, and its message.
    model:
        The model the search ran; it is unchanged.
    bounds:
        The bounds of each control.
    """

    controls: dict | pd.DataFrame
    run: pd.DataFrame
    achieved: pd.DataFrame
    success: bool
    message: str
    model: Model | None = None
    bounds: dict = field(default_factory=dict)

    def __repr__(self) -> str:
        return f"<Backcast {'ok' if self.success else 'not converged'}: max gap {self.achieved['gap'].abs().max():.4g}>"

    @property
    def params(self) -> dict | pd.DataFrame:
        """The policy found: another name for ``controls``."""
        return self.controls

    def to_frame(self) -> pd.DataFrame:
        """The policy as a table.

        A constant policy gives one row per control (``value``, ``lower`` and ``upper``
        bound); a policy with knots gives the table of values, one row per knot.
        """
        if isinstance(self.controls, pd.DataFrame):
            return self.controls.copy()
        return _values_frame(self.controls, self.bounds)

    def summary(self) -> Summary:
        """The policy found and, per target, the value reached and the gap."""
        gaps = self.achieved["gap"].to_numpy(dtype=float)
        gap = float(np.max(np.abs(gaps))) if len(gaps) else 0.0
        status = msg("converged" if self.success else "not_converged")
        title = msg("summary_backcast", status=status, gap=gap)
        return Summary(title, {"values": self.to_frame(), "targets": self.achieved})

    def _repr_html_(self) -> str:
        return self.summary()._repr_html_()


def _targets(model, targets: dict) -> list[tuple[str, float, float]]:
    out = []
    for var, spec in targets.items():
        if isinstance(spec, (int, float)):
            out.append((var, model.stop, float(spec)))
        elif isinstance(spec, tuple) and len(spec) == 2 and not isinstance(spec[0], (tuple, list)):
            out.append((var, float(spec[0]), float(spec[1])))
        else:
            for t, v in spec:
                out.append((var, float(t), float(v)))
    return out


def backcast(
    model: Model,
    targets: dict,
    controls: dict,
    *,
    knots: Sequence[float] | None = None,
    smoothness: float = 0.0,
    run_kwargs: dict | None = None,
) -> BackcastResult:
    """Find the policy that reaches future targets.

    Parameters
    ----------
    targets:
        ``{"CO2": 350}`` (value at the final time), ``{"CO2": (2050, 350)}`` or
        ``{"CO2": [(2030, 400), (2050, 350)]}``.
    controls:
        Constants the policy may change, with bounds: ``{"carbon_tax": (0, 200)}``.
    knots:
        ``None`` for a constant policy. A list of times (e.g. ``[2025, 2030,
        2040, 2050]``) makes each control a piecewise-linear path through those
        times, and the values at the knots are solved for.
    smoothness:
        Penalty on changes between consecutive knot values (relative to the
        bounds); larger values give smoother paths.
    """
    targets = plain(targets)
    controls = plain(controls)
    from scipy import optimize as so

    run_kwargs = dict(run_kwargs or {})
    goal = _targets(model, targets)
    names = list(controls)
    for n in names:
        if n not in model.elements or model.elements[n].kind != "const":
            raise ModelError(f"control '{shown_text(n)}' must be a constant of the model")
    k = 1 if knots is None else len(knots)
    knot_t = None if knots is None else np.asarray(knots, dtype=float)
    lo = np.repeat([float(controls[n][0]) for n in names], k)
    hi = np.repeat([float(controls[n][1]) for n in names], k)
    width = np.where(hi > lo, hi - lo, 1.0)
    defaults = model.params
    x0 = np.repeat(
        [float(np.clip(defaults.get(n, 0.0), controls[n][0], controls[n][1])) for n in names], k
    )
    scales = {}
    for var, _, value in goal:
        scales[var] = max(scales.get(var, 0.0), abs(value))

    def as_params(theta) -> dict:
        p = {}
        for i, n in enumerate(names):
            vals = theta[i * k : (i + 1) * k]
            if knot_t is None:
                p[n] = float(vals[0])
            else:
                kt, kv = knot_t, np.array(vals, dtype=float)
                p[n] = lambda t, kt=kt, kv=kv: float(np.interp(t, kt, kv))
        return p

    def residuals(theta):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            df = cast(pd.DataFrame, model.run(as_params(theta), **run_kwargs))
        tt = df.index.to_numpy(dtype=float)
        r = [
            (np.interp(t, tt, df[var].to_numpy(dtype=float)) - value) / (scales[var] or 1.0)
            for var, t, value in goal
        ]
        if smoothness and knot_t is not None:
            for i in range(len(names)):
                seg = theta[i * k : (i + 1) * k] / width[i * k]
                r.extend(np.sqrt(smoothness) * np.diff(seg))
        r = np.asarray(r, dtype=float)
        return np.where(np.isfinite(r), r, 1e6)

    # Saturating models (a stock floored at zero, a capacity limit) have flat
    # regions where the local solver cannot move, so also start from the
    # middle and the quarter points of the bounds and keep the best solution.
    starts = [x0, lo + 0.5 * (hi - lo), lo + 0.25 * (hi - lo), lo + 0.75 * (hi - lo)]
    sol = None
    for start in starts:
        trial = so.least_squares(residuals, start, bounds=(lo, hi), x_scale="jac")
        if sol is None or trial.cost < sol.cost:
            sol = trial
        if sol.cost < 1e-12:
            break
    assert sol is not None  # starts is not empty
    best = sol.x
    df = cast(pd.DataFrame, model.run(as_params(best), **run_kwargs))
    tt = df.index.to_numpy(dtype=float)
    rows = []
    for var, t, value in goal:
        got = float(np.interp(t, tt, df[var].to_numpy(dtype=float)))
        rows.append(
            {"variable": var, "time": t, "target": value, "achieved": got, "gap": got - value}
        )
    if knot_t is None:
        result_controls: dict | pd.DataFrame = {n: float(best[i]) for i, n in enumerate(names)}
    else:
        result_controls = pd.DataFrame(
            {n: best[i * k : (i + 1) * k] for i, n in enumerate(names)},
            index=pd.Index(knot_t, name="time"),
        )
    return BackcastResult(
        result_controls,
        df,
        pd.DataFrame(rows),
        bool(sol.success),
        str(sol.message),
        model=model,
        bounds={n: (float(controls[n][0]), float(controls[n][1])) for n in names},
    )
