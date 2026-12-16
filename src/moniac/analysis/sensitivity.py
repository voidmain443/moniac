"""Parameter sweeps and Monte Carlo runs (vectorised: one pass for all runs)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import TYPE_CHECKING, cast

import numpy as np
import pandas as pd

from ..core.results import Ensemble
from ..core.symbolic import as_name, plain

if TYPE_CHECKING:
    from ..core.model import Model
    from ..core.symbolic import Variable


def sweep(model: Model, param: str | Variable, values: Iterable[float], **run_kwargs) -> Ensemble:
    """Run once for every value of ``param``."""
    arr = np.asarray(list(values), dtype=float)
    return cast(Ensemble, model.run({as_name(param): arr}, **run_kwargs))


def _ppf(spec, u: np.ndarray) -> np.ndarray:
    from scipy import stats

    if hasattr(spec, "ppf"):
        return np.asarray(spec.ppf(u), dtype=float)
    kind, *args = spec
    kind = str(kind).lower()
    if kind == "uniform":
        lo, hi = args
        return lo + u * (hi - lo)
    if kind == "normal":
        mean, sd = args
        return stats.norm.ppf(u, loc=mean, scale=sd)
    if kind == "lognormal":
        mu, sigma = args
        return np.exp(stats.norm.ppf(u, loc=mu, scale=sigma))
    if kind == "triangular":
        lo, mode, hi = args
        c = (mode - lo) / (hi - lo)
        return stats.triang.ppf(u, c, loc=lo, scale=hi - lo)
    if kind in ("choice", "discrete"):
        options = np.asarray(args[0], dtype=float)
        return options[np.minimum((u * len(options)).astype(int), len(options) - 1)]
    raise ValueError(
        f"unknown distribution {kind!r}; use uniform, normal, lognormal, triangular or choice"
    )


def sample(dists: Mapping, n: int, seed: int | None = 0, method: str = "lhs") -> pd.DataFrame:
    """Draw ``n`` parameter sets. ``method``: ``"lhs"`` (Latin hypercube) or ``"random"``.

    Each distribution is ``("uniform", lo, hi)``, ``("normal", mean, sd)``,
    ``("lognormal", mu, sigma)``, ``("triangular", lo, mode, hi)``,
    ``("choice", [values])`` or a frozen :mod:`scipy.stats` distribution.
    """
    rng = np.random.default_rng(seed)
    cols = {}
    for name, spec in plain(dict(dists)).items():
        if method == "lhs":
            u = (rng.permutation(n) + rng.uniform(size=n)) / n
        else:
            u = rng.uniform(size=n)
        cols[name] = _ppf(spec, u)
    return pd.DataFrame(cols, index=pd.RangeIndex(n, name="run"))


def monte_carlo(
    model: Model,
    dists: Mapping | None = None,
    n: int = 200,
    seed: int | None = 0,
    sampling: str = "lhs",
    **run_kwargs,
) -> Ensemble:
    """``n`` runs with parameters drawn from ``dists``.

    With no ``dists`` the runs differ only through random functions in the
    model (``RANDOM_NORMAL``, ``PINK_NOISE``...), which draw independently
    for every run.
    """
    dists = plain(dists)
    if dists:
        samples = sample(dists, n, seed=seed, method=sampling)
        ens = model.run(
            {k: samples[k].to_numpy() for k in samples.columns}, seed=seed, **run_kwargs
        )
        ens = cast(Ensemble, ens)
        ens.params = samples
        return ens
    return cast(Ensemble, model.run(None, seed=seed, replicates=n, **run_kwargs))
