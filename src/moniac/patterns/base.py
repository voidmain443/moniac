"""What every structure of the catalog shares: a module with units and Korean labels.

A structure is a :class:`~moniac.Module` (T11): its variables are members of the module
with dotted names, and its ports are the inputs and outputs of the module's record.
:class:`Pattern` adds three things to a module. Every member gets a unit, built from the
``unit`` the caller gives and the time unit of the model, so that the unit check of a
model that holds the structure finds nothing. Every member gets a Korean label from the
table ``labels`` of its class. And a parameter may be a number, which becomes a constant
of the module, or an expression of the model around it, which becomes an auxiliary.
"""

from __future__ import annotations

import math
from numbers import Real
from typing import Any

from ..core.elements import normalize_name
from ..core.modules import Module
from ..core.symbolic import Variable
from ..errors import ModelError
from ..i18n import msg

#: The groups of the catalog, in the order of the index page, with their names.
GROUPS: dict[str, dict[str, str]] = {
    "growth": {"en": "Growth and adjustment", "ko": "성장과 조정"},
    "delays": {"en": "Delays and expectations", "ko": "지연과 기대"},
    "chains": {"en": "Chains", "ko": "사슬"},
    "decisions": {"en": "Decisions", "ko": "의사결정"},
    "diffusion": {"en": "Diffusion", "ko": "확산"},
    "competition": {"en": "Competition and learning", "ko": "경쟁과 학습"},
    "economy": {"en": "Economy", "ko": "경제"},
}


def per(unit: str, time: str) -> str:
    """The unit of ``unit`` in each ``time``: ``cases/week``, and ``1/week`` for a
    quantity without a unit."""
    return f"{unit}/{time}"


def times(unit: str, time: str) -> str:
    """The unit of ``unit`` multiplied by ``time``."""
    return time if unit == "1" else f"{unit}*{time}"


def count(value: Any, name: str, least: int = 1) -> int:
    """``value`` as a whole number of at least ``least``: the order of a delay."""
    number = float(value) if isinstance(value, Real) and not isinstance(value, bool) else math.nan
    if not (math.isfinite(number) and number == int(number) and least <= number <= 100):
        raise ModelError(msg("pattern_count", name=name, least=least, value=str(value)[:40]))
    return int(number)


class Pattern(Module):
    """A structure of the catalog: a module whose members have units and Korean labels.

    The functions of :mod:`moniac.patterns` make these; a structure of your own is a
    subclass of :class:`~moniac.Module`, or of this class when it wants the same help.

    Attributes
    ----------
    id:
        The name of the function that adds the structure.
    title:
        The structure's name in English and Korean.
    group:
        The group of the catalog it belongs to, a key of ``GROUPS``.
    labels:
        The Korean label of each member, by its own name.
    references:
        Full citations of the sources.
    """

    id: str = ""
    title: dict[str, str] = {}
    group: str = ""
    labels: dict[str, str] = {}
    references: tuple[str, ...] = ()

    # the time unit of the model, and the unit that the caller gave ------------------
    @property
    def time(self) -> str:
        """The time unit of the model, which the units of flows and delays use."""
        return self.model.time_unit or "time"

    def named(self, name: str, ko: str) -> dict[str, str]:
        """The labels of the member ``name``: its path in English, and the module's
        path with the Korean term ``ko`` in Korean."""
        return {"en": f"{self.path}.{name}", "ko": f"{self.path}.{ko}"}

    def _options(self, name: str, options: dict) -> dict:
        # Model.stock and the others replace a variable that exists; in a structure a
        # second member of one name is a name of the caller's that meets another
        if f"{self.path}.{normalize_name(name)}" in self.model.elements:
            raise ModelError(msg("pattern_member_twice", module=self.path, name=name))
        ko = self.labels.get(name)
        if ko is not None and options.get("label") is None:
            options["label"] = self.named(name, ko)
        return options

    def stock(self, name: str, initial: Any = 0.0, **options: Any) -> Variable:
        """Add a stock of the structure, with its Korean label."""
        return super().stock(name, initial, **self._options(name, options))

    def flow(self, name: str, equation: Any, **options: Any) -> Variable:
        """Add a flow of the structure, with its Korean label."""
        return super().flow(name, equation, **self._options(name, options))

    def aux(self, name: str, equation: Any, **options: Any) -> Variable:
        """Add an auxiliary of the structure, with its Korean label."""
        return super().aux(name, equation, **self._options(name, options))

    def const(self, name: str, value: Any, **options: Any) -> Variable:
        """Add a constant of the structure, with its Korean label."""
        return super().const(name, value, **self._options(name, options))

    def param(self, name: str, value: Any, unit: str) -> Variable:
        """A parameter of the structure: a constant for a number, and an auxiliary for
        an expression of the model, which may change during the run."""
        if isinstance(value, bool) or (isinstance(value, Real) and math.isnan(float(value))):
            raise ModelError(msg("pattern_param", module=self.path, name=name))
        if isinstance(value, Real):
            return self.const(name, float(value), unit=unit)
        return self.aux(name, value, unit=unit)

    def port(self, variable: Variable, unit: str) -> Variable:
        """Give the input port ``variable`` its unit and its Korean label."""
        element = self.model.elements[variable.name]
        element.unit = unit
        name = variable.name[len(self.path) + 1 :]
        ko = self.labels.get(name)
        if ko is not None:
            element.label = self.named(name, ko)
        self.model.invalidate()
        return variable
