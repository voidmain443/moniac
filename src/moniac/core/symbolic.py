"""Model variables as Python objects, so equations are written in Python.

:meth:`Model.stock <moniac.Model.stock>`, :meth:`~moniac.Model.flow`,
:meth:`~moniac.Model.aux`, :meth:`~moniac.Model.const` and :meth:`~moniac.Model.data`
return a :class:`Variable`. Python operators on variables build an :class:`Expr`
instead of computing a number, the way ``pl.col("a") * 2`` builds a polars
expression::

    m = mn.Model("bathtub", stop=60)
    water = m.stock("water", 50)
    drain_time = m.const("drain_time", 10)
    m.flow("drain", water / drain_time, source=water)

The model keeps every expression as equation text (``water / drain_time``), so a
model built in Python runs, draws and saves exactly like one read from a file.

NumPy functions work on variables too (``np.exp(k)``, ``np.where(c, a, b)``), and
the functions here (:func:`where`, :func:`smooth`, :func:`step` ...) give every
system dynamics built-in a Python name. Called with plain numbers or arrays, the
math functions compute the result at once, as NumPy does.
"""

from __future__ import annotations

import ast
import functools
import inspect
import keyword
import math
import numbers
from collections.abc import Callable, Iterable, Mapping
from typing import Any, TypeVar, cast, overload

import numpy as np

from ..i18n import msg
from ..ir.nodes import label_text, unparse
from . import exprdims
from . import functions as F
from .dims import shown_names

_NOFUNCS: dict = {}


# --------------------------------------------------------------------------
# turning Python values into equation nodes
# --------------------------------------------------------------------------


def _number(value: float | int) -> ast.expr:
    """A literal node; negative numbers get an explicit minus so ``(-2) ** 2`` prints right.

    Infinity is the name ``INF`` (LANG-LEX-7).
    """
    if value < 0 or (value == 0 and math.copysign(1.0, value) < 0):
        return ast.UnaryOp(op=ast.USub(), operand=_number(-value))
    if isinstance(value, float) and math.isinf(value):
        return ast.Name(id="INF", ctx=ast.Load())
    return ast.Constant(value)


def _merge(a: dict, b: dict) -> dict:
    if not b:
        return a
    if not a:
        return b
    return {**a, **b}


def _node(value) -> tuple[ast.expr, dict]:
    """Equation node and Python functions for one operand."""
    if isinstance(value, Expr):
        return value._node, value._funcs
    if isinstance(value, Lookup):
        raise TypeError(msg("lookup_value", name=value.name))
    if isinstance(value, (bool, np.bool_)):
        return ast.Constant(int(value)), _NOFUNCS
    if isinstance(value, numbers.Integral):
        return _number(int(value)), _NOFUNCS
    if isinstance(value, numbers.Real):
        v = float(value)
        if math.isnan(v):
            raise ValueError(msg("expr_nan"))
        return _number(v), _NOFUNCS
    if isinstance(value, np.ndarray) and value.ndim == 0:
        return _node(value.item())
    if isinstance(value, (np.ndarray, list, tuple)):
        raise TypeError(msg("expr_array"))
    if isinstance(value, str):
        raise TypeError(msg("expr_string", text=value))
    raise TypeError(msg("expr_operand", what=type(value).__name__))


def _symbolic(*values) -> bool:
    return any(isinstance(v, Expr) for v in values)


def _broadcast(values) -> bool:
    """True when an operand is an array, so an operation makes one expression per element."""
    return any(isinstance(v, np.ndarray) and v.ndim > 0 for v in values)


def _model(*values):
    """The model of the first operand that belongs to one (None when none does)."""
    for v in values:
        if isinstance(v, Expr) and v._model is not None:
            return v._model
    return None


def _call(fname: str, *args) -> Expr:
    nodes, funcs = [], _NOFUNCS
    for a in args:
        node, f = _node(a)
        nodes.append(node)
        funcs = _merge(funcs, f)
    call = ast.Call(func=ast.Name(id=fname, ctx=ast.Load()), args=nodes, keywords=[])
    return Expr(call, funcs, _model(*args))


def _binop(a, b, op: ast.operator) -> Expr:
    na, fa = _node(a)
    nb, fb = _node(b)
    return Expr(ast.BinOp(left=na, op=op, right=nb), _merge(fa, fb), _model(a, b))


def _compare(a, b, op: ast.cmpop) -> Condition:
    na, fa = _node(a)
    nb, fb = _node(b)
    node = ast.Compare(left=na, ops=[op], comparators=[nb])
    return Condition(node, _merge(fa, fb), model=_model(a, b))


def _object_scalar(value) -> np.ndarray:
    out = np.empty((), dtype=object)
    out[()] = value
    return out


def _elementwise(fn: Callable, args) -> np.ndarray:
    """Apply an expression builder to every element of array operands (NumPy broadcasting)."""
    arrays = [a if isinstance(a, np.ndarray) else _object_scalar(a) for a in args]
    return np.frompyfunc(fn, len(args), 1)(*arrays)


# --------------------------------------------------------------------------
# expressions
# --------------------------------------------------------------------------


