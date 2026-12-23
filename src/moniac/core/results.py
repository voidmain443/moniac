"""Simulation results.

A single run returns a plain :class:`pandas.DataFrame` (index = time, one
column per variable). The ``.sd`` accessor adds plotting and checks::

    df = model.run()
    df.sd.plot(["Population"])
    df.sd.to_polars()          # the same table in polars

Runs with many parameter values (sweeps, Monte Carlo, calibration
populations) return an :class:`Ensemble`, a ``time × variable × run`` array:
``np.asarray(ens)`` gives the array, ``for params, df in ens.runs():`` walks
the runs and ``ens.to_long()`` gives a tidy table for pandas, seaborn or polars.
``ens.to_xarray()`` keeps the dimensions, and a grid sweep's runs are selected by
their parameters: ``ens.sel(saving_rate=0.2)``.

With ``mn.options.dataframe = "polars"`` the tables come as polars DataFrames, which
have the same ``df.sd`` helpers (:class:`SDNamespace`).
"""

from __future__ import annotations

import html
import sys
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from typing import TYPE_CHECKING, Any, Literal

import numpy as np
import pandas as pd

from ..errors import shown_text
from ..i18n import label, msg
from . import frames
from ._facade import EnsembleFacade, SDAccessorFacade
from .dims import shown_names
from .frames import output

if TYPE_CHECKING:
    import polars as pl
    import xarray as xr
    from numpy.typing import ArrayLike


def _fmt(v) -> str:
    try:
        return f"{float(v):g}"
    except (TypeError, ValueError):
        return str(v)


def _matches(column: np.ndarray, values: np.ndarray) -> np.ndarray:
    """Which entries of ``column`` equal one of ``values`` (numbers within rounding)."""
    try:
        col = np.asarray(column, dtype=float)
        vals = np.asarray(values, dtype=float)
    except (TypeError, ValueError):
        return np.isin(column, values)
    return np.isclose(col[:, None], vals[None, :], rtol=1e-9, atol=1e-12).any(axis=1)


