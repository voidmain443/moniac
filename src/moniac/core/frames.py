"""Tables in and out: pandas inside, any dataframe library at the edges.

moniac computes with pandas and NumPy. This module is the one place where other table
libraries meet it:

* :func:`to_pandas` reads a table the user passes in (pandas, polars, pyarrow, or any
  object with a ``to_pandas()`` method) as pandas. polars and pyarrow tables have no
  index, so their time is the column named ``time``, or else the first column.
* :func:`output` gives a table that moniac returns in the library that
  ``mn.options.dataframe`` names. Inside moniac every table stays pandas: when the
  caller of the function that returns the table is moniac's own code (not counting
  the ``_facade`` modules, which only pass calls on), the table is returned unchanged.
  So analyses can call ``model.run()`` and use pandas whatever the option says, while
  the user receives polars.
* :func:`to_polars` converts without pyarrow and keeps the metadata of a result table
  (units, labels, the time unit) that pandas holds in ``df.attrs`` and polars has no
  place for; :func:`attrs_of` reads it back, and the ``df.sd`` namespace of polars
  tables uses it.
* :func:`frame_to_xarray` and :func:`ensemble_to_xarray` build ``xarray.Dataset``\\s
  with the units in ``attrs``.

polars and xarray are optional and imported on first use.
"""

from __future__ import annotations

import difflib
import inspect
import weakref
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Protocol, TypeAlias

import numpy as np
import pandas as pd

from ..i18n import msg
from ..ir.model import column_names
from .options import options

if TYPE_CHECKING:
    import polars as pl
    import xarray as xr

    from .results import Ensemble

#: Key in the remembered metadata of a polars table: the column that was the index.
INDEX = "index"


class SupportsToPandas(Protocol):
    """Any object with a ``to_pandas()`` method, such as a pyarrow ``Table``."""

    def to_pandas(self) -> Any: ...


#: The type of a table that moniac reads with :func:`to_pandas`: a pandas DataFrame or
#: Series, a polars DataFrame, LazyFrame or Series, a pyarrow Table, or any object with
#: a ``to_pandas()`` method. A table without an index takes its ``time`` column, or else
#: its first column, as the times. The alias is a string, so it imports neither polars
#: nor pyarrow.
TableLike: TypeAlias = (
    "pd.DataFrame | pd.Series | pl.DataFrame | pl.LazyFrame | pl.Series | SupportsToPandas"
)

# Metadata of the polars tables moniac made, by id, while the table lives.
_ATTRS: dict[int, dict] = {}
_NAMESPACE = {"registered": False}


# ----------------------------------------------------------------------------
# optional libraries
# ----------------------------------------------------------------------------
def polars():
    """The polars module, with the ``df.sd`` namespace registered (needs ``polars``)."""
    try:
        import polars as pl
    except ImportError:
        raise ImportError(msg("need_polars")) from None
    if not _NAMESPACE["registered"]:
        from .results import SDNamespace

        pl.api.register_dataframe_namespace("sd")(SDNamespace)
        _NAMESPACE["registered"] = True
    return pl


def xarray():
    """The xarray module (needs ``xarray``)."""
    try:
        import xarray as xr
    except ImportError:
        raise ImportError(msg("need_xarray")) from None
    return xr


# ----------------------------------------------------------------------------
# metadata of polars tables
# ----------------------------------------------------------------------------
def remember(frame: Any, attrs: dict) -> None:
    """Keep ``attrs`` for ``frame`` (a polars table) as long as the table lives."""
    key = id(frame)
    _ATTRS[key] = dict(attrs)
    weakref.finalize(frame, _ATTRS.pop, key, None)


def attrs_of(frame: Any) -> dict | None:
    """The metadata kept for a polars table that moniac made, or None."""
    return _ATTRS.get(id(frame))


# ----------------------------------------------------------------------------
# tables in
# ----------------------------------------------------------------------------
def _with_index(df: pd.DataFrame, meta: dict | None) -> pd.DataFrame:
    """Set the index of a table that came without one (polars, pyarrow)."""
    if not (isinstance(df.index, pd.RangeIndex) and df.index.name is None):
        return df  # pyarrow kept a pandas index
    if meta is not None:
        name = meta.get(INDEX)
        return df.set_index(name) if name in df.columns else df
    if "time" in df.columns:
        return df.set_index("time")
    if df.shape[1] >= 2:
        return df.set_index(df.columns[0])
    return df


def _from_polars(obj: Any) -> Any:
    pl = polars()
    if isinstance(obj, pl.LazyFrame):
        obj = obj.collect()
    if isinstance(obj, pl.Series):
        return pd.Series(obj.to_numpy(), name=obj.name)
    if not isinstance(obj, pl.DataFrame):
        return obj
    meta = attrs_of(obj)
    df = pd.DataFrame({c: obj[c].to_numpy() for c in obj.columns})
    df = _with_index(df, meta)
    if meta:
        df.attrs.update({k: v for k, v in meta.items() if k != INDEX})
    return df