class Expr:
    """An equation built from model variables with Python operators.

    ``+ - * / // % **``, unary minus and ``abs()`` give arithmetic; ``< <= > >= == !=``
    give conditions; ``&``, ``|`` and ``~`` combine conditions (``and``, ``or`` and
    ``not`` cannot be overloaded in Python). NumPy functions such as ``np.exp`` and
    ``np.where`` also accept expressions. ``str(expr)`` is the equation text.

    An expression has no value until the model runs, so ``if expr:``, ``float(expr)``
    and Python's ``min``/``max`` raise an error that names the function to use instead.

    An expression of variables with named dimensions has dimensions too (:attr:`dims`).
    :meth:`sel` and :meth:`isel` select an element, and :meth:`sum`, :meth:`mean`,
    :meth:`min`, :meth:`max` and :meth:`prod` remove dimensions.
    """

    def __init__(self, node: ast.expr, funcs: dict | None = None, model: Any = None):
        self._node = node
        self._funcs = funcs or _NOFUNCS
        self._model = model

    # text ------------------------------------------------------------------
    def __str__(self) -> str:
        return unparse(self._node)

    def __repr__(self) -> str:
        return f"Expr({self})"

    def __format__(self, spec: str) -> str:
        return format(str(self), spec)

    # arithmetic ------------------------------------------------------------
    def __add__(self, other):
        return _binop(self, other, ast.Add())

    def __radd__(self, other):
        if isinstance(other, numbers.Number) and not isinstance(other, bool) and other == 0:
            return self  # sum() starts from 0
        return _binop(other, self, ast.Add())

    def __sub__(self, other):
        return _binop(self, other, ast.Sub())

    def __rsub__(self, other):
        return _binop(other, self, ast.Sub())

    def __mul__(self, other):
        return _binop(self, other, ast.Mult())

    def __rmul__(self, other):
        return _binop(other, self, ast.Mult())

    def __truediv__(self, other):
        return _binop(self, other, ast.Div())

    def __rtruediv__(self, other):
        return _binop(other, self, ast.Div())

    def __floordiv__(self, other):
        return _binop(self, other, ast.FloorDiv())

    def __rfloordiv__(self, other):
        return _binop(other, self, ast.FloorDiv())

    def __mod__(self, other):
        return _binop(self, other, ast.Mod())

    def __rmod__(self, other):
        return _binop(other, self, ast.Mod())

    def __pow__(self, other):
        return _binop(self, other, ast.Pow())

    def __rpow__(self, other):
        return _binop(other, self, ast.Pow())

    def __neg__(self):
        return Expr(ast.UnaryOp(op=ast.USub(), operand=self._node), self._funcs, self._model)

    def __pos__(self):
        return self

    def __abs__(self):
        return _call("ABS", self)

    def __round__(self, ndigits=None):
        if ndigits not in (None, 0):
            raise TypeError(msg("expr_round"))
        return _call("ROUND", self)

    def __trunc__(self):
        return _call("INTEGER", self)

    # conditions ------------------------------------------------------------
    def __lt__(self, other):
        return _compare(self, other, ast.Lt())

    def __le__(self, other):
        return _compare(self, other, ast.LtE())

    def __gt__(self, other):
        return _compare(self, other, ast.Gt())

    def __ge__(self, other):
        return _compare(self, other, ast.GtE())

    def __eq__(self, other):
        if isinstance(other, str):
            return NotImplemented
        return _compare(self, other, ast.Eq())

    def __ne__(self, other):
        if isinstance(other, str):
            return NotImplemented
        return _compare(self, other, ast.NotEq())

    __hash__ = object.__hash__

    def __and__(self, other):
        return _call("AND", self, other)

    def __rand__(self, other):
        return _call("AND", other, self)

    def __or__(self, other):
        return _call("OR", self, other)

    def __ror__(self, other):
        return _call("OR", other, self)

    def __invert__(self):
        return _call("NOT", self)

    # no value while building -----------------------------------------------
    def __bool__(self):
        raise TypeError(msg("expr_bool", expr=str(self)))

    def __float__(self):
        raise TypeError(msg("expr_number", expr=str(self)))

    def __int__(self):
        raise TypeError(msg("expr_number", expr=str(self)))

    # NumPy -----------------------------------------------------------------
    def __array_ufunc__(self, ufunc, method, *inputs, **kwargs):
        rule = _UFUNCS.get(ufunc)
        if method != "__call__" or rule is None or kwargs.get("out") is not None:
            name = ufunc.__name__ if method == "__call__" else f"{ufunc.__name__}.{method}"
            raise TypeError(msg("expr_numpy", name=name))
        if _broadcast(inputs):
            return _elementwise(rule, inputs)
        return rule(*inputs)

    def __array_function__(self, func, types, args, kwargs):
        impl = _ARRAY_FUNCTIONS.get(func)
        if impl is None:
            raise TypeError(msg("expr_numpy", name=getattr(func, "__name__", str(func))))
        return impl(*args, **kwargs)

    # named dimensions ------------------------------------------------------
    @property
    def dims(self) -> tuple[str, ...]:
        """The names of the dimensions of this expression (empty for a single value).

        ``population.dims`` is ``("region", "age")``; ``population.sum("age").dims`` is
        ``("region",)``.
        """
        return exprdims.dims_of(self._model, self._node)

    def _with(self, node: ast.expr) -> Expr:
        return Expr(node, self._funcs, self._model)

    def sel(self, elements: Mapping | None = None, **more) -> Expr:
        """One element of a dimension, by name: ``population.sel(region="seoul")``.

        The result no longer has that dimension. Several dimensions may be given at
        once, as keywords or as a dictionary ``{dimension: element}``. The equation
        text is ``population[seoul]``.
        """
        picks: dict[str, str] = {}
        for d, label in {**(elements or {}), **more}.items():
            if isinstance(label, (list, tuple, set, slice, np.ndarray)):
                raise TypeError(msg("expr_sel_many", value=label))
            picks[exprdims.dim_name(d)] = label_text(label)
        return self._with(exprdims.select(self._model, self._node, picks))

    def isel(self, elements: Mapping | None = None, **more) -> Expr:
        """One element of a dimension, by position: ``population.isel(age=0)``.

        As :meth:`sel`, with the position of the element in its dimension, from 0;
        a negative number counts from the end.
        """
        picks: dict[str, str] = {}
        registry = self._model.dims if self._model is not None else {}
        for d, position in {**(elements or {}), **more}.items():
            name = exprdims.dim_name(d)
            if not isinstance(position, numbers.Integral) or isinstance(position, bool):
                raise TypeError(msg("expr_sel_many", value=position))
            if name not in registry:
                picks[name] = str(position)  # sel() reports the unknown dimension
                continue
            labels = registry[name].elements
            if not -len(labels) <= int(position) < len(labels):
                raise IndexError(
                    msg("dim_no_label", label=position, dim=name, elements=shown_names(labels))
                )
            picks[name] = labels[int(position)]
        return self._with(exprdims.select(self._model, self._node, picks))

    def _reduce(self, func: str, dim) -> Expr:
        return self._with(exprdims.reduce(self._model, self._node, func, dim))

    def sum(self, dim=None) -> Expr:
        """The sum over ``dim``: a dimension, its name, or several of them.

        Without ``dim`` the sum is over every dimension of the expression.
        ``population.sum("age")`` is the equation ``SUM(population[age!])``.
        """
        return self._reduce("SUM", dim)

    def prod(self, dim=None) -> Expr:
        """The product over ``dim`` (every dimension when left out): ``PROD(x[age!])``."""
        return self._reduce("PROD", dim)

    def min(self, dim=None) -> Expr:
        """The smallest value over ``dim`` (every dimension when left out): ``VMIN(x[age!])``."""
        return self._reduce("VMIN", dim)

    def max(self, dim=None) -> Expr:
        """The largest value over ``dim`` (every dimension when left out): ``VMAX(x[age!])``."""
        return self._reduce("VMAX", dim)

    def mean(self, dim=None) -> Expr:
        """The mean over ``dim`` (every dimension when left out).

        ``population.mean("age")`` is ``SUM(population[age!]) / ELMCOUNT(age)``.
        """
        if dim is None:
            names = list(self.dims)
        elif isinstance(dim, str) or not isinstance(dim, Iterable):
            names = [exprdims.dim_name(dim)]
        else:
            names = [exprdims.dim_name(d) for d in dim]
        total = self._reduce("SUM", names or None)
        return self._with(ast.BinOp(left=total._node, op=ast.Div(), right=exprdims.count(names)))

    # functions as methods, so they chain: price.smooth(2).trend(5) ----------
    # Each builds the same equation as the function of the same name, with this
    # expression as its first argument and the other arguments under the same names.
    def smooth(self, time, *, order=1, initial=None) -> Expr:
        """Exponential smoothing over ``time``: ``x.smooth(4)`` is ``mn.smooth(x, 4)``."""
        return smooth(self, time, order=order, initial=initial)

    def delay(self, time, *, order=1, initial=None) -> Expr:
        """Material delay with average delay ``time``: ``x.delay(3)`` is ``mn.delay(x, 3)``."""
        return delay(self, time, order=order, initial=initial)

    def delay_fixed(self, time, initial) -> Expr:
        """The value ``time`` time units ago: ``x.delay_fixed(2, 0)`` is ``mn.delay_fixed(x, 2, 0)``.

        ``initial`` is the output before that time, as in :func:`delay_fixed`.
        """
        return delay_fixed(self, time, initial)

    def trend(self, time, initial=0) -> Expr:
        """Fractional growth rate averaged over ``time``: ``x.trend(5)`` is ``mn.trend(x, 5)``."""
        return trend(self, time, initial)

    def forecast(self, time, horizon) -> Expr:
        """Extrapolation ``horizon`` ahead: ``x.forecast(5, 10)`` is ``mn.forecast(x, 5, 10)``."""
        return forecast(self, time, horizon)

    def initial(self) -> Expr:
        """The value at the start of the run: ``x.initial()`` is ``mn.initial(x)``."""
        return initial(self)

    def npv(self, rate, initial=0, factor=1) -> Expr:
        """Net present value discounted at ``rate``: ``x.npv(0.05)`` is ``mn.npv(x, 0.05)``."""
        return npv(self, rate, initial, factor)

    def sample_if(self, condition, initial) -> Expr:
        """Sampled while ``condition`` holds and held otherwise: ``mn.sample_if_true``.

        ``x.sample_if(c, 0)`` is ``mn.sample_if_true(c, x, 0)``. The method is called on
        the value it samples, so the condition becomes its first argument.
        """
        return sample_if_true(condition, self, initial)

    def clip(self, lower=None, upper=None) -> Expr:
        """Limited to ``lower`` and ``upper``, either of which may be left out, as in NumPy.

        ``(desired - inventory).clip(0)`` is ``mn.maximum(desired - inventory, 0)`` and
        ``x.clip(0, 1)`` is ``mn.clip(x, 0, 1)``.
        """
        return cast(Expr, clip(self, lower, upper))


