"""The :class:`Model` class: build, inspect and run a system dynamics model."""

from __future__ import annotations

import copy
import difflib
import html
import math
import numbers
import re
import warnings
from collections.abc import Callable, Iterable, Mapping
from os import PathLike
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

import numpy as np
import pandas as pd

from .. import ir
from ..errors import (
    DimensionError,
    EquationError,
    ModelError,
    SimulationError,
    SimulationWarning,
    shown_text,
)
from ..i18n import get_lang, label, msg, pick
from ..ir.model import subscript_text
from ..ir.nodes import code_name
from . import functions as F
from ._facade import ModelFacade
from .compiler import CompiledModel, did_you_mean
from .dims import (
    Dim,
    as_values,
    check_dim_count,
    compiling,
    dim_names,
    key_subs,
    not_too_deep,
)
from .elements import Element, normalize_name
from .explain import Explanation, explain
from .expr import is_number, number_value
from .frames import output, to_pandas
from .integrator import ADAPTIVE, METHODS, Into, integrate, integrate_adaptive
from .modules import Module
from .results import Ensemble
from .seeding import UNSET, Unset, resolve_rng
from .symbolic import (
    Expr,
    Lookup,
    MacroFunction,
    NaNError,
    Variable,
    as_name,
    functions_used,
    lookup_points,
)
from .timeutil import time_function

if TYPE_CHECKING:
    from .frames import TableLike
    from .units import Issue

Number = int | float

#: Keyword arguments of :meth:`Model.run` that are not constants.
RUN_OPTIONS = (
    "params",
    "start",
    "stop",
    "dt",
    "saveper",
    "method",
    "rng",
    "seed",
    "data",
    "include_constants",
    "replicates",
)


def _equation_text(value) -> str:
    """Equation text for a number, an :class:`Expr` or a string."""
    if isinstance(value, (bool, np.bool_)):
        raise ModelError("booleans are not valid equations")
    if isinstance(value, Expr):
        return str(value)
    if isinstance(value, Lookup):
        raise TypeError(msg("lookup_value", name=value.name))
    if isinstance(value, np.ndarray) and value.ndim == 0:
        value = value.item()
    if isinstance(value, numbers.Integral):
        return str(int(value))
    if isinstance(value, numbers.Real):
        v = float(value)
        if math.isnan(v):
            raise ModelError(msg("expr_nan"))
        # infinity as the model text writes it (LANG-LEX-7)
        return repr(v) if not math.isinf(v) else ("INF" if v > 0 else "-INF")
    if isinstance(value, (np.ndarray, list, tuple)):
        raise TypeError(msg("expr_array"))
    return str(value).strip()


def _is_array_value(value) -> bool:
    """True for a value given by element: a table, an array or a list of numbers."""
    if isinstance(value, (pd.Series, pd.DataFrame, list, tuple)):
        return True
    return isinstance(value, np.ndarray) and value.ndim > 0


def _refuse_nan_in(e: Element) -> None:
    """Raise :class:`ModelError` when a number that ``e`` holds is NaN: a constant, a value
    of an array, a point of a lookup or the number of a data variable (LANG-LEX-7). The
    values that a run is given may be NaN."""
    if isinstance(e.value, np.ndarray):
        found = e.value.dtype.kind == "f" and bool(np.isnan(e.value).any())
    else:
        given = (e.value, e.series, *(x for p in e.points or () for x in p))
        found = any(isinstance(x, numbers.Real) and math.isnan(x) for x in given)
    if found:
        raise ModelError(msg("const_nan" if e.kind == "const" else "value_nan", name=e.name))


def _refuse_nan(name: str, value) -> None:
    """Raise :class:`ModelError` when a constant's value is NaN: a model file cannot
    write it. Infinity works (``INF`` in a model file)."""
    if isinstance(value, np.ndarray) and value.ndim == 0:
        value = value.item()
    if isinstance(value, numbers.Real) and math.isnan(value):
        raise ModelError(msg("const_nan", name=name))


def _name(value) -> str:
    """Element name from a string or a variable."""
    return normalize_name(as_name(value))


