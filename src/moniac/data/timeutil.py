"""Converting calendar dates to model time (decimal years)."""

from __future__ import annotations

import numpy as np
import pandas as pd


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
