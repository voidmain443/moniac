"""Parameter sweeps and Monte Carlo runs (vectorised: one pass for all runs)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import TYPE_CHECKING, cast

import numpy as np
import pandas as pd

from ..core.frames import output
from ..core.model import RUN_OPTIONS
from ..core.results import Ensemble
from ..core.seeding import UNSET, Unset, resolve_rng
from ..core.symbolic import as_name, plain
from ..i18n import msg

if TYPE_CHECKING:
    from ..core.model import Model
    from ..core.symbolic import Variable

_SWEPT = (list, tuple, range, np.ndarray)


def sweep(
    model: Model,
    param: str | Variable | Mapping | None = None,
    values: Iterable[float] | None = None,
    **kwargs,
) -> Ensemble:
    """Run once for every value of ``param``, or for every combination of values.

    ``sweep(m, "saving_rate", [0.1, 0.2, 0.3])`` gives three runs.
    ``sweep(m, saving_rate=[0.1, 0.2, 0.3], depreciation=[0.03, 0.05])`` runs the six
    combinations as one ensemble whose ``grid`` keeps the swept constants, so
    ``ens.sel(saving_rate=0.2)`` picks runs and ``ens.to_xarray()`` has the dimensions
    ``time``, ``saving_rate`` and ``depreciation``. A mapping as first argument takes
    the constants too.

    Keywords that are options of :meth:`moniac.Model.run` (``stop``, ``dt``, ``rng``
    ...) go to the run, and so does a constant given a single value or a time series.
    """
    grid: dict[str, np.ndarray] = {}
    if isinstance(param, Mapping):
        grid.update({as_name(k): np.asarray(list(v), dtype=float) for k, v in param.items()})
    elif param is not None:
        if values is None:
            raise TypeError(msg("sweep_nothing"))
        grid[as_name(param)] = np.asarray(list(values), dtype=float)
    run_kwargs: dict = {}
    for key, value in kwargs.items():
        if key not in RUN_OPTIONS and isinstance(value, _SWEPT):
            grid[key] = np.asarray(value, dtype=float).ravel()
        else:
            run_kwargs[key] = value
    if not grid:
        raise TypeError(msg("sweep_nothing"))
    combos = np.meshgrid(*grid.values(), indexing="ij")
    runs = {name: combo.ravel() for name, combo in zip(grid, combos)}
    params = {**dict(run_kwargs.pop("params", None) or {}), **runs}
    ens = cast(Ensemble, model.run(params, **run_kwargs))
    ens.grid = grid
    return ens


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


def _draw(dists: Mapping, n: int, base_seed: int, method: str) -> pd.DataFrame:
    gen = np.random.default_rng(base_seed)
    cols = {}
    for name, spec in plain(dict(dists)).items():
        if method == "lhs":
            u = (gen.permutation(n) + gen.uniform(size=n)) / n
        else:
            u = gen.uniform(size=n)
        cols[name] = _ppf(spec, u)
    return pd.DataFrame(cols, index=pd.RangeIndex(n, name="run"))


def sample(
    dists: Mapping,
    n: int,
    rng: int | np.random.Generator | None = 0,
    method: str = "lhs",
    *,
    seed: int | None | Unset = UNSET,
) -> pd.DataFrame:
    """Draw ``n`` parameter sets. ``method``: ``"lhs"`` (Latin hypercube) or ``"random"``.

    Each distribution is ``("uniform", lo, hi)``, ``("normal", mean, sd)``,
    ``("lognormal", mu, sigma)``, ``("triangular", lo, mode, hi)``,
    ``("choice", [values])`` or a frozen :mod:`scipy.stats` distribution.
    ``rng`` is an int (the same int gives the same sets), a
    :class:`numpy.random.Generator` or None (fresh sets every call); ``seed`` is its
    deprecated name.
    """
    return output(_draw(dists, n, resolve_rng(rng, seed), method))


def monte_carlo(
    model: Model,
    dists: Mapping | None = None,
    n: int = 200,
    rng: int | np.random.Generator | None = 0,
    sampling: str = "lhs",
    *,
    seed: int | None | Unset = UNSET,
    **run_kwargs,
) -> Ensemble:
    """``n`` runs with parameters drawn from ``dists``.

    With no ``dists`` the runs differ only through random functions in the
    model (``RANDOM_NORMAL``, ``PINK_NOISE``...), which draw independently
    for every run. ``rng`` (an int, a :class:`numpy.random.Generator` or None)
    sets both the parameter draws and the random functions; ``seed`` is its
    deprecated name.
    """
    dists = plain(dists)
    base_seed = resolve_rng(rng, seed)
    if dists:
        samples = _draw(dists, n, base_seed, sampling)
        ens = model.run(
            {k: samples[k].to_numpy() for k in samples.columns}, rng=base_seed, **run_kwargs
        )
        ens = cast(Ensemble, ens)
        ens.params = samples
        return ens
    return cast(Ensemble, model.run(None, rng=base_seed, replicates=n, **run_kwargs))