class Model(ModelFacade):
    """A system dynamics model.

    Build it in Python: every builder method returns a :class:`~moniac.Variable`, and
    Python operators on variables write the equations::

        m = mn.Model("population", stop=100, dt=0.25, time_unit="year")
        population = m.stock("population", 1000, unit="people")
        birth_rate = m.const("birth_rate", 0.03, unit="1/year")
        lifetime = m.const("lifetime", 70, unit="year")
        m.flow("births", population * birth_rate, target=population, unit="people/year")
        m.flow("deaths", population / lifetime, source=population, unit="people/year")
        df = m.run()

    A model read from a file (:func:`moniac.load`) or from text (:func:`moniac.parse`)
    is the same object; ``m["population"]`` or ``m.population`` gives its variables.
    Iterating over a model gives its variables in the order they were defined.
    """

    def __init__(
        self,
        name: str = "model",
        *,
        start: Number = 0.0,
        stop: Number = 100.0,
        dt: Number = 1.0,
        saveper: Number | None = None,
        method: str = "euler",
        time_unit: str | None = None,
        title: str | dict | None = None,
        description: str | dict | None = None,
        meta: dict | None = None,
    ):
        self.name = name
        self.start = float(start)
        self.stop = float(stop)
        self.dt = float(dt)
        self.saveper = None if saveper is None else float(saveper)
        self.method = method
        self.time_unit = time_unit
        self.meta: dict = dict(meta or {})
        # The file the model was read from, if any. Kept apart from ``meta`` (the front
        # matter) so a model file cannot point it somewhere else.
        self.path: Path | None = None
        if title is not None:
            self.meta["title"] = title
        if description is not None:
            self.meta["description"] = description
        self._elements: dict[str, Element] = {}
        #: the name of each element as generated code writes it (LANG-MOD-5), to its name
        self._flat: dict[str, str] = {}
        self._functions: dict = {}
        self._compiled: CompiledModel | None = None
        self._dims: dict[str, Dim] = {}
        self._dim_of: dict[str, str] = {}  # each element, with the first dimension that has it
        self._inferred: dict[str, tuple[str, ...]] = {}
        self._modules: dict[str, ir.Module] = {}
        self._macros: dict[str, ir.Macro] = {}

    # ------------------------------------------------------------------
    # construction
    # ------------------------------------------------------------------
    def _put(self, element: Element, *values) -> Model:
        element.name = normalize_name(element.name)
        _refuse_nan_in(element)
        if element.name in self._dims:
            raise DimensionError(msg("dim_name_clash", name=element.name))
        if element.name in self._modules:
            raise ModelError(msg("module_name_taken", name=element.name))
        # one name in the model's code for two variables (LANG-MOD-5): the table of the
        # flat names makes the check one lookup, however many variables there are
        flat = code_name(element.name)
        other = self._flat.get(flat)
        if other is not None and other != element.name and other in self._elements:
            raise ModelError(msg("name_clash", first=other, second=element.name))
        self._flat[flat] = element.name
        self._functions.update(functions_used(values))
        self._elements[element.name] = element
        self.invalidate()
        return self

    def _handle(self, name: str) -> Variable | Lookup:
        if self._elements[name].kind == "lookup":
            return Lookup(self, name)
        return Variable(self, name)

    def add(self, element: Element) -> Variable | Lookup:
        """Add a ready-made :class:`Element` (replaces one with the same name)."""
        self._put(element)
        return self._handle(element.name)

    # ------------------------------------------------------------------
    # named dimensions
    # ------------------------------------------------------------------
    def dim(self, name: str | Dim, elements: Iterable | None = None) -> Dim:
        """Add a named dimension and return it: ``m.dim("region", ["seoul", "busan"])``.

        A :class:`~moniac.Dim` passed as ``dims=`` to a builder method is added the same
        way. Adding a dimension again with the same elements changes nothing; other
        elements under the same name are an error.
        """
        dim = name if isinstance(name, Dim) else Dim(name, elements if elements is not None else ())
        known = self._dims.get(dim.name)
        if known is not None:
            if known != dim:
                raise DimensionError(
                    msg("dim_redefined", dim=dim.name) + f" ({', '.join(known.elements)})"
                )
            return known
        if dim.name in self._elements:
            raise DimensionError(msg("dim_name_clash", name=dim.name))
        if dim.name in self._dim_of:  # an element of an earlier dimension has the name
            raise DimensionError(msg("dim_label_clash", label=dim.name, dim=self._dim_of[dim.name]))
        for element in dim.elements:
            if element == dim.name or element in self._dims:
                raise DimensionError(msg("dim_label_clash", label=element, dim=dim.name))
        self._dims[dim.name] = dim
        for element in dim.elements:
            self._dim_of.setdefault(element, dim.name)
        self.invalidate()
        return dim

    @property
    def dims(self) -> dict[str, Dim]:
        """The model's named dimensions by name, in the order they were added."""
        return dict(self._dims)

    def dims_of(self, name: str | Variable) -> tuple[str, ...]:
        """The names of the dimensions of the variable ``name`` (empty for a single value).

        A variable built without ``dims=`` has the dimensions of its equation.
        """
        key = as_name(name)
        e = self._elements.get(key)
        if e is None or not self._dims:
            return ()
        if e.dims is not None:
            return tuple(e.dims)
        got = self._inferred.get(key)
        if got is None:
            from .lowering import infer_element_dims

            self._inferred[key] = ()  # equations in a circle bring each other no dimension
            got = self._inferred[key] = infer_element_dims(self, e)
        return got

    def _use_dims(self, name: str, dims) -> tuple[str, ...] | None:
        """The names of ``dims=``; the dimensions given as objects join the model."""
        if dims is None:
            return None
        items = [dims] if isinstance(dims, (Dim, str)) else list(dims)
        check_dim_count(items, name)  # before a dimension given as an object joins the model
        for d in items:
            if isinstance(d, Dim):
                self.dim(d)
        names = dim_names(items)
        for d in names:
            if d not in self._dims:
                hint = did_you_mean(d, self._dims)
                raise DimensionError(msg("dim_unknown", owner=name, dim=d, hint=hint), name=name)
        return names

    def _body(self, name: str, value, dims: tuple[str, ...] | None, numbers: bool) -> dict:
        """The fields of an element that hold its value: ``equation``, ``cases`` or
        ``value``. ``numbers`` says whether the kind takes numbers by element (a constant
        or the initial value of a stock)."""
        if isinstance(value, Mapping) or (numbers and _is_array_value(value)):
            if not dims:
                raise DimensionError(msg("dims_needed", owner=name), name=name)
            space = [self._dims[d] for d in dims]
            # an equation for each part: always for a kind that holds equations, and for
            # a constant or an initial value when one of the entries is an equation
            if isinstance(value, Mapping) and (
                not numbers or any(isinstance(v, (Expr, str)) for v in value.values())
            ):
                cases = {key_subs(k, space, name): _equation_text(v) for k, v in value.items()}
                if not cases:  # an empty dictionary gives no part an equation
                    first = name + subscript_text([d.elements[0] for d in space])
                    raise DimensionError(msg("cases_missing", owner=name, text=first), name=name)
                return {"cases": cases}
            return {"value": as_values(value, space, name)}
        return {"equation": _equation_text(value)}

    def stock(
        self,
        name: str,
        initial: Number | Expr | str | Mapping | TableLike = 0.0,
        *,
        dims: Dim | str | Iterable[Dim | str] | None = None,
        unit: str | None = None,
        doc: str | None = None,
        inflows: Iterable[str | Variable] = (),
        outflows: Iterable[str | Variable] = (),
        net: Expr | str | None = None,
        label: str | dict | None = None,
    ) -> Variable:
        """Add a stock (level) and return it.

        ``initial`` is a number or an expression of constants. The stock changes by
        the flows that name it as ``target`` (inflows) or ``source`` (outflows);
        ``inflows=``/``outflows=`` attach flows from this side instead. ``net=``
        gives the rate of change directly, like Vensim ``INTEG(net, initial)``.

        ``dims=`` gives the stock named dimensions (:class:`~moniac.Dim`): it then holds
        one value for every combination of their elements. Its initial value is a
        number or expression for all of them, or values by element: a pandas Series or
        DataFrame whose index levels carry the dimension names, a dictionary from
        element to number or expression, or an array in the order of ``dims``.
        """
        key = normalize_name(name)
        names = self._use_dims(key, dims)
        body = self._body(key, initial, names, numbers=True)
        if net is not None and "cases" in body:
            raise ModelError(msg("stock_net_cases", name=key))
        self._put(
            Element(
                name,
                "stock",
                unit=unit,
                doc=doc,
                inflows=[_name(f) for f in inflows],
                outflows=[_name(f) for f in outflows],
                net=None if net is None else _equation_text(net),
                label=label,
                dims=names,
                **body,
            ),
            *(initial.values() if isinstance(initial, Mapping) else (initial,)),
            net,
        )
        return Variable(self, key)

    def flow(
        self,
        name: str,
        equation: Number | Expr | str | Mapping,
        *,
        source: str | Variable | None = None,
        target: str | Variable | None = None,
        dims: Dim | str | Iterable[Dim | str] | None = None,
        unit: str | None = None,
        doc: str | None = None,
        label: str | dict | None = None,
    ) -> Variable:
        """Add a flow from the stock ``source`` to the stock ``target`` and return it.

        Leave ``source`` out for a flow that comes from outside the model and
        ``target`` out for one that leaves it. A flow has the dimensions of its
        equation, or those of ``dims=``; a dictionary from element to expression gives
        an equation for each element.
        """
        key = normalize_name(name)
        names = self._use_dims(key, dims)
        self._put(
            Element(
                name,
                "flow",
                source=_name(source) if source is not None else None,
                target=_name(target) if target is not None else None,
                unit=unit,
                doc=doc,
                label=label,
                dims=names,
                **self._body(key, equation, names, numbers=False),
            ),
            *(equation.values() if isinstance(equation, Mapping) else (equation,)),
        )
        return Variable(self, key)

    def aux(
        self,
        name: str,
        equation: Number | Expr | str | Mapping,
        *,
        dims: Dim | str | Iterable[Dim | str] | None = None,
        unit: str | None = None,
        doc: str | None = None,
        label: str | dict | None = None,
    ) -> Variable:
        """Add an auxiliary variable, computed from other variables at every step, and return it.

        It has the dimensions of its equation, or those of ``dims=``; a dictionary from
        element to expression gives an equation for each element.
        """
        key = normalize_name(name)
        names = self._use_dims(key, dims)
        self._put(
            Element(
                name,
                "aux",
                unit=unit,
                doc=doc,
                label=label,
                dims=names,
                **self._body(key, equation, names, numbers=False),
            ),
            *(equation.values() if isinstance(equation, Mapping) else (equation,)),
        )
        return Variable(self, key)

    def const(
        self,
        name: str,
        value: Number | Expr | str | Mapping | TableLike,
        *,
        dims: Dim | str | Iterable[Dim | str] | None = None,
        unit: str | None = None,
        doc: str | None = None,
        label: str | dict | None = None,
    ) -> Variable:
        """Add a constant (parameter) and return it.

        ``value`` is a number, or an expression of other constants that is computed
        again whenever they change. Infinity (``math.inf``) is a number too; NaN is not.

        With ``dims=`` the constant has a value for every element of its dimensions:
        one number for all of them, or values by element as a pandas Series or
        DataFrame whose index levels carry the dimension names, a dictionary, or an
        array in the order of ``dims``.
        """
        key = normalize_name(name)
        names = self._use_dims(key, dims)
        common = {"unit": unit, "doc": doc, "label": label, "dims": names}
        _refuse_nan(key, value)
        body = self._body(key, value, names, numbers=True)
        if "value" in body:
            if np.isnan(body["value"]).any():
                raise ModelError(msg("const_nan", name=key))
            element = Element(name, "const", **body, **common)
        elif "cases" in body:
            element = Element(name, "const", **body, **common)
        else:
            text = body["equation"]
            if is_number(text):
                element = Element(name, "const", value=number_value(text), **common)
            else:
                element = Element(name, "const", equation=text, **common)
        self._put(element, *(value.values() if isinstance(value, Mapping) else (value,)))
        return Variable(self, key)

    def lookup(
        self,
        name: str,
        points: Iterable | TableLike | None = None,
        *,
        x: Iterable[float] | None = None,
        y: Iterable[float] | None = None,
        unit: str | None = None,
        doc: str | None = None,
        extrapolate: bool = False,
        label: str | dict | None = None,
    ) -> Lookup:
        """Add a table function and return it; call the result to use it in an equation.

        Give the points as ``[(x1, y1), (x2, y2), ...]``, as ``x=`` and ``y=``
        sequences, or as a pandas Series (index = x). Between points the output is
        interpolated linearly; outside them it is held flat unless ``extrapolate=True``.
        """
        if points is None and x is None:
            raise TypeError(msg("lookup_empty"))
        points = to_pandas(points)
        try:
            pts = tuple(lookup_points(points, None) if points is not None else lookup_points(x, y))
        except NaNError:
            raise ModelError(msg("value_nan", name=_name(name))) from None
        self._put(
            Element(
                name, "lookup", points=pts, unit=unit, doc=doc, extrapolate=extrapolate, label=label
            )
        )
        return Lookup(self, normalize_name(name))

    def data(
        self,
        name: str,
        series: TableLike | None = None,
        *,
        unit: str | None = None,
        doc: str | None = None,
        label: str | dict | None = None,
    ) -> Variable:
        """Add an input read from a time series (a pandas Series, interpolated in time).

        A polars or pyarrow table works too: its ``time`` column, or else its first
        column, gives the times. Leave ``series`` out to supply it later with
        ``run(data=...)``.
        """
        self._put(Element(name, "data", series=to_pandas(series), unit=unit, doc=doc, label=label))
        return Variable(self, normalize_name(name))

    # ------------------------------------------------------------------
    # modules and macros
    # ------------------------------------------------------------------
    def add_module(
        self,
        path: str,
        *,
        inputs: Iterable[str] = (),
        outputs: Iterable[str] = (),
        doc: str | Mapping[str, str] | None = None,
        replace: bool = False,
    ) -> Model:
        """Add the record of a module: its path (``plant.line1``), ports and description.

        :class:`~moniac.Module` and :meth:`module` do this themselves; a program that
        builds the variables of a module by their full names (``m.aux("plant.x", 1)``)
        adds the record with it. The module that ``path`` is in must be there already.
        ``replace=True`` changes the record of a module that exists.
        """
        from .lowering import text_value

        norm = normalize_name(path)
        ir.model.check_module_path("", norm)
        parent = norm.rpartition(".")[0]
        if "__" in norm or (parent and parent not in self._modules):
            raise ModelError(msg("module_bad_name", name=path))
        if norm in self._modules and not replace:
            raise ModelError(msg("module_twice", name=norm))
        if norm in self._elements or norm in self._dims:
            raise ModelError(msg("module_name_taken", name=norm))
        old = self._modules.get(norm)
        self._modules[norm] = ir.Module(
            norm,
            tuple(normalize_name(p) for p in inputs),  # a port is a name, as a variable is
            tuple(normalize_name(p) for p in outputs),
            text_value(doc) if doc is not None or old is None else old.doc,
        )
        self.invalidate()
        return self

    @property
    def module_records(self) -> dict[str, ir.Module]:
        """The records of the modules by path, as the IR holds them."""
        return self._modules

    @property
    def modules(self) -> dict[str, Module]:
        """The model's modules by path, each after the module it is in:
        ``m.modules["plant.line1"]``."""
        return {path: Module.of(self, path) for path in self._modules}

    def add_macro(self, macro: ir.Macro) -> MacroFunction:
        """Add a macro given as the IR holds it (replaces one with the same name)."""
        from .lowering import refuse_nan

        def plain(text: object) -> bool:
            try:  # a name as the model holds names, in one part and without "__"
                return (
                    isinstance(text, str)
                    and normalize_name(text) == text
                    and ("." not in text and "__" not in text)
                )
            except ModelError:
                return False

        if not plain(macro.name):
            raise ModelError(msg("macro_bad_name", name=str(macro.name)[:60]))
        for e in macro.elements:
            refuse_nan(e, f"{macro.name}.{e.name}")
        for name in (*macro.params, *(e.name for e in macro.elements)):
            if not plain(name):
                raise ModelError(msg("macro_bad_local", macro=macro.name, name=str(name)[:60]))
        self._macros[macro.name] = macro
        self.invalidate()
        return MacroFunction(macro.name, macro.params)

    @property
    def macro_records(self) -> dict[str, ir.Macro]:
        """The macros by name, as the IR holds them."""
        return self._macros

    @property
    def macros(self) -> dict[str, MacroFunction]:
        """The model's macros by name, each a function that writes a call of it."""
        return {n: MacroFunction(n, m.params) for n, m in self._macros.items()}

    def macro(
        self, name: str, build: Callable[..., Any], *, doc: str | None = None
    ) -> MacroFunction:
        """Define a macro, a function with stocks of its own, and return it.

        ``build(body, x, tau, ...)`` describes the macro once: ``body`` takes
        ``stock``, ``flow``, ``aux`` and ``const`` as a model does, the other arguments
        are the macro's parameters, and the result is the value of a call::

            def smooth_growth(body, x, tau):
                level = body.stock("level", x)
                body.flow("adjust", (x - level) / tau, target=level)
                return level

            growth = m.macro("SMOOTH_GROWTH", smooth_growth)
            m.aux("expected", growth(demand, 4))

        Every call gets its own copy of the macro's stocks, as a call of
        :func:`moniac.smooth` does. The model saves the macro with it.
        """
        from .lowering import macro_to_ir

        return self.add_macro(macro_to_ir(name, build, doc))

    def absorb_functions(self, other: Model) -> Model:
        """Take over the Python functions (:class:`~moniac.vectorize`) of ``other``, whose
        equations this model was given."""
        self._functions.update(other._functions)
        return self

    def remove(self, name: str | Variable) -> Model:
        """Delete a variable."""
        name = _name(name)
        del self._elements[name]
        if self._flat.get(code_name(name)) == name:
            del self._flat[code_name(name)]
        self.invalidate()
        return self

    def set(self, values: Mapping | None = None, /, **kwargs) -> Model:
        """Change the default value of constants: ``m.set(birth_rate=0.04)``.

        A number replaces the value; an expression of other constants makes the
        constant a computed one. Keys of ``values`` may be variables. A constant with
        dimensions also takes values by element (a dictionary, a pandas Series or an
        array), and ``m.set({"mortality[65+]": 0.1})`` changes one element. ``set`` changes
        this model and returns it; :meth:`with_params` changes a copy instead and
        leaves this model as it is.
        """
        for raw, value in {**dict(values or {}), **kwargs}.items():
            part = _ELEMENT_KEY.fullmatch(as_name(raw)) if self._dims else None
            if part is not None:  # one element of a constant with dimensions
                labels = [x.strip().strip("\"'") for x in part.group(2).split(",")]
                value = {tuple(labels) if len(labels) > 1 else labels[0]: value}
                raw = part.group(1)
            name = _name(raw)
            e = self._elements.get(name)
            if e is None or e.kind != "const":
                raise ModelError(msg("unknown_param", name=name, hint=""))
            self._functions.update(functions_used([value]))
            dims = self.dims_of(name)
            if dims and (isinstance(value, Mapping) or _is_array_value(value)):
                space = [self._dims[d] for d in dims]
                base = None
                if e.value is not None:
                    base = np.broadcast_to(e.value, [len(d) for d in space])
                elif isinstance(value, (Mapping, pd.Series, pd.DataFrame)):
                    base = self.element_values(name).to_numpy().reshape([len(d) for d in space])
                array = as_values(value, space, name, base=base)
                if np.isnan(array).any():
                    raise ModelError(msg("const_nan", name=name))
                e.value, e.equation, e.cases, e.dims = array, None, None, dims
                self.invalidate()
                continue
            _refuse_nan(name, value)
            text = _equation_text(value)
            if dims and e.dims is None:
                e.dims = dims  # the constant keeps the dimensions its equation gave it
            if not is_number(text):
                e.value, e.equation, e.cases = None, text, None
                self.invalidate()
            else:
                order = self._compiled is not None and name in self._compiled.orders
                if e.value is None or e.is_array or order:  # an order is part of the structure
                    self.invalidate()
                e.value, e.equation, e.cases = number_value(text), None, None
        return self

    def with_params(self, mapping: Mapping | None = None, /, **values) -> Model:
        """A copy of the model with new values for constants; this model stays as it is.

        Takes what :meth:`set` takes, names or variables as keys and numbers or
        expressions of other constants as values, and gives a copy with the same name,
        so it fits in a chain::

            thrifty = m.with_params(saving_rate=0.3)
            m.with_params({rate: 0.05}).run()
            fitted = m.with_params(fit.params)
        """
        return self.copy().set(mapping, **values)

    def invalidate(self) -> Model:
        """Forget the compiled form, so the next run compiles the model again.

        The builder methods do this themselves. Call it after changing an element in
        place, for example ``m.elements["births"].equation = "..."``.
        """
        self._compiled = None
        self._inferred = {}
        return self

    def copy(self, name: str | None = None) -> Model:
        """Independent copy of the model (optionally renamed)."""
        new = copy.copy(self)
        new._elements = {k: copy.deepcopy(v) for k, v in self._elements.items()}
        new._flat = dict(self._flat)
        new._functions = dict(self._functions)
        new._dims = dict(self._dims)
        new._dim_of = dict(self._dim_of)
        new._modules = dict(self._modules)
        new._macros = dict(self._macros)
        new.meta = copy.deepcopy(self.meta)
        new.invalidate()
        if name:
            new.name = name
        return new

    # ------------------------------------------------------------------
    # inspection
    # ------------------------------------------------------------------
    @property
    def elements(self) -> dict[str, Element]:
        """Every element by name, in the order they were defined."""
        return self._elements

    def __getitem__(self, key):
        """The variable called ``key``; a tuple of names gives a tuple of variables."""
        if isinstance(key, tuple):
            return tuple(self[k] for k in key)
        name = as_name(key)
        if name in self._modules:
            return Module.of(self, name)
        if name not in self._elements:
            options = difflib.get_close_matches(name, list(self._elements), n=3, cutoff=0.6)
            hint = msg("did_you_mean", options=", ".join(repr(o) for o in options))
            raise KeyError(msg("no_variable", name=name, hint=hint if options else ""))
        return self._handle(name)

    def __getattr__(self, name: str):
        # Variables are also attributes (``m.population``), as columns are in pandas.
        # Methods and settings win when a name is both.
        elements = self.__dict__.get("_elements")
        if not name.startswith("_") and name in self.__dict__.get("_modules", ()):
            return Module.of(self, name)
        if name.startswith("_") or elements is None or name not in elements:
            raise AttributeError(f"{type(self).__name__!r} object has no attribute {name!r}")
        return self._handle(name)

    def __dir__(self):
        return [*super().__dir__(), *(n for n in self._elements if n.isidentifier())]

    def __contains__(self, name) -> bool:
        try:
            return as_name(name) in self._elements
        except TypeError:
            return False

    def __iter__(self):
        return (self._handle(n) for n in list(self._elements))

    def __len__(self) -> int:
        return len(self._elements)

    @property
    def functions(self) -> dict:
        """Python functions (:class:`~moniac.vectorize`) the equations call, by name."""
        return dict(self._functions)

    def names(self, kind: str | None = None) -> list[str]:
        """Element names, optionally of one kind: ``"stock"``, ``"flow"``, ``"aux"``,
        ``"const"``, ``"lookup"`` or ``"data"``."""
        return [n for n, e in self._elements.items() if kind is None or e.kind == kind]

    @property
    def stocks(self) -> list[str]:
        """Names of the stocks."""
        return self.names("stock")

    @property
    def flows(self) -> list[str]:
        """Names of the flows."""
        return self.names("flow")

    @property
    def auxiliaries(self) -> list[str]:
        """Names of the auxiliary variables."""
        return self.names("aux")

    @property
    def constants(self) -> list[str]:
        """Names of the constants."""
        return self.names("const")

    @property
    def lookup_names(self) -> list[str]:
        """Names of the table functions."""
        return self.names("lookup")

    @property
    def params(self) -> dict[str, float]:
        """Current constant values (computed constants are evaluated).

        A constant with dimensions has one entry for each element, named as the columns
        of a run: ``mortality[0-14]``.
        """
        out: dict[str, float] = {}
        arrays = any(e.kind == "const" and (e.dims or e.cases) for e in self._elements.values())
        if arrays or self._dims:
            return self._params_by_element()
        for n, e in self._elements.items():
            if e.kind == "const" and e.value is not None:
                out[n] = e.value
        if any(e.kind == "const" and e.value is None for e in self._elements.values()):
            comp = self.compiled
            env = {**out}
            for name in comp.const_order:
                tree = comp.nodes[name].expr
                assert tree is not None  # a constant without a value has an equation
                code = comp.compile_expr(tree, "<moniac constant>")
                ns = self._constant_namespace(comp)
                # doubles, as in a run: 1 / c is an infinity for c = 0 (SEM-VAL-1)
                ns.update({"v_" + code_name(k): np.float64(v) for k, v in env.items()})
                with np.errstate(all="ignore"):  # IEEE arithmetic (SEM-VAL-1)
                    env[name] = float(eval(code, ns))  # noqa: S307 - code generated from a checked AST
                out[name] = env[name]
        return out

    def _constant_namespace(self, comp: CompiledModel) -> dict:
        ns = comp.namespace()
        ns.update({"_lk_" + code_name(k): table for k, table in comp.lookups.items()})
        reserved = (self.dt, self.start, self.stop, math.pi, math.inf, self.saveper or self.dt)
        for key, value in zip(("_DT", "_T0", "_T1", "_PI", "_INF", "_SAVEPER"), reserved):
            ns[key] = np.float64(value)
        return ns

    def constant_values(self, values: Mapping | None = None) -> dict:
        """The value of every constant, computed ones included, as the engine holds them:
        a number, or an array for a constant with dimensions.

        ``values`` replaces the values of constants given as numbers, as
        :func:`prepare_inputs` returns them.
        """
        comp = self.compiled
        if values is None:
            values = prepare_inputs(self, None, None, need_data=False)[0]
        env = dict(values)
        ns = self._constant_namespace(comp)
        # doubles, as in a run: 1 / c is an infinity for c = 0 (SEM-VAL-1)
        ns.update({"v_" + code_name(k): F._as_float(v) for k, v in env.items()})
        for name in comp.const_order:
            if name not in env:
                with compiling():
                    code = compile(comp.value_code(name), "<moniac constant>", "eval")
                with np.errstate(all="ignore"):
                    env[name] = eval(code, ns)  # noqa: S307 - generated from a checked AST
            ns["v_" + code_name(name)] = F._as_float(env[name])
        return env

    def element_values(self, name: str | Variable) -> pd.Series:
        """The values of the constant ``name`` that has dimensions: a pandas Series with
        one value for each element, indexed by the dimensions."""
        key = as_name(name)
        comp = self.compiled
        dims = comp.nodes[key].dims
        value = np.broadcast_to(self.constant_values()[key], comp.space.shape(dims))
        labels = [comp.space.labels[d] for d in dims]
        if len(dims) == 1:
            index = pd.Index(labels[0], name=dims[0])
        else:
            index = pd.MultiIndex.from_product(labels, names=list(dims))
        return pd.Series(np.array(value, dtype=float).reshape(-1), index=index, name=key)

    def _params_by_element(self) -> dict[str, float]:
        comp = self.compiled
        out: dict[str, float] = {}
        for n, value in self.constant_values().items():
            columns = comp.space.columns(n) if comp.space else [n]
            flat = np.broadcast_to(value, comp.space.shape(comp.nodes[n].dims)).reshape(-1)
            out.update(zip(columns, map(float, flat)))
        order = [c for n in self._elements if n in comp.nodes for c in comp.space.columns(n)]
        return {k: out[k] for k in order if k in out}

    @property
    def units(self) -> dict[str, str]:
        """Unit of every element that has one."""
        return {n: e.unit for n, e in self._elements.items() if e.unit}

    @property
    def title(self) -> str:
        """Title from the front matter in the current language, else the name."""
        return pick(self.meta.get("title")) or self.name

    @property
    def description(self) -> str | None:
        """Description from the front matter in the current language."""
        return pick(self.meta.get("description") or self.meta.get("summary"))

    def label(self, name: str, lang: str | None = None) -> str:
        """Display label for a variable in the current language."""
        lang = lang or get_lang()
        e = self._elements.get(name)
        if e is not None and e.label:
            got = pick(e.label, lang)
            if got:
                return got
        # the front matter is text that someone wrote: anything but a table of labels
        # for each language counts as no labels
        labels = self.meta.get("labels")
        table = labels.get(lang) if isinstance(labels, dict) else None
        got = table.get(name) if isinstance(table, dict) else None
        return name if got is None else str(got)

    @property
    def compiled(self) -> CompiledModel:
        """The compiled form the integrators run (built on first use)."""
        if self._compiled is None:
            try:
                self._compiled = CompiledModel(self)
            except RecursionError:  # a sum of hundreds of terms, or calls as deep
                raise EquationError(msg("model_deep")) from None
        return self._compiled

    def source(self) -> str:
        """The Python code generated for this model (for learning and debugging)."""
        comp = self.compiled
        comp.factory(frozenset())
        return comp.sources[frozenset()]

    def to_ir(self) -> ir.Model:
        """The model's IR (:mod:`moniac.ir`): the form the compiler checks and runs.

        Every equation becomes an expression tree; the result is immutable and compares
        by value, and ``.to_json()`` writes it as stable JSON. :func:`moniac.from_ir`
        turns it back into a model, and :func:`moniac.diff` compares two models through
        it. A data variable's series is stored as ``(time, value)`` points.
        """
        from .lowering import model_to_ir

        return model_to_ir(self)

    def explain(self, stage: str = "plan") -> Explanation:
        """What the compiler makes of the model, as text (and a table in notebooks).

        The default ``stage="plan"`` shows the stocks with their rates of change, the
        hidden stocks and auxiliaries that each stateful function (``SMOOTH``,
        ``DELAY3`` ...) adds, the order in which initial values and the equations of
        every time step are computed, the unit of every variable (inferred units in
        parentheses) and the integration method. ``stage="ir"`` lists the IR as written
        and ``stage="expanded"`` the IR after the stateful functions were expanded, which
        the code generator reads. :meth:`source` shows the generated code.
        """
        with not_too_deep(EquationError, "model_deep"):
            return explain(self, stage)

    def variables(self) -> pd.DataFrame:
        """Table of all elements: kind, equation, unit and description."""
        rows = []
        for e in self._elements.values():
            eq = e.describe()
            if e.kind == "flow":
                arrow = f"{e.source or '☁'} → {e.target or '☁'}"
                eq = f"[{arrow}] {eq}"
            rows.append(
                {
                    "name": e.name,
                    "kind": e.kind,
                    "equation": eq,
                    "unit": e.unit or "",
                    "doc": pick(e.doc) or "",
                }
            )
        return pd.DataFrame(rows, columns=["name", "kind", "equation", "unit", "doc"]).set_index(
            "name"
        )

    def summary(self) -> str:
        """One line with the number of stocks, flows, auxiliaries and constants."""
        return msg(
            "model_summary",
            stocks=len(self.stocks),
            flows=len(self.flows),
            aux=len(self.auxiliaries),
            consts=len(self.constants),
        )

    def __repr__(self) -> str:
        return f"<Model {self.name!r}: {self.summary()}>"

    def _repr_html_(self) -> str:
        table = self.variables()
        table["kind"] = [label(k) for k in table["kind"]]
        table = table.rename(columns={c: label(c) for c in ("kind", "equation", "unit", "doc")})
        desc = self.description
        settings = f"{self.start:g} → {self.stop:g}, dt={self.dt:g}, {self.method}" + (
            f", {self.time_unit}" if self.time_unit else ""
        )
        parts = [
            f"<div><p><b>{html.escape(self.title)}</b> — {html.escape(self.summary())}<br>",
            f"<small>{html.escape(settings)}</small></p>",
        ]
        if desc:
            parts.append(f"<p>{html.escape(desc)}</p>")
        parts.append(table.to_html(escape=True))
        parts.append("</div>")
        return "".join(parts)

    # ------------------------------------------------------------------
    # text formats (from_text, from_file, to_text and to_markdown are in _facade)
    # ------------------------------------------------------------------
    def save(self, path: str | PathLike[str]) -> None:
        """Save as a Markdown model file (``.md``), or as the model's IR in JSON (``.json``).

        :func:`moniac.load` and :func:`moniac.read_json` read the JSON back. A model
        whose equations call Python functions (:class:`~moniac.vectorize`) cannot be
        saved, because a model file holds no Python code.
        """
        if self._functions:
            raise ModelError(msg("function_save", names=", ".join(sorted(self._functions))))
        p = Path(path)
        with not_too_deep(ModelError):
            if p.suffix.lower() == ".json":
                from .lowering import check_depth

                model_ir = self.to_ir()
                check_depth(model_ir)  # a file that would not read back is not written
                text = model_ir.to_json()
            else:
                text = self.to_markdown()
        p.write_text(text, encoding="utf-8")

    # ------------------------------------------------------------------
    # running
    # ------------------------------------------------------------------
    def run(
        self,
        params: Mapping | None = None,
        *,
        start: Number | None = None,
        stop: Number | None = None,
        dt: Number | None = None,
        saveper: Number | None = None,
        method: str | None = None,
        rng: int | np.random.Generator | None = 0,
        data: TableLike | Mapping | None = None,
        include_constants: bool = False,
        replicates: int | None = None,
        seed: int | None | Unset = UNSET,
        **overrides,
    ) -> pd.DataFrame | Ensemble:
        """Simulate the model.

        ``m.run(saving_rate=0.3)`` runs with one constant changed, so a ``for`` loop
        over values is a sweep; an array value (``saving_rate=np.linspace(0.1, 0.4, 7)``)
        runs all of them at once and returns an :class:`Ensemble`. With
        ``mn.options.dataframe = "polars"`` a single run is a polars DataFrame.

        Parameters
        ----------
        params:
            Overrides for constants, lookups and data variables, keyed by name or by
            variable. A number replaces a constant; a list or array runs an
            *ensemble* (one run per value, all in one vectorised pass); a
            :class:`pandas.Series` or a function of time makes the constant
            time-varying.
        start, stop, dt, saveper, method:
            Override the model's time settings. ``method`` is a fixed-step method,
            ``"euler"`` (the default), ``"rk2"`` or ``"rk4"``, which advances the
            stocks by ``dt``; or an adaptive SciPy solver, ``"rk45"``, ``"rk23"``,
            ``"dop853"``, ``"radau"``, ``"bdf"`` or ``"lsoda"``, which chooses its own
            steps, so that ``dt`` only sets how often the results are saved (when
            ``saveper`` is not given). An adaptive solver refuses a model with random
            functions, ``DELAY_FIXED``, ``DELAY_CONVEYOR``, ``QUEUE_FIFO``,
            ``SAMPLE_IF_TRUE`` or ``TIME_STEP``.
        rng:
            Random numbers for random functions: an int (runs with the same int are
            identical), a :class:`numpy.random.Generator` (the run draws one integer
            from it) or None (fresh numbers every run). The int is in
            ``df.attrs["rng"]``.
        data:
            A DataFrame (pandas, polars or pyarrow) or dict of Series for ``data``
            variables.
        include_constants:
            Add a column for every constant to a single run's table (the
            values are also in ``df.attrs["params"]``).
        replicates:
            Run this many copies at once (useful with random functions, which
            then draw independently for every copy). Returns an Ensemble.
        seed:
            Deprecated: use ``rng``. Warns, and works as ``rng`` until 1.0.
        **overrides:
            Constants by name, the same as ``params`` (``m.run(saving_rate=0.3)``).
            A constant whose name is one of the options above goes in ``params``.

        Returns
        -------
        pandas.DataFrame for a single run, :class:`Ensemble` when any parameter
        is an array.
        """
        t0, t1, step, save = resolve_time(self, start, stop, dt, saveper)
        method = (method or self.method or "euler").lower()
        if method not in METHODS:
            raise SimulationError(f"unknown method '{shown_text(method)}'; use one of {METHODS}")
        if overrides:
            params = {**{as_name(k): v for k, v in (params or {}).items()}, **overrides}
        values, dynamic, lookups, size, varied = prepare_inputs(self, params, data)
        if replicates is not None:
            if size is not None and size != int(replicates):
                raise ModelError(
                    msg(
                        "ensemble_size",
                        sizes={"replicates": replicates, **{k: len(v) for k, v in varied.items()}},
                    )
                )
            size = int(replicates)
        base_seed = resolve_rng(rng, seed)
        comp = self.compiled

        def simulate(orders: dict[str, int], into: Into | None = None):
            form = comp.with_orders(orders)
            ctx = F.RunContext(t0, t1, step, seed=base_seed, size=size)
            ctx.saveper = save
            init, ev = form.factory(frozenset(dynamic))(values, lookups, dynamic, ctx)
            shape = (len(form.state_names), len(form.columns), method)
            if method not in ADAPTIVE:
                return integrate(init, ev, ctx, *shape, into=into)
            blockers = form.step_features()
            if blockers:
                raise SimulationError(
                    f"method {method!r} cannot run a model with {', '.join(blockers)}; use euler, rk2 or rk4"
                )
            ctx.half_dt = 1e-9 * max(1.0, abs(t1 - t0))
            return integrate_adaptive(init, ev, ctx, *shape, into=into)

        # one pass for a run. The members of an ensemble that give an order several
        # values differ in structure: a pass for each order computes all of them, so that
        # random functions draw as in one pass, and keeps those that have the order
        first, *others = comp.run_orders(values, dynamic, size)
        times, out = simulate(first[0])
        for orders, members in others:
            simulate(orders, (out, cast(np.ndarray, members)))
        meta = {**result_meta(self, comp), "method": method, "dt": step, "rng": base_seed}
        self._warn_nonfinite(times, out, comp.columns)
        if size is None:
            df = pd.DataFrame(out, index=pd.Index(times, name="time"), columns=list(comp.columns))
            flat = flat_values(comp, values)
            if include_constants:
                for n, v in flat.items():
                    df[n] = v
            df.attrs.update(meta)
            df.attrs["params"] = flat
            return output(df)
        params_frame = pd.DataFrame(varied) if varied else pd.DataFrame(index=pd.RangeIndex(size))
        return Ensemble(times, comp.columns, out, params_frame, meta)

    @staticmethod
    def _warn_nonfinite(times, out, names) -> None:
        bad = ~np.isfinite(out)
        if not bad.any():
            return
        idx = np.argwhere(bad)[0]
        warnings.warn(
            msg("nonfinite", name=names[idx[1]], time=f"{times[idx[0]]:g}"),
            SimulationWarning,
            stacklevel=3,
        )

    # ------------------------------------------------------------------
    # analysis shortcuts (loops, links, diagram, studio, equilibrium, sweep,
    # monte_carlo, explore, simulator and experiment are in _facade)
    # ------------------------------------------------------------------
    def check(self, units: bool = True) -> list[Issue]:
        """Structural and unit checks; returns a list of issues (empty is good)."""
        from .units import check_model

        _ = self.compiled  # structural errors raise here
        with not_too_deep(EquationError, "model_deep"):
            return check_model(self) if units else []

    @property
    def experiments(self) -> list[dict]:
        """Thought experiments shipped with the model (from its front matter).

        Raises a :class:`~moniac.ParseError` that names the experiment and the key when
        ``meta["experiments"]`` holds something else, as a program may have put there.
        """
        from .frontmatter import read_experiments

        return read_experiments(self)


