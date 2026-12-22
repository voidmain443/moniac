"""Chains: the aging chain with n cohorts and the co-flow.

The aging chain is written with one stock for each cohort that the caller names, not
with a dimension. The cohorts are then stocks with pipes between them in the
stock-and-flow diagram, a flow leads from one cohort to the next (a flow between two
elements of one stock with a dimension is no pipe), and the names of the cohorts are
members of the module, where the name of a dimension would belong to the whole model
and meet the dimension of a second chain.
"""

from __future__ import annotations

from collections.abc import Sequence
from numbers import Real
from typing import TYPE_CHECKING, Any

from ..core.modules import local_name
from ..errors import ModelError
from ..i18n import msg
from .base import Pattern, per, times
from .growth import STERMAN

if TYPE_CHECKING:
    from ..core.model import Model
    from ..core.modules import Module


def _each(value: Any, cohorts: Sequence[str], name: str) -> list[Any]:
    """``value`` for every cohort: one value for all, or a sequence of one for each."""
    if isinstance(value, (Real, str)) or not isinstance(value, Sequence):
        return [value] * len(cohorts)
    if len(value) != len(cohorts):
        raise ModelError(msg("pattern_each", name=name, given=len(value), cohorts=len(cohorts)))
    return list(value)


class AgingChain(Pattern):
    """Cohorts in a row: what leaves one cohort enters the next."""

    id = "aging_chain"
    title = {"en": "Aging chain", "ko": "노화 사슬"}
    group = "chains"
    inputs = ("inflow",)
    outputs = ("total", "outflow")
    labels = {"inflow": "유입량", "entering": "진입량", "outflow": "유출량", "total": "합계"}
    references = (STERMAN,)

    def build(
        self,
        inflow,
        cohorts=("young", "adult", "old"),
        residence_time=(15, 50, 15),
        loss_rate=None,
        initial=None,
        unit="people",
    ):
        if isinstance(cohorts, str) or not isinstance(cohorts, Sequence) or not cohorts:
            raise ModelError(msg("pattern_cohorts", module=self.path))
        names = [local_name(c) for c in cohorts]
        t = self.time
        rate = per(unit, t)
        self.port(inflow, rate)
        times_ = _each(residence_time, names, "residence_time")
        losses = _each(loss_rate, names, "loss_rate")
        starts = _each(initial, names, "initial")
        arriving: Any = inflow
        stocks, leaving = [], []
        for i, (c, tau, start) in enumerate(zip(names, times_, starts, strict=True)):
            tau = self.param(f"residence_time_{c}", tau, t)
            self._label(tau, f"{c} 체류 시간")
            loss = losses[i]
            if loss is not None:
                loss = losses[i] = self.param(f"loss_rate_{c}", loss, per("1", t))
                self._label(loss, f"{c} 손실률")
            if start is None:  # in equilibrium with what arrives at the start of the run
                start = arriving * tau if loss is None else arriving / (1 / tau + loss)
            stock = self.stock(c, start, unit=unit, label=self.named(c, c))
            stocks.append(stock)
            leaving.append(stock / tau)
            arriving = stock / tau
        self.flow("entering", inflow, target=stocks[0], unit=rate)
        for i, c in enumerate(names):
            if i + 1 < len(names):
                self.flow(
                    f"aging_{c}",
                    leaving[i],
                    source=stocks[i],
                    target=stocks[i + 1],
                    unit=rate,
                    label=self.named(f"aging_{c}", f"{c} 이동량"),
                )
            else:
                self.flow("outflow", leaving[i], source=stocks[i], unit=rate)
            if losses[i] is not None:
                self.flow(
                    f"loss_{c}",
                    stocks[i] * losses[i],
                    source=stocks[i],
                    unit=rate,
                    label=self.named(f"loss_{c}", f"{c} 손실량"),
                )
        total = stocks[0]
        for stock in stocks[1:]:
            total = total + stock
        self.aux("total", total, unit=unit)

    def _label(self, variable, text: str) -> None:
        name = variable.name[len(self.path) + 1 :]
        self.model.elements[variable.name].label = self.named(name, text)


