"""Converting calendar dates to model time (decimal years).

The functions live in :mod:`moniac.core.timeutil`, because the engine uses them too;
this module keeps the import path ``moniac.data.timeutil`` working.
"""

from __future__ import annotations

from ..core.timeutil import time_values, to_decimal_year

__all__ = ["time_values", "to_decimal_year"]