def resolve_time(
    model: Model,
    start: Number | None,
    stop: Number | None,
    dt: Number | None,
    saveper: Number | None,
) -> tuple[float, float, float, float]:
    """``(start, stop, dt, saveper)`` of a run: the overrides, else the model's settings."""
    t0 = model.start if start is None else float(start)
    t1 = model.stop if stop is None else float(stop)
    step = model.dt if dt is None else float(dt)
    if not (step > 0 and t1 > t0 and math.isfinite(t0) and math.isfinite(t1)):
        raise SimulationError(msg("bad_time", start=t0, stop=t1, dt=step))
    save = (
        saveper if saveper is not None else (model.saveper if model.saveper is not None else step)
    )
    save = max(float(save), step)
    # each setting is a number that a run can count steps with (SEM-TIME-7)
    if not math.isfinite(step) or not math.isfinite((t1 - t0) / step):
        raise SimulationError(msg("bad_setting", setting="dt", value=step))
    if not math.isfinite(save):
        raise SimulationError(msg("bad_setting", setting="saveper", value=save))
    return t0, t1, step, save


def result_meta(model: Model, comp: CompiledModel) -> dict:
    """What a result table says about its columns in ``attrs``: the model, the time
    unit, and the unit, kind and label of every column.

    For a model with dimensions, ``dims`` holds the elements of every dimension and
    ``var_dims`` the dimensions of every variable that has any; a variable's unit,
    kind and label are listed under its own name and under each of its columns
    (``population[seoul,0-14]``).
    """
    units = model.units
    kinds = {n: model.elements[n].kind for n in comp.record_names}
    # constants too, so a chart of runs that vary a constant can name it
    labels = {n: model.label(n) for n in (*comp.record_names, *model.elements)}
    meta: dict = {"model": model.name, "time_unit": model.time_unit}
    families = comp.families()
    if families:
        for name in families:
            columns = comp.space.columns(name)
            tails = [c[len(name) :] for c in columns]
            kinds.update(dict.fromkeys(columns, kinds[name]))
            labels.update({c: labels[name] + t for c, t in zip(columns, tails)})
            if name in units:
                units.update(dict.fromkeys(columns, units[name]))
        meta["dims"] = {d: list(x) for d, x in comp.space.labels.items()}
        meta["var_dims"] = {n: list(d) for n, d in families.items()}
    meta.update({"units": units, "kinds": kinds, "labels": labels})
    return meta


