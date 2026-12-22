"""moniac: system dynamics for economists, written in Python.

Variables are Python objects and equations are Python expressions, so a model is
ordinary code that works with loops, functions, NumPy, pandas and matplotlib::

    import moniac as mn

    m = mn.Model("population", stop=50, time_unit="year")
    population = m.stock("population", 1000, unit="people")
    birth_rate = m.const("birth_rate", 0.03, unit="1/year")
    lifetime = m.const("lifetime", 70, unit="year")
    m.flow("births", population * birth_rate, target=population, unit="people/year")
    m.flow("deaths", population / lifetime, source=population, unit="people/year")

    df = m.run()                 # a pandas DataFrame, one column per variable
    df.sd.plot()

Models can also be read from SD-Markdown files (:func:`load`, :func:`parse`), a
plain-text format for sharing models; both routes give the same :class:`Model`.

The name honours MONIAC, the hydraulic computer Bill Phillips built in 1949
to simulate a national economy with water flowing between tanks.
"""

import typing as _typing

from . import ir as ir
from ._version import __version__
from .core.dims import Dim
from .core.functions import PUBLIC_FUNCTIONS as functions
from .core.lowering import from_ir, read_json
from .core.model import Model
from .core.modules import Module
from .core.options import options
from .core.results import Ensemble
from .core.symbolic import (
    Condition,
    Expr,
    Lookup,
    Variable,
    abs,
    active_initial,
    allocate_by_priority,
    arccos,
    arcsin,
    arctan,
    clip,
    cos,
    delay,
    delay_conveyor,
    delay_fixed,
    exp,
    forecast,
    get_data_at_time,
    initial,
    interp,
    log,
    log10,
    lookup_area,
    lookup_backward,
    lookup_forward,
    lookup_invert,
    maximum,
    minimum,
    npv,
    pink_noise,
    pulse,
    pulse_train,
    quantum,
    queue_fifo,
    ramp,
    random_beta,
    random_binomial,
    random_exponential,
    random_gamma,
    random_normal,
    random_poisson,
    random_triangular,
    random_uniform,
    random_weibull,
    round,
    sample_if_true,
    sign,
    sin,
    smooth,
    sqrt,
    step,
    tan,
    tanh,
    time,
    time_step,
    trend,
    trunc,
    vector_rank,
    vector_select,
    vector_sort_order,
    vectorize,
    where,
    xidz,
    zidz,
)
from .dsl.parser import parse, parse_file
from .errors import (
    AlgebraicLoopError,
    DimensionError,
    EquationError,
    ModelError,
    MoniacError,
    ParseError,
    SimulationError,
    SimulationWarning,
    UndefinedNameError,
)
from .i18n import get_lang, set_lang
from .ir.diff import diff

#: Functions for equations, by group (the Python guide has the full table).
FUNCTION_GROUPS = {
    "math": [
        "where",
        "minimum",
        "maximum",
        "clip",
        "abs",
        "exp",
        "log",
        "log10",
        "sqrt",
        "sin",
        "cos",
        "tan",
        "arcsin",
        "arccos",
        "arctan",
        "tanh",
        "sign",
        "trunc",
        "round",
        "quantum",
        "xidz",
        "zidz",
        "interp",
    ],
    "time": [
        "time",
        "time_step",
        "step",
        "pulse",
        "ramp",
        "pulse_train",
    ],
    "random": [
        "random_uniform",
        "random_normal",
        "pink_noise",
        "random_exponential",
        "random_poisson",
        "random_gamma",
        "random_beta",
        "random_triangular",
        "random_binomial",
        "random_weibull",
    ],
    "memory": [
        "smooth",
        "delay",
        "delay_fixed",
        "trend",
        "forecast",
        "initial",
        "npv",
        "sample_if_true",
        "delay_conveyor",
        "queue_fifo",
        "active_initial",
    ],
    "lookup": [
        "lookup_forward",
        "lookup_backward",
        "lookup_invert",
        "lookup_area",
        "get_data_at_time",
    ],
    "array": [
        "vector_select",
        "vector_sort_order",
        "vector_rank",
        "allocate_by_priority",
    ],
}

