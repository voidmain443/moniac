"""Diffusion: the Bass diffusion model and the SIR model of an epidemic."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .base import Pattern, per

if TYPE_CHECKING:
    from ..core.model import Model
    from ..core.modules import Module


class BassDiffusion(Pattern):
    """Adoption of a new product through advertising and through word of mouth."""

    id = "bass_diffusion"
    title = {"en": "Bass diffusion", "ko": "배스 확산"}
    group = "diffusion"
    outputs = ("adopters", "adoption")
    labels = {
        "potential_adopters": "잠재 고객",
        "adopters": "채택자",
        "adoption": "채택",
        "adoption_from_advertising": "광고에 의한 채택",
        "adoption_from_word_of_mouth": "입소문에 의한 채택",
        "market_size": "시장 규모",
        "initial_adopters": "초기 채택자",
        "innovation": "혁신 계수",
        "imitation": "모방 계수",
    }
    references = (
        "Bass, F. M. (1969). A new product growth for model consumer durables. "
        "Management Science, 15(5), 215–227. https://doi.org/10.1287/mnsc.15.5.215",
    )

    def build(
        self, market_size=1000, innovation=0.03, imitation=0.38, initial_adopters=0, unit="people"
    ):
        t = self.time
        size = self.param("market_size", market_size, unit)
        p = self.param("innovation", innovation, per("1", t))
        q = self.param("imitation", imitation, per("1", t))
        start = self.param("initial_adopters", initial_adopters, unit)
        potential = self.stock("potential_adopters", size - start, unit=unit)
        adopters = self.stock("adopters", start, unit=unit)
        advertising = self.aux("adoption_from_advertising", p * potential, unit=per(unit, t))
        word = self.aux(
            "adoption_from_word_of_mouth", q * potential * adopters / size, unit=per(unit, t)
        )
        self.flow(
            "adoption", advertising + word, source=potential, target=adopters, unit=per(unit, t)
        )


class SIR(Pattern):
    """An epidemic in a closed population: susceptible, infectious and recovered."""

    id = "sir"
    title = {"en": "SIR epidemic", "ko": "SIR 전염병"}
    group = "diffusion"
    outputs = ("susceptible", "infectious", "recovered")
    labels = {
        "susceptible": "감수성자",
        "infectious": "감염자",
        "recovered": "회복자",
        "infection": "감염",
        "recovery": "회복",
        "population": "전체 인구",
        "initial_infectious": "초기 감염자",
        "contact_rate": "접촉률",
        "infectivity": "감염 확률",
        "duration": "감염 기간",
        "reproduction_number": "기초감염재생산수",
    }
    references = (
        "Kermack, W. O., & McKendrick, A. G. (1927). A contribution to the mathematical "
        "theory of epidemics. Proceedings of the Royal Society of London. Series A, "
        "115(772), 700–721. https://doi.org/10.1098/rspa.1927.0118",
    )

    def build(
        self,
        population=1000,
        initial_infectious=1,
        contact_rate=6,
        infectivity=0.05,
        duration=10,
        unit="people",
    ):
        t = self.time
        total = self.param("population", population, unit)
        start = self.param("initial_infectious", initial_infectious, unit)
        contacts = self.param("contact_rate", contact_rate, per("1", t))
        chance = self.param("infectivity", infectivity, "1")
        period = self.param("duration", duration, t)
        susceptible = self.stock("susceptible", total - start, unit=unit)
        infectious = self.stock("infectious", start, unit=unit)
        recovered = self.stock("recovered", 0, unit=unit)
        self.flow(
            "infection",
            contacts * chance * susceptible * infectious / total,
            source=susceptible,
            target=infectious,
            unit=per(unit, t),
        )
        self.flow(
            "recovery", infectious / period, source=infectious, target=recovered, unit=per(unit, t)
        )
        self.aux("reproduction_number", contacts * chance * period, unit="1")


def bass_diffusion(
    model: Model | Module,
    name: str,
    *,
    market_size: Any = 1000,
    innovation: Any = 0.03,
    imitation: Any = 0.38,
    initial_adopters: Any = 0,
    unit: str = "people",
) -> BassDiffusion:
    """Add Bass diffusion: potential adopters become adopters through advertising
    (``innovation``, the coefficient p) and through word of mouth (``imitation``, the
    coefficient q, times the share of the market that has adopted).

    Adoption peaks ``ln(q / p) / (p + q)`` after the start when there are no adopters
    at first, and the adopters follow an S-shaped curve up to ``market_size``.

    Outputs: ``adopters`` (the stock) and ``adoption`` (the flow, the sales of a
    product that is bought once).
    """
    return BassDiffusion(
        model,
        name,
        market_size=market_size,
        innovation=innovation,
        imitation=imitation,
        initial_adopters=initial_adopters,
        unit=unit,
    )


def sir(
    model: Model | Module,
    name: str,
    *,
    population: Any = 1000,
    initial_infectious: Any = 1,
    contact_rate: Any = 6,
    infectivity: Any = 0.05,
    duration: Any = 10,
    unit: str = "people",
) -> SIR:
    """Add the SIR model of an epidemic in a closed population.

    A susceptible person meets ``contact_rate`` people per unit of time, the share
    ``infectious / population`` of them infectious, and each such contact infects with
    the probability ``infectivity``. An infectious person recovers after ``duration``
    on average and is immune. ``reproduction_number`` is ``contact_rate * infectivity
    * duration``: above 1 the epidemic grows, and it ends before everyone was infected.

    Outputs: ``susceptible``, ``infectious`` and ``recovered`` (the three stocks).
    """
    return SIR(
        model,
        name,
        population=population,
        initial_infectious=initial_infectious,
        contact_rate=contact_rate,
        infectivity=infectivity,
        duration=duration,
        unit=unit,
    )


__all__ = ["SIR", "BassDiffusion", "bass_diffusion", "sir"]