def flat_values(comp: CompiledModel, values: Mapping) -> dict[str, float]:
    """The constants of a single run by name, a constant with dimensions as one entry for
    each element (``mortality[0-14]``)."""
    out: dict[str, float] = {}
    for name, v in values.items():
        if np.ndim(v) == 0:
            out[name] = float(v)
        elif comp.space and np.ndim(v) == len(comp.nodes[name].dims):
            out.update(zip(comp.space.columns(name), map(float, np.reshape(v, -1))))
    return out


#: ``mortality[0-14]``, or ``plant.mortality[0-14]`` in a module (SEM-MOD-1)
_ELEMENT_KEY = re.compile(r"\s*([^\W\d]\w*(?:\.[^\W\d]\w*)*)\s*\[(.*)\]\s*")


class _Inputs:
    """The constants of a run while :func:`prepare_inputs` reads the overrides."""

    def __init__(self, model: Model, comp: CompiledModel, given: bool = True):
        self.model, self.comp = model, comp
        self.named: dict[str, Dim] | None = None  # the dimensions of the model, once asked
        self.values: dict[str, Any] = {}
        self.sizes: dict[str, int] = {}
        self.varied: dict[str, np.ndarray] = {}
        if given:
            self.fill()

    def fill(self) -> None:
        """The value of every constant that the model gives one, where none is held yet.
        Without ``given`` they are read when a change needs them: the changes of a thought
        experiment name a few constants of a model that may have thousands."""
        comp = self.comp
        for n, e in self.model.elements.items():
            if e.kind == "const" and e.value is not None and n not in self.values:
                dims = self.dims(n)
                if dims:
                    full = np.broadcast_to(e.value, comp.space.shape(dims))
                    self.values[n] = np.array(full, dtype=float)
                else:
                    self.values[n] = np.float64(e.value)

    def dims(self, name: str) -> tuple[str, ...]:
        return self.comp.nodes[name].dims if self.comp.space and name in self.comp.nodes else ()

    def space(self, dims: tuple[str, ...]) -> list[Dim]:
        """The dimensions of the model with the names ``dims``. The model is asked once:
        it gives a copy each time, and a run may set thousands of elements by name."""
        if self.named is None:
            self.named = self.model.dims
        return [self.named[d] for d in dims]

    def dims_of_key(self, raw) -> tuple[str, ...]:
        """The dimensions of the constant that a key of ``params`` names (none if it
        names no constant)."""
        try:
            return self.dims(normalize_name(as_name(raw)))
        except (ModelError, TypeError):
            return ()

    def element_key(self, raw: str) -> tuple[str, tuple] | None:
        """``("mortality", index)`` for the key ``"mortality[0-14]"`` of a constant with
        dimensions, else None."""
        m = _ELEMENT_KEY.fullmatch(raw)
        if not m or not self.comp.space:
            return None
        try:
            name = normalize_name(m.group(1))
        except ModelError:
            return None
        e = self.model.elements.get(name)
        dims = self.dims(name)
        if e is None or e.kind != "const" or not dims:
            return None
        labels = tuple(x.strip().strip("\"'") for x in m.group(2).split(","))
        space = self.space(dims)
        subs = key_subs(labels, space, name)
        return name, tuple(slice(None) if s == d.name else d.index(s) for s, d in zip(subs, space))

    def base(self, name: str) -> np.ndarray:
        """The values of a constant with dimensions, to change one part of."""
        if name not in self.values:
            got = self.model.elements[name].value
            if got is None:  # a computed constant: its value so far
                self.fill()
                got = self.model.constant_values(
                    {k: v for k, v in self.values.items() if np.ndim(v) == len(self.dims(k))}
                )[name]
            shape = self.comp.space.shape(self.dims(name))
            self.values[name] = np.array(np.broadcast_to(got, shape), dtype=float)
        return self.values[name]

    def set_part(self, key: str, name: str, index: tuple, val) -> None:
        """Give the elements at ``index`` of ``name`` a number, or a value for each run."""
        base = self.base(name)
        rank = len(self.dims(name))
        if isinstance(val, (list, tuple, np.ndarray)) and np.ndim(val) == 1:
            arr = np.asarray(val, dtype=float)
            if base.ndim == rank:
                base = np.array(np.broadcast_to(base, (len(arr), *base.shape)))
            self.sizes[key] = len(arr)
            self.varied[key] = arr
            part = base[(slice(None), *index)]
            part[...] = arr.reshape(-1, *([1] * (part.ndim - 1)))
        elif np.ndim(val) == 0 and not callable(val):
            base[(Ellipsis, *index)] = float(cast(Any, val))
        else:
            raise ModelError(msg("dim_override", name=key))
        self.values[name] = base

    def set_all(self, name: str, val) -> None:
        """Give a constant with dimensions a value for every element, or for some."""
        dims = self.dims(name)
        space = self.space(dims)
        if callable(val) and not isinstance(val, np.ndarray):
            raise ModelError(msg("dim_override", name=name))
        if isinstance(val, np.ndarray) and val.ndim == len(dims) + 1:
            arr = np.asarray(val, dtype=float)
            if arr.shape[1:] != self.comp.space.shape(dims):
                as_values(arr[0], space, name)  # raises with the shapes
            self.sizes[name] = len(arr)
            self.values[name] = arr
            flat = arr.reshape(len(arr), -1)
            self.varied.update(zip(self.comp.space.columns(name), flat.T))
            return
        partial = isinstance(val, (Mapping, pd.Series, pd.DataFrame))
        got = as_values(val, space, name, base=self.base(name) if partial else None)
        shape = self.comp.space.shape(dims)
        self.values[name] = np.array(np.broadcast_to(got, shape), dtype=float)


