"""Named dimensions in the moniac language: ``dim`` lines, the subscripts of a
definition, lists of values and definitions written part by part (LANG-DIM-1 to 6).

::

    dim region: seoul, busan
    dim age: "0-14", "15-64", "65+"

    stock population[region, age] = 10, 60, 30; 5, 30, 15
    const mortality[age] = 0.001, 0.002, 0.05
    aux weight[seoul] = 1
    aux weight[busan] = 0.5
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

import numpy as np

from ..core.dims import MAX_DIMS, Dim, check_values, did_you_mean, shown_count
from ..core.elements import Element
from ..core.expr import STRING, is_signed_number, number_value
from ..errors import DimensionError, ParseError
from ..i18n import msg
from ..ir.model import subscript_text
from ..ir.nodes import is_plain_label, label_text

_IDENT = r"[^\W\d]\w*"
DIM_RE = re.compile(rf"^(?:dim|차원)[ \t]+(?P<name>{_IDENT})[ \t]*:(?P<rest>.*)$")
_ITEM_RE = re.compile(rf"(?:{_IDENT}|{STRING})")
_SEPARATOR_RE = re.compile(r"[,;]")


def _items(text: str) -> list[str] | None:
    """The names and quoted elements of a list separated by commas (one comma may
    follow the last), without their quotes; None when ``text`` is not such a list."""
    parts = [p.strip() for p in text.split(",")]
    if len(parts) > 1 and parts[-1] == "":
        parts.pop()
    out = []
    for part in parts:
        if not _ITEM_RE.fullmatch(part):
            return None
        if part[0] in "\"'":
            out.append(label_text(part[1:-1]))
            continue
        name = label_text(part)  # a name is what it is after NFKC (LANG-LEX-5)
        if not (is_plain_label(part) and is_plain_label(name)):
            return None  # not a name of Python, or one of its keywords: it needs quotes
        out.append(name)
    return out


def parse_dimension(text: str, line: int) -> Dim | None:
    """The dimension a ``dim`` line defines (LANG-DIM-1), or None for another line."""
    m = DIM_RE.match(text)
    if not m:
        return None
    labels = _items(m.group("rest"))
    if labels is None:
        raise ParseError(msg("parse_dim", line=line, text=text), line=line)
    try:
        return Dim(m.group("name"), labels)
    except DimensionError as exc:
        raise DimensionError(msg("line_error", line=line, error=exc), line=line) from None


@dataclass
class Subscripts:
    """The subscripts after the name of a definition (LANG-DIM-2, LANG-DIM-5).

    ``dims`` are the dimensions of the variable, one for each subscript, and ``subs``
    the subscripts as written: the name of the dimension, or one of its elements.
    """

    dims: tuple[str, ...]
    subs: tuple[str, ...]

    @property
    def partial(self) -> bool:
        """True when a subscript names an element: the line defines a part."""
        return self.dims != self.subs


class DimTable(dict):
    """The dimensions of a document by name. It finds the dimensions that hold an
    element from a table that is made once, when the first definition asks."""

    _holders: dict[str, list[str]] | None = None
    _size = -1

    def holding(self, element: str) -> list[str]:
        if self._holders is None or self._size != len(self):
            holders: dict[str, list[str]] = {}
            for d in self.values():
                for x in d.elements:
                    holders.setdefault(x, []).append(d.name)
            self._holders, self._size = holders, len(self)
        return self._holders.get(element, [])


def read_subscripts(text: str, name: str, dims: Mapping[str, Dim], line: int) -> Subscripts:
    """The subscripts ``text`` (the inside of the brackets) of the definition of ``name``."""

    def refuse(error: str):
        message = msg("parse_subscript_unit", line=line, error=error, name=name)
        return DimensionError(message, name=name, line=line)

    subs = _items(text)
    if not subs:
        raise refuse(msg("dim_unknown", owner=name, dim=text.strip(), hint=""))
    if len(subs) > MAX_DIMS:  # asked before the subscripts are looked up (SEM-DIM-9)
        error = msg("dims_too_many", owner=name, count=len(subs), limit=MAX_DIMS)
        raise DimensionError(msg("line_error", line=line, error=error), name=name, line=line)
    owners: list[str] = []
    for sub in subs:
        if sub in dims:
            owners.append(sub)
            continue
        if isinstance(dims, DimTable):
            found = dims.holding(sub)
        else:
            found = [d.name for d in dims.values() if sub in d]
        if len(found) == 1:
            owners.append(found[0])
        elif found:
            raise refuse(
                msg(
                    "sub_ambiguous",
                    sub=sub,
                    text=name + subscript_text(subs),
                    owner=name,
                    var=name,
                    dims=", ".join(found),
                )
            )
        else:
            pool = [*dims, *(x for d in dims.values() for x in d.elements)]
            raise refuse(msg("dim_unknown", owner=name, dim=sub, hint=did_you_mean(sub, pool)))
    for i, d in enumerate(owners):
        if d in owners[:i]:
            raise DimensionError(
                msg("line_error", line=line, error=msg("dim_twice", owner=name, dim=d)),
                name=name,
                line=line,
            )
    return Subscripts(tuple(owners), tuple(subs))


def read_values(text: str) -> tuple[float, ...] | None:
    """The numbers of a list of values ``1, 2; 3, 4`` (LANG-DIM-4), or None when ``text``
    is not a list of two or more numbers."""
    parts = [p.strip() for p in _SEPARATOR_RE.split(text)]
    if len(parts) > 1 and parts[-1] == "":
        parts.pop()
    if len(parts) < 2 or not all(is_signed_number(p) for p in parts):
        return None
    return tuple(number_value(p) for p in parts)


def values_array(
    values: Sequence[float], dims: Sequence[str], space: Mapping[str, Dim], name: str, line: int
) -> np.ndarray:
    """``values`` as an array over ``dims``; the last dimension changes fastest."""
    shape = tuple(len(space[d]) for d in dims)
    if len(values) != math.prod(shape):
        error = msg(
            "values_count",
            owner=name,
            expected=shown_count(math.prod(shape)),
            dims=subscript_text(dims),
            got=len(values),
        )
        raise DimensionError(msg("line_error", line=line, error=error), name=name, line=line)
    return np.array(values, dtype=float).reshape(shape)


@dataclass
class Parts:
    """The lines that define one variable part by part (LANG-DIM-5)."""

    element: Element
    dims: tuple[str, ...]
    #: for each part its subscripts, its text or values, and its line
    parts: list[tuple[tuple[str, ...], str | tuple[float, ...], int]] = field(default_factory=list)

    @property
    def numeric(self) -> bool:
        """Whether every part gives numbers to a constant or to a stock: the variable
        then has an array of values, one for each of its elements (LANG-DIM-5)."""
        return self.element.kind in ("const", "stock") and all(
            isinstance(v, tuple) or is_signed_number(v) for _, v, _ in self.parts
        )

    def add(self, other: Parts, line: int) -> None:
        """Add the part that another line defines."""
        e, new = self.element, other.element
        first = e.line

        def differ(what: str):
            text = msg("parse_case_differs", line=line, name=e.name, what=what, first_line=first)
            return ParseError(text, line=line)

        if new.kind != e.kind:
            raise ParseError(
                msg(
                    "parse_case_kind",
                    line=line,
                    name=e.name,
                    first=e.kind,
                    first_line=first,
                    second=new.kind,
                ),
                line=line,
            )
        if other.dims != self.dims:
            raise differ(msg("parse_case_dims"))
        if (new.source, new.target) != (e.source, e.target):
            raise differ(msg("parse_case_ends"))
        if new.unit is not None and e.unit is not None and new.unit != e.unit:
            raise differ(msg("parse_case_unit"))
        e.unit = e.unit if e.unit is not None else new.unit
        e.doc = e.doc if e.doc is not None else new.doc
        self.parts.extend(other.parts)

    def finish(self, space: Mapping[str, Dim]) -> Element:
        """The element of all the parts: an array of values when every part of a constant
        or a stock gives numbers, else an equation for each part."""
        e = self.element
        if not self.numeric:
            cases: dict[tuple[str, ...], str] = {}
            for subs, value, line in self.parts:
                if isinstance(value, tuple):
                    text = ", ".join(f"{v:g}" for v in value)
                    raise ParseError(
                        msg("parse_values", line=line, name=e.name, text=text), line=line
                    )
                if subs in cases:
                    error = msg("cases_twice", owner=e.name, text=e.name + subscript_text(subs))
                    raise DimensionError(
                        msg("line_error", line=line, error=error), name=e.name, line=line
                    )
                cases[subs] = value
            e.cases = cases
            return e
        shape = tuple(len(space[d]) for d in self.dims)
        try:  # the size comes from the shape, before an array of it is made (SEM-DIM-8)
            check_values(math.prod(shape), 0, e.name, self.dims)
        except DimensionError as exc:
            raise DimensionError(
                msg("line_error", line=e.line, error=exc), name=e.name, line=e.line
            ) from None
        array = np.full(shape, np.nan)
        filled = np.zeros(shape, dtype=int)
        for subs, value, line in self.parts:
            index = tuple(
                slice(None) if s == d else space[d].index(s) for s, d in zip(subs, self.dims)
            )
            stay = [d for s, d in zip(subs, self.dims) if s == d]
            if isinstance(value, tuple):
                array[index] = values_array(value, stay, space, e.name, line)
            else:
                array[index] = number_value(value)
            filled[index] += 1
        for bad, key in ((filled == 0, "cases_missing"), (filled > 1, "cases_twice")):
            if bad.any():
                position = np.argwhere(bad)[0]
                labels = [space[d].elements[i] for d, i in zip(self.dims, position)]
                error = msg(key, owner=e.name, text=e.name + subscript_text(labels))
                raise DimensionError(
                    msg("line_error", line=e.line, error=error), name=e.name, line=e.line
                )
        e.value, e.equation = array, None
        return e
