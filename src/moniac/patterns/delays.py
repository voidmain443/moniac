"""Delays and expectations: the material delay of order n, the information delay,
adaptive expectations and trend extrapolation.

The two delays are written with a number of stocks that the caller chooses (``order``),
not with a dimension: the stages are then stocks with pipes between them in the
stock-and-flow diagram and columns of their own in a result, and nothing of the
structure lives outside the module, as the name of a dimension would.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .base import Pattern, count, per
from .growth import STERMAN

if TYPE_CHECKING:
    from ..core.model import Model
    from ..core.modules import Module

FORRESTER = "Forrester, J. W. (1961). Industrial dynamics. MIT Press."


class MaterialDelay(Pattern):
    """A chain of stocks that holds what flows in for an average delay time."""

    id = "material_delay"
    title = {"en": "Material delay", "ko": "물질 지연"}
    group = "delays"
    inputs = ("inflow",)
    outputs = ("outflow", "in_transit")
    labels = {
        "inflow": "유입량",
        "entering": "진입량",
        "outflow": "유출량",
        "in_transit": "이동 중인 양",
        "delay_time": "지연 시간",
        "stage_time": "단계별 지연 시간",
    }
    references = (FORRESTER, STERMAN)

    def build(self, inflow, delay_time=4, order=3, initial=None, unit="units"):
        n = count(order, "order")
        t = self.time
        rate = per(unit, t)
        self.port(inflow, rate)
        tau = self.param("delay_time", delay_time, t)
        if n > 1:
            tau = self.aux("stage_time", tau / n, unit=t)
        start = inflow if initial is None else self.param("initial", initial, rate)
        stages = [
            self.stock(
                f"stage_{k}", start * tau, unit=unit, label=self.named(f"stage_{k}", f"{k}단계")
            )
            for k in range(1, n + 1)
        ]
        self.flow("entering", inflow, target=stages[0], unit=rate)
        for k, (stage, following) in enumerate(zip(stages, stages[1:], strict=False), 1):
            self.flow(
                f"transfer_{k}",
                stage / tau,
                source=stage,
                target=following,
                unit=rate,
                label=self.named(f"transfer_{k}", f"{k}단계 이동량"),
            )
        self.flow("outflow", stages[-1] / tau, source=stages[-1], unit=rate)
        total = stages[0]
        for stage in stages[1:]:
            total = total + stage
        self.aux("in_transit", total, unit=unit)


class InformationDelay(Pattern):
    """A perceived value that follows the actual value gradually."""

    id = "information_delay"
    title = {"en": "Information delay", "ko": "정보 지연"}
    group = "delays"
    inputs = ("actual",)
    outputs = ("perceived",)
    labels = {
        "actual": "실제 값",
        "perceived": "인지한 값",
        "change": "인지 변화",
        "delay_time": "지연 시간",
        "stage_time": "단계별 지연 시간",
        "initial": "초기값",
    }
    references = (FORRESTER, STERMAN)

    def build(self, actual, delay_time=4, order=1, initial=None, unit="units"):
        n = count(order, "order")
        t = self.time
        self.port(actual, unit)
        tau = self.param("delay_time", delay_time, t)
        if n > 1:
            tau = self.aux("stage_time", tau / n, unit=t)
        start = actual if initial is None else self.param("initial", initial, unit)
        previous = actual
        for k in range(1, n):
            stage = self.stock(
                f"stage_{k}", start, unit=unit, label=self.named(f"stage_{k}", f"{k}단계")
            )
            self.flow(
                f"change_{k}",
                (previous - stage) / tau,
                target=stage,
                unit=per(unit, t),
                label=self.named(f"change_{k}", f"{k}단계 변화"),
            )
            previous = stage
        perceived = self.stock("perceived", start, unit=unit)
        self.flow("change", (previous - perceived) / tau, target=perceived, unit=per(unit, t))


class AdaptiveExpectations(Pattern):
    """An expectation that is revised by a fraction of its latest error."""

    id = "adaptive_expectations"
    title = {"en": "Adaptive expectations", "ko": "적응적 기대"}
    group = "delays"
    inputs = ("actual",)
    outputs = ("expected",)
    labels = {
        "actual": "실제 값",
        "expected": "기대값",
        "error": "예측 오차",
        "revision": "기대 수정",
        "adjustment_time": "조정 시간",
        "initial": "초기 기대값",
    }
    references = (
        "Cagan, P. (1956). The monetary dynamics of hyperinflation. In M. Friedman (Ed.), "
        "Studies in the quantity theory of money (pp. 25–117). University of Chicago Press.",
        "Nerlove, M. (1958). Adaptive expectations and cobweb phenomena. Quarterly Journal "
        "of Economics, 72(2), 227–240. https://doi.org/10.2307/1880597",
    )

    def build(self, actual, adjustment_time=4, initial=None, unit="units"):
        self.port(actual, unit)
        tau = self.param("adjustment_time", adjustment_time, self.time)
        start = actual if initial is None else self.param("initial", initial, unit)
        expected = self.stock("expected", start, unit=unit)
        error = self.aux("error", actual - expected, unit=unit)
        self.flow("revision", error / tau, target=expected, unit=per(unit, self.time))


class TrendExtrapolation(Pattern):
    """A growth rate read from the recent past of a variable, and the forecast that
    extends it."""

    id = "trend_extrapolation"
    title = {"en": "Trend extrapolation", "ko": "추세 외삽"}
    group = "delays"
    inputs = ("actual",)
    outputs = ("trend", "forecast")
    labels = {
        "actual": "실제 값",
        "perceived": "인지한 현재 값",
        "reference": "기준 값",
        "indicated_trend": "현재 추세",
        "trend": "인지한 추세",
        "forecast": "예측값",
        "perceiving": "인지 변화",
        "reference_change": "기준 값 변화",
        "trend_change": "추세 변화",
        "perception_time": "인지 시간",
        "historical_horizon": "과거 기준 기간",
        "trend_time": "추세 인지 시간",
        "forecast_horizon": "예측 기간",
        "initial_trend": "초기 추세",
    }
    references = (
        "Sterman, J. D. (1987). Expectation formation in behavioral simulation models. "
        "Behavioral Science, 32(3), 190–211. https://doi.org/10.1002/bs.3830320304",
    )

    def build(
        self,
        actual,
        perception_time=1,
        historical_horizon=4,
        trend_time=1,
        forecast_horizon=1,
        initial_trend=0,
        unit="units",
    ):
        t = self.time
        self.port(actual, unit)
        perception = self.param("perception_time", perception_time, t)
        history = self.param("historical_horizon", historical_horizon, t)
        trend_time = self.param("trend_time", trend_time, t)
        horizon = self.param("forecast_horizon", forecast_horizon, t)
        start = self.param("initial_trend", initial_trend, per("1", t))
        perceived = self.stock("perceived", actual / (1 + perception * start), unit=unit)
        reference = self.stock("reference", perceived / (1 + history * start), unit=unit)
        trend = self.stock("trend", start, unit=per("1", t))
        self.flow(
            "perceiving", (actual - perceived) / perception, target=perceived, unit=per(unit, t)
        )
        self.flow(
            "reference_change",
            (perceived - reference) / history,
            target=reference,
            unit=per(unit, t),
        )
        indicated = self.aux(
            "indicated_trend", (perceived - reference) / (reference * history), unit=per("1", t)
        )
        self.flow("trend_change", (indicated - trend) / trend_time, target=trend, unit=f"1/{t}/{t}")
        self.aux("forecast", perceived * (1 + trend * (perception + horizon)), unit=unit)


def material_delay(
    model: Model | Module,
    name: str,
    *,
    inflow: Any,
    delay_time: Any = 4,
    order: int = 3,
    initial: Any = None,
    unit: str = "units",
) -> MaterialDelay:
    """Add a material delay of the given ``order``: a chain of ``order`` stocks, each of
    which passes on its contents with the time constant ``delay_time / order``.

    Whatever flows in comes out, ``delay_time`` later on average; a higher order
    spreads the arrivals less. The stages start in equilibrium with the inflow at the
    start of the run, or with ``initial``, a rate. ``order`` is a whole number of
    stocks and not a dimension: the stages are ``stage_1`` to ``stage_n``.

    Input: ``inflow``, a rate. Outputs: ``outflow`` (the flow that leaves the last
    stage) and ``in_transit`` (the sum of the stages).
    """
    return MaterialDelay(
        model, name, inflow=inflow, delay_time=delay_time, order=order, initial=initial, unit=unit
    )


def information_delay(
    model: Model | Module,
    name: str,
    *,
    actual: Any,
    delay_time: Any = 4,
    order: int = 1,
    initial: Any = None,
    unit: str = "units",
) -> InformationDelay:
    """Add an information delay: the value that someone perceives follows the actual
    value with the average delay ``delay_time`` (exponential smoothing).

    Unlike a material delay it conserves nothing: the perceived value is a belief that
    is corrected, not a quantity in transit. With ``order`` above 1 the value passes
    through that many stocks, ``stage_1`` to the last one, ``perceived``.

    Input: ``actual``. Output: ``perceived``, which starts at the actual value or at
    ``initial``.
    """
    return InformationDelay(
        model, name, actual=actual, delay_time=delay_time, order=order, initial=initial, unit=unit
    )


def adaptive_expectations(
    model: Model | Module,
    name: str,
    *,
    actual: Any,
    adjustment_time: Any = 4,
    initial: Any = None,
    unit: str = "units",
) -> AdaptiveExpectations:
    """Add adaptive expectations: the expected value is revised by
    ``1 / adjustment_time`` of its error, ``actual - expected``, in every unit of time.

    The expectation follows a level that has changed, and stays behind a variable that
    keeps growing by ``adjustment_time`` times the growth per unit of time.

    Input: ``actual``. Output: ``expected``, which starts at the actual value or at
    ``initial``.
    """
    return AdaptiveExpectations(
        model, name, actual=actual, adjustment_time=adjustment_time, initial=initial, unit=unit
    )


def trend_extrapolation(
    model: Model | Module,
    name: str,
    *,
    actual: Any,
    perception_time: Any = 1,
    historical_horizon: Any = 4,
    trend_time: Any = 1,
    forecast_horizon: Any = 1,
    initial_trend: Any = 0,
    unit: str = "units",
) -> TrendExtrapolation:
    """Add trend extrapolation: the fractional growth rate that a decision maker reads
    from the recent past of ``actual``, and a forecast ``forecast_horizon`` ahead.

    The actual value is perceived with a delay (``perception_time``) and compared
    with a reference, its own average over ``historical_horizon``; the growth rate
    between the two becomes the perceived trend after ``trend_time``. For a variable
    that grows exponentially, the trend settles at its growth rate.

    Input: ``actual``, a positive quantity. Outputs: ``trend`` (a fraction per unit of
    time) and ``forecast``.
    """
    return TrendExtrapolation(
        model,
        name,
        actual=actual,
        perception_time=perception_time,
        historical_horizon=historical_horizon,
        trend_time=trend_time,
        forecast_horizon=forecast_horizon,
        initial_trend=initial_trend,
        unit=unit,
    )


__all__ = [
    "AdaptiveExpectations",
    "InformationDelay",
    "MaterialDelay",
    "TrendExtrapolation",
    "adaptive_expectations",
    "information_delay",
    "material_delay",
    "trend_extrapolation",
]