class ConstantChanges:
    """The constants with dimensions of a model while keys change them one after the
    other, as :func:`prepare_inputs` does with the ``params`` of a run.

    ``values`` are the constants as they stand, those of a simulator. Without them the
    changes start from the values of the model, and of its constants only those that a
    change needs are read. Either way the model is read once for all the keys: thousands
    of them take time that grows with their number.
    """

    def __init__(self, model: Model, values: Mapping[str, Any] | None = None):
        self.model = model
        comp = model.compiled
        self.inputs = _Inputs(model, comp, given=values is not None) if comp.space else None
        if self.inputs is not None and values is not None:
            self.inputs.values.update(
                {k: np.array(v) if np.ndim(v) else v for k, v in values.items()}
            )

    def change(self, key: str, value: Any) -> tuple[str, np.ndarray] | None:
        """Give ``value`` to the constant with dimensions that ``key`` names, whole or one
        element of it: its name and its values after the change, or None when ``key``
        names no constant with dimensions. What ``value`` leaves out keeps its value, and
        a constant that is an equation of others starts from its value at this moment."""
        inputs = self.inputs
        if inputs is None:
            return None
        part = inputs.element_key(key)
        if part is not None:
            name = part[0]
            inputs.set_part(key, name, part[1], value)
        else:
            e = self.model.elements.get(key)
            if e is None or e.kind != "const" or not inputs.dims(key):
                return None
            name = key
            inputs.set_all(name, value)
        if inputs.sizes:
            raise SimulationError(msg("simulator_one_run"))
        return name, inputs.values[name]

    def number(self, name: str, value: float) -> None:
        """A constant without dimensions got the number ``value``: a constant that is an
        equation and that a later key changes is made of it."""
        if self.inputs is not None:
            self.inputs.values[name] = np.float64(value)