class Condition(Expr):
    """The result of a comparison, for :func:`where` and ``& | ~``.

    Comparing two model variables with ``==`` or ``!=`` also answers the plain
    Python question "is this the same variable?" when it is used as ``True``/``False``,
    so variables work in lists (``x in [a, b]``) and as dictionary keys.
    """

    def __init__(
        self,
        node: ast.expr,
        funcs: dict | None = None,
        truth: bool | None = None,
        model: Any = None,
    ):
        super().__init__(node, funcs, model)
        self._truth = truth

    def __bool__(self):
        if self._truth is None:
            raise TypeError(msg("expr_bool", expr=str(self)))
        return self._truth


# --------------------------------------------------------------------------
# variables
# --------------------------------------------------------------------------


class Variable(Expr, str):
    """A model variable (stock, flow, auxiliary, constant or data).

    The model methods :meth:`~moniac.Model.stock`, :meth:`~moniac.Model.flow`,
    :meth:`~moniac.Model.aux`, :meth:`~moniac.Model.const` and
    :meth:`~moniac.Model.data` return one; ``m["name"]`` and ``m.name`` return the
    variable of a model read from a file.

    A variable is also a string, its name, so it works wherever a name does: as a
    column of a result (``df[rate]``), a dictionary key (``m.run(params={rate: 0.3})``)
    or a chart label. Arithmetic operators build expressions instead of joining text.

    Attributes
    ----------
    name:
        The variable's name.
    model:
        The :class:`~moniac.Model` it belongs to.
    """

    def __new__(cls, model, name: str):
        return str.__new__(cls, name)

    def __init__(self, model, name: str):
        Expr.__init__(self, ast.Name(id=name, ctx=ast.Load()), None, model)
        self.name = name
        self.model = model

    def __reduce__(self):
        return (type(self), (self.model, self.name))

    def __bool__(self) -> bool:
        return True  # a reference to a variable, like a non-empty name

    # behaves like its name in dicts, sets, `in` checks and table columns ---
    def __hash__(self) -> int:
        return str.__hash__(self)

    def __eq__(self, other):
        if isinstance(other, str) and not isinstance(other, Variable):
            return self.name == str(other)
        out = _compare(self, other, ast.Eq())
        if isinstance(other, Variable):
            out._truth = self._same(other)
        return out

    def __ne__(self, other):
        if isinstance(other, str) and not isinstance(other, Variable):
            return self.name != str(other)
        out = _compare(self, other, ast.NotEq())
        if isinstance(other, Variable):
            out._truth = not self._same(other)
        return out

    def _same(self, other: Variable) -> bool:
        return self.name == other.name and self.model is other.model

    # what the model says about it -----------------------------------------
    @property
    def element(self):
        """The :class:`~moniac.core.elements.Element` that defines this variable."""
        try:
            return self.model.elements[self.name]
        except KeyError:
            raise KeyError(msg("var_removed", name=self.name)) from None

    @property
    def kind(self) -> str:
        """``"stock"``, ``"flow"``, ``"aux"``, ``"const"`` or ``"data"``."""
        return self.element.kind

    @property
    def unit(self) -> str | None:
        """The unit given in the definition (None if there is none)."""
        return self.element.unit

    @property
    def doc(self):
        """The description given in the definition."""
        return self.element.doc

    @property
    def equation(self) -> str:
        """The equation text: the initial value of a stock, the formula of a flow or auxiliary."""
        return self.element.describe()

    @property
    def source(self) -> Variable | None:
        """For a flow: the stock it drains, or None when it comes from outside the model."""
        return self._ref(self._flow().source)

    @property
    def target(self) -> Variable | None:
        """For a flow: the stock it fills, or None when it leaves the model."""
        return self._ref(self._flow().target)

    @property
    def inflows(self) -> list[Variable]:
        """For a stock: the flows that fill it."""
        return [self._ref(n) for n in self._wiring()[0]]

    @property
    def outflows(self) -> list[Variable]:
        """For a stock: the flows that drain it."""
        return [self._ref(n) for n in self._wiring()[1]]

    def _flow(self):
        e = self.element
        if e.kind != "flow":
            raise AttributeError(msg("var_kind", name=self.name, kind=e.kind, need="flow"))
        return e

    def _wiring(self) -> tuple[list[str], list[str]]:
        e = self.element
        if e.kind != "stock":
            raise AttributeError(msg("var_kind", name=self.name, kind=e.kind, need="stock"))
        ins, outs = list(e.inflows), list(e.outflows)
        for f in self.model.elements.values():
            if f.kind == "flow" and f.target == self.name and f.name not in ins:
                ins.append(f.name)
            if f.kind == "flow" and f.source == self.name and f.name not in outs:
                outs.append(f.name)
        return ins, outs

    def _ref(self, name: str | None) -> Any:
        if name is None:
            return None
        if name in self.model.elements:
            return self.model[name]
        return name

    @property
    def dims(self) -> tuple[str, ...]:
        """The names of the variable's dimensions (empty for a single value)."""
        return self.model.dims_of(self.name)

    @property
    def value(self) -> Any:
        """Current value of a constant (computed constants are evaluated).

        A number, or for a constant with dimensions a pandas Series with one value for
        each element, indexed by the dimensions.
        """
        if self.kind != "const":
            raise TypeError(msg("var_value", name=self.name, kind=self.kind))
        if self.dims:
            return self.model.element_values(self.name)
        return self.model.params[self.name]

    def __repr__(self) -> str:
        from ._facade import definition_line

        try:
            return f"<{definition_line(self.element, self.dims)}>"
        except KeyError:
            return f"<removed variable {self.name!r}>"


