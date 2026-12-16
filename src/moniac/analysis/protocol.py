"""One protocol for the results of analyses.

Every analysis that returns a result object answers the same calls, so what you learn
on one works on the others::

    fit = m.calibrate(data, {"saving_rate": (0.05, 0.4)})
    fit.summary()      # a headline and short tables
    fit.to_frame()     # the values found, one row each
    fit.plot()         # a chart of the result
    fit.model          # the model behind the result

:class:`~moniac.analysis.calibration.CalibrationResult`,
:class:`~moniac.analysis.optimize.OptimizeResult`,
:class:`~moniac.analysis.optimize.BackcastResult` and
:class:`~moniac.analysis.equilibrium.EquilibriumResult` follow
:class:`AnalysisResult`. Sweeps and Monte Carlo runs return an
:class:`~moniac.Ensemble`, and loops, ``dt_test`` and ``extreme_conditions`` a
pandas table, which have their own methods.
"""

from __future__ import annotations

import html
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    import pandas as pd

    from ..core.model import Model


class Summary:
    """A short report of an analysis result: a headline and one or more small tables.

    A notebook shows it as HTML and a terminal as text. ``title`` is the headline and
    ``tables`` holds the tables by name, so ``fit.summary()["values"]`` is a DataFrame.
    """

    def __init__(self, title: str, tables: Mapping[str, pd.DataFrame]):
        self.title = title
        self.tables: dict[str, pd.DataFrame] = dict(tables)

    def __getitem__(self, name: str) -> pd.DataFrame:
        return self.tables[name]

    def __repr__(self) -> str:
        return "\n\n".join([self.title, *(t.to_string() for t in self.tables.values())])

    def _repr_html_(self) -> str:
        body = "".join(t._repr_html_() or t.to_html() for t in self.tables.values())
        return f"<div><p><b>{html.escape(self.title)}</b></p>{body}</div>"


@runtime_checkable
class AnalysisResult(Protocol):
    """What every analysis result answers: ``summary()``, ``to_frame()``, ``plot()``, ``model``.

    ``isinstance(result, AnalysisResult)`` checks that an object has all four. The
    tables of ``to_frame()`` use the same columns in every class where they can: one
    row per constant (or stock) with its ``value``, and ``lower`` and ``upper`` where
    the analysis had bounds.
    """

    @property
    def model(self) -> Model | None:
        """The model behind the result. Analyses never change the model they receive."""
        ...

    def summary(self) -> Summary:
        """A headline and short tables, shown as HTML in a notebook."""
        ...

    def to_frame(self) -> pd.DataFrame:
        """The values the analysis found, as a table."""
        ...

    def plot(self, *args: Any, **kwargs: Any) -> Any:
        """A chart of the result (matplotlib)."""
        ...
