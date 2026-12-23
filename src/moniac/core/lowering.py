"""Between a :class:`~moniac.Model` and its IR.

:func:`model_to_ir` lowers a model to :class:`moniac.ir.Model`, the form every front end
shares: the Python API and the SD-Markdown and Vensim readers all build a ``Model`` whose
equations are text as written, and this is the one place where that text becomes
expression trees. :func:`from_ir` goes the other way, writing each tree back as text in
the moniac language, and :func:`read_json` reads a model saved as JSON.
"""

from __future__ import annotations

import copy
import datetime as _dt
import math
from collections.abc import Mapping, Sequence
from os import PathLike
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np

from .. import ir
from ..errors import ModelError
from ..files import read_utf8
from ..i18n import msg
from ..ir.nodes import MAX_LEVELS, MAX_TERMS, label_text
from . import functions as F
from .dims import REDUCERS, Space, check_dim_count, not_too_deep
from .elements import Element
from .expr import element_ir, parse_ir
from .timeutil import time_function

if TYPE_CHECKING:
    from .model import Model

#: Front-matter keys that the IR holds as the model's name and settings.
SETTING_KEYS = ("id", "time", "method", "start", "stop", "dt", "saveper", "time_unit")


def json_value(value: Any) -> Any:
    """``value`` as JSON data: dates as ISO text, tuples and sets as lists, keys as text."""
    if isinstance(value, Mapping):
        return {str(k): json_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [json_value(v) for v in value]
    if isinstance(value, (_dt.date, _dt.datetime, _dt.time)):
        return value.isoformat()
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if hasattr(value, "item"):  # a NumPy scalar
        return json_value(value.item())
    return str(value)


def text_value(value: Any) -> ir.Text | None:
    """A description or a label as the IR holds it: text, or text by language code."""
    return _text(value)


def macro_to_ir(name: str, build: Any, doc: Any = None) -> ir.Macro:
    """The macro that the Python function ``build(body, *parameters)`` describes
    (:meth:`moniac.Model.macro`)."""
    import inspect

    from .model import Model
    from .symbolic import Expr, Variable

    params = tuple(inspect.signature(build).parameters)[1:]
    body = Model(name)
    result = build(body, *(Variable(body, p) for p in params))
    if isinstance(result, bool) or not isinstance(result, (Expr, int, float)):
        raise ModelError(msg("macro_python", macro=name))
    if isinstance(result, float) and math.isinf(result):
        result = "INF" if result > 0 else "-INF"
    elements = tuple(element_to_ir(e) for e in body.elements.values())
    note = doc if doc is not None else (inspect.getdoc(build) or "").split("\n\n")[0] or None
    return ir.Macro(name, params, elements, parse_ir(str(result), name), text_value(note))


def _text(value: Any) -> ir.Text | None:
    if value is None or isinstance(value, str):
        return value
    if isinstance(value, Mapping):
        return {str(k): str(v) for k, v in value.items()}
    return str(value)


def data_ref(series: Any, name: str) -> ir.DataRef | None:
    """The values a data element carries, as stored in the IR (None for none)."""
    if series is None:
        return None
    if isinstance(series, (int, float)) and not isinstance(series, bool):
        return ir.DataRef(value=float(series))
    fn = time_function(series, name)
    if not isinstance(fn, F.TimeSeriesInput):
        raise ModelError(msg("data_store", name=name))
    return ir.DataRef(points=tuple((float(t), float(v)) for t, v in zip(fn.t, fn.v)))


def _cases(e: Element) -> tuple[ir.Case, ...]:
    return tuple(
        ir.Case(tuple(subs), element_ir(e, text)) for subs, text in (e.cases or {}).items()
    )


def _values(e: Element) -> tuple[float, ...]:
    return tuple(float(v) for v in np.asarray(e.value, dtype=float).reshape(-1))


def infer_element_dims(model: Model, e: Element) -> tuple[str, ...]:
    """The dimensions of an element built without ``dims=``: those of its equation (for
    a stock, of its initial value), in the order the equation brings them."""
    if e.equation in (None, "") or e.kind not in ("aux", "flow", "const", "stock"):
        return ()
    tree = element_ir(e, e.equation)
    of = {n: model.dims_of(n) for n in ir.names(tree) if n in model.elements}
    if not any(of.values()):
        return ()
    space = Space((d.to_ir() for d in model.dims.values()), of, model.lookup_names)
    return space.infer(tree, e.name)


def element_to_ir(
    e: Element, *, full: bool = True, dims: Sequence[str] | None = None
) -> ir.Element:
    """The IR of one element; ``full=False`` leaves out the values of data elements.

    ``dims`` are the element's dimensions when the element itself does not name them.
    """
    common: dict[str, Any] = {
        "unit": e.unit,
        "doc": _text(e.doc),
        "label": _text(e.label),
        "dims": tuple(e.dims if e.dims is not None else (dims or ())),
    }
    if e.kind in ("aux", "flow"):
        return ir.Element(
            e.name,
            e.kind,
            equation=None if e.cases else element_ir(e, e.equation or ""),
            cases=_cases(e),
            source=e.source,
            target=e.target,
            **common,
        )
    if e.kind == "stock":
        init = e.equation if e.equation not in (None, "") else "0"
        given = bool(e.cases) or e.is_array
        return ir.Element(
            e.name,
            "stock",
            equation=None if given else element_ir(e, init),
            values=_values(e) if e.is_array else (),
            cases=_cases(e),
            rate=None if e.net is None else element_ir(e, e.net),
            inflows=tuple(e.inflows),
            outflows=tuple(e.outflows),
            **common,
        )
    if e.kind == "const":
        if e.is_array:
            return ir.Element(e.name, "const", values=_values(e), **common)
        if e.value is not None:
            return ir.Element(e.name, "const", value=float(e.value), **common)
        if e.cases:
            return ir.Element(e.name, "const", cases=_cases(e), **common)
        return ir.Element(e.name, "const", equation=element_ir(e, e.equation or ""), **common)
    if e.kind == "lookup":
        points = tuple((float(x), float(y)) for x, y in (e.points or ()))
        return ir.Element(
            e.name, "lookup", points=points, extrapolate=bool(e.extrapolate), **common
        )
    if e.kind == "data":
        ref = data_ref(e.series, e.name) if full else None
        return ir.Element(e.name, "data", data=ref, **common)
    raise ModelError(msg("ir_bad", what=f"element '{e.name}' of kind {e.kind!r}"))


def model_to_ir(model: Model, *, full: bool = True) -> ir.Model:
    """The IR of ``model`` (:meth:`Model.to_ir`).

    ``full=False`` gives what the compiler needs: no metadata and no data values.
    """
    settings = ir.Settings(
        start=float(model.start),
        stop=float(model.stop),
        dt=float(model.dt),
        saveper=None if model.saveper is None else float(model.saveper),
        method=model.method,
        time_unit=model.time_unit,
    )
    registry = model.dims
    if registry:
        elements = tuple(
            element_to_ir(e, full=full, dims=model.dims_of(e.name)) for e in model.elements.values()
        )
    else:
        elements = tuple(element_to_ir(e, full=full) for e in model.elements.values())
    meta: dict[str, Any] = {}
    if full:
        meta = {k: json_value(v) for k, v in model.meta.items() if k not in SETTING_KEYS}
    dims = tuple(d.to_ir() for d in registry.values())
    modules = tuple(model.module_records.values())
    macros = tuple(model.macro_records.values())
    return ir.Model(model.name, settings, elements, meta, dims, modules, macros)


def element_from_ir(e: ir.Element, sizes: Mapping[str, int] | None = None) -> Element:
    """A model element for an element of the IR, with its equations as text.

    ``sizes`` gives the number of elements of every dimension of the model, for an
    element with ``values``.
    """
    if e.owner is not None:
        raise ModelError(msg("ir_expanded", name=e.name))
    check_dim_count(e.dims, e.name)  # before an array of that many dimensions is asked for
    common: dict[str, Any] = {
        "unit": e.unit,
        "doc": copy.deepcopy(e.doc),
        "label": copy.deepcopy(e.label),
        "dims": tuple(label_text(d) for d in e.dims),
        "cases": {tuple(map(label_text, c.subs)): str(c.equation) for c in e.cases} or None,
    }
    eq = None if e.equation is None else str(e.equation)
    array = None
    if e.values:
        shape = tuple((sizes or {}).get(label_text(d), -1) for d in e.dims)
        try:
            array = np.array(e.values, dtype=float).reshape(shape)
        except ValueError:
            raise ModelError(
                msg(
                    "values_count",
                    owner=e.name,
                    expected="×".join(map(str, shape)),
                    dims=ir.model.subscript_text(e.dims),
                    got=len(e.values),
                )
            ) from None
    if e.kind in ("aux", "flow"):
        return Element(e.name, e.kind, equation=eq, source=e.source, target=e.target, **common)
    if e.kind == "stock":
        return Element(
            e.name,
            "stock",
            equation=eq,
            value=array,
            net=None if e.rate is None else str(e.rate),
            inflows=list(e.inflows),
            outflows=list(e.outflows),
            **common,
        )
    if e.kind == "const":
        if array is not None:
            return Element(e.name, "const", value=array, **common)
        if e.value is not None:
            if math.isnan(e.value):
                raise ModelError(msg("const_nan", name=e.name))
            return Element(e.name, "const", value=float(e.value), **common)
        return Element(e.name, "const", equation=eq, **common)
    if e.kind == "lookup":
        return Element(
            e.name, "lookup", points=tuple(e.points), extrapolate=e.extrapolate, **common
        )
    if e.kind == "data":
        series: Any = None
        if e.data is not None and e.data.value is not None:
            series = float(e.data.value)
        elif e.data is not None and e.data.points:
            series = (
                [t for t, _ in e.data.points],
                [v for _, v in e.data.points],
            )
        return Element(e.name, "data", series=series, **common)
    raise ModelError(msg("ir_bad", what=f"element '{e.name}' of kind {e.kind!r}"))


def check_depth(model_ir: ir.Model) -> None:
    """Raise :class:`ModelError` for an equation that is nested deeper, or has a longer row
    of terms, than a model can run and write from any usual caller (IR-DOC-5)."""
    trees = [("", e.name, t) for e in model_ir.elements for t in e.equations()]
    for macro in model_ir.macros:
        # the name of the macro is joined to that of its element for the error only: one
        # long name joined to many elements would hold it as many times
        trees += [(macro.name, e.name, t) for e in macro.elements for t in e.equations()]
        if macro.result is not None:
            trees.append(("", macro.name, macro.result))
    for macro_name, name, tree in trees:
        levels, terms = _depth(tree)
        if levels > MAX_LEVELS or terms > MAX_TERMS:
            owner = f"{macro_name}.{name}" if macro_name else name
            text = msg("ir_equation_deep", owner=owner, nested=MAX_LEVELS, row=MAX_TERMS)
            raise ModelError(text)


def _depth(expr: ir.Expr) -> tuple[int, int]:
    """The levels that ``expr`` is nested, and the terms on its longest way to a name or a
    number: a level of a call counts as two and one of a function over a dimension as
    five, for the frames of Python's stack that each takes. A tree that stands at two
    places is looked at once, and nothing here calls itself."""
    seen: dict[int, tuple[int, int]] = {}
    stack = [expr]
    while stack:
        node = stack[-1]
        children = node.children()
        waiting = [c for c in children if id(c) not in seen]
        if waiting:
            stack.extend(waiting)
            continue
        stack.pop()
        levels = terms = 0
        for place, child in enumerate(children):
            # a + b + c is one row: the sum on the left of a sum is no level deeper
            row = place == 0 and isinstance(node, ir.Binary) and isinstance(child, ir.Binary)
            below = seen[id(child)]
            levels = max(levels, below[0] + (not row))
            terms = max(terms, below[1])
        if isinstance(node, ir.Call):
            up = node.func.upper()
            cost = 5 if up in REDUCERS or up in F.ALONG or up == "VECTOR_SELECT" else 2
        else:
            cost = 2 if isinstance(node, ir.Conditional) else 1
        seen[id(node)] = (levels, terms + cost)
    return seen[id(expr)]


def refuse_nan(e: ir.Element, name: str) -> None:
    """Raise :class:`ModelError` when a number of ``e`` is NaN where SD-Markdown writes a
    plain number (LANG-LEX-7): a value, a point of a lookup or the number of a data
    variable. A NaN inside an equation is written as an expression that gives it."""
    given = [e.value, *e.values, e.data.value if e.data is not None else None]
    given += [x for p in e.points for x in p]
    tables = (t for tree in e.equations() for t in ir.walk(tree) if isinstance(t, ir.Points))
    given += [x for t in tables for p in t.points for x in p]
    if any(x is not None and x != x for x in given):
        raise ModelError(msg("const_nan" if e.kind == "const" else "value_nan", name=name))


def from_ir(model_ir: ir.Model) -> Model:
    """A :class:`~moniac.Model` from its IR, the inverse of :meth:`Model.to_ir`.

    Each equation is written back as text in the moniac language, so the model reads
    and saves like any other. ``mn.from_ir(m.to_ir())`` runs exactly as ``m``. An
    expanded IR (from ``m.explain(stage="expanded")``) cannot be turned back, because
    its hidden elements are not part of the model.
    """
    with not_too_deep(ModelError):
        return _from_ir(model_ir)


def _from_ir(model_ir: ir.Model) -> Model:
    from .model import Model

    if not isinstance(model_ir, ir.Model):
        raise TypeError(f"from_ir() takes a moniac.ir.Model, not {type(model_ir).__name__}")
    # compared as the model will hold them, after NFKC (LANG-LEX-5): otherwise the
    # second of two names that differ only in form would replace the first; a member
    # of a module and the name code gives it are one name too (IR-MOD-2)
    clash = ir.model.name_clash([e.name for e in model_ir.elements]) or ir.model.path_clash(
        [m.name for m in model_ir.modules], [e.name for e in model_ir.elements]
    )
    if clash is not None:  # IR-ELEM-2
        if "." in clash[0] or "." in clash[1]:
            raise ModelError(msg("name_clash", first=clash[0], second=clash[1]))
        raise ModelError(msg("ir_duplicate", name=clash[1]))
    s = model_ir.settings
    for value in (s.start, s.stop, s.dt):
        if not math.isfinite(value):
            raise ModelError(msg("bad_time", start=s.start, stop=s.stop, dt=s.dt))
    if s.saveper is not None and math.isnan(s.saveper):
        raise ModelError(msg("bad_setting", setting="saveper", value=s.saveper))
    check_depth(model_ir)
    model = Model(
        model_ir.name,
        start=s.start,
        stop=s.stop,
        dt=s.dt,
        saveper=s.saveper,
        method=s.method,
        time_unit=s.time_unit,
        meta=copy.deepcopy(dict(model_ir.meta)),
    )
    names: set[str] = set()  # of the dimensions so far; model.dims is a copy each time
    for d in model_ir.dims:
        if label_text(d.name) in names:  # defined once (LANG-DIM-1)
            raise ModelError(msg("ir_duplicate_dim", name=d.name))
        names.add(model.dim(d.name, d.elements).name)
    sizes = {name: len(dim.elements) for name, dim in model.dims.items()}
    for m in model_ir.modules:
        model.add_module(m.name, inputs=m.inputs, outputs=m.outputs, doc=copy.deepcopy(m.doc))
    for e in model_ir.elements:
        refuse_nan(e, e.name)
        model.add(element_from_ir(e, sizes))
    for macro in model_ir.macros:
        if macro.name in model.macro_records:
            raise ModelError(msg("macro_twice", name=macro.name))
        model.add_macro(macro)
    return model


def read_json(path: str | PathLike[str]) -> Model:
    """Read a model saved as JSON (``m.save("model.json")``, or ``ir.to_json()``)."""
    p = Path(path)
    model = from_ir(ir.Model.from_json(read_utf8(p)))
    model.path = p.resolve()
    return model
