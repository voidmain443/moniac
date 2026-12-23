"""Model time from calendar dates, and time series as functions of model time.

The engine needs these to read ``data`` variables and time-varying constants, so they
live in ``core``; :mod:`moniac.data.timeutil` keeps the older import path.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pandas as pd

from ..errors import ModelError, shown_text
from . import functions as F
from .frames import to_pandas


def to_decimal_year(index) -> np.ndarray:
    """Convert dates to decimal years: 2020-07-02 -> about 2020.5.

    Numeric input is returned as floats unchanged.
    """
    if isinstance(index, pd.PeriodIndex):
        index = index.to_timestamp()
    if isinstance(index, (pd.DatetimeIndex, pd.Series)) and pd.api.types.is_datetime64_any_dtype(
        index
    ):
        idx = pd.DatetimeIndex(index)
        year = idx.year.to_numpy()
        start = pd.to_datetime(pd.Series(year).astype(str) + "-01-01").to_numpy()
        end = pd.to_datetime(pd.Series(year + 1).astype(str) + "-01-01").to_numpy()
        frac = (idx.to_numpy() - start) / (end - start)
        return year + frac.astype(float)
    return np.asarray(index, dtype=float)


def time_values(index) -> np.ndarray:
    """Model time for a pandas index (dates become decimal years)."""
    return to_decimal_year(index)


def time_function(value, name: str) -> Callable:
    """Turn a Series, DataFrame column, (times, values) pair, number or callable into f(t).

    Series and tables may be pandas, polars or pyarrow (see
    :func:`moniac.core.frames.to_pandas`).
    """
    if isinstance(value, F.TimeSeriesInput):
        return value
    value = to_pandas(value)
    if isinstance(value, pd.DataFrame):
        if value.shape[1] != 1:
            raise ModelError(f"data for '{shown_text(name)}' must be a single column")
        value = value.iloc[:, 0]
    if isinstance(value, pd.Series):
        return F.TimeSeriesInput(time_values(value.index), value.to_numpy(dtype=float), name)
    if isinstance(value, tuple) and len(value) == 2:
        return F.TimeSeriesInput(value[0], value[1], name)
    if isinstance(value, (int, float, np.floating)):
        v = float(value)
        return lambda t: v
    if callable(value):
        return value
    raise ModelError(f"cannot use {type(value).__name__} as a time series for '{shown_text(name)}'")