class Lookup(str):
    """A table function (Vensim lookup). Call it with an input to use it in an equation::

        effect = m.lookup("effect", [(0, 1.0), (1, 0.8), (2, 0.2)])
        m.aux("births", population * birth_rate * effect(density))

    Like a :class:`Variable` it is also its name, so it works as a key of ``params``.

    Attributes
    ----------
    name:
        The table function's name.
    model:
        The :class:`~moniac.Model` it belongs to.
    """

    def __new__(cls, model, name: str):
        return str.__new__(cls, name)

    def __init__(self, model, name: str):
        self.name = name
        self.model = model

    def __reduce__(self):
        return (type(self), (self.model, self.name))

    def _no_math(self, *_):
        raise TypeError(msg("lookup_value", name=self.name))

    # str has its own +, * and % methods; a table function has no arithmetic at all.
    __add__ = __radd__ = __sub__ = __rsub__ = __mul__ = __rmul__ = _no_math  # pyright: ignore[reportAssignmentType]
    __truediv__ = __rtruediv__ = __pow__ = __rpow__ = __neg__ = _no_math

    def __call__(self, x) -> Expr | float | np.ndarray:
        if not isinstance(x, Expr) and not _broadcast((x,)):
            return F.LookupTable(self.points, self.model.elements[self.name].extrapolate)(x)
        if _broadcast((x,)):
            return _elementwise(self, (x,))
        return _call(self.name, x)

    @property
    def points(self) -> tuple[tuple[float, float], ...]:
        """The ``(x, y)`` points of the table."""
        return tuple(self.model.elements[self.name].points or ())

    @property
    def x(self) -> np.ndarray:
        """Input values of the points."""
        return np.array([p[0] for p in self.points])

    @property
    def y(self) -> np.ndarray:
        """Output values of the points."""
        return np.array([p[1] for p in self.points])

    def __hash__(self) -> int:
        return str.__hash__(self)

    def __eq__(self, other):
        if isinstance(other, Lookup):
            return self.name == other.name and self.model is other.model
        if isinstance(other, str):
            return self.name == str(other)
        return NotImplemented

    def __ne__(self, other):
        out = self.__eq__(other)
        return out if out is NotImplemented else not out

    def __str__(self) -> str:
        return self.name

    def __repr__(self) -> str:
        from ._facade import definition_line

        try:
            return f"<{definition_line(self.model.elements[self.name])}>"
        except KeyError:
            return f"<removed table function {self.name!r}>"


def as_name(value) -> str:
    """The variable name for a :class:`Variable`, a :class:`Lookup` or a string."""
    if isinstance(value, (Variable, Lookup)):
        return value.name
    if isinstance(value, str):
        return value
    if isinstance(value, Expr):
        raise TypeError(msg("expr_not_name", expr=str(value)))
    raise TypeError(msg("expr_operand", what=type(value).__name__))


_T = TypeVar("_T")


@overload
def plain(value: Variable | Lookup) -> str: ...
@overload
def plain(value: Mapping) -> dict: ...
@overload
def plain(value: list) -> list: ...
@overload
def plain(value: tuple) -> tuple: ...
@overload
def plain(value: _T) -> _T: ...


def plain(value):
    """``value`` with every :class:`Variable` or :class:`Lookup` in it replaced by its name.

    Walks dictionaries (keys and values), lists and tuples; anything else is returned
    as it is. Public functions call this first, so variables work wherever names do.
    """
    if isinstance(value, (Variable, Lookup)):
        return value.name
    if isinstance(value, Mapping):
        return {plain(k): plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [plain(v) for v in value]
    if isinstance(value, tuple):
        return tuple(plain(v) for v in value)
    return value


def as_names(values) -> list[str] | None:
    """:func:`as_name` for one value or a list of them (None stays None)."""
    if values is None:
        return None
    if isinstance(values, (str, Variable, Lookup)):
        return [as_name(values)]
    return [as_name(v) for v in values]


# --------------------------------------------------------------------------
# Python functions inside equations
# --------------------------------------------------------------------------


class vectorize:
    """Use a Python function inside model equations, as :class:`numpy.vectorize` does.

    The function receives plain numbers at every time step, so it can use ``if``,
    ``for``, ``min`` and anything else Python offers::

        @mn.vectorize
        def income_tax(income):
            if income <= 1200:
                return 0.06 * income
            return 72 + 0.15 * (income - 1200)

        m.aux("tax", income_tax(income))

    Called with model variables it returns an :class:`Expr`; called with numbers it
    simply runs, so it can be tested on its own. In ensemble runs it is called once
    per run. A model that uses one cannot be saved to a model file, because the
    function lives in Python.
    """

    def __init__(self, fn: Callable, *, name: str | None = None):
        if not callable(fn):
            raise TypeError(msg("expr_operand", what=type(fn).__name__))
        self.fn = fn
        self.name = name or getattr(fn, "__name__", "")
        if (
            not self.name.isidentifier()
            or keyword.iskeyword(self.name)
            or self.name.startswith("_")
            or F.canonical(self.name) is not None
        ):
            raise ValueError(msg("function_name", name=self.name))
        try:
            sig = inspect.signature(fn)
            params = list(sig.parameters.values())
            if any(p.kind is p.VAR_POSITIONAL for p in params):
                self.arity: tuple[int, int | None] = (0, None)
            else:
                positional = [
                    p for p in params if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)
                ]
                required = [p for p in positional if p.default is p.empty]
                self.arity = (len(required), len(positional))
        except (TypeError, ValueError):
            self.arity = (0, None)
        functools.update_wrapper(self, fn)

    def __call__(self, *args):
        if _symbolic(*args):
            out = _call(self.name, *args)
            out._funcs = _merge(out._funcs, {self.name: self})
            return out
        return self.fn(*args)

    def evaluate(self, *args):
        """Run the function at simulation time: floats for one run, arrays for an ensemble."""
        if _broadcast(args):
            return np.vectorize(self.fn, otypes=[float])(*args)
        return float(self.fn(*args))

    def __repr__(self) -> str:
        return f"<moniac.vectorize {self.name}>"


