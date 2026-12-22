"""Economy: capital accumulation and debt dynamics."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .base import Pattern, per

if TYPE_CHECKING:
    from ..core.model import Model
    from ..core.modules import Module


class CapitalAccumulation(Pattern):
    """Capital that grows by the saved share of the output it produces and wears out."""

    id = "capital_accumulation"
    title = {"en": "Capital accumulation", "ko": "자본 축적"}
    group = "economy"
    outputs = ("capital", "output")
    labels = {
        "capital": "자본",
        "output": "산출",
        "investment": "투자",
        "depreciation": "감가상각",
        "consumption": "소비",
        "saving_rate": "저축률",
        "depreciation_rate": "감가상각률",
        "capital_share": "자본소득분배율",
        "productivity": "기준 산출",
        "reference_capital": "기준 자본",
        "initial": "초기 자본",
    }
    references = (
        "Solow, R. M. (1956). A contribution to the theory of economic growth. Quarterly "
        "Journal of Economics, 70(1), 65–94. https://doi.org/10.2307/1884513",
    )

    def build(
        self,
        initial=100,
        saving_rate=0.2,
        depreciation_rate=0.05,
        capital_share=0.3,
        productivity=30,
        reference_capital=100,
        unit="USD",
    ):
        t = self.time
        start = self.param("initial", initial, unit)
        saving = self.param("saving_rate", saving_rate, "1")
        wear = self.param("depreciation_rate", depreciation_rate, per("1", t))
        share = self.param("capital_share", capital_share, "1")
        scale = self.param("productivity", productivity, per(unit, t))
        reference = self.param("reference_capital", reference_capital, unit)
        capital = self.stock("capital", start, unit=unit)
        output = self.aux("output", scale * (capital / reference) ** share, unit=per(unit, t))
        investment = self.flow("investment", saving * output, target=capital, unit=per(unit, t))
        self.flow("depreciation", wear * capital, source=capital, unit=per(unit, t))
        self.aux("consumption", output - investment, unit=per(unit, t))


class DebtDynamics(Pattern):
    """Debt that grows by a primary deficit and by its own interest, measured against
    the income that carries it."""

    id = "debt_dynamics"
    title = {"en": "Debt dynamics", "ko": "부채 동학"}
    group = "economy"
    inputs = ("income",)
    outputs = ("debt", "debt_ratio")
    labels = {
        "income": "소득",
        "debt": "부채",
        "debt_ratio": "부채 비율",
        "borrowing": "신규 차입",
        "interest": "이자",
        "deficit_ratio": "기초 적자 비율",
        "interest_rate": "금리",
        "initial_ratio": "초기 부채 비율",
    }
    references = (
        'Domar, E. D. (1944). The "burden of the debt" and the national income. American '
        "Economic Review, 34(4), 798–827.",
    )

    def build(self, income, deficit_ratio=0.03, interest_rate=0.02, initial_ratio=0.5, unit="USD"):
        t = self.time
        self.port(income, per(unit, t))
        deficit = self.param("deficit_ratio", deficit_ratio, "1")
        rate = self.param("interest_rate", interest_rate, per("1", t))
        start = self.param("initial_ratio", initial_ratio, t)
        debt = self.stock("debt", start * income, unit=unit)
        self.flow("borrowing", deficit * income, target=debt, unit=per(unit, t))
        self.flow("interest", rate * debt, target=debt, unit=per(unit, t))
        self.aux("debt_ratio", debt / income, unit=t)


def capital_accumulation(
    model: Model | Module,
    name: str,
    *,
    initial: Any = 100,
    saving_rate: Any = 0.2,
    depreciation_rate: Any = 0.05,
    capital_share: Any = 0.3,
    productivity: Any = 30,
    reference_capital: Any = 100,
    unit: str = "USD",
) -> CapitalAccumulation:
    """Add capital accumulation: the share ``saving_rate`` of output is invested, and
    capital wears out at ``depreciation_rate``.

    Output is ``productivity * (capital / reference_capital) ** capital_share``:
    ``productivity`` is the output per unit of time of the capital
    ``reference_capital``, and more capital adds less and less (diminishing returns).
    Capital approaches the steady state at which investment replaces depreciation, as
    in the growth model of Solow with a constant labour force.

    Outputs: ``capital`` (the stock) and ``output``; ``investment``, ``depreciation``
    and ``consumption`` are members too.
    """
    return CapitalAccumulation(
        model,
        name,
        initial=initial,
        saving_rate=saving_rate,
        depreciation_rate=depreciation_rate,
        capital_share=capital_share,
        productivity=productivity,
        reference_capital=reference_capital,
        unit=unit,
    )


def debt_dynamics(
    model: Model | Module,
    name: str,
    *,
    income: Any,
    deficit_ratio: Any = 0.03,
    interest_rate: Any = 0.02,
    initial_ratio: Any = 0.5,
    unit: str = "USD",
) -> DebtDynamics:
    """Add debt dynamics: debt grows by new borrowing, the share ``deficit_ratio`` of
    income, and by interest on itself.

    The debt ratio is debt divided by income per unit of time, so it is counted in
    units of time: 0.5 with years means half a year's income. When income grows at
    the rate g and g is above ``interest_rate``, the ratio approaches
    ``deficit_ratio / (g - interest_rate)``; otherwise it grows without limit.

    Input: ``income``, a rate, such as the national income of the model. Outputs:
    ``debt`` (the stock, which starts at ``initial_ratio`` times the income) and
    ``debt_ratio``.
    """
    return DebtDynamics(
        model,
        name,
        income=income,
        deficit_ratio=deficit_ratio,
        interest_rate=interest_rate,
        initial_ratio=initial_ratio,
        unit=unit,
    )


__all__ = ["CapitalAccumulation", "DebtDynamics", "capital_accumulation", "debt_dynamics"]
