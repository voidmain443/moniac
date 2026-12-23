"""Differences between two models, element by element, from their IR."""

from __future__ import annotations

from dataclasses import fields
from typing import TYPE_CHECKING, Any

from ..errors import ModelError
from ..i18n import msg
from .model import Element, Model, Settings

if TYPE_CHECKING:
    import pandas as pd

COLUMNS = ["kind", "change", "fields", "before", "after"]


def as_ir(model: Any) -> Model:
    """The IR of ``model``: an IR itself, or anything with a ``to_ir()`` method."""
    if isinstance(model, Model):
        return model
    to_ir = getattr(model, "to_ir", None)
    if to_ir is None:
        raise TypeError(f"cannot compare {type(model).__name__}: expected a model or its IR")
    return to_ir()


def element_text(e: Element) -> str:
    """The element as one line of the moniac language, with its unit."""
    return e.describe() + (f" [{e.unit}]" if e.unit else "")


def changed_fields(a: Element, b: Element) -> list[str]:
    """The fields in which two elements of the same name differ."""
    return [
        f.name
        for f in fields(Element)
        if f.name != "name" and getattr(a, f.name) != getattr(b, f.name)
    ]


def _settings_rows(a: Settings, b: Settings) -> list[dict[str, Any]]:
    rows = []
    for f in fields(Settings):
        before, after = getattr(a, f.name), getattr(b, f.name)
        if before != after:
            rows.append(
                {
                    "name": f.name,
                    "kind": "setting",
                    "change": "changed",
                    "fields": "value",
                    "before": "" if before is None else str(before),
                    "after": "" if after is None else str(after),
                }
            )
    return rows


def diff(a: Any, b: Any) -> pd.DataFrame:
    """Added, removed and changed elements from model ``a`` to model ``b``.

    ``a`` and ``b`` are models or their IR. Equations are compared as expression trees,
    so spacing and redundant parentheses do not count as changes. The result has one row
    per element that differs, indexed by name, with the columns ``kind``, ``change``
    (``"added"``, ``"removed"`` or ``"changed"``), ``fields`` (the fields that changed),
    ``before`` and ``after`` (the definitions as text); changed simulation settings come
    first, as rows of kind ``"setting"``. Equal models give an empty table.
    """
    try:
        return _diff(a, b)
    except RecursionError:  # Python compares two trees level by level
        raise ModelError(msg("stack_deep")) from None


def _diff(a: Any, b: Any) -> pd.DataFrame:
    import pandas as pd

    old, new = as_ir(a), as_ir(b)
    rows = _settings_rows(old.settings, new.settings)
    after = {e.name: e for e in new.elements}
    before = {e.name: e for e in old.elements}
    for e in old.elements:
        other = after.get(e.name)
        if other is None:
            rows.append(
                {
                    "name": e.name,
                    "kind": e.kind,
                    "change": "removed",
                    "fields": "",
                    "before": element_text(e),
                    "after": "",
                }
            )
        elif other != e:
            rows.append(
                {
                    "name": e.name,
                    "kind": other.kind,
                    "change": "changed",
                    "fields": ", ".join(changed_fields(e, other)),
                    "before": element_text(e),
                    "after": element_text(other),
                }
            )
    for e in new.elements:
        if e.name not in before:
            rows.append(
                {
                    "name": e.name,
                    "kind": e.kind,
                    "change": "added",
                    "fields": "",
                    "before": "",
                    "after": element_text(e),
                }
            )
    return pd.DataFrame(rows, columns=["name", *COLUMNS]).set_index("name")