class MacroFunction:
    """A macro of a model as a Python function: ``growth(x, 4)`` writes a call of it.

    :meth:`moniac.Model.macro` returns one, and ``m.macros`` lists them.

    Attributes
    ----------
    name:
        The macro's name, which equations call.
    params:
        The names of its parameters.
    """

    def __init__(self, name: str, params: tuple[str, ...]):
        self.name = name
        self.params = tuple(params)

    def __call__(self, *args) -> Expr:
        if len(args) != len(self.params):
            raise TypeError(
                msg("arity", name=self.name, expected=len(self.params), got=len(args), owner="?")
            )
        return _call(self.name, *args)

    def __repr__(self) -> str:
        return f"<macro {self.name}({', '.join(self.params)})>"


# --------------------------------------------------------------------------
# functions (NumPy names where NumPy has one, else the Vensim name in lower case)
# --------------------------------------------------------------------------


def _pure(fname: str, *args):
    if _symbolic(*args):
        if _broadcast(args):
            return _elementwise(lambda *xs: _call(fname, *xs), args)
        return _call(fname, *args)
    fn = F.BUILTINS[fname].fn
    assert fn is not None  # every pure built-in has a NumPy function
    return fn(*args)


def where(condition, x, y):
    """``x`` where ``condition`` holds, otherwise ``y`` (Vensim ``IF THEN ELSE``)."""
    return _pure("IF_THEN_ELSE", condition, x, y)


def minimum(x, y, *more):
    """The smaller value (Vensim ``MIN``). Python's ``min()`` cannot compare expressions."""
    return _pure("MIN", x, y, *more)


def maximum(x, y, *more):
    """The larger value (Vensim ``MAX``). Python's ``max()`` cannot compare expressions."""
    return _pure("MAX", x, y, *more)


def clip(x, lower=None, upper=None):
    """``x`` limited to the range from ``lower`` to ``upper``.

    As in :func:`numpy.clip`, one of the limits may be ``None``: ``clip(x, 0)`` is
    ``maximum(x, 0)`` and ``clip(x, None, 1)`` is ``minimum(x, 1)``.
    """
    if lower is None and upper is None:
        raise TypeError(msg("expr_clip"))
    if _symbolic(x, lower, upper):
        if upper is None:
            return maximum(x, lower)
        if lower is None:
            return minimum(x, upper)
        return minimum(maximum(x, lower), upper)
    x = np.asarray(x)  # the types of the result are those of numpy.clip
    if lower is not None:
        x = F.MAX(x, np.asarray(lower))
    return x if upper is None else F.MIN(x, np.asarray(upper))


def exp(x):
    """e to the power ``x`` (Vensim ``EXP``)."""
    return _pure("EXP", x)


def log(x, base=None):
    """Natural logarithm (Vensim ``LN``), or the logarithm to ``base`` (Vensim ``LOG``)."""
    if base is None:
        return _pure("LN", x)
    return _pure("LOG", x, base)


def log10(x):
    """Base-10 logarithm (Vensim ``LOG10``)."""
    return _pure("LOG10", x)


def sqrt(x):
    """Square root (Vensim ``SQRT``)."""
    return _pure("SQRT", x)


def sin(x):
    """Sine of ``x`` in radians."""
    return _pure("SIN", x)


def cos(x):
    """Cosine of ``x`` in radians."""
    return _pure("COS", x)


def tan(x):
    """Tangent of ``x`` in radians."""
    return _pure("TAN", x)


def arcsin(x):
    """Inverse sine."""
    return _pure("ARCSIN", x)


def arccos(x):
    """Inverse cosine."""
    return _pure("ARCCOS", x)


def arctan(x):
    """Inverse tangent."""
    return _pure("ARCTAN", x)


def tanh(x):
    """Hyperbolic tangent."""
    return _pure("TANH", x)


def sign(x):
    """-1, 0 or 1 by the sign of ``x``."""
    return _pure("SIGN", x)


def trunc(x):
    """``x`` without its fractional part (Vensim ``INTEGER``)."""
    return _pure("INTEGER", x)


def _round(x):
    """``x`` rounded to the nearest whole number (Vensim ``ROUND``)."""
    return _pure("ROUND", x)


def _abs(x):
    """Absolute value (Vensim ``ABS``); ``abs(x)`` works too."""
    return _pure("ABS", x)


def quantum(x, q):
    """``x`` rounded down to a multiple of ``q`` (Vensim ``QUANTUM``)."""
    return _pure("QUANTUM", x, q)


def xidz(a, b, x):
    """``a / b``, or ``x`` when ``b`` is zero (Vensim ``XIDZ``)."""
    return _pure("XIDZ", a, b, x)


def zidz(a, b):
    """``a / b``, or 0 when ``b`` is zero (Vensim ``ZIDZ``)."""
    return _pure("ZIDZ", a, b)


def interp(x, xp, fp=None):
    """Table function written in place (Vensim ``WITH LOOKUP``), like :func:`numpy.interp`.

    ``interp(x, [0, 1, 2], [1.0, 0.8, 0.2])`` or ``interp(x, [(0, 1.0), (1, 0.8), (2, 0.2)])``.
    The output is held flat outside the table.
    """
    points = lookup_points(xp, fp)
    if not _symbolic(x):
        return F.LookupTable(points)(x)
    node, funcs = _node(x)
    table = ast.Tuple(
        elts=[ast.Tuple(elts=[_number(px), _number(py)], ctx=ast.Load()) for px, py in points],
        ctx=ast.Load(),
    )
    return Expr(
        ast.Call(func=ast.Name(id="WITH_LOOKUP", ctx=ast.Load()), args=[node, table], keywords=[]),
        funcs,
        _model(x),
    )


