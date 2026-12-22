"""Growth and adjustment: exponential growth and decay, goal seeking, logistic growth,
and overshoot and collapse on a renewable resource."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .base import Pattern, per

if TYPE_CHECKING:
    from ..core.model import Model
    from ..core.modules import Module

STERMAN = (
    "Sterman, J. D. (2000). Business dynamics: Systems thinking and modeling for a "
    "complex world. Irwin/McGraw-Hill."
)


class ExponentialGrowth(Pattern):
    """A stock whose inflow is a constant fraction of the stock itself."""

    id = "exponential_growth"
    title = {"en": "Exponential growth", "ko": "지수 성장"}
    group = "growth"
    outputs = ("quantity", "growth")
    labels = {
        "quantity": "수량",
        "growth": "증가량",
        "growth_rate": "성장률",
        "initial": "초기값",
        "doubling_time": "배가 시간",
    }
    references = (STERMAN,)

    def build(self, initial=100, growth_rate=0.05, unit="units"):
        start = self.param("initial", initial, unit)
        rate = self.param("growth_rate", growth_rate, per("1", self.time))
        quantity = self.stock("quantity", start, unit=unit)
        self.flow("growth", quantity * rate, target=quantity, unit=per(unit, self.time))
        self.aux("doubling_time", "LN(2) / growth_rate", unit=self.time)


class ExponentialDecay(Pattern):
    """A stock whose outflow is the stock divided by a time constant."""

    id = "exponential_decay"
    title = {"en": "Exponential decay", "ko": "지수 감소"}
    group = "growth"
    outputs = ("quantity", "decay")
    labels = {
        "quantity": "수량",
        "decay": "감소량",
        "time_constant": "시간 상수",
        "initial": "초기값",
        "half_life": "반감기",
    }
    references = (STERMAN,)

    def build(self, initial=100, time_constant=10, unit="units"):
        start = self.param("initial", initial, unit)
        tau = self.param("time_constant", time_constant, self.time)
        quantity = self.stock("quantity", start, unit=unit)
        self.flow("decay", quantity / tau, source=quantity, unit=per(unit, self.time))
        self.aux("half_life", "LN(2) * time_constant", unit=self.time)


class GoalSeeking(Pattern):
    """A stock that closes a fixed fraction of its gap to a goal in every unit of time."""

    id = "goal_seeking"
    title = {"en": "Goal seeking", "ko": "목표 추구"}
    group = "growth"
    inputs = ("goal",)
    outputs = ("state", "adjustment")
    labels = {
        "goal": "목표",
        "state": "상태",
        "gap": "차이",
        "adjustment": "조정량",
        "adjustment_time": "조정 시간",
        "initial": "초기값",
    }
    references = (STERMAN,)

    def build(self, goal, initial=0, adjustment_time=5, unit="units"):
        self.port(goal, unit)
        start = self.param("initial", initial, unit)
        tau = self.param("adjustment_time", adjustment_time, self.time)
        state = self.stock("state", start, unit=unit)
        gap = self.aux("gap", goal - state, unit=unit)
        self.flow("adjustment", gap / tau, target=state, unit=per(unit, self.time))


class LogisticGrowth(Pattern):
    """A stock whose fractional growth rate falls in a straight line to zero as the
    stock approaches its carrying capacity."""

    id = "logistic_growth"
    title = {"en": "Logistic growth", "ko": "로지스틱 성장"}
    group = "growth"
    outputs = ("population", "net_growth")
    labels = {
        "population": "개체 수",
        "net_growth": "순증가량",
        "growth_rate": "성장률",
        "carrying_capacity": "수용 한계",
        "initial": "초기값",
    }
    references = (
        "Verhulst, P.-F. (1838). Notice sur la loi que la population suit dans son "
        "accroissement. Correspondance mathématique et physique, 10, 113–121.",
        STERMAN,
    )

    def build(self, initial=10, growth_rate=0.5, carrying_capacity=1000, unit="people"):
        start = self.param("initial", initial, unit)
        rate = self.param("growth_rate", growth_rate, per("1", self.time))
        capacity = self.param("carrying_capacity", carrying_capacity, unit)
        population = self.stock("population", start, unit=unit)
        self.flow(
            "net_growth",
            rate * population * (1 - population / capacity),
            target=population,
            unit=per(unit, self.time),
        )


class OvershootAndCollapse(Pattern):
    """A population that lives on a resource which grows back more slowly than the
    population can use it."""

    id = "overshoot_and_collapse"
    title = {"en": "Overshoot and collapse", "ko": "과잉 성장과 붕괴"}
    group = "growth"
    outputs = ("population", "resource")
    labels = {
        "population": "인구",
        "resource": "자원",
        "availability": "자원 가용도",
        "births": "출생",
        "deaths": "사망",
        "regeneration": "재생량",
        "harvest": "수확량",
        "initial": "초기 인구",
        "birth_rate": "최대 출생률",
        "lifetime": "수명",
        "resource_capacity": "자원 수용 한계",
        "regeneration_rate": "재생률",
        "harvest_per_person": "1인당 수확량",
        "initial_resource": "초기 자원",
    }
    references = (
        "Brander, J. A., & Taylor, M. S. (1998). The simple economics of Easter Island: "
        "A Ricardo-Malthus model of renewable resource use. American Economic Review, "
        "88(1), 119–138.",
        "Meadows, D. H., Meadows, D. L., Randers, J., & Behrens, W. W., III (1972). "
        "The limits to growth. Universe Books.",
    )

    def build(
        self,
        initial=40,
        birth_rate=0.08,
        lifetime=25,
        resource_capacity=12000,
        regeneration_rate=0.04,
        harvest_per_person=0.5,
        initial_resource=None,
        unit="people",
        resource_unit="trees",
    ):
        t = self.time
        start = self.param("initial", initial, unit)
        fertility = self.param("birth_rate", birth_rate, per("1", t))
        life = self.param("lifetime", lifetime, t)
        capacity = self.param("resource_capacity", resource_capacity, resource_unit)
        regrowth = self.param("regeneration_rate", regeneration_rate, per("1", t))
        use = self.param("harvest_per_person", harvest_per_person, f"{resource_unit}/({unit}*{t})")
        population = self.stock("population", start, unit=unit)
        if initial_resource is not None:
            initial_resource = self.param("initial_resource", initial_resource, resource_unit)
        resource = self.stock(
            "resource",
            capacity if initial_resource is None else initial_resource,
            unit=resource_unit,
        )
        availability = self.aux("availability", resource / capacity, unit="1")
        self.flow(
            "births", population * fertility * availability, target=population, unit=per(unit, t)
        )
        self.flow("deaths", population / life, source=population, unit=per(unit, t))
        self.flow(
            "regeneration",
            regrowth * resource * (1 - availability),
            target=resource,
            unit=per(resource_unit, t),
        )
        self.flow(
            "harvest",
            population * use * availability,
            source=resource,
            unit=per(resource_unit, t),
        )


def exponential_growth(
    model: Model | Module,
    name: str,
    *,
    initial: Any = 100,
    growth_rate: Any = 0.05,
    unit: str = "units",
) -> ExponentialGrowth:
    """Add exponential growth: a stock that grows by the fraction ``growth_rate`` of
    itself in every unit of time, ``initial * exp(growth_rate * t)``.

    Outputs: ``quantity`` (the stock) and ``growth`` (its inflow). ``doubling_time`` is
    ``ln 2 / growth_rate``. A parameter is a number, which becomes a constant of the
    module (``name.growth_rate``), or an expression of the model.
    """
    return ExponentialGrowth(model, name, initial=initial, growth_rate=growth_rate, unit=unit)


def exponential_decay(
    model: Model | Module,
    name: str,
    *,
    initial: Any = 100,
    time_constant: Any = 10,
    unit: str = "units",
) -> ExponentialDecay:
    """Add exponential decay: a stock that loses ``1 / time_constant`` of itself in
    every unit of time, ``initial * exp(-t / time_constant)``.

    Outputs: ``quantity`` (the stock) and ``decay`` (its outflow). ``half_life`` is
    ``ln 2 * time_constant``.
    """
    return ExponentialDecay(model, name, initial=initial, time_constant=time_constant, unit=unit)


def goal_seeking(
    model: Model | Module,
    name: str,
    *,
    goal: Any,
    initial: Any = 0,
    adjustment_time: Any = 5,
    unit: str = "units",
) -> GoalSeeking:
    """Add goal seeking: a stock that moves towards ``goal`` and closes
    ``1 / adjustment_time`` of the remaining gap in every unit of time.

    Input: ``goal``, a number or an expression of the model. Outputs: ``state`` (the
    stock) and ``adjustment`` (its net flow); ``gap`` is ``goal - state``.
    """
    return GoalSeeking(
        model, name, goal=goal, initial=initial, adjustment_time=adjustment_time, unit=unit
    )


def logistic_growth(
    model: Model | Module,
    name: str,
    *,
    initial: Any = 10,
    growth_rate: Any = 0.5,
    carrying_capacity: Any = 1000,
    unit: str = "people",
) -> LogisticGrowth:
    """Add logistic growth: a stock that grows almost exponentially while it is small
    and levels off at ``carrying_capacity``, along an S-shaped curve.

    Outputs: ``population`` (the stock) and ``net_growth``
    (``growth_rate * population * (1 - population / carrying_capacity)``).
    """
    return LogisticGrowth(
        model,
        name,
        initial=initial,
        growth_rate=growth_rate,
        carrying_capacity=carrying_capacity,
        unit=unit,
    )


def overshoot_and_collapse(
    model: Model | Module,
    name: str,
    *,
    initial: Any = 40,
    birth_rate: Any = 0.08,
    lifetime: Any = 25,
    resource_capacity: Any = 12000,
    regeneration_rate: Any = 0.04,
    harvest_per_person: Any = 0.5,
    initial_resource: Any = None,
    unit: str = "people",
    resource_unit: str = "trees",
) -> OvershootAndCollapse:
    """Add overshoot and collapse: a population that harvests a renewable resource.

    Births are ``birth_rate`` times the availability of the resource (``resource /
    resource_capacity``), and people live ``lifetime``. The resource grows back
    logistically at ``regeneration_rate`` and loses ``harvest_per_person`` times the
    availability for every person. The population grows past what the resource can
    carry, the resource falls, and the population follows it down.

    The resource starts at ``resource_capacity``, or at ``initial_resource``.

    Outputs: ``population`` and ``resource`` (the two stocks).
    """
    return OvershootAndCollapse(
        model,
        name,
        initial=initial,
        birth_rate=birth_rate,
        lifetime=lifetime,
        resource_capacity=resource_capacity,
        regeneration_rate=regeneration_rate,
        harvest_per_person=harvest_per_person,
        initial_resource=initial_resource,
        unit=unit,
        resource_unit=resource_unit,
    )


__all__ = [
    "ExponentialDecay",
    "ExponentialGrowth",
    "GoalSeeking",
    "LogisticGrowth",
    "OvershootAndCollapse",
    "exponential_decay",
    "exponential_growth",
    "goal_seeking",
    "logistic_growth",
    "overshoot_and_collapse",
]
