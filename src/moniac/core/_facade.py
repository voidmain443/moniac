"""The methods of ``core`` objects that call the outer packages.

``core`` is the bottom layer of moniac: its modules import nothing outside ``core``,
``errors`` and ``i18n``. The convenience methods that reach outwards, such as
``m.diagram()``, ``m.loops()`` and ``df.sd.plot()``, live in this module as mixins that
:class:`~moniac.Model`, :class:`~moniac.Ensemble` and the ``.sd`` accessor inherit. Each
method does one lazy import and one call, so the work stays in the outer package.
The import-linter contract in ``pyproject.toml`` allows these imports for this module
only.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from os import PathLike

    import pandas as pd

    from ..analysis.calibration import CalibrationResult
    from ..analysis.equilibrium import EquilibriumResult
    from ..analysis.optimize import BackcastResult, OptimizeResult
    from ..experiment.scenarios import ExperimentResult
    from ..experiment.simulator import Simulator
    from ..viz.explore import Explorer
    from ..viz.studio import Studio
    from .elements import Element
    from .frames import TableLike
    from .model import Model
    from .modules import Module
    from .results import Ensemble
    from .symbolic import Variable


def definition_line(element: Element, dims: tuple[str, ...] | None = None) -> str:
    """One element as a line of the moniac language (``Variable`` and ``Lookup`` reprs).

    ``dims`` are the element's dimensions when it does not name them itself.
    """
    from ..dsl.writer import definition_line

    return definition_line(element, dims)


class ModelFacade:
    """Methods of :class:`~moniac.Model` that call ``dsl``, ``analysis``, ``experiment``
    and ``viz``."""

    @classmethod
    def from_text(cls, text: str, name: str | None = None) -> Model:
        """Same as :func:`moniac.parse`."""
        from ..dsl.parser import parse

        return parse(text, name=name)

    @classmethod
    def from_file(cls, path: str | PathLike[str]) -> Model:
        """Same as :func:`moniac.parse_file`."""
        from ..dsl.parser import parse_file

        return parse_file(path)

    def module(self, name: str, source: Model | str | PathLike[str], /, **bindings) -> Module:
        """Add a model as a module and return the module: ``m.module("labour", "population")``.

        ``source`` is the id of a library model, the path of a model file or a
        :class:`~moniac.Model`. Its variables become variables of this model under the
        module's name (``labour.population``). Each keyword argument names a constant
        or an auxiliary of the source and gives it an equation of this model, which
        makes it an input of the module: ``birth_rate=fertility * 0.5``. The module
        runs with the time settings of this model.
        """
        from ..dsl.blocks import include

        return include(cast("Model", self), name, source, bindings)

    def to_text(self) -> str:
        """The model in the moniac language (equations only)."""
        from ..dsl.writer import to_text

        return to_text(cast("Model", self))

    def to_markdown(self) -> str:
        """A literate Markdown document with front matter and an ``sd`` block."""
        from ..dsl.writer import to_markdown

        return to_markdown(cast("Model", self))

    def to_xmile(self, path: str | PathLike[str] | None = None) -> str:
        """The model as an XMILE 1.0 document, the interchange format of system dynamics
        tools; written to ``path`` when one is given. :func:`moniac.read_xmile` reads it
        back. See :mod:`moniac.io.xmile_write` for what XMILE has no place for."""
        from ..io.xmile_write import to_xmile

        return to_xmile(cast("Model", self), path)

    def to_pysd(self, **kwargs):
        """The model as a PySD model, through XMILE (needs ``moniac[interop]``).

        Keyword arguments go to ``pysd.read_xmile``."""
        from ..io.pysd import to_pysd

        return to_pysd(cast("Model", self), **kwargs)

    def loops(self, **kwargs) -> pd.DataFrame:
        """Feedback loops with their polarity (R = reinforcing, B = balancing)."""
        from ..analysis.loops import loops

        return loops(cast("Model", self), **kwargs)

    def links(self, **kwargs) -> pd.DataFrame:
        """Causal links with their polarity."""
        from ..analysis.loops import links

        return links(cast("Model", self), **kwargs)

    def diagram(
        self,
        kind: str = "sfd",
        *,
        style: str = "sketch",
        run: TableLike | bool | None = None,
        baseline: TableLike | bool | None = None,
        positions=None,
        lang: str | None = None,
        **kwargs,
    ):
        """Stock-and-flow (``"sfd"``) or causal loop (``"cld"``) diagram.

        The default ``style="sketch"`` draws the model in system dynamics notation as
        SVG: stocks as boxes, flows as pipes with valves, curved links marked with
        their polarity, and R/B markers for the feedback loops. ``run=`` (a result,
        or ``True`` to run the model) puts a small graph of each variable's behaviour
        into the diagram and ``baseline=`` adds a second run in grey. A layout saved
        from :meth:`studio` is used when there is one. ``style="mermaid"`` gives the
        Mermaid text diagram (``direction=``, ``constants=``, ``polarity=``).

        A module is drawn as one box with its input and output ports.
        ``expand="retailer"`` shows the inside of that module, a list several, and
        ``expand=True`` every variable of every module.
        """
        from ..viz.diagram import draw_model

        return draw_model(
            cast("Model", self),
            kind,
            style=style,
            run=run,
            baseline=baseline,
            positions=positions,
            lang=lang,
            **kwargs,
        )

    def studio(
        self,
        *,
        port: int | None = None,
        open_browser: bool = True,
        lang: str | None = None,
        **kwargs,
    ) -> Studio:
        """Open the model in moniac studio, a page served from this computer.

        The page shows the stock-and-flow diagram with a slider on every constant
        and a small graph in every variable; moving a slider re-runs the model at
        once, and a time player fills the stocks and runs the flows. Returns the
        running :class:`moniac.viz.studio.Studio`: ``.url`` is its address,
        ``.show()`` embeds it in a local notebook and ``.stop()`` ends it. Other
        keywords go to :meth:`run`.
        """
        from ..viz.studio import studio

        return studio(
            cast("Model", self), port=port, open_browser=open_browser, lang=lang, **kwargs
        )

    def equilibrium(self, **kwargs) -> EquilibriumResult:
        """Find a steady state and classify its stability."""
        from ..analysis.equilibrium import equilibrium

        return equilibrium(cast("Model", self), **kwargs)

    def sweep(
        self,
        param: str | Variable | Mapping | None = None,
        values: Iterable[float] | None = None,
        **kwargs,
    ) -> Ensemble:
        """Run once per value of ``param``, or once per combination of values (vectorised).

        ``m.sweep("saving_rate", [0.1, 0.2, 0.3])`` gives three runs, and
        ``m.sweep(saving_rate=[0.1, 0.2, 0.3], depreciation=[0.03, 0.05])`` the six
        combinations as one :class:`~moniac.Ensemble` with the swept constants as its
        grid: ``ens.sel(saving_rate=0.2)``, ``ens.to_xarray()``. Options of :meth:`run`
        (``stop=``, ``rng=`` ...) go to the run.
        """
        from ..analysis.sensitivity import sweep

        return sweep(cast("Model", self), param, values, **kwargs)

    def monte_carlo(self, dists: Mapping | None = None, n: int = 200, **kwargs) -> Ensemble:
        """Monte Carlo runs with parameters drawn from ``dists``."""
        from ..analysis.sensitivity import monte_carlo

        return monte_carlo(cast("Model", self), dists, n=n, **kwargs)

    def calibrate(self, data: TableLike, params: dict, **kwargs) -> CalibrationResult:
        """Estimate constants by fitting the model to data: ``mn.calibrate(m, data, params)``.

        ``data`` may also be a polars or pyarrow table. Other keywords go to
        :func:`moniac.analysis.calibration.calibrate`. This model stays as it is; the
        result's ``model`` is a copy with the estimates.
        """
        from ..analysis.calibration import calibrate

        return calibrate(cast("Model", self), data, params, **kwargs)

    def optimize(
        self,
        objective: Callable[[pd.DataFrame], float] | str | Sequence[str],
        params: dict,
        **kwargs,
    ) -> OptimizeResult:
        """Constants that minimise or maximise an objective: ``mn.optimize(m, objective, params)``.

        Other keywords (``maximize=True`` ...) go to
        :func:`moniac.analysis.optimize.optimize`. This model stays as it is.
        """
        from ..analysis.optimize import optimize

        return optimize(cast("Model", self), objective, params, **kwargs)

    def backcast(self, targets: dict, controls: dict, **kwargs) -> BackcastResult:
        """The policy that reaches future targets: ``mn.backcast(m, targets, controls)``.

        Other keywords (``knots=`` ...) go to :func:`moniac.analysis.optimize.backcast`.
        This model stays as it is.
        """
        from ..analysis.optimize import backcast

        return backcast(cast("Model", self), targets, controls, **kwargs)

    def explore(
        self, params: Iterable[str] | None = None, watch: Iterable[str] | None = None, **kwargs
    ) -> Explorer:
        """Sliders for constants that re-run the model and redraw it (Jupyter).

        ``params`` names the constants to put on sliders (default: every constant
        with a number value, up to 12) and ``watch`` the variables to draw
        (default: the stocks, up to 4). ``ranges={"name": (min, max)}`` overrides
        a slider's range; other keywords go to :meth:`run`. The run with the
        default values stays on the chart in grey. See
        :class:`moniac.viz.explore.Explorer`.
        """
        from ..viz.explore import Explorer

        return Explorer(cast("Model", self), params, watch, **kwargs)

    def simulator(self, **kwargs) -> Simulator:
        """Step-by-step simulator for interactive use and decision games."""
        from ..experiment.simulator import Simulator

        return Simulator(cast("Model", self), **kwargs)

    def experiment(self, id: str | None = None, **run_kwargs) -> ExperimentResult:
        """Run a thought experiment from the model file: baseline vs. scenario."""
        from ..experiment.scenarios import run_thought_experiment

        return run_thought_experiment(cast("Model", self), id, **run_kwargs)


class EnsembleFacade:
    """Methods of :class:`~moniac.Ensemble` that call ``viz``."""

    def plot(self, name: str, kind: str = "auto", **kwargs):
        """One line per run for small sweeps (up to 8 runs), otherwise a fan chart.

        ``kind="lines"`` or ``kind="fan"`` forces the form.
        """
        from ..viz.plot import plot_runs

        return plot_runs(cast("Ensemble", self), name, kind, **kwargs)


class SDAccessorFacade:
    """Methods of the ``df.sd`` accessor that call ``viz`` and ``analysis``."""

    _df: pd.DataFrame

    def plot(self, columns=None, **kwargs):
        """Line chart of the chosen columns (all stocks by default)."""
        from ..viz.plot import plot

        return plot(self._df, columns, **kwargs)

    def phase(self, x: str, y: str, **kwargs):
        """Phase plot: ``y`` against ``x``."""
        from ..viz.plot import plot_phase

        return plot_phase(self._df, x, y, **kwargs)

    def fit(self, observed: TableLike, columns: Sequence[str] | None = None) -> pd.DataFrame:
        """Fit statistics (RMSE, MAPE, Theil decomposition) against data."""
        from ..analysis.validation import fit_table

        return fit_table(self._df, observed, columns)
