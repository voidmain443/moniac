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
import unicodedata
from collections.abc import Mapping
from os import PathLike
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .. import ir
from ..errors import ModelError
from ..i18n import msg
from . import functions as F
from .elements import Element
from .expr import parse_ir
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


def element_to_ir(e: Element, *, full: bool = True) -> ir.Element:
    """The IR of one element; ``full=False`` leaves out the values of data elements."""
    common: dict[str, Any] = {
        "unit": e.unit,
        "doc": _text(e.doc),
        "label": _text(e.label),
    }
    if e.kind in ("aux", "flow"):
        return ir.Element(
            e.name,
            e.kind,
            equation=parse_ir(e.equation or "", e.name),
            source=e.source,
            target=e.target,
            **common,
        )
    if e.kind == "stock":
        init = e.equation if e.equation not in (None, "") else "0"
        return ir.Element(
            e.name,
            "stock",
            equation=parse_ir(init, e.name),
            rate=None if e.net is None else parse_ir(e.net, e.name),
            inflows=tuple(e.inflows),
            outflows=tuple(e.outflows),
            **common,
        )
    if e.kind == "const":
        if e.value is not None:
            return ir.Element(e.name, "const", value=float(e.value), **common)
        return ir.Element(e.name, "const", equation=parse_ir(e.equation or "", e.name), **common)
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
    elements = tuple(element_to_ir(e, full=full) for e in model.elements.values())
    meta: dict[str, Any] = {}
    if full:
        meta = {k: json_value(v) for k, v in model.meta.items() if k not in SETTING_KEYS}
    return ir.Model(model.name, settings, elements, meta)


def element_from_ir(e: ir.Element) -> Element:
    """A model element for an element of the IR, with its equations as text."""
    if e.owner is not None:
        raise ModelError(msg("ir_expanded", name=e.name))
    common: dict[str, Any] = {
        "unit": e.unit,
        "doc": copy.deepcopy(e.doc),
        "label": copy.deepcopy(e.label),
    }
    eq = None if e.equation is None else str(e.equation)
    if e.kind in ("aux", "flow"):
        return Element(e.name, e.kind, equation=eq, source=e.source, target=e.target, **common)
    if e.kind == "stock":
        return Element(
            e.name,
            "stock",
            equation=eq,
            net=None if e.rate is None else str(e.rate),
            inflows=list(e.inflows),
            outflows=list(e.outflows),
            **common,
        )
    if e.kind == "const":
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


def from_ir(model_ir: ir.Model) -> Model:
    """A :class:`~moniac.Model` from its IR, the inverse of :meth:`Model.to_ir`.

    Each equation is written back as text in the moniac language, so the model reads
    and saves like any other. ``mn.from_ir(m.to_ir())`` runs exactly as ``m``. An
    expanded IR (from ``m.explain(stage="expanded")``) cannot be turned back, because
    its hidden elements are not part of the model.
    """
    from .model import Model

    if not isinstance(model_ir, ir.Model):
        raise TypeError(f"from_ir() takes a moniac.ir.Model, not {type(model_ir).__name__}")
    seen: set[str] = set()
    for e in model_ir.elements:
        # compared as the model will hold them, after NFKC (LANG-LEX-5): otherwise the
        # second of two names that differ only in form would replace the first
        name = unicodedata.normalize("NFKC", str(e.name).strip())
        if name in seen:  # IR-ELEM-2
            raise ModelError(msg("ir_duplicate", name=e.name))
        seen.add(name)
    s = model_ir.settings
    for value in (s.start, s.stop, s.dt):
        if not math.isfinite(value):
            raise ModelError(msg("bad_time", start=s.start, stop=s.stop, dt=s.dt))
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
    for e in model_ir.elements:
        model.add(element_from_ir(e))
    return model


def read_json(path: str | PathLike[str]) -> Model:
    """Read a model saved as JSON (``m.save("model.json")``, or ``ir.to_json()``)."""
    p = Path(path)
    model = from_ir(ir.Model.from_json(p.read_text(encoding="utf-8")))
    model.path = p.resolve()
    return model
