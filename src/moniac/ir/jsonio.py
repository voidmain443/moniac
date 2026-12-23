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
from .model import (
    IR_VERSION,
    Case,
    DataRef,
    Dimension,
    Element,
    Macro,
    Model,
    Module,
    Settings,
    check_module_path,
    name_clash,
    path_clash,
)
from .nodes import (
    BINARY_OPS,
    COMPARE_OPS,
    MAX_LEVELS,
    MAX_TERMS,
    NODE_TYPES,
    UNARY_OPS,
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
    check_compare,
    checked_name,
    is_label,
    label_text,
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
    if model.modules:
        out["modules"] = [module_json(m) for m in model.modules]
    if model.macros:
        out["macros"] = [macro_json(m) for m in model.macros]
    return out


def module_json(m: Module) -> dict[str, Any]:
    """The JSON object of a module, without the fields at their default value."""
    out: dict[str, Any] = {"name": m.name}
    for key in ("inputs", "outputs"):
        if getattr(m, key):
            out[key] = _Inline(list(getattr(m, key)))
    if m.doc is not None:
        out["doc"] = _text(m.doc)
    return out


def macro_json(m: Macro) -> dict[str, Any]:
    """The JSON object of a macro."""
    assert m.result is not None, "a macro without a result"
    out: dict[str, Any] = {
        "name": m.name,
        "params": _Inline(list(m.params)),
        "elements": [element_json(e) for e in m.elements],
        "result": _Inline(expr_json(m.result)),
    }
    if m.doc is not None:
        out["doc"] = _text(m.doc)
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
    try:
        return float(_num(value))
    except OverflowError:  # a whole number too large for a double
        raise ModelError(msg("ir_bad", what=f"the number {str(value)[:20]}...")) from None


def _optional_text(value, what: str) -> str | None:
    """A field that is text or nothing: a unit, the owner of a hidden element."""
    if value is None or isinstance(value, str):
        return value
    raise ModelError(msg("ir_bad", what=f"{what} expected as text, got {str(value)[:60]!r}"))


def _site(value) -> int | None:
    """The number of a call site. The compiler writes it into the code it generates, so
    it is a whole number or nothing, whatever the document holds."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ModelError(msg("ir_bad", what=f"site {value!r} of a call"))
    return value


def _points(raw) -> tuple[tuple[float, float], ...]:
    """Pairs of numbers, and nothing that only unpacks like them."""
    if not isinstance(raw, (list, tuple)):
        raise ModelError(msg("ir_bad", what=f"points expected, got {str(raw)[:60]!r}"))
    for pair in raw:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            raise ModelError(msg("ir_bad", what=f"a point expected, got {str(pair)[:60]!r}"))
    return tuple((_float(x), _float(y)) for x, y in raw)


def _operator(op, allowed: tuple[str, ...]) -> str:
    """An operator that the IR has for this kind of node (IR-EXPR-1)."""
    if not isinstance(op, str) or op not in allowed:
        raise ModelError(msg("ir_bad", what=f"the operator {str(op)[:20]!r}"))
    return op


def _end(value) -> str | None:
    """The stock at an end of a flow, or a flow of a stock: a name or a path."""
    return None if value is None else checked_name(value)


def expr_from_json(raw) -> Expr:
    """The expression node of a JSON object written by :func:`expr_json`."""
    if not isinstance(raw, Mapping) or raw.get("type") not in NODE_TYPES:
        raise ModelError(msg("ir_bad", what=f"not an expression: {raw!r}"))
    kind = raw["type"]
    try:
        if kind == "number":
            return Number(_num(raw["value"]))
        if kind == "name":
            return Name(checked_name(raw["id"]))
        if kind == "subscript":
            value = expr_from_json(raw["value"])
            if not isinstance(value, Name):
                raise ModelError(msg("ir_bad", what=f"subscript of {raw['value']!r}"))
            subs = _labels(raw["subs"])
            return Subscript(value, subs, _labels(raw.get("reduce", ())))
        if kind == "call":
            args = tuple(expr_from_json(a) for a in raw.get("args", ()))
            return Call(checked_name(raw["func"]), args, _site(raw.get("site")))
        if kind == "unary":
            return Unary(_operator(raw["op"], UNARY_OPS), expr_from_json(raw["operand"]))
        if kind == "binary":
            op = _operator(raw["op"], BINARY_OPS)
            return Binary(op, expr_from_json(raw["left"]), expr_from_json(raw["right"]))
        if kind == "compare":
            if not isinstance(raw["ops"], (list, tuple)) or isinstance(raw["operands"], str):
                raise ModelError(msg("ir_bad", what="a comparison without lists"))
            operands = tuple(expr_from_json(o) for o in raw["operands"])
            compare = Compare(tuple(_operator(op, COMPARE_OPS) for op in raw["ops"]), operands)
            check_compare(compare)
            return compare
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
        name=checked_name(raw["name"]),
        kind=str(raw["kind"]),
        equation=expr_from_json(raw["equation"]) if "equation" in raw else None,
        rate=expr_from_json(raw["rate"]) if "rate" in raw else None,
        value=None if value is None else _float(value),
        unit=_optional_text(raw.get("unit"), "a unit"),
        doc=_text_from(raw.get("doc")),
        label=_text_from(raw.get("label")),
        source=_end(raw.get("source")),
        target=_end(raw.get("target")),
        inflows=tuple(checked_name(f) for f in raw.get("inflows", ())),
        outflows=tuple(checked_name(f) for f in raw.get("outflows", ())),
        points=_points(raw.get("points", ())),
        extrapolate=bool(raw.get("extrapolate", False)),
        data=ref,
        dims=tuple(label_text(d) for d in raw.get("dims", ())),
        values=tuple(_float(v) for v in raw.get("values", ())),
        cases=tuple(
            Case(_labels(c["subs"]), expr_from_json(c["equation"])) for c in raw.get("cases", ())
        ),
        owner=_optional_text(raw.get("owner"), "an owner"),
    )


def _labels(raw) -> tuple[str, ...]:
    """Names of dimensions and of their elements, each as a model holds it (IR-DIM-1).

    Text that could not stand between the quotes of a subscript is refused here: written
    into an equation, it would read as something else.
    """
    out = tuple(label_text(s) for s in raw)
    for label in out:
        if not is_label(label):
            raise ModelError(msg("ir_bad", what=f"the element name {label[:60]!r}"))
    return out


def _check_version(version) -> None:
    try:
        major, minor = (int(p) for p in str(version).split("."))
        ours_major, ours_minor = (int(p) for p in IR_VERSION.split("."))
    except ValueError:
        raise ModelError(msg("ir_bad", what=f"moniac_ir {version!r}")) from None
    if major != ours_major or minor > ours_minor:
        raise ModelError(msg("ir_version", version=version, supported=IR_VERSION))


def loads(text: str) -> Model:
    """The IR of a JSON text written by :func:`dumps`.

    Whatever the text holds, the error is :class:`~moniac.ModelError`: an operator is
    one that the IR has, a name in an equation or at an end of a flow is a name or a
    path, and points are pairs of numbers (IR-JSON-3).
    """
    try:
        return _loads(text)
    except RecursionError:
        raise ModelError(msg("ir_deep", nested=MAX_LEVELS, row=MAX_TERMS)) from None
    except (ValueError, KeyError, TypeError, IndexError, AttributeError) as exc:
        what = f"{type(exc).__name__}: {str(exc)[:120]}"
        raise ModelError(msg("ir_bad", what=what)) from None


def _loads(text: str) -> Model:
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
        time_unit=_optional_text(s.get("time_unit"), "the unit of time"),
    )
    try:
        elements = tuple(element_from_json(e) for e in raw.get("elements", ()))
    except KeyError as exc:
        raise ModelError(msg("ir_bad", what=f"element without {exc.args[0]!r}")) from None
    # A name is what it is after NFKC (LANG-LEX-5): "a" and a full-width "a" are one
    # name, and the second of two such elements would silently replace the first. So are
    # a member of a module and the name that code gives it (IR-MOD-2)
    modules = _modules(raw.get("modules", ()))
    clash = name_clash([e.name for e in elements]) or path_clash(
        [m.name for m in modules], [e.name for e in elements]
    )
    if clash is not None:  # IR-ELEM-2
        if "." in clash[0] or "." in clash[1]:
            raise ModelError(msg("name_clash", first=clash[0], second=clash[1]))
        raise ModelError(msg("ir_duplicate", name=clash[1]))
    try:
        dims = tuple(
            Dimension(label_text(d["name"]), _labels(d["elements"])) for d in raw.get("dims", ())
        )
    except (KeyError, TypeError):
        raise ModelError(msg("ir_bad", what="a dimension without name or elements")) from None
    names: set[str] = set()
    for d in dims:  # a dimension is defined once (LANG-DIM-1)
        if d.name in names:
            raise ModelError(msg("ir_duplicate_dim", name=d.name))
        names.add(d.name)
    return Model(
        name=str(raw.get("name", "model")),
        settings=settings,
        elements=elements,
        meta=dict(raw.get("meta") or {}),
        dims=dims,
        modules=modules,
        macros=_macros(raw.get("macros", ())),
    )


def _names(raw) -> tuple[str, ...]:
    if isinstance(raw, (str, Mapping)):
        raise ModelError(msg("ir_bad", what=f"a list of names expected, got {raw!r}"))
    return tuple(str(n) for n in raw)


def _modules(raw) -> tuple[Module, ...]:
    modules = _module_records(raw)
    for m in modules:  # LANG-MOD-8
        check_module_path("", m.name)
    return modules


def _module_records(raw) -> tuple[Module, ...]:
    try:
        return tuple(
            Module(
                str(m["name"]),
                _names(m.get("inputs", ())),
                _names(m.get("outputs", ())),
                _text_from(m.get("doc")),
            )
            for m in raw
        )
    except (KeyError, TypeError, AttributeError):
        raise ModelError(msg("ir_bad", what="a module without a name")) from None


def _macros(raw) -> tuple[Macro, ...]:
    try:
        return tuple(
            Macro(
                str(m["name"]),
                _names(m.get("params", ())),
                tuple(element_from_json(e) for e in m.get("elements", ())),
                expr_from_json(m["result"]),
                _text_from(m.get("doc")),
            )
            for m in raw
        )
    except (KeyError, TypeError, AttributeError):
        raise ModelError(msg("ir_bad", what="a macro without name or result")) from None