class Ensemble(EnsembleFacade):
    """Many runs of one model, stored as a ``time × variable × run`` array.

    ``params`` holds the parameter values of every run (one row per run) and ``grid``
    the swept parameters of a grid sweep (:meth:`moniac.Model.sweep`), each with its
    values; the runs of a grid are the combinations of those values in order, the last
    parameter changing fastest.
    """

    def __init__(
        self,
        times: ArrayLike,
        names: Iterable[str],
        values: ArrayLike,
        params: pd.DataFrame | None = None,
        meta: dict | None = None,
        grid: Mapping[str, ArrayLike] | None = None,
    ):
        self.times = np.asarray(times, dtype=float)
        self.names = list(names)
        self.values = np.asarray(values, dtype=float)
        n_runs = self.values.shape[2]
        self.params = (
            params if params is not None else pd.DataFrame(index=pd.RangeIndex(n_runs, name="run"))
        )
        self.params.index.name = "run"
        self.meta = meta or {}
        self.grid: dict[str, np.ndarray] = {k: np.asarray(v) for k, v in (grid or {}).items()}
        self._pos = {n: i for i, n in enumerate(self.names)}

    # ------------------------------------------------------------------
    @property
    def n_runs(self) -> int:
        """Number of runs (also ``len(ensemble)``)."""
        return self.values.shape[2]

    def __len__(self) -> int:
        return self.n_runs

    def __contains__(self, name: str) -> bool:
        return name in self._pos

    def __iter__(self):
        """Iterate over the variable names, as a dictionary does; :meth:`runs` gives the runs."""
        return iter(self.names)

    @property
    def shape(self) -> tuple[int, int, int]:
        """``(times, variables, runs)``: the shape of :attr:`values`."""
        return self.values.shape

    def __array__(self, dtype=None, copy=None):
        """``np.asarray(ensemble)`` is the ``time × variable × run`` array."""
        out = self.values if dtype is None else self.values.astype(dtype, copy=False)
        return out.copy() if copy else out

    def runs(self) -> Iterator[tuple[pd.Series, pd.DataFrame]]:
        """Iterate over the runs: ``for params, df in ens.runs(): ...``.

        ``params`` is a Series with the values that set the run (its ``name`` is the
        run number) and ``df`` is the run's result table, as :meth:`run` returns it.
        """
        for i in range(self.n_runs):
            if len(self.params.columns):
                params = self.params.iloc[i].copy()
            else:
                params = pd.Series(dtype=float)
            params.name = i
            yield params, output(self.run(i))

    def _index(self, name: str) -> int:
        try:
            return self._pos[name]
        except KeyError:
            columns = frames.family_columns(self.meta, self.names, str(name))
            if columns:
                raise KeyError(msg("ensemble_family", name=name, example=columns[0])) from None
            raise KeyError(
                f"'{shown_text(name)}' is not in this ensemble; variables: {shown_names(self.names)}"
            ) from None

    def __getitem__(self, name: str) -> pd.DataFrame:
        """``time × run`` table for one variable."""
        data = self.values[:, self._index(name), :]
        frame = pd.DataFrame(
            data,
            index=pd.Index(self.times, name="time"),
            columns=pd.RangeIndex(self.n_runs, name="run"),
        )
        return output(frame)

    def run(self, i: int) -> pd.DataFrame:
        """One member as an ordinary result table."""
        df = pd.DataFrame(
            self.values[:, :, i], index=pd.Index(self.times, name="time"), columns=self.names
        )
        df.attrs.update({k: v for k, v in self.meta.items() if k != "params"})
        df.attrs["params"] = self.params.iloc[i].to_dict() if len(self.params.columns) else {}
        return output(df)

    def mean(self, name: str) -> pd.Series:
        """Mean of ``name`` across runs at every time."""
        return pd.Series(
            self.values[:, self._index(name), :].mean(axis=1),
            index=pd.Index(self.times, name="time"),
            name=name,
        )

    def quantiles(
        self, name: str, q: Sequence[float] = (0.05, 0.25, 0.5, 0.75, 0.95)
    ) -> pd.DataFrame:
        """Quantiles across runs at every time (columns are the quantiles)."""
        data = self.values[:, self._index(name), :]
        qs = np.nanquantile(data, q, axis=1).T
        return output(pd.DataFrame(qs, index=pd.Index(self.times, name="time"), columns=list(q)))

    def at(self, time: float, name: str | None = None) -> pd.DataFrame | pd.Series:
        """Values at ``time`` (linear interpolation) for every run."""
        names = [name] if name else self.names
        out = {}
        for n in names:
            data = self.values[:, self._index(n), :]
            out[n] = np.array([np.interp(time, self.times, data[:, j]) for j in range(self.n_runs)])
        frame = pd.DataFrame(out, index=pd.RangeIndex(self.n_runs, name="run"))
        return frame[name] if name else output(frame)

    def final(self, name: str | None = None) -> pd.DataFrame | pd.Series:
        """Final values of every run, next to the parameters that produced them."""
        last = pd.DataFrame(
            self.values[-1].T, columns=self.names, index=pd.RangeIndex(self.n_runs, name="run")
        )
        if name:
            return last[name]
        return output(
            pd.concat([self.params.reset_index(drop=True), last], axis=1).rename_axis("run")
        )

    def probability(
        self, name: str, predicate: Callable[[float], bool], at: str | float = "final"
    ) -> float:
        """Share of runs for which ``predicate(value)`` is true.

        ``at`` is ``"final"``, ``"min"``, ``"max"`` or a time.
        """
        data = self.values[:, self._index(name), :]
        if at == "final":
            vals = data[-1]
        elif at == "min":
            vals = data.min(axis=0)
        elif at == "max":
            vals = data.max(axis=0)
        else:
            vals = self.at(float(at), name).to_numpy()
        return float(np.mean([bool(predicate(v)) for v in vals]))

    def sensitivity(
        self,
        name: str,
        at: str | float = "final",
        method: Literal["spearman", "pearson", "src"] = "spearman",
    ) -> pd.Series:
        """Correlation between each varied parameter and the output.

        ``method``: ``"spearman"`` (rank), ``"pearson"`` or ``"src"``
        (standardised regression coefficients).
        """
        if at == "final":
            y = self.values[-1, self._index(name), :]
        else:
            y = self.at(float(at), name).to_numpy()
        X = self.params.select_dtypes("number")
        if X.empty:
            return pd.Series(dtype=float, name=name)
        if method == "src":
            Xs = (X - X.mean()) / X.std(ddof=0).replace(0, np.nan)
            Xs = Xs.fillna(0.0).to_numpy()
            ys = (y - y.mean()) / (y.std() or 1.0)
            coef, *_ = np.linalg.lstsq(np.column_stack([Xs, np.ones(len(ys))]), ys, rcond=None)
            return pd.Series(coef[:-1], index=X.columns, name=name)
        frame = X.copy()
        frame["__y"] = y
        corr = frame.corr(method=method).pop("__y").drop("__y")
        corr.name = name
        return corr

    def to_long(self) -> pd.DataFrame:
        """Long table: ``run, time, variable, value`` (plus parameter columns)."""
        n_t, n_v, n_r = self.values.shape
        frame = pd.DataFrame(
            {
                "run": np.tile(np.arange(n_r), n_t * n_v),
                "time": np.repeat(self.times, n_v * n_r),
                "variable": np.tile(np.repeat(self.names, n_r), n_t),
                "value": self.values.reshape(-1),
            }
        )
        if len(self.params.columns):
            frame = frame.merge(self.params.reset_index(), on="run", how="left")
        return output(frame)

    def to_polars(self) -> pl.DataFrame:
        """The long table of :meth:`to_long` as a polars DataFrame (needs ``polars``)."""
        pl = frames.polars()
        n_t, n_v, n_r = self.values.shape
        cols = {
            "run": np.tile(np.arange(n_r), n_t * n_v),
            "time": np.repeat(self.times, n_v * n_r),
            "variable": np.tile(np.repeat(np.array(self.names, dtype=object), n_r), n_t).tolist(),
            "value": self.values.reshape(-1),
        }
        frame = pl.DataFrame(cols)
        if len(self.params.columns):
            params = {"run": np.arange(n_r)}
            params.update({str(c): self.params[c].to_numpy() for c in self.params.columns})
            frame = frame.join(pl.DataFrame(params), on="run", how="left")
        return frame

    def to_xarray(self) -> xr.Dataset:
        """The runs as an ``xarray.Dataset`` (needs ``xarray``), one data variable per
        model variable, with the units in ``attrs``.

        The dimensions of a grid sweep are ``time`` and the swept parameters, so
        ``ds["capital"].sel(saving_rate=0.2)`` works; other ensembles have ``time`` and
        ``run``, with the parameters as coordinates along ``run``. A variable with
        named dimensions has them after these: ``ds["population"].sel(region="seoul")``.
        """
        return frames.ensemble_to_xarray(self)

    def sel(self, indexers: Mapping[str, Any] | None = None, **params: Any) -> Ensemble:
        """The runs whose parameters have the given values, as a smaller ensemble.

        ``ens.sel(saving_rate=0.2)`` keeps the runs with that value, and a list keeps
        the runs with any of its values: ``ens.sel(saving_rate=[0.1, 0.3])``. Numbers
        match within floating-point rounding. A parameter selected with one value
        stops being a dimension of the grid; ``indexers`` takes names that are not
        identifiers.
        """
        wanted = {**dict(indexers or {}), **params}
        keep = np.ones(self.n_runs, dtype=bool)
        grid = dict(self.grid)
        for name, value in wanted.items():
            name = str(name)
            if name not in self.params.columns:
                raise KeyError(
                    msg(
                        "ensemble_no_param",
                        name=name,
                        options=", ".join(map(str, self.params.columns)) or "-",
                    )
                )
            column = self.params[name].to_numpy()
            values = np.atleast_1d(np.asarray(value))
            missing = [v for v in values if not _matches(column, np.array([v])).any()]
            if missing:
                raise KeyError(
                    msg(
                        "ensemble_no_value",
                        name=name,
                        value=_fmt(missing[0]),
                        options=", ".join(_fmt(v) for v in pd.unique(column)),
                    )
                )
            keep &= _matches(column, values)
            if name in grid:
                if np.ndim(value) == 0:
                    del grid[name]
                else:
                    grid[name] = grid[name][_matches(grid[name], values)]
        idx = np.flatnonzero(keep)
        if not len(idx):
            raise KeyError(msg("ensemble_no_runs", selection=wanted))
        return Ensemble(
            self.times,
            self.names,
            self.values[:, :, idx],
            self.params.iloc[idx].reset_index(drop=True),
            dict(self.meta),
            grid=grid,
        )

    def varying(self) -> list[str]:
        """Parameters that differ between runs."""
        counts = self.params.nunique().to_dict()
        return [c for c in self.params.columns if counts[c] > 1]

    def run_labels(self) -> list[str]:
        """A label per run: the value when one parameter varies, else ``"a=1, b=2"``."""
        varying = self.varying()
        if not varying:
            return [str(i) for i in range(self.n_runs)]
        if len(varying) == 1:
            return [_fmt(v) for v in self.params[varying[0]]]
        return [
            ", ".join(f"{c}={_fmt(row[c])}" for c in varying) for _, row in self.params.iterrows()
        ]

    def __repr__(self) -> str:
        return f"<Ensemble: {self.n_runs} runs × {len(self.names)} variables × {len(self.times)} times>"

    def _repr_html_(self) -> str:
        head = html.escape(repr(self))
        params = self.params.head(10)._repr_html_() if len(self.params.columns) else ""
        return f"<div><p><b>{head}</b></p>{params}</div>"


