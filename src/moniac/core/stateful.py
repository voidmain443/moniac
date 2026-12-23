"""Pass 3: stateful functions become hidden stocks and auxiliaries.

``SMOOTH(x, tau)`` in an equation becomes a hidden stock ``__1`` with the initial value
``x`` and the rate ``(x - __1) / (tau / 1)``, and the equation reads ``__1`` instead of
the call, exactly as Vensim defines the function. Each function has an expander here.
Hidden names start with ``__<k>`` (``k`` counts the stateful calls and ``WITH_LOOKUP``
tables of the model), so they never clash with user names; each hidden element keeps
its ``owner``, the element whose equation made it. Random functions, ``DELAY_FIXED`` and
``SAMPLE_IF_TRUE`` get a ``site``, the number of their random stream, history or held
value.

The expanded IR lists the elements in the order the generated code declares them:
constants, data and lookups as defined, then every auxiliary and flow preceded by the
hidden elements its equation made, then the stocks, each with its rate of change, then
the hidden elements the stock rates made.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from typing import Any

import numpy as np

from .. import ir
from ..errors import EquationError, ModelError, shown_text
from ..i18n import msg
from . import functions as F
from .dims import Space, shown_count
from .macros import arity_error, check_macros, expand_call
from .passes import check_arity, wiring

#: The most hidden elements that the stateful functions of one model add in all
#: (FN-STATE-2). The stages of a ``SMOOTHN`` or a ``DELAYN`` are counted from the
#: order, before one of them is made.
MAX_HIDDEN = 20_000


def order_number(value: Any) -> int | None:
    """The order of a ``SMOOTHN`` or a ``DELAYN`` that ``value`` gives: a whole number of
    at least 1, or None. The values by element of a constant with dimensions give one
    when they are all the same."""
    if isinstance(value, (np.ndarray, tuple)):
        numbers = np.unique(np.asarray(value, dtype=float))
        if numbers.size != 1:
            return None
        value = float(numbers[0])
    if value is None or (isinstance(value, float) and not math.isfinite(value)):
        return None
    return int(value) if value >= 1 and int(value) == value else None


def _shown(value: float) -> str:
    """A number for a message, never rounded to a whole one (``2.9999999`` is no order)."""
    short = f"{value:g}"
    return short if float(short) == value or value != value else repr(float(value))


def order_error(name: str, function: str, owner: str, value: Any) -> EquationError:
    """The error of a constant whose value is no order (FN-SMOOTH-2)."""
    if isinstance(value, (np.ndarray, tuple)):
        value = ", ".join(_shown(v) for v in np.unique(np.asarray(value, dtype=float))[:6])
    elif isinstance(value, float):
        value = _shown(value)
    return EquationError(
        msg(
            "order_constant",
            name=shown_text(name),
            function=function,
            owner=shown_text(owner),
            value=shown_text(value),
        )
    )


@dataclass(frozen=True)
class OrderUse:
    """A call that names a constant as its order.

    Attributes
    ----------
    constant:
        The constant.
    owner, function:
        The element whose equation made the call, and the function it calls.
    order:
        The order that the call was expanded with.
    each:
        The hidden elements of one stage.
    """

    constant: str
    owner: str
    function: str
    order: int
    each: int


@dataclass(frozen=True)
class StatefulCall:
    """One stateful call and what the expansion made of it.

    Attributes
    ----------
    owner:
        The element whose equation made the call.
    function:
        The function's canonical name (``"SMOOTH3"``).
    call:
        The call, with any stateful calls in its arguments already replaced.
    created:
        The hidden elements it added, in order.
    result:
        The expression that replaces the call in the owner's equation.
    """

    owner: str
    function: str
    call: ir.Call
    created: tuple[str, ...]
    result: ir.Expr


@dataclass(frozen=True)
class Expanded:
    """The result of :func:`expand_stateful`.

    Attributes
    ----------
    model:
        The expanded IR: hidden elements included, every stock with its rate.
    calls:
        The stateful calls in the order they were expanded.
    orders:
        The calls that name a constant as their order (FN-SMOOTH-2).
    hidden:
        The number of hidden elements that the stateful functions added (FN-STATE-2).
    """

    model: ir.Model
    calls: tuple[StatefulCall, ...]
    orders: tuple[OrderUse, ...] = ()
    hidden: int = 0


@dataclass
class _State:
    constants: Mapping[str, Any]  # the values that an order may name
    lookups: set[str]
    space: Space | None = None  # None for a model without dimensions
    macros: dict[str, ir.Macro] = field(default_factory=dict)
    context: tuple[str, ...] = ()  # the dimensions of the equation being expanded
    k: itertools.count = field(default_factory=lambda: itertools.count(1))
    site: itertools.count = field(default_factory=lambda: itertools.count(1))
    pending: list[ir.Element] = field(default_factory=list)
    calls: list[StatefulCall] = field(default_factory=list)
    orders: list[OrderUse] = field(default_factory=list)
    hidden: int = 0  # the hidden elements that the stateful functions added so far

    def take(self) -> list[ir.Element]:
        out, self.pending = self.pending, []
        return out

    def expand(self, tree: ir.Expr, owner: str, context: tuple[str, ...] = ()) -> ir.Expr:
        """``tree`` with every stateful call replaced, inner calls first.

        ``context`` are the dimensions of the equation that ``tree`` is.
        """
        self.context = context
        return ir.transform(tree, lambda node: self._visit(node, owner))

    def expand_inner(
        self, tree: ir.Expr, owner: str, context: tuple[str, ...] | None = None
    ) -> ir.Expr:
        """``tree`` with its calls replaced, inside the expansion of a call of ``owner``.

        ``context`` are the dimensions of the equation that ``tree`` is: for the
        equation of an element of a macro those of the call (SEM-MACRO-2). Without it
        ``tree`` is a part of the equation being expanded, as the result of a macro is.
        """
        outer = self.context
        self.context = outer if context is None else context
        try:
            return ir.transform(tree, lambda node: self._visit(node, owner))
        finally:
            self.context = outer

    def dims(self, expr: ir.Expr, owner: str) -> tuple[str, ...]:
        """The dimensions of ``expr`` (none in a model without dimensions)."""
        return () if self.space is None else self.space.infer(expr, owner, self.context)

    def room(self, more: int, owner: str, function: str, constant: str | None = None) -> None:
        """Raise unless a call of ``function`` in ``owner`` may add ``more`` hidden
        elements to those that the stateful functions added so far (FN-STATE-2).
        ``constant`` is the constant that gives the order of the call, if one does."""
        if self.hidden + more > MAX_HIDDEN:
            named = "" if constant is None else msg("order_from", name=shown_text(constant))
            raise ModelError(
                msg(
                    "stateful_total",
                    order=named,
                    owner=owner,
                    name=function,
                    more=shown_count(more),
                    have=self.hidden,
                    limit=MAX_HIDDEN,
                )
            )

    def add(self, element: ir.Element) -> None:
        """Add a hidden element."""
        self.pending.append(element)
        if self.space is not None:
            self.space.of[element.name] = element.dims

    def _visit(self, node: ir.Expr, owner: str) -> ir.Expr:
        if not isinstance(node, ir.Call):
            return node
        if node.func in self.lookups:
            # the call of a lookup keeps no state, whatever a document says of its site:
            # with one it would pass for the call of the function of that name
            return node if node.site is None else replace(node, site=None)
        up = F.canonical(node.func)
        if up is None:
            macro = self.macros.get(node.func)
            if macro is None:
                return node
            if (error := arity_error(macro, node, owner)) is not None:
                raise error
            ex = Expansion(self, owner, self.dims(node, owner))
            result = expand_call(ex, macro, list(node.args))
            self.calls.append(StatefulCall(owner, macro.name, node, tuple(ex.created), result))
            return result
        b = F.BUILTINS[up]
        check_arity(b, node, owner)
        if b.kind == "stateful":
            ex = Expansion(self, owner, self.dims(node, owner))
            result = STATEFUL_EXPANDERS[up](ex, up, list(node.args))
            self.room(len(ex.created), owner, up)
            self.hidden += len(ex.created)
            self.calls.append(StatefulCall(owner, up, node, tuple(ex.created), result))
            return result
        if up == "WITH_LOOKUP":
            table = node.args[1]
            if not isinstance(table, ir.Points):
                raise EquationError(msg("equation_unsupported", owner=owner, what="lookup points"))
            name = f"__wl{next(self.k)}"
            self.lookups.add(name)
            if self.space is not None:
                self.space.lookups.add(name)
            self.pending.append(ir.Element(name, "lookup", points=table.points, owner=owner))
            result = ir.Call(name, (node.args[0],))
            self.calls.append(StatefulCall(owner, up, node, (name,), result))
            return result
        if up == "INTEG":
            raise EquationError(msg("stateful_here", name=up, owner=owner))
        if b.kind == "random":
            return replace(node, site=next(self.site))
        return node


class Expansion:
    """The hidden stocks and auxiliaries that one stateful call adds.

    Attributes
    ----------
    owner:
        The element whose equation made the call.
    base:
        The name of the call's hidden elements, ``__<k>``; others add a suffix.
    created:
        The names added so far.
    dims:
        The dimensions of the call, which its hidden stocks have.
    """

    def __init__(self, state: _State, owner: str, dims: tuple[str, ...] = ()):
        self.state = state
        self.owner = owner
        self.dims = dims
        self.base = f"__{next(state.k)}"
        self.created: list[str] = []

    def _add(self, element: ir.Element) -> None:
        self.state.add(element)
        self.created.append(element.name)

    def ref(self, arg: ir.Expr, suffix: str) -> ir.Expr:
        """``arg`` itself when it is a name or a number, else a hidden auxiliary for it."""
        if isinstance(arg, ir.Name) or ir.literal_number(arg) is not None:
            return arg
        name = f"{self.base}_{suffix}"
        self.haux(name, arg, self.state.dims(arg, self.owner))
        return ir.Name(name)

    def hstock(self, name: str, init: ir.Expr, rate: ir.Expr) -> None:
        """Add a hidden stock with an initial value and a rate of change."""
        self._add(
            ir.Element(name, "stock", equation=init, rate=rate, owner=self.owner, dims=self.dims)
        )

    def haux(self, name: str, expr: ir.Expr, dims: tuple[str, ...] | None = None) -> None:
        """Add a hidden auxiliary, with the dimensions of the call unless ``dims`` says otherwise."""
        dims = self.dims if dims is None else dims
        self._add(ir.Element(name, "aux", equation=expr, owner=self.owner, dims=dims))

    def site(self) -> int:
        """The next random-stream or history number."""
        return next(self.state.site)

    def order(self, up: str, args: list[ir.Expr], fixed: dict[str, int], each: int) -> int:
        """The number of stages: fixed by the function's name, or its fourth argument.

        A stage is ``each`` hidden elements. The stages are counted here, with what
        the call added for its arguments, so that an order which passes the limit
        of the model is an error before a stage is made (FN-STATE-2)."""
        n, constant = fixed.get(up), None
        if n is None:
            node = args[3]
            value = ir.literal_number(node)
            if isinstance(node, ir.Name) and node.id in self.state.constants:
                constant, value = node.id, self.state.constants[node.id]
            n = order_number(value)
            if n is None and constant is not None:
                raise order_error(constant, up, self.owner, value)
            if n is None:
                what = f"{up}: order must be a positive whole number"
                raise EquationError(msg("equation_unsupported", owner=self.owner, what=what))
        self.state.room(len(self.created) + n * each, self.owner, up, constant)
        if constant is not None:
            self.state.orders.append(OrderUse(constant, self.owner, up, n, each))
        return n


Expander = Callable[[Expansion, str, list[ir.Expr]], ir.Expr]

_N = ir.Name


def _op(op: str, left: ir.Expr, right: ir.Expr) -> ir.Binary:
    return ir.Binary(op, left, right)


def _num(value: float) -> ir.Number:
    return ir.Number(value)


def _smooth(ex: Expansion, up: str, args: list[ir.Expr]) -> ir.Expr:
    """SMOOTH, SMOOTHI, SMOOTH3, SMOOTH3I, SMOOTHN: a chain of first-order smooths."""
    x = ex.ref(args[0], "in")
    tau = ex.ref(args[1], "tau")
    init = x if up in ("SMOOTH", "SMOOTH3") else ex.ref(args[2], "init")
    n = ex.order(up, args, {"SMOOTH": 1, "SMOOTHI": 1, "SMOOTH3": 3, "SMOOTH3I": 3}, 1)
    prev = x
    for i in range(1, n + 1):
        s = ex.base if n == 1 else f"{ex.base}_s{i}"
        # (prev - s) / (tau / n)
        ex.hstock(s, init, _op("/", _op("-", prev, _N(s)), _op("/", tau, _num(n))))
        prev = _N(s)
    return prev


def _delay(ex: Expansion, up: str, args: list[ir.Expr]) -> ir.Expr:
    """DELAY1, DELAY1I, DELAY3, DELAY3I, DELAYN: a chain of first-order material delays."""
    x = ex.ref(args[0], "in")
    tau = ex.ref(args[1], "tau")
    init = x if up in ("DELAY1", "DELAY3") else ex.ref(args[2], "init")
    n = ex.order(up, args, {"DELAY1": 1, "DELAY1I": 1, "DELAY3": 3, "DELAY3I": 3}, 2)
    stage = _op("/", tau, _num(n))
    inflow = x
    for i in range(1, n + 1):
        s, o = f"{ex.base}_s{i}", f"{ex.base}_o{i}"
        # init * stage as the content, inflow - o as the rate, s / stage as the outflow
        ex.hstock(s, _op("*", init, stage), _op("-", inflow, _N(o)))
        ex.haux(o, _op("/", _N(s), stage))
        inflow = _N(o)
    return inflow


def _zidz_growth(x: ir.Expr, base: str, avg: ir.Expr) -> ir.Call:
    """ZIDZ(x - s, s * avg): the fractional growth rate against the smoothed value."""
    return ir.Call("ZIDZ", (_op("-", x, _N(base)), _op("*", _N(base), avg)))


def _trend(ex: Expansion, up: str, args: list[ir.Expr]) -> ir.Expr:
    """TREND: fractional growth rate of the input against its smoothed value."""
    x, avg, g0 = ex.ref(args[0], "in"), ex.ref(args[1], "avg"), ex.ref(args[2], "init")
    base = ex.base
    ex.hstock(
        base,
        _op("/", x, _op("+", _num(1), _op("*", g0, avg))),
        _op("/", _op("-", x, _N(base)), avg),
    )
    ex.haux(f"{base}_o", _zidz_growth(x, base, avg))
    return _N(f"{base}_o")


def _forecast(ex: Expansion, up: str, args: list[ir.Expr]) -> ir.Expr:
    """FORECAST: extrapolate the input's trend over a horizon."""
    x, avg, h = ex.ref(args[0], "in"), ex.ref(args[1], "avg"), ex.ref(args[2], "horizon")
    base = ex.base
    ex.hstock(base, x, _op("/", _op("-", x, _N(base)), avg))
    # x * (1 + ZIDZ(x - s, s * avg) * h)
    ex.haux(f"{base}_o", _op("*", x, _op("+", _num(1), _op("*", _zidz_growth(x, base, avg), h))))
    return _N(f"{base}_o")


