"""moniac — system dynamics for economists.

Write stock-flow models in a Markdown-like language, simulate them in
Jupyter, and test them against data::

    import moniac as mn

    m = mn.parse('''
    stock Population = 1000 [people]
    flow births: -> Population = Population * birth_rate [people/year]
    flow deaths: Population -> = Population / lifetime [people/year]
    const birth_rate = 0.03 [1/year]
    const lifetime = 70 [year]
    ''')
    df = m.run(stop=50)
    df.sd.plot()

The name honours MONIAC, the hydraulic computer Bill Phillips built in 1949
to simulate a national economy with water flowing between tanks.
"""

import typing as _typing

from ._version import __version__
from .core.functions import PUBLIC_FUNCTIONS as functions
from .core.model import Model
from .core.results import Ensemble
from .dsl.parser import parse, parse_file
from .errors import (
    AlgebraicLoopError,
    EquationError,
    ModelError,
    MoniacError,
    ParseError,
    SimulationError,
    SimulationWarning,
    UndefinedNameError,
)
from .i18n import get_lang, set_lang

__all__ = [
    "__version__",
    "Model",
    "Ensemble",
    "parse",
    "parse_file",
    "load",
    "set_lang",
    "get_lang",
    "functions",
    "MoniacError",
    "ParseError",
    "EquationError",
    "ModelError",
    "UndefinedNameError",
    "AlgebraicLoopError",
    "SimulationError",
    "SimulationWarning",
]


def load(name_or_path) -> Model:
    """Load a model file (``.md``/``.sd``/``.mdl``) or a model from the built-in library."""
    from pathlib import Path

    p = Path(str(name_or_path))
    if p.exists():
        if p.suffix.lower() == ".mdl":
            from .io.vensim import read_vensim

            return read_vensim(p)
        return parse_file(p)
    if p.suffix.lower() in (".md", ".sd", ".mdl", ".markdown") or len(p.parts) > 1:
        raise FileNotFoundError(f"no model file {str(p)!r}")
    from . import library

    return library.load(str(name_or_path))


def load_ipython_extension(ipython) -> None:
    """``%load_ext moniac`` registers the ``%%sd`` and ``%%cld`` cell magics."""
    from .jupyter import load_ipython_extension as _load

    _load(ipython)


# Sub-modules and helpers that load on first use, so ``import moniac`` stays quick.
_LAZY_MODULES = frozenset(
    {"analysis", "data", "experiment", "io", "jupyter", "library", "llm", "viz"}
)
_HELPERS = {
    "plot": ("viz.plot", "plot"),
    "plot_phase": ("viz.plot", "plot_phase"),
    "plot_compare": ("viz.plot", "plot_compare"),
    "plot_ensemble": ("viz.plot", "plot_ensemble"),
    "plot_fit": ("viz.plot", "plot_fit"),
    "use_korean_font": ("viz.style", "use_korean_font"),
    "cld": ("dsl.cld", "cld"),
    "CLD": ("dsl.cld", "CLD"),
    "loops": ("analysis.loops", "loops"),
    "links": ("analysis.loops", "links"),
    "equilibrium": ("analysis.equilibrium", "equilibrium"),
    "sweep": ("analysis.sensitivity", "sweep"),
    "monte_carlo": ("analysis.sensitivity", "monte_carlo"),
    "sample": ("analysis.sensitivity", "sample"),
    "calibrate": ("analysis.calibration", "calibrate"),
    "optimize": ("analysis.optimize", "optimize"),
    "backcast": ("analysis.optimize", "backcast"),
    "fit_stats": ("analysis.validation", "fit_stats"),
    "fit_table": ("analysis.validation", "fit_table"),
    "dt_test": ("analysis.validation", "dt_test"),
    "extreme_conditions": ("analysis.validation", "extreme_conditions"),
    "Experiment": ("experiment.scenarios", "Experiment"),
    "Simulator": ("experiment.simulator", "Simulator"),
    "DecisionGame": ("experiment.game", "DecisionGame"),
    "read_vensim": ("io.vensim", "read_vensim"),
}


def __getattr__(name):
    import importlib

    if name in _LAZY_MODULES:
        return importlib.import_module(f".{name}", __name__)
    if name in _HELPERS:
        mod, attr = _HELPERS[name]
        return getattr(importlib.import_module(f".{mod}", __name__), attr)
    raise AttributeError(f"module 'moniac' has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | _LAZY_MODULES | set(_HELPERS))


if _typing.TYPE_CHECKING:  # the lazy names, for editors and type checkers
    from . import analysis as analysis
    from . import data as data
    from . import experiment as experiment
    from . import io as io
    from . import jupyter as jupyter
    from . import library as library
    from . import llm as llm
    from . import viz as viz
    from .analysis.calibration import calibrate as calibrate
    from .analysis.equilibrium import equilibrium as equilibrium
    from .analysis.loops import links as links
    from .analysis.loops import loops as loops
    from .analysis.optimize import backcast as backcast
    from .analysis.optimize import optimize as optimize
    from .analysis.sensitivity import monte_carlo as monte_carlo
    from .analysis.sensitivity import sample as sample
    from .analysis.sensitivity import sweep as sweep
    from .analysis.validation import dt_test as dt_test
    from .analysis.validation import extreme_conditions as extreme_conditions
    from .analysis.validation import fit_stats as fit_stats
    from .analysis.validation import fit_table as fit_table
    from .dsl.cld import CLD as CLD
    from .dsl.cld import cld as cld
    from .experiment.game import DecisionGame as DecisionGame
    from .experiment.scenarios import Experiment as Experiment
    from .experiment.simulator import Simulator as Simulator
    from .io.vensim import read_vensim as read_vensim
    from .viz.plot import plot as plot
    from .viz.plot import plot_compare as plot_compare
    from .viz.plot import plot_ensemble as plot_ensemble
    from .viz.plot import plot_fit as plot_fit
    from .viz.plot import plot_phase as plot_phase
    from .viz.style import use_korean_font as use_korean_font