def to_pandas(obj: Any) -> Any:
    """Read a table in any dataframe library as pandas; other objects pass unchanged.

    pandas objects are returned as they are. polars DataFrames, LazyFrames and Series
    are converted without pyarrow; a table that moniac returned gets back its index and
    ``attrs``. Other objects with a ``to_pandas()`` method (pyarrow tables and arrays,
    xarray objects, ...) are converted by it. A table without an index takes the column
    named ``time`` as its index, or else its first column.
    """
    if obj is None or isinstance(obj, (pd.DataFrame, pd.Series)):
        return obj
    if type(obj).__module__.partition(".")[0] == "polars":
        return _from_polars(obj)
    convert = getattr(obj, "to_pandas", None)
    if not callable(convert):
        return obj
    out = convert()
    return _with_index(out, None) if isinstance(out, pd.DataFrame) else out


# ----------------------------------------------------------------------------
# tables out
# ----------------------------------------------------------------------------
def to_polars(df: pd.DataFrame, index: str | None = None) -> pl.DataFrame:
    """A pandas table as polars, its index as the first column (unless it is a plain
    0, 1, 2 ... index), its ``attrs`` remembered for :func:`attrs_of`.

    ``index`` names the index column; by default it is the index's own name, or
    ``"index"``. No pyarrow is needed.
    """
    pl = polars()
    plain = isinstance(df.index, pd.RangeIndex) and df.index.name is None
    cols: dict[str, Any] = {}
    name = None
    if index is not None or not plain:
        name = str(index or df.index.name or "index")
        cols[name] = df.index.to_numpy()
    for c in df.columns:
        values = df[c].to_numpy()
        # Python objects (strings, lists of names) let polars infer String and List types
        cols[str(c)] = values.tolist() if values.dtype == object else values
    frame = pl.DataFrame(cols)
    remember(frame, {**df.attrs, INDEX: name})
    return frame


def _inside_moniac(depth: int) -> bool:
    """Whether the frame ``depth`` levels above the caller is moniac's own code;
    ``_facade`` modules, which only pass calls on, are skipped."""
    frame = inspect.currentframe()
    for _ in range(depth + 1):
        frame = frame.f_back if frame is not None else None
    while frame is not None:
        name = frame.f_globals.get("__name__", "")
        if not (name == "moniac" or name.startswith("moniac.")):
            return False
        if not name.endswith("._facade"):
            return True
        frame = frame.f_back
    return False


def output(table: Any) -> Any:
    """A table that a public function returns, in the library of ``mn.options.dataframe``.

    Call it in the ``return`` statement of the function that hands the table out. The
    table stays pandas when the option is ``"pandas"``, when it is not a DataFrame (a
    Series keeps its index) and when the function was called by moniac's own code.
    """
    if options.dataframe == "pandas" or not isinstance(table, pd.DataFrame):
        return table
    if _inside_moniac(2):
        return table
    return to_polars(table)


def as_output(table: Any) -> Any:
    """Like :func:`output`, but for a table that leaves moniac whoever called (such as
    the result a notebook magic stores in the user's namespace)."""
    if options.dataframe == "pandas" or not isinstance(table, pd.DataFrame):
        return table
    return to_polars(table)


# ----------------------------------------------------------------------------
# xarray
# ----------------------------------------------------------------------------
def _dataset_attrs(attrs: dict) -> dict:
    keys = ("model", "time_unit", "method", "dt", "rng")
    return {k: attrs[k] for k in keys if isinstance(attrs.get(k), (str, int, float))}


def _describe(ds: xr.Dataset, attrs: dict) -> xr.Dataset:
    """Units, labels and kinds of the variables, and the time unit, in ``attrs``."""
    units = attrs.get("units") or {}
    labels = attrs.get("labels") or {}
    kinds = attrs.get("kinds") or {}
    for name in ds.data_vars:
        var = ds[name]
        if units.get(name):
            var.attrs["units"] = units[name]
        if labels.get(name) and labels[name] != name:
            var.attrs["long_name"] = labels[name]
        if kinds.get(name):
            var.attrs["kind"] = kinds[name]
    ds["time"].attrs["long_name"] = "time"
    if attrs.get("time_unit"):
        ds["time"].attrs["units"] = attrs["time_unit"]
    for name in ds.coords:
        if name not in ("time", "run") and units.get(name):
            ds[name].attrs["units"] = units[name]
    return ds


def families(attrs: dict | None, columns: Any) -> dict[str, tuple[list[str], list[list[str]]]]:
    """The variables with dimensions whose values are all among ``columns``.

    For each: the names of its dimensions and the elements of each. A table says so in
    ``attrs`` (``var_dims`` and ``dims``, see :func:`moniac.core.model.result_meta`).
    """
    attrs = attrs or {}
    labels = attrs.get("dims") or {}
    have = {str(c) for c in columns}
    out = {}
    for name, dims in (attrs.get("var_dims") or {}).items():
        if not all(d in labels for d in dims):
            continue
        elements = [list(labels[d]) for d in dims]
        if all(c in have for c in column_names(name, elements)):
            out[name] = (list(dims), elements)
    return out