class NaNError(ValueError):
    """A point of a lookup is NaN."""


def lookup_points(xp, fp=None) -> list[tuple[float, float]]:
    """``(x, y)`` pairs from pairs, from ``x`` and ``y`` sequences or from a pandas Series."""
    if fp is None and hasattr(xp, "index") and hasattr(xp, "to_numpy"):
        fp, xp = xp.to_numpy(dtype=float), np.asarray(xp.index, dtype=float)
    if fp is None and isinstance(xp, Mapping):
        xp = list(xp.items())
    if fp is None:
        points = [(float(a), float(b)) for a, b in xp]
    else:
        xs, ys = np.asarray(xp, dtype=float).ravel(), np.asarray(fp, dtype=float).ravel()
        if len(xs) != len(ys):
            raise ValueError(msg("lookup_lengths", nx=len(xs), ny=len(ys)))
        points = list(zip(xs.tolist(), ys.tolist()))
    if not points:
        raise ValueError(msg("lookup_empty"))
    if any(math.isnan(a) or math.isnan(b) for a, b in points):
        raise NaNError(msg("expr_nan"))
    return sorted(points)


# time ---------------------------------------------------------------------

#: The simulation clock (Vensim ``Time``).
time = Expr(ast.Name(id="time", ctx=ast.Load()))

#: The integration step ``dt`` (Vensim ``TIME STEP``).
time_step = Expr(ast.Name(id="TIME_STEP", ctx=ast.Load()))


def step(height, start):
    """0 before ``start``, then ``height`` (Vensim ``STEP``)."""
    return _call("STEP", height, start)


def pulse(start, width):
    """1 from ``start`` for ``width`` time units, else 0 (Vensim ``PULSE``)."""
    return _call("PULSE", start, width)


def ramp(slope, start, end=None):
    """0 until ``start``, then rising by ``slope`` per time unit until ``end`` (Vensim ``RAMP``)."""
    if end is None:
        return _call("RAMP", slope, start)
    return _call("RAMP", slope, start, end)


def pulse_train(start, width, interval, end):
    """Pulses of ``width`` every ``interval`` from ``start`` until ``end`` (Vensim ``PULSE TRAIN``)."""
    return _call("PULSE_TRAIN", start, width, interval, end)


# random numbers -----------------------------------------------------------


def random_uniform(low, high, seed=0):
    """A new uniform random number every step (Vensim ``RANDOM UNIFORM``)."""
    return _call("RANDOM_UNIFORM", low, high, seed)


def random_normal(mean, sd, *, low=-math.inf, high=math.inf, seed=0):
    """A new normal random number every step, cut to ``[low, high]`` (Vensim ``RANDOM NORMAL``)."""
    return _call("RANDOM_NORMAL", low, high, mean, sd, seed)


def pink_noise(mean, sd, correlation_time, seed=0):
    """Autocorrelated (first-order smoothed) noise (Vensim ``PINK NOISE``)."""
    return _call("PINK_NOISE", mean, sd, correlation_time, seed)


def _bounded(fname: str, low, high, *args) -> Expr:
    return _call(fname, low, high, *args)


def random_exponential(mean=1, *, low=-math.inf, high=math.inf, seed=0):
    """A new number from the exponential distribution every step, held inside
    ``[low, high]`` (Vensim ``RANDOM EXPONENTIAL``)."""
    return _bounded("RANDOM_EXPONENTIAL", low, high, 0, mean, seed)


def random_poisson(mean, *, low=-math.inf, high=math.inf, seed=0):
    """A new whole number from the Poisson distribution every step, held inside
    ``[low, high]`` (Vensim ``RANDOM POISSON``). A ``mean`` below 0 gives NaN."""
    return _bounded("RANDOM_POISSON", low, high, mean, 0, 1, seed)


def random_gamma(shape, scale=1, *, low=-math.inf, high=math.inf, seed=0):
    """A new number from the gamma distribution every step, held inside ``[low, high]``
    (Vensim ``RANDOM GAMMA``). A ``shape`` that is not above 0 gives NaN."""
    return _bounded("RANDOM_GAMMA", low, high, shape, 0, scale, seed)


def random_beta(a, b, *, low=-math.inf, high=math.inf, seed=0):
    """A new number from the beta distribution every step, held inside ``[low, high]``
    (Vensim ``RANDOM BETA``). An ``a`` or ``b`` that is not above 0 gives NaN."""
    return _bounded("RANDOM_BETA", low, high, a, b, 0, 1, seed)


def random_triangular(left, mode, right, *, low=-math.inf, high=math.inf, seed=0):
    """A new number from the triangular distribution over ``[left, right]`` with its
    peak at ``mode`` every step (Vensim ``RANDOM TRIANGULAR``). NaN unless
    ``left <= mode <= right``."""
    return _bounded("RANDOM_TRIANGULAR", low, high, left, mode, right, seed)


def random_binomial(n, p, *, low=-math.inf, high=math.inf, seed=0):
    """The number of successes among ``n`` trials of probability ``p``, drawn anew every
    step (Vensim ``RANDOM BINOMIAL``). NaN for a ``p`` outside ``[0, 1]`` or an ``n``
    below 0."""
    return _bounded("RANDOM_BINOMIAL", low, high, p, n, 0, 1, seed)


def random_weibull(shape, scale=1, *, low=-math.inf, high=math.inf, seed=0):
    """A new number from the Weibull distribution every step, held inside
    ``[low, high]`` (Vensim ``RANDOM WEIBULL``). A ``shape`` that is not above 0 gives NaN."""
    return _bounded("RANDOM_WEIBULL", low, high, shape, 0, scale, seed)


# stateful functions (they add hidden stocks) ------------------------------


def _order(order) -> int:
    if isinstance(order, bool) or not isinstance(order, numbers.Integral) or order < 1:
        raise ValueError(msg("expr_order", order=order))
    return int(order)


def smooth(x, time, *, order=1, initial=None):
    """Exponential smoothing of ``x`` over ``time`` (Vensim ``SMOOTH``, ``SMOOTH3``, ``SMOOTHN``).

    ``order=3`` gives a third-order smooth. ``initial`` sets the starting value
    (default: the input's starting value), as Vensim ``SMOOTHI`` does.
    """
    n = _order(order)
    if n in (1, 3):
        name = "SMOOTH" if n == 1 else "SMOOTH3"
        if initial is None:
            return _call(name, x, time)
        return _call(name + "I", x, time, initial)
    return _call("SMOOTHN", x, time, x if initial is None else initial, n)


