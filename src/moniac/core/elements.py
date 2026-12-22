"""Model elements: stocks, flows, auxiliaries, constants, lookups and data."""

from __future__ import annotations

import functools
import keyword
import unicodedata
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from ..errors import ModelError
from ..i18n import msg
from ..ir.model import subscript_text
from .expr import reserved_kind

KINDS = ("stock", "flow", "aux", "const", "lookup", "data")


def normalize_name(name: str) -> str:
    """NFKC-normalise and validate a variable name (Korean names are welcome).

    A member of a module is named by a path, ``retailer.orders``: each of its parts is
    a name.
    """
    if not isinstance(name, str):
        raise ModelError(msg("parse_bad_name", name=name))
    norm = name.strip()
    if not norm.isascii():
        norm = unicodedata.normalize("NFKC", norm)
    for part in norm.split("."):
        problem = _part_problem(part)
        if problem is not None:
            raise ModelError(msg(problem, name=name))
    return norm


@functools.lru_cache(maxsize=4096)
def _part_problem(part: str) -> str | None:
    """The message for a part of a path that is no name, or None. The same parts come
    again and again in the paths of a model, so the answer is remembered."""
    if not part.isidentifier() or keyword.iskeyword(part) or part.startswith("__"):
        return "parse_bad_name"
    if reserved_kind(part) is not None:
        return "parse_reserved"
    return None


@dataclass
class Element:
    """One named element of a model.

    ``equation`` holds the equation for aux and flow, the initial value for a
    stock, and the expression for a computed constant.

    An element with named dimensions lists them in ``dims`` (None when the element was
    built without ``dims=``: its dimensions are then those of its equation). In place
    of ``equation`` it may hold ``cases``, an equation for each part, keyed by one
    subscript for each dimension (an element, or the dimension's name for all of
    them); a constant or a stock may hold an array in ``value``, its value or initial
    value for every element.
    """

    name: str
    kind: str
    equation: str | None = None
    unit: str | None = None
    doc: str | None = None
    # stock
    net: str | None = None  # Vensim style INTEG(net, init)
    inflows: list[str] = field(default_factory=list)
    outflows: list[str] = field(default_factory=list)
    # flow
    source: str | None = None
    target: str | None = None
    # const (and, as an array, the initial value of a stock with dimensions)
    value: Any = None
    # lookup
    points: tuple[tuple[float, float], ...] | None = None
    extrapolate: bool = False
    # data
    series: object | None = None
    # bookkeeping
    line: int | None = None
    label: str | dict | None = None
    # named dimensions
    dims: tuple[str, ...] | None = None
    cases: dict[tuple[str, ...], str] | None = None

    @property
    def is_array(self) -> bool:
        """True when ``value`` holds one number for every element of the dimensions."""
        return isinstance(self.value, np.ndarray)

    def describe(self) -> str:
        """Equation text as it would appear in the model language."""
        if self.cases:
            return "; ".join(
                f"{subscript_text(subs)} = {text}" for subs, text in self.cases.items()
            )
        if self.is_array:
            flat = self.value.reshape(-1)
            shown = ", ".join(f"{v:g}" for v in flat[:6])
            return shown + (", ..." if flat.size > 6 else "")
        if self.kind == "const":
            return repr(self.value) if self.value is not None else (self.equation or "")
        if self.kind == "lookup":
            return ", ".join(f"({x:g}, {y:g})" for x, y in (self.points or ()))
        if self.kind == "stock" and self.net is not None:
            return f"INTEG({self.net}, {self.equation})"
        if self.kind == "data":
            return "(data)"
        return self.equation or ""