@pd.api.extensions.register_dataframe_accessor("sd")
class SDAccessor(SDAccessorFacade):
    """``df.sd``: system dynamics helpers on a result table."""

    def __init__(self, df: pd.DataFrame):
        self._df = df

    def units(self) -> dict:
        """Unit of every column that has one."""
        return dict(self._df.attrs.get("units", {}))

    def to_long(self) -> pd.DataFrame:
        """Tidy table with columns ``time, variable, value`` (for seaborn, plotnine, polars)."""
        df = self._df
        return (
            df.rename_axis("time")
            .reset_index()
            .melt(id_vars="time", var_name="variable", value_name="value")
        )

    def to_polars(self) -> pl.DataFrame:
        """The table as a polars DataFrame, with time as the first column (needs ``polars``).

        The polars table has the same ``df.sd`` helpers, and keeps the units.
        """
        return frames.to_polars(self._df, index="time")

    def to_xarray(self) -> xr.Dataset:
        """The table as an ``xarray.Dataset`` with the dimension ``time`` (needs
        ``xarray``); the units are in the ``attrs`` of every variable.

        A variable with named dimensions is one data variable with ``time`` and its
        dimensions.
        """
        return frames.frame_to_xarray(self._df)

    def get(self, name: str) -> pd.DataFrame | pd.Series:
        """The values of one variable: ``df.sd.get("population")``.

        For a variable with named dimensions, a table with one column for each element;
        the levels of the columns are named after the dimensions, so
        ``df.sd.get("population").T.groupby("region").sum().T`` adds up the regions and
        ``df.sd.get("population")["seoul"]`` selects one. For any other column, the
        column itself.
        """
        return frames.family_frame(self._df, name)

    def at(self, time: float) -> pd.Series:
        """All variables at ``time`` (linear interpolation)."""
        t = self._df.index.to_numpy(dtype=float)
        return pd.Series(
            {
                c: float(np.interp(time, t, self._df[c].to_numpy(dtype=float)))
                for c in self._df.columns
            },
            name=time,
        )

    def time_label(self) -> str:
        """Axis label for time, with the time unit: ``"time (year)"``."""
        unit = self._df.attrs.get("time_unit")
        base = label("time")
        return f"{base} ({unit})" if unit else base