def delay(x, time, *, order=1, initial=None):
    """Material delay of ``x`` with average delay ``time`` (Vensim ``DELAY1``, ``DELAY3``, ``DELAYN``).

    The output starts at the input's starting value unless ``initial`` is given.
    ``order=3`` gives the third-order delay Vensim calls ``DELAY3``.
    """
    n = _order(order)
    if n in (1, 3):
        name = f"DELAY{n}"
        if initial is None:
            return _call(name, x, time)
        return _call(name + "I", x, time, initial)
    return _call("DELAYN", x, time, x if initial is None else initial, n)


def delay_fixed(x, time, initial):
    """``x`` exactly ``time`` time units ago; ``initial`` before that (Vensim ``DELAY FIXED``)."""
    return _call("DELAY_FIXED", x, time, initial)


def trend(x, time, initial=0):
    """Fractional growth rate of ``x``, averaged over ``time`` (Vensim ``TREND``)."""
    return _call("TREND", x, time, initial)


def forecast(x, time, horizon):
    """``x`` extrapolated ``horizon`` time units ahead from its trend (Vensim ``FORECAST``)."""
    return _call("FORECAST", x, time, horizon)


def initial(x):
    """The value ``x`` had at the start of the run (Vensim ``INITIAL``)."""
    return _call("INITIAL", x)


def npv(stream, rate, initial=0, factor=1):
    """Net present value of ``stream`` discounted at ``rate`` (Vensim ``NPV``)."""
    return _call("NPV", stream, rate, initial, factor)


def sample_if_true(condition, x, initial):
    """``x`` sampled whenever ``condition`` holds, held otherwise (Vensim ``SAMPLE IF TRUE``)."""
    return _call("SAMPLE_IF_TRUE", condition, x, initial)


def delay_conveyor(x, time, initial=0, capacity=None):
    """The outflow of a conveyor: what it takes in comes out exactly ``time`` later.

    ``initial`` is the outflow during the first ``time``. A belt with a ``capacity``,
    an amount, takes in only what fits; the rest waits in front of it, in the order
    it arrived, and nothing is lost. What is on the belt and in front of it is the
    stock that ``x`` fills and the function drains::

        m.flow("arriving", demand, to=in_transit)
        m.flow("delivered", mn.delay_conveyor(arriving, 3), frm=in_transit)

    The function needs a fixed time step (``euler``, ``rk2`` or ``rk4``).
    """
    if capacity is None:
        return _call("DELAY_CONVEYOR", x, time, initial)
    return _call("DELAY_CONVEYOR", x, time, initial, capacity)


def queue_fifo(x, rate, initial=0):
    """The outflow of a first-in-first-out queue that lets at most ``rate`` pass.

    What arrives and cannot pass waits; ``initial`` is the amount that waits at the
    start. The amount that waits is the stock that ``x`` fills and the function drains,
    and the waiting time is that stock divided by the outflow. The function needs a
    fixed time step (``euler``, ``rk2`` or ``rk4``).
    """
    return _call("QUEUE_FIFO", x, rate, initial)


def active_initial(active, initial):
    """``active`` at every step, and ``initial`` while the initial values are computed.

    It breaks a cycle among initial values: a stock that starts at a value which
    depends, through ``active``, on the stock itself (Vensim ``ACTIVE INITIAL``).
    """
    return _call("ACTIVE_INITIAL", active, initial)


# functions of a lookup and of a data variable ------------------------------


def _table_call(fname: str, table, *args) -> Expr:
    if not isinstance(table, Lookup):
        raise TypeError(msg("expr_table", name=fname.lower(), what=type(table).__name__))
    out = _call(fname, 0, *args)
    assert isinstance(out._node, ast.Call)
    out._node.args[0] = ast.Name(id=table.name, ctx=ast.Load())
    return Expr(out._node, out._funcs, out._model or table.model)


def lookup_forward(table, x):
    """The ``y`` of the first point of the lookup ``table`` at or after ``x``, without
    interpolation (Vensim ``LOOKUP FORWARD``)."""
    return _table_call("LOOKUP_FORWARD", table, x)


def lookup_backward(table, x):
    """The ``y`` of the last point of the lookup ``table`` at or before ``x``, without
    interpolation (Vensim ``LOOKUP BACKWARD``)."""
    return _table_call("LOOKUP_BACKWARD", table, x)


def lookup_invert(table, y):
    """The smallest ``x`` at which the lookup ``table`` gives ``y`` (Vensim ``LOOKUP INVERT``)."""
    return _table_call("LOOKUP_INVERT", table, y)


def lookup_area(table, start, end):
    """The area under the lookup ``table`` from ``start`` to ``end`` (Vensim ``LOOKUP AREA``)."""
    return _table_call("LOOKUP_AREA", table, start, end)


def get_data_at_time(data, time):
    """The value of the data variable ``data`` at ``time``, which may be another time
    than the one being computed (Vensim ``GET DATA AT TIME``)."""
    if not isinstance(data, Variable):
        raise TypeError(msg("expr_data", what=type(data).__name__))
    return _call("GET_DATA_AT_TIME", data, time)


# functions over the elements of a dimension --------------------------------


def _marked_call(fname: str, marked: tuple, rest: tuple, dim, *, one: bool) -> Expr:
    out = _call(fname, *marked, *rest)
    assert isinstance(out._node, ast.Call)
    nodes = exprdims.mark(out._model, out._node.args[: len(marked)], dim, one=fname if one else "")
    out._node.args[: len(marked)] = nodes
    return out


def vector_select(selection, x, dim=None, *, missing=0, action="sum"):
    """The values of ``x`` at which ``selection`` is not 0, combined over ``dim``.

    ``action`` is ``"sum"``, ``"product"``, ``"min"``, ``"max"`` or ``"mean"``;
    ``missing`` is the result where nothing is selected. ``dim`` is a dimension, its
    name or several of them, and every dimension when left out (Vensim
    ``VECTOR SELECT``).
    """
    if action not in F.SELECT_ACTIONS:
        raise ValueError(msg("expr_action", action=action, actions=", ".join(F.SELECT_ACTIONS)))
    rest = (missing, F.SELECT_ACTIONS.index(action))
    return _marked_call("VECTOR_SELECT", (selection, x), rest, dim, one=False)


def vector_sort_order(x, dim=None, *, ascending=True):
    """The positions of the elements of ``x`` along ``dim`` in sorted order, counted
    from 0: the first value is the position of the smallest element.

    ``dim`` may be left out when ``x`` has one dimension. Equal values keep the order
    of the elements (Vensim ``VECTOR SORT ORDER``).
    """
    return _marked_call("VECTOR_SORT_ORDER", (x,), (1 if ascending else -1,), dim, one=True)


