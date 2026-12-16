"""Helpers that several chart modules of :mod:`moniac.viz` share.

The module name starts with an underscore because it belongs to ``viz``: modules
outside the package do not import it.
"""

from __future__ import annotations

import pandas as pd

from ..i18n import label, unit_text


def pyplot():
    """``matplotlib.pyplot``, imported on first use so ``import moniac`` stays quick."""
    import matplotlib.pyplot as plt

    return plt


def display_name(df: pd.DataFrame, name: str, labels: dict | None) -> str:
    """The label to show for column ``name``: from ``labels``, else from the run's labels."""
    if labels and name in labels:
        return labels[name]
    return (df.attrs.get("labels") or {}).get(name, name)


def time_label(df) -> str:
    """Axis label for time with the time unit of a result table or ensemble."""
    unit = df.attrs.get("time_unit") if hasattr(df, "attrs") else None
    if unit is None and hasattr(df, "meta"):
        unit = df.meta.get("time_unit")
    return f"{label('time')} ({unit_text(unit)})" if unit else label("time")


def with_unit(name: str, unit) -> str:
    """``"name [unit]"``, or just the name for a missing or dimensionless unit."""
    if not unit or dimensionless(unit):
        return name
    return f"{name} [{unit_text(unit)}]"


def dimensionless(unit) -> bool:
    """True if ``unit`` parses as a dimensionless unit (``1``, ``%``, ``people/people``)."""
    from ..core.units import parse_unit

    try:
        parsed = parse_unit(unit)
    except Exception:
        return False
    return parsed is not None and parsed.dimensionless
