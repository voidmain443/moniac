"""The JSON form of the model IR.

The document is an object with the keys ``moniac_ir`` (the IR version), ``name``,
``settings``, ``elements``, ``meta`` and, for a model with named dimensions, ``dims``. Keys are sorted and indented by two spaces, and
each equation and each list of points sits on one line, so a changed equation is one
changed line in a diff. Fields at their default value are left out. Numbers use Python's
shortest round-trip form (the same on every platform); the values JSON cannot hold are
written as the strings ``"Infinity"``, ``"-Infinity"`` and ``"NaN"``.
:file:`schema.json` beside this module is the JSON Schema of the document.
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from typing import Any

from ..errors import ModelError
from ..i18n import msg
from .model import IR_VERSION, Case, DataRef, Dimension, Element, Model, Settings
from .nodes import (
    NODE_TYPES,
    Binary,
    Call,
    Compare,
    Conditional,
    Expr,
    Name,
    Number,
    Points,
    Subscript,
    Unary,
)

_NONFINITE = {"Infinity": math.inf, "-Infinity": -math.inf, "NaN": math.nan}


class _Inline:
    """A value written on one line."""

    def __init__(self, value: Any):
        self.value = value


# --------------------------------------------------------------------------
# writing
# --------------------------------------------------------------------------


def number(value: float) -> float | int | str:
    """A JSON number, or one of the strings ``"Infinity"``, ``"-Infinity"``, ``"NaN"``."""
    if isinstance(value, float) and not math.isfinite(value):
        return "NaN" if math.isnan(value) else ("Infinity" if value > 0 else "-Infinity")
    return value


def expr_json(expr: Expr) -> dict[str, Any]:
    """The JSON object of an expression node."""
    if isinstance(expr, Number):
        return {"type": "number", "value": number(expr.value)}
    if isinstance(expr, Name):
        return {"type": "name", "id": expr.id}
    if isinstance(expr, Subscript):
        sub: dict[str, Any] = {
            "type": "subscript",
            "value": expr_json(expr.value),
            "subs": list(expr.subs),
        }
        if expr.reduce:
            sub["reduce"] = list(expr.reduce)
        return sub
    if isinstance(expr, Call):
        out: dict[str, Any] = {
            "type": "call",
            "func": expr.func,
            "args": [expr_json(a) for a in expr.args],
        }
        if expr.site is not None:
            out["site"] = expr.site
        return out
    if isinstance(expr, Unary):
        return {"type": "unary", "op": expr.op, "operand": expr_json(expr.operand)}
    if isinstance(expr, Binary):
        return {
            "type": "binary",
            "op": expr.op,
            "left": expr_json(expr.left),
            "right": expr_json(expr.right),
        }
    if isinstance(expr, Compare):
        return {
            "type": "compare",
            "ops": list(expr.ops),
            "operands": [expr_json(o) for o in expr.operands],
        }
    if isinstance(expr, Conditional):
        return {
            "type": "conditional",
            "test": expr_json(expr.test),
            "then": expr_json(expr.then),
            "else": expr_json(expr.orelse),
        }
    if isinstance(expr, Points):
        return {"type": "points", "points": _points_json(expr.points)}
    raise TypeError(f"not an IR expression: {expr!r}")


def _points_json(points) -> list[list[float | int | str]]:
    return [[number(x), number(y)] for x, y in points]


def _text(value):
    return dict(value) if isinstance(value, Mapping) else value


def element_json(e: Element) -> dict[str, Any]:
    """The JSON object of an element, without the fields at their default value."""
    out: dict[str, Any] = {"name": e.name, "kind": e.kind}
    if e.equation is not None:
        out["equation"] = _Inline(expr_json(e.equation))
    if e.rate is not None:
        out["rate"] = _Inline(expr_json(e.rate))
    if e.value is not None:
        out["value"] = number(e.value)
    if e.values:
        out["values"] = _Inline([number(v) for v in e.values])
    if e.cases:
        out["cases"] = [
            _Inline({"subs": list(c.subs), "equation": expr_json(c.equation)}) for c in e.cases
        ]
    for key in ("unit", "source", "target", "owner"):
        if getattr(e, key) is not None:
            out[key] = getattr(e, key)
    for key in ("doc", "label"):
        if getattr(e, key) is not None:
            out[key] = _text(getattr(e, key))
    for key in ("inflows", "outflows", "dims"):
        if getattr(e, key):
            out[key] = _Inline(list(getattr(e, key)))
    if e.points:
        out["points"] = _Inline(_points_json(e.points))
    if e.extrapolate:
        out["extrapolate"] = True
    if e.data is not None:
        data: dict[str, Any] = {}
        if e.data.value is not None:
            data["value"] = number(e.data.value)
        if e.data.points:
            data["points"] = _Inline(_points_json(e.data.points))
        out["data"] = data
    return out


def settings_json(s: Settings) -> dict[str, Any]:
    """The JSON object of the settings, without the fields that are None."""
    out: dict[str, Any] = {
        "start": number(s.start),
        "stop": number(s.stop),
        "dt": number(s.dt),
        "method": s.method,
    }
    if s.saveper is not None:
        out["saveper"] = number(s.saveper)
    if s.time_unit is not None:
        out["time_unit"] = s.time_unit
    return out


def _plain(value):
    """``value`` with non-finite floats as strings, for the metadata."""
    if isinstance(value, float):
        return number(value)
    if isinstance(value, Mapping):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    return value


def document(model: Model) -> dict[str, Any]:
    """The JSON document of ``model`` as Python values (one-line parts wrapped)."""
    out = {
        "moniac_ir": IR_VERSION,
        "name": model.name,
        "settings": settings_json(model.settings),
        "elements": [element_json(e) for e in model.elements],
        "meta": _plain(model.meta),
    }
    if model.dims:
        out["dims"] = [_Inline({"name": d.name, "elements": list(d.elements)}) for d in model.dims]
    return out


def _write(value, level: int, out: list[str]) -> None:
    pad = "  " * level
    if isinstance(value, _Inline):
        out.append(
            json.dumps(
                value.value,
                sort_keys=True,
                ensure_ascii=False,
                allow_nan=False,
                separators=(", ", ": "),
            )
        )
    elif isinstance(value, dict) and value:
        out.append("{\n")
        for i, key in enumerate(sorted(value)):
            out.append(f"{pad}  {json.dumps(key, ensure_ascii=False)}: ")
            _write(value[key], level + 1, out)
            out.append(",\n" if i < len(value) - 1 else "\n")
        out.append(pad + "}")
    elif isinstance(value, list) and value:
        out.append("[\n")
        for i, item in enumerate(value):
            out.append(pad + "  ")
            _write(item, level + 1, out)
            out.append(",\n" if i < len(value) - 1 else "\n")
        out.append(pad + "]")
    else:
        out.append(json.dumps(value, ensure_ascii=False, allow_nan=False))


def dumps(model: Model) -> str:
    """The JSON text of ``model`` (see the module docstring for the form)."""
    out: list[str] = []
    _write(document(model), 0, out)
    return "".join(out) + "\n"


# --------------------------------------------------------------------------
# reading
# --------------------------------------------------------------------------


def _num(value) -> float:
    if isinstance(value, str) and value in _NONFINITE:
        return _NONFINITE[value]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ModelError(msg("ir_bad", what=f"number expected, got {value!r}"))
    return value


def _float(value) -> float:
    return float(_num(value))


def _points(raw) -> tuple[tuple[float, float], ...]:
    return tuple((_float(x), _float(y)) for x, y in raw)


def expr_from_json(raw) -> Expr:
    """The expression node of a JSON object written by :func:`expr_json`."""
    if not isinstance(raw, Mapping) or raw.get("type") not in NODE_TYPES:
        raise ModelError(msg("ir_bad", what=f"not an expression: {raw!r}"))
    kind = raw["type"]
    try:
        if kind == "number":
            return Number(_num(raw["value"]))
        if kind == "name":
            return Name(str(raw["id"]))
        if kind == "subscript":
            value = expr_from_json(raw["value"])
            if not isinstance(value, Name):
                raise ModelError(msg("ir_bad", what=f"subscript of {raw['value']!r}"))
            subs = tuple(str(s) for s in raw["subs"])
            return Subscript(value, subs, tuple(str(s) for s in raw.get("reduce", ())))
        if kind == "call":
            args = tuple(expr_from_json(a) for a in raw.get("args", ()))
            return Call(str(raw["func"]), args, raw.get("site"))
        if kind == "unary":
            return Unary(raw["op"], expr_from_json(raw["operand"]))
        if kind == "binary":
            return Binary(raw["op"], expr_from_json(raw["left"]), expr_from_json(raw["right"]))
        if kind == "compare":
            operands = tuple(expr_from_json(o) for o in raw["operands"])
            return Compare(tuple(raw["ops"]), operands)
        if kind == "conditional":
            return Conditional(
                expr_from_json(raw["test"]),
                expr_from_json(raw["then"]),
                expr_from_json(raw["else"]),
            )
        return Points(_points(raw["points"]))
    except KeyError as exc:
        raise ModelError(msg("ir_bad", what=f"{kind} without {exc.args[0]!r}")) from None


def _text_from(value):
    if value is None or isinstance(value, str):
        return value
    return {str(k): str(v) for k, v in value.items()}


def element_from_json(raw: Mapping[str, Any]) -> Element:
    """The element of a JSON object written by :func:`element_json`."""
    data = raw.get("data")
    ref = None
    if data is not None:
        value = data.get("value")
        ref = DataRef(
            value=None if value is None else _float(value), points=_points(data.get("points", ()))
        )
    value = raw.get("value")
    return Element(
        name=str(raw["name"]),
        kind=str(raw["kind"]),
        equation=expr_from_json(raw["equation"]) if "equation" in raw else None,
        rate=expr_from_json(raw["rate"]) if "rate" in raw else None,
        value=None if value is None else _float(value),
        unit=raw.get("unit"),
        doc=_text_from(raw.get("doc")),
        label=_text_from(raw.get("label")),
        source=raw.get("source"),
        target=raw.get("target"),
        inflows=tuple(raw.get("inflows", ())),
        outflows=tuple(raw.get("outflows", ())),
        points=_points(raw.get("points", ())),
        extrapolate=bool(raw.get("extrapolate", False)),
        data=ref,
        dims=tuple(raw.get("dims", ())),
        values=tuple(_float(v) for v in raw.get("values", ())),
        cases=tuple(
            Case(tuple(str(s) for s in c["subs"]), expr_from_json(c["equation"]))
            for c in raw.get("cases", ())
        ),
        owner=raw.get("owner"),
    )


def _check_version(version) -> None:
    try:
        major, minor = (int(p) for p in str(version).split("."))
        ours_major, ours_minor = (int(p) for p in IR_VERSION.split("."))
    except ValueError:
        raise ModelError(msg("ir_bad", what=f"moniac_ir {version!r}")) from None
    if major != ours_major or minor > ours_minor:
        raise ModelError(msg("ir_version", version=version, supported=IR_VERSION))


def loads(text: str) -> Model:
    """The IR of a JSON text written by :func:`dumps`."""
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ModelError(msg("ir_bad", what=str(exc))) from None
    if not isinstance(raw, Mapping) or "moniac_ir" not in raw:
        raise ModelError(msg("ir_bad", what="no 'moniac_ir' key"))
    _check_version(raw["moniac_ir"])
    s = raw.get("settings") or {}
    saveper = s.get("saveper")
    settings = Settings(
        start=_float(s.get("start", 0.0)),
        stop=_float(s.get("stop", 100.0)),
        dt=_float(s.get("dt", 1.0)),
        saveper=None if saveper is None else _float(saveper),
        method=str(s.get("method", "euler")),
        time_unit=s.get("time_unit"),
    )
    try:
        elements = tuple(element_from_json(e) for e in raw.get("elements", ()))
    except KeyError as exc:
        raise ModelError(msg("ir_bad", what=f"element without {exc.args[0]!r}")) from None
    try:
        dims = tuple(
            Dimension(str(d["name"]), tuple(str(x) for x in d["elements"]))
            for d in raw.get("dims", ())
        )
    except (KeyError, TypeError):
        raise ModelError(msg("ir_bad", what="a dimension without name or elements")) from None
    names = [e.name for e in elements]
    twice = next((n for i, n in enumerate(names) if n in names[:i]), None)
    if twice is not None:  # IR-ELEM-2
        raise ModelError(msg("ir_duplicate", name=twice))
    return Model(
        name=str(raw.get("name", "model")),
        settings=settings,
        elements=elements,
        meta=dict(raw.get("meta") or {}),
        dims=dims,
    )
