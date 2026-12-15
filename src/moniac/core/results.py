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
"""

from __future__ import annotations

import html

import numpy as np
import pandas as pd

from ..i18n import label, msg


def _fmt(v) -> str:
    try:
        return f"{float(v):g}"
    except (TypeError, ValueError):
        return str(v)


def _polars():
    try:
        import polars as pl
    except ImportError:
        raise ImportError(msg("need_polars")) from None
    return pl


class Ensemble:
    """Many runs of one model, stored as a ``time × variable × run`` array."""

    def __init__(
        self, times, names, values, params: pd.DataFrame | None = None, meta: dict | None = None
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

    def runs(self):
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
            yield params, self.run(i)

    def _index(self, name: str) -> int:
        try:
            return self._pos[name]
        except KeyError:
            raise KeyError(
                f"'{name}' is not in this ensemble; variables: {', '.join(self.names)}"
            ) from None

    def __getitem__(self, name: str) -> pd.DataFrame:
        """``time × run`` table for one variable."""
        data = self.values[:, self._index(name), :]
        return pd.DataFrame(
            data,
            index=pd.Index(self.times, name="time"),
            columns=pd.RangeIndex(self.n_runs, name="run"),
        )

    def run(self, i: int) -> pd.DataFrame:
        """One member as an ordinary result table."""
        df = pd.DataFrame(
            self.values[:, :, i], index=pd.Index(self.times, name="time"), columns=self.names
        )
        df.attrs.update({k: v for k, v in self.meta.items() if k != "params"})
        df.attrs["params"] = self.params.iloc[i].to_dict() if len(self.params.columns) else {}
        return df

    def mean(self, name: str) -> pd.Series:
        """Mean of ``name`` across runs at every time."""
        return pd.Series(
            self.values[:, self._index(name), :].mean(axis=1),
            index=pd.Index(self.times, name="time"),
            name=name,
        )

    def quantiles(self, name: str, q=(0.05, 0.25, 0.5, 0.75, 0.95)) -> pd.DataFrame:
        """Quantiles across runs at every time (columns are the quantiles)."""
        data = self.values[:, self._index(name), :]
        qs = np.nanquantile(data, q, axis=1).T
        return pd.DataFrame(qs, index=pd.Index(self.times, name="time"), columns=list(q))

    def at(self, time: float, name: str | None = None):
        """Values at ``time`` (linear interpolation) for every run."""
        names = [name] if name else self.names
        out = {}
        for n in names:
            data = self.values[:, self._index(n), :]
            out[n] = np.array([np.interp(time, self.times, data[:, j]) for j in range(self.n_runs)])
        frame = pd.DataFrame(out, index=pd.RangeIndex(self.n_runs, name="run"))
        return frame[name] if name else frame

    def final(self, name: str | None = None):
        """Final values of every run, next to the parameters that produced them."""
        last = pd.DataFrame(
            self.values[-1].T, columns=self.names, index=pd.RangeIndex(self.n_runs, name="run")
        )
        if name:
            return last[name]
        return pd.concat([self.params.reset_index(drop=True), last], axis=1).rename_axis("run")

    def probability(self, name: str, predicate, at: str | float = "final") -> float:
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
        self, name: str, at: str | float = "final", method: str = "spearman"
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
        corr = frame.corr(method=method)["__y"].drop("__y")
        return corr.rename(name)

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
        return frame

    def to_polars(self):
        """The long table of :meth:`to_long` as a polars DataFrame (needs ``polars``)."""
        pl = _polars()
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

    def varying(self) -> list[str]:
        """Parameters that differ between runs."""
        return [c for c in self.params.columns if self.params[c].nunique() > 1]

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

    def plot(self, name: str, kind: str = "auto", **kwargs):
        """One line per run for small sweeps (up to 8 runs), otherwise a fan chart.

        ``kind="lines"`` or ``kind="fan"`` forces the form.
        """
        from ..viz.plot import plot_compare, plot_ensemble

        if kind == "lines" or (kind == "auto" and self.n_runs <= 8):
            runs = {lab: self.run(i) for i, lab in enumerate(self.run_labels())}
            varying = self.varying()
            if len(varying) == 1:
                kwargs.setdefault(
                    "legend_title", (self.meta.get("labels") or {}).get(varying[0], varying[0])
                )
            return plot_compare(runs, name, **kwargs)
        return plot_ensemble(self, name, **kwargs)

    def __repr__(self) -> str:
        return f"<Ensemble: {self.n_runs} runs × {len(self.names)} variables × {len(self.times)} times>"

    def _repr_html_(self) -> str:
        head = html.escape(repr(self))
        params = self.params.head(10)._repr_html_() if len(self.params.columns) else ""
        return f"<div><p><b>{head}</b></p>{params}</div>"


@pd.api.extensions.register_dataframe_accessor("sd")
class SDAccessor:
    """``df.sd``: system dynamics helpers on a result table."""

    def __init__(self, df: pd.DataFrame):
        self._df = df

    def plot(self, columns=None, **kwargs):
        """Line chart of the chosen columns (all stocks by default)."""
        from ..viz.plot import plot

        return plot(self._df, columns, **kwargs)

    def phase(self, x: str, y: str, **kwargs):
        """Phase plot: ``y`` against ``x``."""
        from ..viz.plot import plot_phase

        return plot_phase(self._df, x, y, **kwargs)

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

    def to_polars(self):
        """The table as a polars DataFrame, with time as the first column (needs ``polars``)."""
        pl = _polars()
        cols = {"time": self._df.index.to_numpy(dtype=float)}
        cols.update({str(c): self._df[c].to_numpy() for c in self._df.columns})
        return pl.DataFrame(cols)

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

    def fit(self, observed: pd.DataFrame | pd.Series, columns=None) -> pd.DataFrame:
        """Fit statistics (RMSE, MAPE, Theil decomposition) against data."""
        from ..analysis.validation import fit_table

        return fit_table(self._df, observed, columns)

    def time_label(self) -> str:
        """Axis label for time, with the time unit: ``"time (year)"``."""
        unit = self._df.attrs.get("time_unit")
        base = label("time")
        return f"{base} ({unit})" if unit else base