def vector_rank(x, dim=None, *, ascending=True):
    """The rank of every element of ``x`` along ``dim``, counted from 1: the smallest
    element has rank 1, or the largest with ``ascending=False``.

    ``dim`` may be left out when ``x`` has one dimension. Equal values get ranks in
    the order of the elements (Vensim ``VECTOR RANK``).
    """
    return _marked_call("VECTOR_RANK", (x,), (1 if ascending else -1,), dim, one=True)


def allocate_by_priority(request, priority, width, supply, dim=None):
    """``supply`` split over the requesters along ``dim``, the higher priorities first.

    Each requester gets at most its ``request``. ``width`` says how far apart two
    priorities must be for the higher one to be served in full before the lower one
    gets anything; closer priorities share. A ``width`` of 0 serves strictly in order
    of priority. ``dim`` may be left out when ``request`` has one dimension (Vensim
    ``ALLOCATE BY PRIORITY``).
    """
    return _marked_call("ALLOCATE_BY_PRIORITY", (request, priority), (width, supply), dim, one=True)


# exported under the NumPy names
round = _round
abs = _abs
round.__name__ = round.__qualname__ = "round"
abs.__name__ = abs.__qualname__ = "abs"


# --------------------------------------------------------------------------
# NumPy dispatch tables
# --------------------------------------------------------------------------


def _binop_rule(op: type[ast.operator]):
    return lambda a, b: _binop(a, b, op())


def _cmp_rule(op: type[ast.cmpop]):
    return lambda a, b: _compare(a, b, op())


def _call_rule(fname: str):
    return lambda *xs: _call(fname, *xs)


_UFUNCS: dict = {
    np.add: _binop_rule(ast.Add),
    np.subtract: _binop_rule(ast.Sub),
    np.multiply: _binop_rule(ast.Mult),
    np.divide: _binop_rule(ast.Div),
    np.floor_divide: _binop_rule(ast.FloorDiv),
    np.remainder: _binop_rule(ast.Mod),
    np.power: _binop_rule(ast.Pow),
    np.float_power: _binop_rule(ast.Pow),
    np.less: _cmp_rule(ast.Lt),
    np.less_equal: _cmp_rule(ast.LtE),
    np.greater: _cmp_rule(ast.Gt),
    np.greater_equal: _cmp_rule(ast.GtE),
    np.equal: _cmp_rule(ast.Eq),
    np.not_equal: _cmp_rule(ast.NotEq),
    np.negative: lambda x: -_as_expr(x),
    np.positive: lambda x: x,
    np.absolute: _call_rule("ABS"),
    np.fabs: _call_rule("ABS"),
    np.exp: _call_rule("EXP"),
    np.log: _call_rule("LN"),
    np.log10: _call_rule("LOG10"),
    np.log2: lambda x: _call("LOG", x, 2),
    np.expm1: lambda x: _call("EXP", x) - 1,
    np.log1p: lambda x: _call("LN", 1 + _as_expr(x)),
    np.sqrt: _call_rule("SQRT"),
    np.square: lambda x: _binop(x, 2, ast.Pow()),
    np.reciprocal: lambda x: _binop(1, x, ast.Div()),
    np.sin: _call_rule("SIN"),
    np.cos: _call_rule("COS"),
    np.tan: _call_rule("TAN"),
    np.arcsin: _call_rule("ARCSIN"),
    np.arccos: _call_rule("ARCCOS"),
    np.arctan: _call_rule("ARCTAN"),
    np.tanh: _call_rule("TANH"),
    np.sign: _call_rule("SIGN"),
    np.trunc: _call_rule("INTEGER"),
    np.rint: _call_rule("ROUND"),
    np.maximum: _call_rule("MAX"),
    np.fmax: _call_rule("MAX"),
    np.minimum: _call_rule("MIN"),
    np.fmin: _call_rule("MIN"),
    np.logical_and: _call_rule("AND"),
    np.logical_or: _call_rule("OR"),
    np.logical_not: _call_rule("NOT"),
}


def _as_expr(x) -> Expr:
    if isinstance(x, Expr):
        return x
    node, funcs = _node(x)
    return Expr(node, funcs)


def _np_round(a, decimals=0, out=None):
    if decimals != 0 or out is not None:
        raise TypeError(msg("expr_round"))
    return _round(a)


def _np_clip(a, a_min=None, a_max=None, out=None, **kwargs):
    lo = a_min if a_min is not None else kwargs.get("min")
    hi = a_max if a_max is not None else kwargs.get("max")
    if out is not None:
        raise TypeError(msg("expr_numpy", name="clip(out=...)"))
    if lo is None:
        return minimum(a, hi)
    if hi is None:
        return maximum(a, lo)
    return clip(a, lo, hi)


def _np_where(condition, x=None, y=None):
    if x is None or y is None:
        raise TypeError(msg("expr_numpy", name="where(condition)"))
    return where(condition, x, y)


def _np_interp(x, xp, fp, left=None, right=None, period=None):
    if left is not None or right is not None or period is not None:
        raise TypeError(msg("expr_numpy", name="interp(left=, right=, period=)"))
    return interp(x, xp, fp)


_ARRAY_FUNCTIONS: dict = {
    np.where: _np_where,
    np.clip: _np_clip,
    np.round: _np_round,
    np.interp: _np_interp,
}
if hasattr(np, "around"):
    _ARRAY_FUNCTIONS[np.around] = _np_round


def functions_used(values: Iterable) -> dict:
    """Python functions (:class:`vectorize`) referenced by any of ``values``."""
    out: dict = {}
    for v in values:
        if isinstance(v, Expr) and v._funcs:
            out.update(v._funcs)
    return out


__all__ = [
    "Expr",
    "Condition",
    "Variable",
    "Lookup",
    "as_name",
    "as_names",
    "vectorize",
    "where",
    "minimum",
    "maximum",
    "clip",
    "abs",
    "exp",
    "log",
    "log10",
    "sqrt",
    "sin",
    "cos",
    "tan",
    "arcsin",
    "arccos",
    "arctan",
    "tanh",
    "sign",
    "trunc",
    "round",
    "quantum",
    "xidz",
    "zidz",
    "interp",
    "time",
    "time_step",
    "step",
    "pulse",
    "ramp",
    "pulse_train",
    "random_uniform",
    "random_normal",
    "pink_noise",
    "smooth",
    "delay",
    "delay_fixed",
    "trend",
    "forecast",
    "initial",
    "npv",
    "sample_if_true",
    "random_exponential",
    "random_poisson",
    "random_gamma",
    "random_beta",
    "random_triangular",
    "random_binomial",
    "random_weibull",
    "delay_conveyor",
    "queue_fifo",
    "active_initial",
    "lookup_forward",
    "lookup_backward",
    "lookup_invert",
    "lookup_area",
    "get_data_at_time",
    "vector_select",
    "vector_sort_order",
    "vector_rank",
    "allocate_by_priority",
]