def family_columns(attrs: dict | None, columns: Any, name: str) -> list[str] | None:
    """The columns of the variable ``name`` when it has dimensions, else None."""
    found = families(attrs, columns).get(name)
    return None if found is None else column_names(name, found[1])


def expand_families(df: pd.DataFrame, names: Any) -> list[str]:
    """``names`` with every variable that has dimensions replaced by its columns."""
    out: list[str] = []
    for name in names:
        out.extend(family_columns(df.attrs, df.columns, str(name)) or [str(name)])
    return out


def family_frame(df: pd.DataFrame, name: str) -> pd.DataFrame | pd.Series:
    """The values of one variable of a result table (``df.sd.get``).

    A variable with dimensions gives a table with one column for each element, the
    levels of the columns named after the dimensions; any other column gives a Series.
    """
    name = str(name)
    found = families(df.attrs, df.columns).get(name)
    if found is None:
        if name in df.columns:
            return df[name]
        pool = [*map(str, df.columns), *(df.attrs.get("var_dims") or {})]
        close = difflib.get_close_matches(name, pool, n=3, cutoff=0.6)
        hint = f" Did you mean: {', '.join(close)}?" if close else ""
        raise KeyError(msg("sd_get_unknown", name=name, hint=hint))
    dims, elements = found
    out = df[column_names(name, elements)].copy()
    if len(dims) == 1:
        out.columns = pd.Index(elements[0], name=dims[0])
    else:
        out.columns = pd.MultiIndex.from_product(elements, names=dims)
    out.attrs = dict(df.attrs)
    return out


def _dim_coords(found: Mapping[str, tuple[list[str], list[list[str]]]]) -> dict[str, list[str]]:
    coords: dict[str, list[str]] = {}
    for dims, elements in found.values():
        coords.update(zip(dims, elements))
    return coords


def frame_to_xarray(df: pd.DataFrame) -> xr.Dataset:
    """One run's table as an ``xarray.Dataset`` with the dimension ``time``.

    A variable with named dimensions is one data variable with the dimensions ``time``
    and its own.
    """
    xr = xarray()
    found = families(df.attrs, df.columns)
    data: dict[str, Any] = {}
    done: set[str] = set()
    for c in map(str, df.columns):
        if c in done:
            continue
        name = c.split("[", 1)[0]
        if name in found and name not in data:
            dims, elements = found[name]
            columns = column_names(name, elements)
            if c in columns:
                block = df[columns].to_numpy(dtype=float)
                data[name] = (("time", *dims), block.reshape(len(df), *map(len, elements)))
                done.update(columns)
                continue
        data[c] = ("time", df[c].to_numpy(dtype=float))
    ds = xr.Dataset(
        data,
        coords={"time": df.index.to_numpy(dtype=float), **_dim_coords(found)},
        attrs=_dataset_attrs(df.attrs),
    )
    return _describe(ds, df.attrs)


def ensemble_to_xarray(ens: Ensemble) -> xr.Dataset:
    """An ensemble as an ``xarray.Dataset``: dimensions ``time`` and the swept
    parameters of a grid, or ``time`` and ``run`` with the parameters as coordinates.

    The named dimensions of a variable come after these.
    """
    xr = xarray()
    n_t, _, n_r = ens.values.shape
    shape = tuple(len(v) for v in ens.grid.values())
    coords: dict[str, Any] = {"time": ens.times}
    if ens.grid and int(np.prod(shape)) == n_r:
        dims: tuple[str, ...] = ("time", *ens.grid)
        coords.update({k: np.asarray(v) for k, v in ens.grid.items()})
        for c in ens.params.columns:  # parameters fixed by sel(): scalar coordinates
            values = pd.unique(ens.params[c].to_numpy())
            if c not in ens.grid and len(values) == 1:
                coords[str(c)] = values[0]
    else:
        shape = (n_r,)
        dims = ("time", "run")
        coords["run"] = np.arange(n_r)
        coords.update({str(c): ("run", ens.params[c].to_numpy()) for c in ens.params.columns})
    found = families(ens.meta, ens.names)
    position = {n: i for i, n in enumerate(ens.names)}
    data: dict[str, Any] = {}
    done: set[str] = set()
    for c in ens.names:
        if c in done:
            continue
        name = c.split("[", 1)[0]
        if name in found and name not in data:
            own, elements = found[name]
            columns = column_names(name, elements)
            if c in columns:
                block = ens.values[:, [position[x] for x in columns], :]  # time, element, run
                block = block.transpose(0, 2, 1).reshape(n_t, *shape, *map(len, elements))
                data[name] = ((*dims, *own), block)
                done.update(columns)
                continue
        data[c] = (dims, ens.values[:, position[c], :].reshape(n_t, *shape))
    coords.update(_dim_coords(found))
    ds = xr.Dataset(data, coords=coords, attrs=_dataset_attrs(ens.meta))
    return _describe(ds, ens.meta)
