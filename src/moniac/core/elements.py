"""Model elements: stocks, flows, auxiliaries, constants, lookups and data."""

from __future__ import annotations

import keyword
import unicodedata
from dataclasses import dataclass, field

from ..errors import ModelError
from ..i18n import msg
from .expr import reserved_kind

KINDS = ("stock", "flow", "aux", "const", "lookup", "data")


def normalize_name(name: str) -> str:
    """NFKC-normalise and validate a variable name (Korean names are welcome)."""
    if not isinstance(name, str):
        raise ModelError(msg("parse_bad_name", name=name))
    norm = unicodedata.normalize("NFKC", name.strip())
    if not norm.isidentifier() or keyword.iskeyword(norm) or norm.startswith("__"):
        raise ModelError(msg("parse_bad_name", name=name))
    if reserved_kind(norm) is not None:
        raise ModelError(msg("parse_reserved", name=name))
    return norm


@dataclass
class Element:
    """One named element of a model.

    ``equation`` holds the equation for aux and flow, the initial value for a
    stock, and the expression for a computed constant.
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
    # const
    value: float | None = None
    # lookup
    points: tuple[tuple[float, float], ...] | None = None
    extrapolate: bool = False
    # data
    series: object | None = None
    # bookkeeping
    line: int | None = None
    label: str | dict | None = None

    def describe(self) -> str:
        """Equation text as it would appear in the model language."""
        if self.kind == "const":
            return repr(self.value) if self.value is not None else (self.equation or "")
        if self.kind == "lookup":
            return ", ".join(f"({x:g}, {y:g})" for x, y in (self.points or ()))
        if self.kind == "stock" and self.net is not None:
            return f"INTEG({self.net}, {self.equation})"
        if self.kind == "data":
            return "(data)"
        return self.equation or ""