def _initial(ex: Expansion, up: str, args: list[ir.Expr]) -> ir.Expr:
    """INITIAL: the input's value at the start, held."""
    x = ex.ref(args[0], "in")
    ex.hstock(ex.base, x, _num(0.0))
    return _N(ex.base)


def _npv(ex: Expansion, up: str, args: list[ir.Expr]) -> ir.Expr:
    """NPV: present value of a stream, with a discount-factor stock."""
    stream, rate, init, factor = (
        ex.ref(a, s) for a, s in zip(args, ("in", "rate", "init", "factor"))
    )
    base = ex.base
    df = f"{base}_df"
    ex.hstock(df, _num(1.0), _op("*", ir.Unary("-", rate), _N(df)))
    ex.hstock(base, init, _op("*", _op("*", stream, _N(df)), factor))
    return _N(base)


def _pink_noise(ex: Expansion, up: str, args: list[ir.Expr]) -> ir.Expr:
    """PINK_NOISE: white noise smoothed by a first-order stock."""
    mean, sd, tau = ex.ref(args[0], "mean"), ex.ref(args[1], "sd"), ex.ref(args[2], "tau")
    seed = args[3] if len(args) > 3 else _num(0)
    white = ir.Call("_PINK_WHITE", (mean, sd, tau, seed), site=ex.site())
    base = ex.base
    ex.haux(f"{base}_w", white)
    ex.hstock(base, mean, _op("/", _op("-", _N(f"{base}_w"), _N(base)), tau))
    return _N(base)


