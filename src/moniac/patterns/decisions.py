"""Decisions: stock management with a supply line, and capacity expansion."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ..core.symbolic import maximum, minimum, smooth
from .base import Pattern, per
from .growth import STERMAN

if TYPE_CHECKING:
    from ..core.model import Model
    from ..core.modules import Module


class StockManagement(Pattern):
    """One stage of a supply chain: orders replace what is shipped and close the gaps
    of the inventory and of the supply line."""

    id = "stock_management"
    title = {"en": "Stock management", "ko": "재고 관리"}
    group = "decisions"
    inputs = ("demand",)
    outputs = ("orders", "inventory")
    labels = {
        "demand": "수요",
        "inventory": "재고",
        "supply_line": "공급선",
        "expected_demand": "기대 수요",
        "desired_supply_line": "목표 공급선",
        "orders": "주문",
        "acquisitions": "입고",
        "shipments": "출고",
        "delay": "조달 지연",
        "adjustment_time": "조정 시간",
        "desired_inventory": "목표 재고",
        "expectation_time": "기대 형성 시간",
        "supply_line_weight": "공급선 가중치",
        "shipment_time": "최소 출고 시간",
    }
    references = (
        "Sterman, J. D. (1989). Modeling managerial behavior: Misperceptions of feedback "
        "in a dynamic decision making experiment. Management Science, 35(3), 321–339. "
        "https://doi.org/10.1287/mnsc.35.3.321",
        STERMAN,
    )

    def build(
        self,
        demand,
        delay=2,
        adjustment_time=4,
        desired_inventory=12,
        expectation_time=2,
        supply_line_weight=1,
        shipment_time=1,
        unit="cases",
    ):
        t = self.time
        rate = per(unit, t)
        self.port(demand, rate)
        delay = self.param("delay", delay, t)
        adjustment = self.param("adjustment_time", adjustment_time, t)
        target = self.param("desired_inventory", desired_inventory, unit)
        expectation = self.param("expectation_time", expectation_time, t)
        weight = self.param("supply_line_weight", supply_line_weight, "1")
        shipping = self.param("shipment_time", shipment_time, t)
        expected = self.aux("expected_demand", smooth(demand, expectation), unit=rate)
        pipeline = self.aux("desired_supply_line", expected * delay, unit=unit)
        inventory = self.stock("inventory", target, unit=unit)
        supply = self.stock("supply_line", pipeline, unit=unit)
        self.flow(
            "orders",
            maximum(
                0,
                expected
                + (target - inventory) / adjustment
                + weight * (pipeline - supply) / adjustment,
            ),
            target=supply,
            unit=rate,
        )
        self.flow("acquisitions", supply / delay, source=supply, target=inventory, unit=rate)
        self.flow("shipments", minimum(demand, inventory / shipping), source=inventory, unit=rate)


class CapacityExpansion(Pattern):
    """Capacity that is ordered to meet expected demand and arrives after a
    construction delay."""

    id = "capacity_expansion"
    title = {"en": "Capacity expansion", "ko": "생산 능력 확충"}
    group = "decisions"
    inputs = ("demand",)
    outputs = ("capacity", "utilisation")
    labels = {
        "demand": "수요",
        "capacity": "생산 능력",
        "under_construction": "건설 중인 능력",
        "expected_demand": "기대 수요",
        "desired_capacity": "목표 생산 능력",
        "desired_under_construction": "목표 건설 물량",
        "starts": "착공",
        "completions": "완공",
        "discards": "폐기",
        "utilisation": "가동률",
        "construction_time": "건설 기간",
        "lifetime": "수명",
        "adjustment_time": "조정 시간",
        "expectation_time": "기대 형성 시간",
        "target_utilisation": "목표 가동률",
        "supply_line_weight": "공급선 가중치",
    }
    references = (
        "Forrester, J. W. (1968). Market growth as influenced by capital investment. "
        "Industrial Management Review, 9(2), 83–105.",
        STERMAN,
    )

    def build(
        self,
        demand,
        construction_time=2,
        lifetime=20,
        adjustment_time=3,
        expectation_time=1,
        target_utilisation=0.8,
        supply_line_weight=1,
        unit="units/year",
    ):
        t = self.time
        rate = per(unit, t)
        self.port(demand, unit)
        building = self.param("construction_time", construction_time, t)
        life = self.param("lifetime", lifetime, t)
        adjustment = self.param("adjustment_time", adjustment_time, t)
        expectation = self.param("expectation_time", expectation_time, t)
        goal = self.param("target_utilisation", target_utilisation, "1")
        weight = self.param("supply_line_weight", supply_line_weight, "1")
        expected = self.aux("expected_demand", smooth(demand, expectation), unit=unit)
        desired = self.aux("desired_capacity", expected / goal, unit=unit)
        capacity = self.stock("capacity", desired, unit=unit)
        pipeline = self.aux("desired_under_construction", capacity / life * building, unit=unit)
        ordered = self.stock("under_construction", pipeline, unit=unit)
        self.flow(
            "starts",
            maximum(
                0,
                capacity / life
                + (desired - capacity) / adjustment
                + weight * (pipeline - ordered) / adjustment,
            ),
            target=ordered,
            unit=rate,
        )
        self.flow("completions", ordered / building, source=ordered, target=capacity, unit=rate)
        self.flow("discards", capacity / life, source=capacity, unit=rate)
        self.aux("utilisation", demand / capacity, unit="1")


def stock_management(
    model: Model | Module,
    name: str,
    *,
    demand: Any,
    delay: Any = 2,
    adjustment_time: Any = 4,
    desired_inventory: Any = 12,
    expectation_time: Any = 2,
    supply_line_weight: Any = 1,
    shipment_time: Any = 1,
    unit: str = "cases",
) -> StockManagement:
    """Add stock management with a supply line: one stage of a supply chain, as in the
    beer game.

    The stage ships what is demanded from its inventory and orders from its supplier.
    Its orders are the demand it expects (the demand smoothed over
    ``expectation_time``), plus the gap between ``desired_inventory`` and the inventory
    and ``supply_line_weight`` times the gap of the supply line, both closed over
    ``adjustment_time``. What is ordered arrives after ``delay`` on average, a
    first-order delay. Shipments cannot empty the inventory faster than in
    ``shipment_time``. A weight below 1 forgets orders that are on their way, which
    makes the inventory oscillate.

    Input: ``demand``, a rate. Outputs: ``orders`` (the flow into the supply line, which
    is the demand of the next stage of a chain) and ``inventory``.
    """
    return StockManagement(
        model,
        name,
        demand=demand,
        delay=delay,
        adjustment_time=adjustment_time,
        desired_inventory=desired_inventory,
        expectation_time=expectation_time,
        supply_line_weight=supply_line_weight,
        shipment_time=shipment_time,
        unit=unit,
    )


def capacity_expansion(
    model: Model | Module,
    name: str,
    *,
    demand: Any,
    construction_time: Any = 2,
    lifetime: Any = 20,
    adjustment_time: Any = 3,
    expectation_time: Any = 1,
    target_utilisation: Any = 0.8,
    supply_line_weight: Any = 1,
    unit: str = "units/year",
) -> CapacityExpansion:
    """Add capacity expansion: capacity that follows demand through a construction
    delay.

    Desired capacity is the expected demand divided by ``target_utilisation``.
    Construction starts replace the capacity that is discarded (``capacity /
    lifetime``) and close the gaps of the capacity and of what is under construction
    over ``adjustment_time``; a start becomes capacity ``construction_time`` later on
    average. The structure is stock management applied to capacity.

    Input: ``demand``, in the unit of capacity (an amount per unit of time). Outputs:
    ``capacity`` and ``utilisation`` (``demand / capacity``).
    """
    return CapacityExpansion(
        model,
        name,
        demand=demand,
        construction_time=construction_time,
        lifetime=lifetime,
        adjustment_time=adjustment_time,
        expectation_time=expectation_time,
        target_utilisation=target_utilisation,
        supply_line_weight=supply_line_weight,
        unit=unit,
    )


__all__ = ["CapacityExpansion", "StockManagement", "capacity_expansion", "stock_management"]