class SDNamespace(SDAccessorFacade):
    """``df.sd`` on a polars result table: the helpers of the pandas accessor.

    polars tables have no ``attrs``, so moniac keeps the units and labels of the
    tables it returns beside them; a table that polars makes from one (with
    ``filter`` or ``select``, say) starts without them. The plotting helpers read the
    table as pandas, with time as the index.
    """

    def __init__(self, df: pl.DataFrame):
        self._frame = df

    @property
    def _df(self) -> pd.DataFrame:
        """The table as pandas, with its index and ``attrs`` back."""
        return frames.to_pandas(self._frame)

    def units(self) -> dict:
        """Unit of every column that has one."""
        return dict((frames.attrs_of(self._frame) or {}).get("units", {}))

    def to_pandas(self) -> pd.DataFrame:
        """The table as pandas, indexed by time, with the units in ``df.attrs``."""
        return self._df

    def to_long(self) -> pl.DataFrame:
        """Tidy table with columns ``time, variable, value``."""
        return frames.to_polars(SDAccessor(self._df).to_long())

    def to_xarray(self) -> xr.Dataset:
        """The table as an ``xarray.Dataset`` with the dimension ``time`` (needs ``xarray``)."""
        return frames.frame_to_xarray(self._df)

    def get(self, name: str) -> pd.DataFrame | pd.Series:
        """The values of one variable as pandas; a variable with named dimensions gives a
        table whose column levels are named after the dimensions."""
        return frames.family_frame(self._df, name)

    def at(self, time: float) -> pd.Series:
        """All variables at ``time`` (linear interpolation), as a pandas Series."""
        return SDAccessor(self._df).at(time)

    def time_label(self) -> str:
        """Axis label for time, with the time unit: ``"time (year)"``."""
        return SDAccessor(self._df).time_label()


if sys.modules.get("polars") is not None:  # polars is loaded: give its tables df.sd now
    frames.polars()
