"""The methods of ``analysis`` results that call ``viz``.

``analysis`` sits below ``viz`` in the layers, so its modules do not import ``viz``. The
``plot()`` methods of the result objects live here as mixins; each does one lazy import
and one call. The import-linter contract in ``pyproject.toml`` allows these imports for
this module only.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    import pandas as pd

    from .equilibrium import EquilibriumResult
    from .optimize import BackcastResult, OptimizeResult


class CalibrationResultFacade:
    """Methods of :class:`~moniac.analysis.calibration.CalibrationResult` that call ``viz``."""

    simulated: pd.DataFrame
    observed: pd.DataFrame
    stats: pd.DataFrame

    def plot(self, **kwargs):
        """Simulated lines against the data points, one panel per target."""
        from ..viz.plot import plot_fit

        return plot_fit(self.simulated, self.observed, list(self.stats.index), **kwargs)


class BackcastResultFacade:
    """Methods of :class:`~moniac.analysis.optimize.BackcastResult` that call ``viz``."""

    def plot(self, columns=None, **kwargs):
        """The run with the policy, with the targets as diamonds."""
        from ..viz.plot import plot_backcast

        return plot_backcast(cast("BackcastResult", self), columns, **kwargs)


class OptimizeResultFacade:
    """Methods of :class:`~moniac.analysis.optimize.OptimizeResult` that call ``viz``."""

    def plot(self, columns=None, **kwargs):
        """The run with the best constants: the objective's variable, or else the stocks."""
        from ..viz.plot import plot_optimum

        return plot_optimum(cast("OptimizeResult", self), columns, **kwargs)


class EquilibriumResultFacade:
    """Methods of :class:`~moniac.analysis.equilibrium.EquilibriumResult` that call ``viz``."""

    def plot(self, **kwargs):
        """The eigenvalues in the complex plane, with the stable half shaded."""
        from ..viz.plot import plot_eigenvalues

        return plot_eigenvalues(cast("EquilibriumResult", self), **kwargs)