def changed_constants(
    model: Model, changes: Mapping[str, Any]
) -> tuple[dict[str, np.ndarray], dict[str, Any]]:
    """The constants with dimensions that the keys of ``changes`` name, whole or by
    element, with their values after all the changes in the order given, and the changes
    that name none of them, as they are.

    The values are those of a run with ``changes`` as its ``params``
    (:func:`prepare_inputs`): a constant that is an equation of others starts from its
    value at the changes before it.
    """
    made = ConstantChanges(model)
    arrays: dict[str, np.ndarray] = {}
    rest: dict[str, Any] = {}
    for key, value in changes.items():
        changed = made.change(key, value)
        if changed is not None:
            arrays[changed[0]] = changed[1]
            continue
        rest[key] = value
        e = model.elements.get(key)
        if e is not None and e.kind == "const" and np.ndim(value) == 0 and not callable(value):
            made.number(key, value)
    return arrays, rest


def prepare_inputs(
    model: Model,
    params: Mapping | None,
    data: TableLike | Mapping | None,
    need_data: bool = True,
) -> tuple[dict, dict, dict, int | None, dict]:
    """What the generated code needs for one run.

    Returns ``(values, dynamic, lookups, size, varied)``: constant values by name,
    time-varying inputs as functions of time, lookup tables, the ensemble size (None
    for a single run) and the constants given as arrays. A constant with dimensions
    takes a number, or values by element as a dictionary, a pandas Series or an array
    (see :func:`moniac.core.dims.as_values`; elements left out keep their value); the
    key ``"mortality[0-14]"`` changes one element, and takes an array to vary it over
    the runs of an ensemble. ``need_data=False`` leaves data variables without a
    series out instead of raising.
    """
    comp = model.compiled
    inputs = _Inputs(model, comp) if comp.space else None
    if inputs is not None:
        values, sizes, varied = inputs.values, inputs.sizes, inputs.varied
    else:  # no dimensions: every constant is a number
        values: dict[str, Any] = {
            n: np.float64(e.value)
            for n, e in model.elements.items()
            if e.kind == "const" and e.value is not None
        }
        sizes, varied = {}, {}
    dynamic: dict[str, Callable] = {}
    lookups = dict(comp.lookups)
    for raw_name, val in (params or {}).items():
        if inputs is None:
            val = to_pandas(val)
        else:
            part = inputs.element_key(as_name(raw_name))
            if part is not None:
                inputs.set_part(as_name(raw_name), part[0], part[1], val)
                continue
            if not inputs.dims_of_key(raw_name):
                val = to_pandas(val)
        name = normalize_name(as_name(raw_name))
        e = model.elements.get(name)
        if e is None or e.kind not in ("const", "lookup", "data"):
            hint = did_you_mean(
                name,
                model.names("const") + model.lookup_names + model.names("data") + [*RUN_OPTIONS],
            )
            raise ModelError(msg("unknown_param", name=name, hint=hint))
        if e.kind == "lookup":
            lookups[name] = (
                val if isinstance(val, F.LookupTable) else F.LookupTable(val, e.extrapolate)
            )
        elif e.kind == "data":
            dynamic[name] = time_function(val, name)
        elif inputs is not None and inputs.dims(name):
            inputs.set_all(name, val)
        elif isinstance(val, pd.Series) or (callable(val) and not isinstance(val, np.ndarray)):
            dynamic[name] = time_function(val, name)
        elif isinstance(val, (list, tuple, np.ndarray)):
            arr = np.asarray(val, dtype=float).ravel()
            sizes[name] = len(arr)
            values[name] = arr
            varied[name] = arr
        else:
            values[name] = np.float64(val)
    frame = None
    if data is not None:
        table = to_pandas(data)
        frame = table if isinstance(table, Mapping) else {c: table[c] for c in table.columns}
    for n, e in model.elements.items():
        if e.kind != "data" or n in dynamic:
            continue
        if frame is not None and n in frame:
            dynamic[n] = time_function(frame[n], n)
        elif e.series is not None:
            dynamic[n] = time_function(e.series, n)
        elif need_data:
            raise SimulationError(msg("missing_data", name=n))
    size = None
    if sizes:
        distinct = set(sizes.values())
        if len(distinct) != 1:
            raise ModelError(msg("ensemble_size", sizes=sizes))
        size = distinct.pop()
    if size is not None and inputs is not None:
        for n, v in values.items():  # every run gets the values that were not varied
            rank = len(inputs.dims(n))
            if rank and np.ndim(v) == rank + 1 and len(cast(Any, v)) != size:
                raise ModelError(msg("ensemble_size", sizes=sizes))
    return values, dynamic, lookups, size, varied
