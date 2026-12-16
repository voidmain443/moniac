"""The methods of ``experiment`` objects that call ``viz``.

``experiment`` sits below ``viz`` in the layers, so its modules do not import ``viz``.
The methods that draw live here as mixins; each does one lazy import and one call. The
import-linter contract in ``pyproject.toml`` allows these imports for this module only.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from .game import DecisionGame
    from .scenarios import ExperimentResult


class ExperimentResultFacade:
    """Methods of :class:`~moniac.experiment.scenarios.ExperimentResult` that call ``viz``."""

    def plot(self, column: str | None = None, **kwargs):
        """One variable across the scenarios (default: the first watched one)."""
        from ..viz.plot import plot_scenarios

        return plot_scenarios(cast("ExperimentResult", self), column, **kwargs)


class DecisionGameFacade:
    """Methods of :class:`~moniac.DecisionGame` that call ``viz``."""

    def widget(self, chart: list[str] | None = None):
        """Play the game in Jupyter (requires ``ipywidgets``)."""
        from ..viz.game import game_widget

        return game_widget(cast("DecisionGame", self), chart)