class Coflow(Pattern):
    """The average of an attribute of what a stock holds, carried along with its flows."""

    id = "coflow"
    title = {"en": "Co-flow", "ko": "공동 흐름"}
    group = "chains"
    inputs = ("quantity", "inflow", "outflow", "inflow_attribute")
    outputs = ("average",)
    labels = {
        "quantity": "저량의 크기",
        "inflow": "유입량",
        "outflow": "유출량",
        "inflow_attribute": "유입분의 속성",
        "total_attribute": "속성 총량",
        "average": "평균 속성",
        "attribute_in": "속성 유입",
        "attribute_out": "속성 유출",
        "initial_average": "초기 평균 속성",
    }
    references = (
        STERMAN,
        "Hines, J. (2005). Molecules of structure: Building blocks for system dynamics "
        "models (Version 2.02). LeapTec and Ventana Systems.",
    )

    def build(
        self,
        quantity,
        inflow,
        outflow,
        inflow_attribute,
        initial_average=None,
        unit="people",
        attribute_unit="skill",
    ):
        t = self.time
        self.port(quantity, unit)
        self.port(inflow, per(unit, t))
        self.port(outflow, per(unit, t))
        self.port(inflow_attribute, attribute_unit)
        start = (
            inflow_attribute
            if initial_average is None
            else self.param("initial_average", initial_average, attribute_unit)
        )
        both = times(attribute_unit, unit) if attribute_unit != "1" else unit
        total = self.stock("total_attribute", start * quantity, unit=both)
        average = self.aux("average", total / quantity, unit=attribute_unit)
        self.flow("attribute_in", inflow * inflow_attribute, target=total, unit=per(both, t))
        self.flow("attribute_out", outflow * average, source=total, unit=per(both, t))


def aging_chain(
    model: Model | Module,
    name: str,
    *,
    inflow: Any,
    cohorts: Sequence[str] = ("young", "adult", "old"),
    residence_time: Any = (15, 50, 15),
    loss_rate: Any = None,
    initial: Any = None,
    unit: str = "people",
) -> AgingChain:
    """Add an aging chain: one stock for each of ``cohorts``, in which whatever enters
    stays ``residence_time`` on average and then moves on to the next cohort.

    ``residence_time``, ``loss_rate`` (a fraction of the cohort lost per unit of time,
    such as deaths) and ``initial`` are one value for all cohorts or a sequence with a
    value for each. Without ``initial`` the chain starts in equilibrium with the
    inflow at the start of the run. The cohorts are stocks of the module under the
    names given (``name.young``), not the elements of a dimension, so the number of
    cohorts is the caller's choice and two chains never share a name.

    Input: ``inflow``, a rate. Outputs: ``total`` (the sum of the cohorts) and
    ``outflow`` (the flow that leaves the last cohort).
    """
    return AgingChain(
        model,
        name,
        inflow=inflow,
        cohorts=cohorts,
        residence_time=residence_time,
        loss_rate=loss_rate,
        initial=initial,
        unit=unit,
    )


def coflow(
    model: Model | Module,
    name: str,
    *,
    quantity: Any,
    inflow: Any,
    outflow: Any,
    inflow_attribute: Any,
    initial_average: Any = None,
    unit: str = "people",
    attribute_unit: str = "skill",
) -> Coflow:
    """Add a co-flow: the average of an attribute of what a stock of the model holds,
    such as the average skill of a workforce or the average age of machines.

    The structure keeps the total of the attribute in a stock of its own. Every unit
    that flows into the stock brings ``inflow_attribute`` with it, and every unit that
    leaves takes the current average along. The average therefore moves towards the
    attribute of the inflow at the pace at which the stock is replaced.

    Inputs: ``quantity`` (the stock), ``inflow`` and ``outflow`` (its flows) and
    ``inflow_attribute``. Output: ``average``, which starts at the attribute of the
    inflow or at ``initial_average``.
    """
    return Coflow(
        model,
        name,
        quantity=quantity,
        inflow=inflow,
        outflow=outflow,
        inflow_attribute=inflow_attribute,
        initial_average=initial_average,
        unit=unit,
        attribute_unit=attribute_unit,
    )


__all__ = ["AgingChain", "Coflow", "aging_chain", "coflow"]