__all__ = [
    "__version__",
    "Model",
    "Module",
    "Variable",
    "Dim",
    "DimensionError",
    "Lookup",
    "Expr",
    "Condition",
    "Ensemble",
    "vectorize",
    "where",
    "minimum",
    "maximum",
    "clip",
    "abs",
    "exp",
    "log",
    "log10",
    "sqrt",
    "sin",
    "cos",
    "tan",
    "arcsin",
    "arccos",
    "arctan",
    "tanh",
    "sign",
    "trunc",
    "round",
    "quantum",
    "xidz",
    "zidz",
    "interp",
    "time",
    "time_step",
    "step",
    "pulse",
    "ramp",
    "pulse_train",
    "random_uniform",
    "random_normal",
    "pink_noise",
    "smooth",
    "delay",
    "delay_fixed",
    "trend",
    "forecast",
    "initial",
    "npv",
    "sample_if_true",
    "random_exponential",
    "random_poisson",
    "random_gamma",
    "random_beta",
    "random_triangular",
    "random_binomial",
    "random_weibull",
    "delay_conveyor",
    "queue_fifo",
    "active_initial",
    "lookup_forward",
    "lookup_backward",
    "lookup_invert",
    "lookup_area",
    "get_data_at_time",
    "vector_select",
    "vector_sort_order",
    "vector_rank",
    "allocate_by_priority",
    "parse",
    "parse_file",
    "load",
    "read_json",
    "from_ir",
    "diff",
    "set_lang",
    "get_lang",
    "options",
    "functions",
    "FUNCTION_GROUPS",
    "MoniacError",
    "ParseError",
    "EquationError",
    "ModelError",
    "UndefinedNameError",
    "AlgebraicLoopError",
    "SimulationError",
    "SimulationWarning",
]


def load(name_or_path: "str | PathLike[str]") -> Model:
    """Load a model file (``.md``/``.sd``/``.mdl``/``.xmile``/``.stmx``/``.json``) or a model
    from the built-in library."""
    from pathlib import Path

    p = Path(str(name_or_path))
    if p.exists():
        if p.suffix.lower() == ".mdl":
            from .io.vensim import read_vensim

            return read_vensim(p)
        if p.suffix.lower() in (".xmile", ".stmx", ".itmx"):
            from .io.xmile import read_xmile

            return read_xmile(p)
        if p.suffix.lower() == ".json":
            return read_json(p)
        return parse_file(p)
    suffixes = (".md", ".sd", ".mdl", ".markdown", ".json", ".xmile", ".stmx", ".itmx")
    if p.suffix.lower() in suffixes or len(p.parts) > 1:
        raise FileNotFoundError(f"no model file {str(p)!r}")
    from . import library

    return library.load(str(name_or_path))


def load_ipython_extension(ipython) -> None:
    """``%load_ext moniac`` registers the ``%%sd`` and ``%%cld`` cell magics."""
    from .jupyter import load_ipython_extension as _load

    _load(ipython)


# Sub-modules and helpers that load on first use, so ``import moniac`` stays quick.
_LAZY_MODULES = frozenset(
    {"analysis", "data", "experiment", "io", "jupyter", "library", "llm", "patterns", "viz"}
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
    "read_xmile": ("io.xmile", "read_xmile"),
    "glossary": ("terms", "glossary"),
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
    from os import PathLike

    from . import analysis as analysis
    from . import data as data
    from . import experiment as experiment
    from . import io as io
    from . import jupyter as jupyter
    from . import library as library
    from . import llm as llm
    from . import patterns as patterns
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
    from .io.xmile import read_xmile as read_xmile
    from .terms import glossary as glossary
    from .viz.plot import plot as plot
    from .viz.plot import plot_compare as plot_compare
    from .viz.plot import plot_ensemble as plot_ensemble
    from .viz.plot import plot_fit as plot_fit
    from .viz.plot import plot_phase as plot_phase
    from .viz.style import use_korean_font as use_korean_font