def _sample_if_true(ex: Expansion, up: str, args: list[ir.Expr]) -> ir.Expr:
    """SAMPLE_IF_TRUE: take the input while the condition holds, keep it otherwise.

    The hidden element keeps the call, with a site: the engine holds the function's
    value and updates it once per step, so rk2 and rk4 keep the same sample as Euler.
    """
    cond, x, init = ex.ref(args[0], "cond"), ex.ref(args[1], "in"), ex.ref(args[2], "init")
    ex.haux(ex.base, ir.Call("SAMPLE_IF_TRUE", (cond, x, init), site=ex.site()))
    return _N(ex.base)


def _delay_fixed(ex: Expansion, up: str, args: list[ir.Expr]) -> ir.Expr:
    """DELAY_FIXED: a pipeline that returns the input exactly ``delay`` time units later.

    The hidden element keeps the call, with a site: the engine stores the input's
    history and reads it back ``delay`` later.
    """
    x, d, init = ex.ref(args[0], "in"), ex.ref(args[1], "delay"), ex.ref(args[2], "init")
    ex.haux(ex.base, ir.Call("DELAY_FIXED", (x, d, init), site=ex.site()))
    return _N(ex.base)


def _active_initial(ex: Expansion, up: str, args: list[ir.Expr]) -> ir.Expr:
    """ACTIVE_INITIAL: one equation at every step, another while the initial values are
    computed.

    The hidden element keeps the call with both equations as they are written: an
    auxiliary for the first would be computed with the initial values as well, and the
    cycle that the function is there to break would stay.
    """
    ex.haux(ex.base, ir.Call("ACTIVE_INITIAL", (args[0], args[1]), site=ex.site()))
    return _N(ex.base)


