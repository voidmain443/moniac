"""The structure catalog: structures that recur in system dynamics, as modules.

Each function adds one structure to a model as a module (:class:`~moniac.Module`) and
returns it, with its ports as attributes::

    import moniac as mn
    from moniac import patterns as pt

    m = mn.Model("beer_game", stop=40, dt=0.25, time_unit="week")
    incoming = m.aux("customer_demand", 4 + mn.step(4, 5), unit="cases/week")
    stages = []
    for name in ["retailer", "wholesaler", "distributor", "factory"]:
        stage = pt.stock_management(m, name, demand=incoming, delay=2, adjustment_time=4)
        stages.append(stage)
        incoming = stage.orders          # the next stage takes these orders as its demand

    m.run()[[s.inventory for s in stages]]

The variables of a structure are members of its module (``retailer.inventory``), so a
model may hold the same structure many times. Every member has a unit, built from
``unit=`` and the time unit of the model, and a Korean label. A parameter is a number,
which becomes a constant of the module (``retailer.delay``, to change in ``m.run``), or
an expression of the model. :func:`catalog` lists the structures; the documentation has
a page for each.
"""

from __future__ import annotations

import pandas as pd

from ..core.frames import output
from ..i18n import pick
from .base import GROUPS, Pattern
from .chains import AgingChain, Coflow, aging_chain, coflow
from .competition import LearningCurve, MarketShare, learning_curve, market_share
from .decisions import CapacityExpansion, StockManagement, capacity_expansion, stock_management
from .delays import (
    AdaptiveExpectations,
    InformationDelay,
    MaterialDelay,
    TrendExtrapolation,
    adaptive_expectations,
    information_delay,
    material_delay,
    trend_extrapolation,
)
from .diffusion import SIR, BassDiffusion, bass_diffusion, sir
from .economy import CapitalAccumulation, DebtDynamics, capital_accumulation, debt_dynamics
from .growth import (
    ExponentialDecay,
    ExponentialGrowth,
    GoalSeeking,
    LogisticGrowth,
    OvershootAndCollapse,
    exponential_decay,
    exponential_growth,
    goal_seeking,
    logistic_growth,
    overshoot_and_collapse,
)

#: The structures of the catalog by the name of their function, in the order of the
#: index page.
STRUCTURES: dict[str, type[Pattern]] = {
    cls.id: cls
    for cls in (
        ExponentialGrowth,
        ExponentialDecay,
        GoalSeeking,
        LogisticGrowth,
        OvershootAndCollapse,
        MaterialDelay,
        InformationDelay,
        AdaptiveExpectations,
        TrendExtrapolation,
        AgingChain,
        Coflow,
        StockManagement,
        CapacityExpansion,
        BassDiffusion,
        SIR,
        LearningCurve,
        MarketShare,
        CapitalAccumulation,
        DebtDynamics,
    )
}


def names() -> list[str]:
    """The names of the functions that add a structure, in the order of the catalog."""
    return list(STRUCTURES)


def catalog(lang: str | None = None) -> pd.DataFrame:
    """One row per structure: its title, group, input and output ports and first source.

    ``lang`` is ``"en"`` or ``"ko"``; without it the titles are in the current language.
    """
    rows = [
        {
            "id": cls.id,
            "title": pick(cls.title, lang),
            "group": pick(GROUPS[cls.group], lang),
            "inputs": ", ".join(cls.inputs),
            "outputs": ", ".join(cls.outputs),
            "reference": cls.references[0] if cls.references else "",
        }
        for cls in STRUCTURES.values()
    ]
    return output(pd.DataFrame(rows).set_index("id"))


__all__ = [
    "GROUPS",
    "SIR",
    "STRUCTURES",
    "AdaptiveExpectations",
    "AgingChain",
    "BassDiffusion",
    "CapacityExpansion",
    "CapitalAccumulation",
    "Coflow",
    "DebtDynamics",
    "ExponentialDecay",
    "ExponentialGrowth",
    "GoalSeeking",
    "InformationDelay",
    "LearningCurve",
    "LogisticGrowth",
    "MarketShare",
    "MaterialDelay",
    "OvershootAndCollapse",
    "Pattern",
    "StockManagement",
    "TrendExtrapolation",
    "adaptive_expectations",
    "aging_chain",
    "bass_diffusion",
    "capacity_expansion",
    "capital_accumulation",
    "catalog",
    "coflow",
    "debt_dynamics",
    "exponential_decay",
    "exponential_growth",
    "goal_seeking",
    "information_delay",
    "learning_curve",
    "logistic_growth",
    "market_share",
    "material_delay",
    "names",
    "overshoot_and_collapse",
    "sir",
    "stock_management",
    "trend_extrapolation",
]
