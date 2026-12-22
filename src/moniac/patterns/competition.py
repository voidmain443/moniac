"""Competition and learning: the learning curve, and attractiveness and market share."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .base import Pattern, per
from .growth import STERMAN

if TYPE_CHECKING:
    from ..core.model import Model
    from ..core.modules import Module


class LearningCurve(Pattern):
    """A unit cost that falls by a fixed fraction with every doubling of cumulative
    production."""

    id = "learning_curve"
    title = {"en": "Learning curve", "ko": "학습 곡선"}
    group = "competition"
    inputs = ("production",)
    outputs = ("unit_cost", "experience")
    labels = {
        "production": "생산량",
        "experience": "누적 생산량",
        "gaining": "경험 축적",
        "unit_cost": "단위 원가",
        "learning_exponent": "학습 지수",
        "initial_cost": "초기 단위 원가",
        "initial_experience": "초기 누적 생산량",
        "progress_ratio": "진보율",
    }
    references = (
        "Wright, T. P. (1936). Factors affecting the cost of airplanes. Journal of the "
        "Aeronautical Sciences, 3(4), 122–128. https://doi.org/10.2514/8.155",
        "Arrow, K. J. (1962). The economic implications of learning by doing. Review of "
        "Economic Studies, 29(3), 155–173. https://doi.org/10.2307/2295952",
    )

    def build(
        self,
        production,
        initial_cost=100,
        progress_ratio=0.8,
        initial_experience=1000,
        unit="units",
        cost_unit="USD",
    ):
        t = self.time
        self.port(production, per(unit, t))
        cost = self.param("initial_cost", initial_cost, per(cost_unit, unit))
        self.param("progress_ratio", progress_ratio, "1")
        start = self.param("initial_experience", initial_experience, unit)
        experience = self.stock("experience", start, unit=unit)
        self.flow("gaining", production, target=experience, unit=per(unit, t))
        exponent = self.aux("learning_exponent", "LN(progress_ratio) / LN(2)", unit="1")
        self.aux("unit_cost", cost * (experience / start) ** exponent, unit=per(cost_unit, unit))


class MarketShare(Pattern):
    """A market share that follows the share of a product in the attractiveness of all
    products."""

    id = "market_share"
    title = {"en": "Attractiveness and market share", "ko": "매력도와 시장 점유율"}
    group = "competition"
    inputs = ("attractiveness", "competitor_attractiveness")
    outputs = ("market_share",)
    labels = {
        "attractiveness": "매력도",
        "competitor_attractiveness": "경쟁 제품의 매력도",
        "indicated_share": "매력도에 따른 점유율",
        "market_share": "시장 점유율",
        "share_change": "점유율 변화",
        "adjustment_time": "조정 시간",
        "initial": "초기 점유율",
    }
    references = (
        "Bell, D. E., Keeney, R. L., & Little, J. D. C. (1975). A market share theorem. "
        "Journal of Marketing Research, 12(2), 136–141. "
        "https://doi.org/10.1177/002224377501200202",
        STERMAN,
    )

    def build(self, attractiveness, competitor_attractiveness, adjustment_time=2, initial=None):
        t = self.time
        self.port(attractiveness, "1")
        self.port(competitor_attractiveness, "1")
        tau = self.param("adjustment_time", adjustment_time, t)
        indicated = self.aux(
            "indicated_share",
            attractiveness / (attractiveness + competitor_attractiveness),
            unit="1",
        )
        start = indicated if initial is None else self.param("initial", initial, "1")
        share = self.stock("market_share", start, unit="1")
        self.flow("share_change", (indicated - share) / tau, target=share, unit=per("1", t))


def learning_curve(
    model: Model | Module,
    name: str,
    *,
    production: Any,
    initial_cost: Any = 100,
    progress_ratio: Any = 0.8,
    initial_experience: Any = 1000,
    unit: str = "units",
    cost_unit: str = "USD",
) -> LearningCurve:
    """Add a learning curve: the unit cost falls to ``progress_ratio`` of its value
    whenever cumulative production doubles.

    ``experience`` accumulates ``production`` from ``initial_experience``, and
    ``unit_cost`` is ``initial_cost * (experience / initial_experience) **
    log2(progress_ratio)``.

    Input: ``production``, a rate. Outputs: ``unit_cost`` and ``experience``.
    """
    return LearningCurve(
        model,
        name,
        production=production,
        initial_cost=initial_cost,
        progress_ratio=progress_ratio,
        initial_experience=initial_experience,
        unit=unit,
        cost_unit=cost_unit,
    )


def market_share(
    model: Model | Module,
    name: str,
    *,
    attractiveness: Any,
    competitor_attractiveness: Any,
    adjustment_time: Any = 2,
    initial: Any = None,
) -> MarketShare:
    """Add attractiveness and market share: customers move towards the product that is
    more attractive, in proportion.

    The share that the attractiveness indicates is ``attractiveness / (attractiveness
    + competitor_attractiveness)``, and the market share approaches it over
    ``adjustment_time``, the time customers take to switch. Attractiveness is a
    positive number without a unit, made by the model from price, quality, delivery
    delay or whatever customers weigh.

    Inputs: ``attractiveness`` and ``competitor_attractiveness`` (the sum over all
    other products). Output: ``market_share``, which starts at the indicated share or
    at ``initial``.
    """
    return MarketShare(
        model,
        name,
        attractiveness=attractiveness,
        competitor_attractiveness=competitor_attractiveness,
        adjustment_time=adjustment_time,
        initial=initial,
    )


__all__ = ["LearningCurve", "MarketShare", "learning_curve", "market_share"]