def _delay_conveyor(ex: Expansion, up: str, args: list[ir.Expr]) -> ir.Expr:
    """DELAY_CONVEYOR: a belt that gives back what it took in one transit time later.

    The hidden element keeps the call, with a site: the engine keeps what is on the belt
    and what waits in front of it. Without a capacity the belt takes everything.
    """
    x, time, init = ex.ref(args[0], "in"), ex.ref(args[1], "time"), ex.ref(args[2], "init")
    capacity = ex.ref(args[3], "capacity") if len(args) > 3 else _N("INF")
    ex.haux(ex.base, ir.Call("DELAY_CONVEYOR", (x, time, init, capacity), site=ex.site()))
    return _N(ex.base)


def _queue_fifo(ex: Expansion, up: str, args: list[ir.Expr]) -> ir.Expr:
    """QUEUE_FIFO: a queue that lets at most a rate pass; the engine keeps what waits."""
    x, rate = ex.ref(args[0], "in"), ex.ref(args[1], "rate")
    init = ex.ref(args[2], "init") if len(args) > 2 else _num(0)
    ex.haux(ex.base, ir.Call("QUEUE_FIFO", (x, rate, init), site=ex.site()))
    return _N(ex.base)


#: The expander of every stateful built-in, by canonical name. A new stateful built-in
#: in :mod:`moniac.core.functions` needs an entry here.
STATEFUL_EXPANDERS: dict[str, Expander] = {
    **dict.fromkeys(("SMOOTH", "SMOOTHI", "SMOOTH3", "SMOOTH3I", "SMOOTHN"), _smooth),
    **dict.fromkeys(("DELAY1", "DELAY1I", "DELAY3", "DELAY3I", "DELAYN"), _delay),
    "TREND": _trend,
    "FORECAST": _forecast,
    "INITIAL": _initial,
    "NPV": _npv,
    "PINK_NOISE": _pink_noise,
    "SAMPLE_IF_TRUE": _sample_if_true,
    "DELAY_FIXED": _delay_fixed,
    "ACTIVE_INITIAL": _active_initial,
    "DELAY_CONVEYOR": _delay_conveyor,
    "QUEUE_FIFO": _queue_fifo,
}


def net_flow(ins: list[str], outs: list[str]) -> ir.Expr:
    """``(in1 + in2) - (out1)``, the rate of a stock from its flows (``0`` for none)."""

    def total(names: list[str]) -> ir.Expr:
        if not names:
            return _num(0)
        out: ir.Expr = _N(names[0])
        for n in names[1:]:
            out = _op("+", out, _N(n))
        return out

    return _op("-", total(ins), total(outs))


def _expand_element(state: _State, e: ir.Element) -> ir.Element:
    """``e`` with the stateful calls of its equation, or of its parts, expanded."""
    if e.cases:
        assert state.space is not None  # check_dims refused cases without dimensions
        cases = tuple(
            replace(
                c, equation=state.expand(c.equation, e.name, state.space.case_dims(e.name, c.subs))
            )
            for c in e.cases
        )
        return replace(e, cases=cases)
    assert e.equation is not None  # resolve_names checked it
    return replace(e, equation=state.expand(e.equation, e.name, e.dims))


def expand_stateful(
    model: ir.Model, space: Space | None = None, orders: Mapping[str, int] | None = None
) -> Expanded:
    """Pass 3: the expanded IR of a model whose names :func:`resolve_names` checked.

    ``space`` holds the dimensions of a model that has any (:func:`moniac.core.dims.check_dims`);
    the hidden elements get theirs and are added to it. ``orders`` are the values that a
    run gives to constants which calls name as their order, in place of the model's
    (SEM-RUN-2).

    Every stateful call becomes hidden elements (see the module docstring), every random
    call gets a site, ``WITH_LOOKUP`` tables become hidden lookups, and every stock gets
    its rate: its own (``INTEG``) or inflows minus outflows.
    """
    constants: dict[str, Any] = {
        e.name: e.values if e.value is None else e.value
        for e in model.elements
        if e.kind == "const" and (e.value is not None or e.values)
    }
    constants.update(orders or {})
    lookups = {e.name for e in model.elements if e.kind == "lookup"}
    state = _State(constants, lookups, space if space else None, check_macros(model))
    out = [e for e in model.elements if e.kind in ("const", "data", "lookup")]
    for e in model.elements:
        if e.kind in ("aux", "flow"):
            expanded = _expand_element(state, e)
            out.extend(state.take())
            out.append(expanded)
    inflows, outflows = wiring(model)
    stocks = [e for e in model.elements if e.kind == "stock"]
    rates: dict[str, ir.Expr] = {}
    for e in stocks:
        if e.rate is not None:
            rates[e.name] = state.expand(e.rate, e.name, e.dims)
        else:
            rates[e.name] = net_flow(inflows[e.name], outflows[e.name])
    for e in stocks:
        init = e.equation if e.equation is not None or e.cases or e.values else _num(0)
        out.append(replace(e, equation=init, rate=rates[e.name]))
    out.extend(state.take())
    return Expanded(
        replace(model, elements=tuple(out)), tuple(state.calls), tuple(state.orders), state.hidden
    )
