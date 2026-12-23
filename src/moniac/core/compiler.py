"""Compile a :class:`~moniac.core.model.Model` into plain Python code.

Steps
-----
1. Lower the model to its IR (:meth:`Model.to_ir`): every equation becomes an
   expression tree, checked against a whitelist (:mod:`moniac.core.expr`).
2. Run the passes of :mod:`moniac.core.passes` on the IR: resolve names (with close
   matches for typos), expand stateful built-ins (``SMOOTH``, ``DELAY3``, ``TREND`` ...)
   into hidden stocks and auxiliaries exactly as Vensim defines them, and order the
   equations, which also finds algebraic loops.
   A model with named dimensions is checked in between
   (:func:`moniac.core.dims.check_dims`): every equation must fit the dimensions of its
   variable.
3. Generate one Python function from the expanded IR that computes all rates for a
   given state. A variable with dimensions is an array with one axis for each of them,
   after the axis of the runs of an ensemble; operands are laid out by the names of
   their dimensions before NumPy combines them. The generated source is kept in :attr:`CompiledModel.sources` so
   learners can read exactly what the simulator does.
"""

from __future__ import annotations

import ast
import math
from collections import OrderedDict
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from functools import cached_property
from types import CodeType
from typing import Any

import numpy as np

from .. import ir
from ..errors import (
    DimensionError,
    EquationError,
    ModelError,
    UndefinedNameError,
    shown_text,
)
from ..i18n import msg
from ..ir.nodes import binary_op, chain, checked_name, code_name, compare_op, number_ast
from . import functions as F
from .dims import REDUCERS, Space, check_dims, compiling, not_too_deep, union
from .expr import reserved_kind
from .lowering import model_to_ir
from .passes import (
    EVAL_KINDS,
    STOCK_KINDS,
    Order,
    did_you_mean,
    node_kind,
    resolve_names,
    sort_equations,
    wiring,
)
from .stateful import (
    STATEFUL_EXPANDERS,
    Expanded,
    expand_stateful,
    order_error,
    order_number,
)

__all__ = [
    "EVAL_KINDS",
    "STATEFUL_EXPANDERS",
    "STOCK_KINDS",
    "CompiledModel",
    "Node",
    "did_you_mean",
]

_RESERVED_CODE = {
    "time": "t",
    "dt": "_DT",
    "t0": "_T0",
    "t1": "_T1",
    "saveper": "_SAVEPER",
    "pi": "_PI",
    "inf": "_INF",
}


#: How many forms of a model with other orders :meth:`CompiledModel.with_orders` keeps,
#: and the most hidden elements of one that it keeps: a form at the limit of FN-STATE-2
#: takes hundreds of megabytes.
KEPT_FORMS, KEPT_HIDDEN = 8, 1000


@dataclass
class Node:
    """A compiled variable (user-defined or hidden), read from the expanded IR.

    ``kind`` is one of ``stock flow aux data const cexpr hstock haux dfixed sample ainit
    conveyor queue`` (see :func:`moniac.core.passes.node_kind`); the trees are IR
    expressions.
    """

    name: str
    kind: str
    expr: ir.Expr | None = None
    init: ir.Expr | None = None
    rate: ir.Expr | None = None
    owner: str | None = None
    site: int | None = None
    df_input: ir.Expr | None = None
    df_delay: ir.Expr | None = None
    df_init: ir.Expr | None = None
    user: bool = True
    dims: tuple[str, ...] = ()
    cases: tuple[ir.Case, ...] = ()
    values: tuple[float, ...] = ()


def _node(e: ir.Element, kind: str) -> Node:
    node = Node(e.name, kind, owner=e.owner, user=e.owner is None)
    node.dims, node.cases, node.values = e.dims, e.cases, e.values
    if kind in STOCK_KINDS:
        node.init, node.rate = e.equation, e.rate
    elif kind == "dfixed":
        assert isinstance(e.equation, ir.Call)
        node.site = e.equation.site
        node.df_input, node.df_delay, node.df_init = e.equation.args
    else:
        node.expr = e.equation
        if kind in ("sample", "ainit", "conveyor", "queue"):
            assert isinstance(e.equation, ir.Call)
            node.site = e.equation.site
    return node


class CompiledModel:
    """A model turned into generated Python functions.

    Use :meth:`simulate` (normally through :meth:`Model.run`) to run it.

    Attributes
    ----------
    ir:
        The model's IR as the compiler read it (without data values or metadata).
    expanded:
        The expanded IR and the stateful calls it came from (:mod:`moniac.core.stateful`).
    order:
        The evaluation order (:class:`moniac.core.passes.Order`).
    space:
        The model's dimensions and those of every element, hidden ones included
        (:class:`moniac.core.dims.Space`); false for a model without dimensions.
    columns:
        The names of the columns of a run: ``record_names``, with a variable that has
        dimensions as one column for each element, ``population[seoul,0-14]``.
    state_names:
        The names of the values of the state: ``stock_names`` written out the same way.
    """

    def __init__(self, model, orders: Mapping[str, int] | None = None):
        self.model = model
        self._forms: OrderedDict[tuple, CompiledModel] = OrderedDict()
        # Python functions the equations call (moniac.vectorize), by name
        self.functions: dict = dict(getattr(model, "functions", None) or {})
        self.sources: dict[frozenset, str] = {}
        self._factories: dict[frozenset, Callable] = {}
        self.ir: ir.Model = model_to_ir(model, full=False)
        resolve_names(self.ir, self.functions)
        self.space: Space = check_dims(self.ir)
        self.expanded: Expanded = expand_stateful(self.ir, self.space, orders)
        if self.space:  # with the hidden elements, before a column of a variable is named
            self.space.check_values(self.expanded.model.elements)
        self.order: Order = sort_equations(self.expanded.model)
        self._read(self.expanded.model)

    def _read(self, expanded: ir.Model) -> None:
        """The attributes the code generator and the analyses use."""
        self.inflows, self.outflows = wiring(self.ir)
        self.nodes: dict[str, Node] = {}
        self.lookups: dict[str, F.LookupTable] = {}
        for e in expanded.elements:
            kind = node_kind(e)
            if kind is None:
                if not e.points:  # a table from a document that gave it no points
                    raise ModelError(msg("lookup_no_points", name=e.name))
                self.lookups[e.name] = F.LookupTable(e.points, e.extrapolate)
            else:
                self.nodes[e.name] = _node(e, kind)
        self.stock_names = [n for n, v in self.nodes.items() if v.kind == "stock"] + [
            n for n, v in self.nodes.items() if v.kind == "hstock"
        ]
        self.user_stocks = [n for n, v in self.nodes.items() if v.kind == "stock"]
        self.record_names = [
            e.name for e in self.ir.elements if e.kind in ("stock", "flow", "aux", "data")
        ]
        self.eval_order = list(self.order.step)
        self.init_order = list(self.order.initial)
        self.const_order = list(self.order.constants)
        self.dfixed = [n for n, v in self.nodes.items() if v.kind == "dfixed"]
        self.samples = [n for n, v in self.nodes.items() if v.kind == "sample"]
        self.conveyors = [n for n, v in self.nodes.items() if v.kind == "conveyor"]
        self.queues = [n for n, v in self.nodes.items() if v.kind == "queue"]
        self.columns: list[str] = list(self.record_names)
        self.state_names: list[str] = list(self.stock_names)
        if self.space:
            self.columns = [c for n in self.record_names for c in self.space.columns(n)]
            self.state_names = [c for n in self.stock_names for c in self.space.columns(n)]

    # ------------------------------------------------------------------
    # the orders that a run gives
    # ------------------------------------------------------------------
    @cached_property
    def orders(self) -> dict[str, int]:
        """The constants that calls of ``SMOOTHN`` and ``DELAYN`` name as their order,
        each with the order that this form was compiled for."""
        return {use.constant: use.order for use in self.expanded.orders}

    def with_orders(self, orders: Mapping[str, int]) -> CompiledModel:
        """The form of the model for other orders (SEM-RUN-2): an order is a number of
        hidden stocks, so each has code of its own. This one is unchanged."""
        if all(self.orders[n] == order for n, order in orders.items()):
            return self
        key = tuple(sorted(orders.items()))
        form = self._forms.get(key)
        if form is None:
            try:
                form = CompiledModel(self.model, orders)
            except RecursionError:
                raise EquationError(msg("model_deep")) from None
            if form.expanded.hidden <= KEPT_HIDDEN:
                self._forms[key] = form
                if len(self._forms) > KEPT_FORMS:
                    self._forms.popitem(last=False)
        else:
            self._forms.move_to_end(key)
        return form

    def _order(self, name: str, value: Any) -> int:
        """The order that ``value`` gives as the constant ``name``, or the error of it."""
        n = order_number(value)
        if n is None:
            use = next(u for u in self.expanded.orders if u.constant == name)
            raise order_error(name, use.function, use.owner, value)
        return n

    def run_orders(
        self, values: Mapping[str, Any], dynamic: Mapping[str, Any], size: int | None = None
    ) -> list[tuple[dict[str, int], np.ndarray | None]]:
        """The orders of a run with the constants ``values`` (:meth:`with_orders`).

        A single run has one entry. An ensemble has one for each combination of orders
        among its ``size`` members, with the positions of the members that have it, or
        None for all of them. The entry with the most stages comes first, so that a
        number above the limit of FN-STATE-2 is an error before anything is computed.
        A constant that is an order cannot vary in time.
        """
        for use in self.expanded.orders:
            if use.constant in dynamic:
                name = shown_text(use.constant)
                raise ModelError(msg("order_time", name=name, function=use.function))
        common: dict[str, int] = {}
        varied: dict[str, list[int]] = {}
        for name in self.orders:
            value = values[name]
            if size is not None and np.ndim(value) > len(self.nodes[name].dims):
                varied[name] = [self._order(name, v) for v in value]
            else:
                common[name] = self._order(name, value)
        if not varied:
            return [(common, None)]
        groups: dict[tuple[int, ...], list[int]] = {}
        for i, combination in enumerate(zip(*varied.values())):
            groups.setdefault(combination, []).append(i)
        found = [({**common, **dict(zip(varied, c))}, np.array(at)) for c, at in groups.items()]
        if len(found) == 1:
            return [(found[0][0], None)]
        uses = self.expanded.orders
        return sorted(found, key=lambda x: -sum(x[0][u.constant] * u.each for u in uses))

    def families(self) -> dict[str, tuple[str, ...]]:
        """The recorded variables that have dimensions, each with its dimensions."""
        if not self.space:
            return {}
        return {n: self.nodes[n].dims for n in self.record_names if self.nodes[n].dims}

    def layout(self, names: list[str]) -> tuple[tuple[int, int, tuple[int, ...]], ...]:
        """Where the values of ``names`` sit in one packed array: ``(start, stop, shape)``
        for each."""
        out, start = [], 0
        for n in names:
            shape = self.space.shape(self.nodes[n].dims)
            stop = start + self.space.size(self.nodes[n].dims)
            out.append((start, stop, shape))
            start = stop
        return tuple(out)

    @cached_property
    def user_trees(self) -> dict[str, ast.AST]:
        """The equations of the auxiliaries, flows and ``INTEG`` stocks as Python syntax
        trees, before expansion (for :mod:`moniac.analysis.loops` and the diagrams)."""
        out: dict[str, ast.AST] = {}
        for e in self.ir.elements:
            if e.kind in ("aux", "flow") and e.cases:
                # an element defined part by part: its equations together, as a tuple
                parts = [ir.to_ast(c.equation) for c in e.cases]
                out[e.name] = ast.Tuple(elts=parts, ctx=ast.Load())
            elif e.kind in ("aux", "flow") and e.equation is not None:
                out[e.name] = ir.to_ast(e.equation)
        for e in self.ir.elements:
            if e.kind == "stock" and e.rate is not None:
                out[e.name] = ir.to_ast(e.rate)
        return out

    def user_parts(self, name: str) -> list[tuple[ast.AST, tuple[str, ...]]]:
        """The equations that define ``name`` in :attr:`user_trees`, each with the
        dimensions of its value: one equation, or one for each part of a variable
        defined part by part."""
        tree = self.user_trees[name]
        e = next(x for x in self.ir.elements if x.name == name)
        if e.cases and e.kind in ("aux", "flow") and isinstance(tree, ast.Tuple):
            return [
                (part, self.space.case_dims(name, case.subs))
                for part, case in zip(tree.elts, e.cases)
            ]
        return [(tree, e.dims)]

    # ------------------------------------------------------------------
    # code generation
    # ------------------------------------------------------------------
    def code(
        self, tree: ir.Expr | ast.AST | None, dims: tuple[str, ...] = (), fill: bool = False
    ) -> str:
        """Python source for an IR expression (or a checked Python syntax tree), as the
        generated functions use it.

        In a model with dimensions, ``dims`` are the dimensions of the variable the
        expression is for: the code lays the value out along them, and with ``fill``
        it has one value for every element.
        """
        assert tree is not None, "a compiled node is missing its equation"
        if isinstance(tree, ast.AST):
            tree = ir.from_ast(tree)
        if not self.space:
            return ast.unparse(_CodeGen(self).visit(tree))
        return ast.unparse(_DimCodeGen(self, dims).fitted(tree, fill))

    def argument(self, tree: ir.Expr | None, dims: tuple[str, ...] = (), fill: bool = False) -> str:
        """:meth:`code` for the argument of a function: a written number is a double
        there (SEM-VAL-1)."""
        return self.code(None if tree is None else _argument(tree), dims, fill)

    def value(self, tree: ir.Expr | None, dims: tuple[str, ...] = (), fill: bool = False) -> str:
        """Python source for the whole value of a variable, which is a double also when
        the equation is one number (SEM-VAL-1). A variable with ``dims`` has an array of
        doubles, with one value for every element when ``fill`` is set."""
        assert tree is not None, "a compiled node is missing its equation"
        if not self.space:
            return ast.unparse(_CodeGen(self).value(tree))
        return ast.unparse(_DimCodeGen(self, dims).fitted(tree, fill, whole=True))

    def compile_expr(
        self,
        tree: ir.Expr | ast.AST,
        filename: str = "<moniac expr>",
        dims: tuple[str, ...] = (),
    ) -> CodeType:
        """A code object for one equation tree, for ``eval`` in :meth:`namespace`.

        Variables are read as ``v_<name>`` and lookups as ``_lk_<name>``; the caller puts
        them in the namespace. :mod:`moniac.analysis.loops` uses it to evaluate single
        equations. ``dims`` are the dimensions of the variable the equation defines.
        """
        with compiling():
            return compile(self.code(tree, dims, fill=bool(dims)), filename, "eval")

    def value_code(self, name: str, tree: ir.Expr | None = None) -> str:
        """The code of the value of ``name`` from its equation (or ``tree``), its parts
        or its numbers."""
        node = self.nodes[name]
        if node.values:
            return f"_V_{code_name(name)}"
        if node.cases:
            parts = []
            for case in node.cases:
                index = self.space.case_index(name, case.subs)
                stay = self.space.case_dims(name, case.subs)
                picked = ", ".join("None" if isinstance(i, slice) else str(i) for i in index)
                shape = self.space.shape(stay)
                parts.append(f"(({picked},), {self.code(case.equation, stay, fill=True)}, {shape})")
            shape = self.space.shape(node.dims)
            return f"_F__CASES({shape}, ({', '.join(parts)},))"
        return self.value(tree if tree is not None else node.expr, node.dims, fill=bool(node.dims))

    def _kept(self, node: Node, method: str, args: list[ir.Expr]) -> str:
        """The statement for a value that the run context keeps: ``_ctx.method(site, ...)``."""
        codes = ", ".join(self.argument(a, node.dims) for a in args)
        value = f"_as_float(_ctx.{method}({node.site}, {codes}))"
        if node.dims:
            value = f"_F__FILL({value}, {self.space.shape(node.dims)})"
        return f"v_{code_name(node.name)} = {value}"

    def _stmt(self, name: str, init: bool = False) -> str:
        """The statement that computes ``name``: at a step, or with ``init`` while the
        initial values are computed."""
        node = self.nodes[name]
        var = "v_" + code_name(name)
        if node.kind == "ainit":
            assert isinstance(node.expr, ir.Call)
            active, initial = node.expr.args
            tree = initial if init else active
            return f"{var} = {self.value(tree, node.dims, fill=bool(node.dims))}"
        if node.kind == "conveyor":
            assert isinstance(node.expr, ir.Call)
            return self._kept(node, "conveyor_out", list(node.expr.args[1:3]))
        if node.kind == "queue":
            assert isinstance(node.expr, ir.Call)
            return self._kept(node, "queue_out", list(node.expr.args))
        if node.kind in STOCK_KINDS:
            if node.dims:
                return f"{var} = {self.value_code(name, node.init)}"
            return f"{var} = _as_float({self.code(node.init)})"
        if node.kind == "data":
            return f"{var} = _as_float(_dy_{code_name(name)}(t))"
        if node.kind == "dfixed":
            delay = self.argument(node.df_delay, node.dims)
            before = self.argument(node.df_init, node.dims)
            value = f"_as_float(_ctx.df_get({node.site}, t, {delay}, {before}))"
            if node.dims:
                value = f"_F__FILL({value}, {self.space.shape(node.dims)})"
            return f"{var} = {value}"
        if node.kind == "sample":
            assert isinstance(node.expr, ir.Call)
            args = ", ".join(self.argument(a, node.dims) for a in node.expr.args)
            value = f"_as_float(_ctx.sample({node.site}, {args}))"
            if node.dims:
                value = f"_F__FILL({value}, {self.space.shape(node.dims)})"
            return f"{var} = {value}"
        return f"{var} = {self.value_code(name)}"

    def _deps(self, name: str) -> list[str]:
        node = self.nodes[name]
        trees = [c.equation for c in node.cases] if node.cases else [node.expr]
        return [n for t in trees if t is not None for n in ir.names(t) if n in self.nodes]

    @not_too_deep(EquationError, "model_deep")
    def source(self, dynamic: frozenset = frozenset()) -> str:
        """Generated Python source for the given set of time-varying inputs."""
        consts = [n for n, v in self.nodes.items() if v.kind == "const"]
        dyn = set(dynamic)
        dyn_literal = [n for n in consts + self.const_order if n in dyn]
        dyn_computed = []
        for c in self.const_order:
            if c in dyn:
                continue
            if any(d in dyn for d in self._deps(c)):
                dyn.add(c)
                dyn_computed.append(c)
        data_vars = [n for n, v in self.nodes.items() if v.kind == "data"]
        L = ["def __factory(_p, _lk, _dyn, _ctx):"]
        # doubles, so arithmetic on them follows IEEE rules (SEM-VAL-1)
        L.append(
            "    _DT, _T0, _T1, _SAVEPER = _np.float64((_ctx.dt, _ctx.t0, _ctx.t1, _ctx.saveper))"
        )
        L.append(f"    _PI = _np.float64({math.pi!r})")
        L.append("    _INF = _np.float64(_np.inf)")
        # lookups first: a computed constant may call one (LANG-DEF-6)
        for lk in self.lookups:
            L.append(f"    _lk_{code_name(lk)} = _lk[{lk!r}]")
        # whoever calls hands over the constants and the time: doubles from here on
        for c in consts:
            if c not in dyn:
                L.append(f"    v_{code_name(c)} = _as_float(_p[{c!r}])")
        for c in self.const_order:
            if c not in dyn:
                given = f"_as_float(_p[{c!r}]) if {c!r} in _p"
                L.append(f"    v_{code_name(c)} = {given} else ({self.value_code(c)})")
        for d in dyn_literal + data_vars:
            L.append(f"    _dy_{code_name(d)} = _dyn[{d!r}]")
        per_time = [f"v_{code_name(c)} = _as_float(_dy_{code_name(c)}(t))" for c in dyn_literal]
        per_time += [f"v_{code_name(c)} = {self.value_code(c)}" for c in dyn_computed]
        packed = bool(self.space)
        state = self.layout(self.stock_names) if packed else ()
        L.append("    def __init(t):")
        L.append("        t = _as_float(t)")
        L.extend("        " + s for s in per_time)
        L.extend("        " + self._stmt(n, init=True) for n in self.init_order)
        stocks = ", ".join("v_" + code_name(s) for s in self.stock_names)
        if packed:
            # one array for the state: a row for every element of every stock
            L.append(f"        return _F__PACK(_ctx, {state!r}, ({stocks}{',' if stocks else ''}))")
        else:
            L.append(f"        return [{stocks}]")
        L.append("    def __eval(t, _s):")
        L.append("        t = _as_float(t)")
        if packed:
            for s, (start, stop, shape) in zip(self.stock_names, state):
                if shape:
                    L.append(
                        f"        v_{code_name(s)} = _F__UNPACK(_s, {start}, {stop}, {shape!r})"
                    )
                else:
                    L.append(f"        v_{code_name(s)} = _s[{start}]")
        elif self.stock_names:
            L.append(f"        {stocks}, = _s")
        L.extend("        " + s for s in per_time)
        L.extend("        " + self._stmt(n) for n in self.eval_order)
        for n in self.dfixed:
            node = self.nodes[n]
            put = self.argument(node.df_input, node.dims, fill=bool(node.dims))
            L.append(f"        if _ctx.primary: _ctx.df_put({node.site}, {put})")
        for n in self.samples:
            L.append(f"        if _ctx.primary: _ctx.hold({self.nodes[n].site}, v_{code_name(n)})")
        for n in self.conveyors + self.queues:
            node = self.nodes[n]
            assert isinstance(node.expr, ir.Call)
            taken = [node.expr.args[0]]
            if node.kind == "conveyor":
                taken.append(node.expr.args[3])
            codes = ", ".join(self.argument(a, node.dims) for a in taken)
            method = "conveyor_in" if node.kind == "conveyor" else "queue_in"
            L.append(
                f"        if _ctx.primary: _ctx.{method}({node.site}, {codes}, v_{code_name(n)})"
            )
        rates = ", ".join(
            self.code(self.nodes[s].rate, self.nodes[s].dims) for s in self.stock_names
        )
        recs = ", ".join("v_" + code_name(r) for r in self.record_names)
        if packed:
            records = self.layout(self.record_names)
            L.append(
                f"        return _F__PACK(_ctx, {state!r}, ({rates}{',' if rates else ''})), "
                f"_F__PACK(_ctx, {records!r}, ({recs}{',' if recs else ''}))"
            )
        else:
            L.append(f"        return [{rates}], ({recs}{',' if recs else ''})")
        L.append("    return __init, __eval")
        return "\n".join(L) + "\n"

    def step_features(self) -> list[str]:
        """Step-based features that rule out adaptive solvers (empty list = none): what
        the equations use, the hidden ones of modules, macros and functions included."""
        trees = [t for e in self.expanded.model.elements for t in e.equations()]
        called = {c.func for t in trees for c in ir.calls(t)} - set(self.lookups)
        kinds = {F.BUILTINS[up].kind for f in called if (up := F.canonical(f, hidden=True))}
        found = []
        if any(reserved_kind(name) == "dt" for t in trees for name in ir.names(t)):
            found.append("TIME_STEP")
        if self.samples:
            found.append("SAMPLE_IF_TRUE")
        if "random" in kinds:
            found.append("random functions")
        if self.dfixed:
            found.append("DELAY_FIXED")
        if self.conveyors:
            found.append("DELAY_CONVEYOR")
        if self.queues:
            found.append("QUEUE_FIFO")
        return found

    def factory(self, dynamic: frozenset = frozenset()) -> Callable[..., tuple[Callable, Callable]]:
        """Compiled factory ``f(params, lookups, dynamic, ctx) -> (init, eval)``."""
        key = frozenset(dynamic)
        fn = self._factories.get(key)
        if fn is None:
            namespace = self.namespace()
            try:
                src = self.source(key)
                code = compile(src, f"<moniac model {self.model.name!r}>", "exec")
            except (RecursionError, SyntaxError, MemoryError):
                # a sum of hundreds of terms, or calls hundreds of levels deep
                raise EquationError(msg("model_deep")) from None
            exec(code, namespace)  # noqa: S102
            fn = _quiet(namespace["__factory"])
            self._factories[key] = fn
            self.sources[key] = src
        return fn

    def namespace(self) -> dict:
        """Globals for generated code: the built-ins and the model's Python functions."""
        ns = F.namespace()
        for name, fn in self.functions.items():
            ns["_U_" + name] = fn.evaluate
        for name, node in self.nodes.items():
            if node.values and node.kind in STOCK_KINDS:  # initial values given as numbers
                shape = self.space.shape(node.dims)
                ns["_V_" + code_name(name)] = np.array(node.values, dtype=float).reshape(shape)
        return ns


def _quiet(factory: Callable) -> Callable:
    """``factory`` with NumPy's floating-point warnings off while it computes the
    constants: a constant of 1 / 0 is an infinity, reported with the run's values
    (SEM-VAL-1, SEM-VAL-2)."""

    def run(*args):
        with np.errstate(all="ignore"):
            return factory(*args)

    return run


def _name(identifier: str) -> ast.Name:
    return ast.Name(id=identifier, ctx=ast.Load())


def _call(func: str, args: list[ast.expr]) -> ast.Call:
    return ast.Call(func=_name(func), args=args, keywords=[])


def _literal(expr: ir.Expr) -> bool:
    """True for arithmetic on number literals alone (``1 / 0``, ``(-8) ** (1 / 3)``)."""
    if isinstance(expr, ir.Number):
        return True
    if isinstance(expr, ir.Unary):
        return expr.op != "not" and _literal(expr.operand)
    if isinstance(expr, ir.Binary):
        return expr.op not in ("and", "or") and _literal(expr.left) and _literal(expr.right)
    return False


def _double_value(value: int | float) -> int | float:
    """``value``, or an infinity for a whole number too large for a double (``1`` and
    400 zeros), as the double nearest to it (SEM-VAL-1)."""
    try:
        float(value)
    except OverflowError:
        return math.inf if value > 0 else -math.inf
    return value


def _written(expr: ir.Expr) -> float | None:
    """The double that a written number is, with the signs in front of it, or None for
    any other expression. ``-0`` is the whole number 0, whose double has no sign."""
    minus = False
    while isinstance(expr, ir.Unary) and expr.op in ("-", "+"):
        minus ^= expr.op == "-"
        expr = expr.operand
    if not isinstance(expr, ir.Number):
        return None
    value = float(_double_value(expr.value))
    return -value if minus and (value != 0 or isinstance(expr.value, float)) else value


def _argument(expr: ir.Expr) -> ir.Expr:
    """``expr`` as the argument of a function: a written number is a double there."""
    number = _written(expr)
    return expr if number is None else ir.Number(number)


def _double(code: ast.expr) -> ast.expr:
    """``_np.float64(code)``: a literal that computes as an IEEE double."""
    func = ast.Attribute(value=_name("_np"), attr="float64", ctx=ast.Load())
    return ast.Call(func=func, args=[code], keywords=[])


def _as_double(code: ast.expr) -> ast.expr:
    """``_as_float(code)``: the value of ``code`` as a double, whatever it computes."""
    return _call("_as_float", [code])


# NumPy gives a double from these for doubles and for the literals of an equation, so
# their result is used as it is. Every other call may hand back one of its arguments (a
# literal of Python: MAX(0, x)), a truth value (AND) or a whole number (ABS(-3)).
_GIVES_DOUBLE = frozenset(
    {
        "EXP",
        "LN",
        "LOG",
        "LOG10",
        "SQRT",
        "SIN",
        "COS",
        "TAN",
        "ARCSIN",
        "ARCCOS",
        "ARCTAN",
        "TANH",
        "POWER",
    }
)
_LOGICAL = frozenset({"AND", "OR", "NOT"})


class _CodeGen:
    """Turn an IR expression into the Python syntax tree of the generated code.

    The code that :meth:`visit` returns computes an IEEE double (an array of doubles in
    an ensemble) or is a number literal: a variable, a call, a comparison and a logical
    operation are doubles, so an operation that has one of them on either side follows
    IEEE rules, and :meth:`visit` makes a double of the left side where both sides are
    literals. :meth:`value` covers an equation that is one literal (SEM-VAL-1). A truth
    value is the double 1 or 0 (SEM-VAL-3); only where a value is just tested for being
    true, in :meth:`truth`, does it stay what Python and NumPy make of it.
    """

    def __init__(self, comp: CompiledModel):
        self.comp = comp

    def value(self, expr: ir.Expr) -> ast.expr:
        """Code for the whole value of a variable: a double even for one literal."""
        code = self.visit(expr)
        return _double(code) if ir.literal_number(expr) is not None else code

    def argument(self, expr: ir.Expr) -> ast.expr:
        """Code for the argument of a function: a written number reaches it as a double,
        as every other value does (SEM-VAL-1)."""
        return self.visit(_argument(expr))

    def truth(self, expr: ir.Expr) -> ast.expr:
        """Code for a value that is only tested for being true (the condition of
        ``IF_THEN_ELSE``, an operand of ``and``, ``or`` and ``not``)."""
        if isinstance(expr, ir.Compare):
            return self.compare(expr)
        if isinstance(expr, ir.Unary) and expr.op == "not":
            return _call("_F_NOT", [self.truth(expr.operand)])
        if isinstance(expr, ir.Binary) and expr.op in ("and", "or"):
            return self.logical(expr)
        if isinstance(expr, ir.Call):
            return self.call(expr, tested=True)
        return self.visit(expr)

    def logical(self, expr: ir.Binary) -> ast.expr:
        fn = "_F_AND" if expr.op == "and" else "_F_OR"
        return _call(fn, [self.truth(v) for v in chain(expr.op, expr)])

    def visit(self, expr: ir.Expr) -> ast.expr:
        if isinstance(expr, ir.Number):
            value = _double_value(expr.value)
            if math.isinf(value):  # as INF, the name the model text uses (LANG-LEX-7)
                inf = _name(_RESERVED_CODE["inf"])
                return ast.UnaryOp(op=ast.USub(), operand=inf) if value < 0 else inf
            return number_ast(value)
        if isinstance(expr, ir.Name):
            rk = reserved_kind(expr.id)
            return _name(_RESERVED_CODE[rk] if rk else "v_" + code_name(checked_name(expr.id)))
        if isinstance(expr, ir.Call):
            return self.call(expr)
        if isinstance(expr, ir.Unary):
            if expr.op == "not":
                return _as_double(self.truth(expr))
            # an operator outside the list is an error, never another operator
            return ast.UnaryOp(op=ir.nodes.unary_op(expr.op), operand=self.visit(expr.operand))
        if isinstance(expr, ir.Binary):
            if expr.op in ("and", "or"):
                return _as_double(self.logical(expr))
            left = self.visit(expr.left)
            if _literal(expr) and ir.literal_number(expr.left) is not None:
                # Python's int and float rules would raise on 1 / 0 or 10 ** 400; a double
                # on the left makes the operation follow IEEE rules (SEM-VAL-1)
                left = _double(left)
            return ast.BinOp(left=left, op=binary_op(expr.op), right=self.visit(expr.right))
        if isinstance(expr, ir.Compare):
            return _as_double(self.compare(expr))
        if isinstance(expr, ir.Conditional):
            args = [self.truth(expr.test), self.argument(expr.then), self.argument(expr.orelse)]
            return _as_double(_call("_F_IF_THEN_ELSE", args))
        raise EquationError(msg("equation_unsupported", owner="?", what=type(expr).__name__))

    def compare(self, expr: ir.Compare) -> ast.expr:
        # a < b < c becomes AND(a < b, b < c); each operand's code appears where it is used
        ir.nodes.check_compare(expr)
        parts: list[ast.expr] = [
            ast.Compare(left=self.visit(a), ops=[compare_op(op)], comparators=[self.visit(b)])
            for a, op, b in zip(expr.operands, expr.ops, expr.operands[1:])
        ]
        return parts[0] if len(parts) == 1 else _call("_F_AND", parts)

    def call(self, expr: ir.Call, tested: bool = False) -> ast.expr:
        """Code for a call; with ``tested`` its value is only tested for being true."""
        fname = expr.func
        up = F.canonical(fname, hidden=expr.site is not None)
        if fname in self.comp.lookups or (fname in self.comp.functions and up is None):
            prefix = "_lk_" if fname in self.comp.lookups else "_U_"
            return _as_double(
                _call(prefix + code_name(fname), [self.argument(a) for a in expr.args])
            )
        if up is None:  # resolve_names lets only known functions through to the model's code
            raise UndefinedNameError(msg("unknown_function", name=fname, owner="?", hint=""))
        # an argument is visited once: twice would double the work at every level of
        # calls inside calls
        if up in _LOGICAL:
            args = [self.truth(a) for a in expr.args]
        elif up == "IF_THEN_ELSE":
            args = [self.truth(a) if i == 0 else self.argument(a) for i, a in enumerate(expr.args)]
        else:
            args = [self.argument(a) for a in expr.args]
        b = F.BUILTINS[up]
        if b.kind == "time":
            args = [_name("t"), _name("_ctx"), *args]
        elif b.kind == "random":
            if expr.site is None:  # the passes number a random call wherever they allow one
                raise EquationError(msg("random_here", name=up, owner="?"))
            args = [_name("t"), _name("_ctx"), ast.Constant(expr.site), *args]
        elif b.kind in ("table", "data"):
            args[0] = _table(expr)
        elif b.kind == "array":  # check_dims refuses these in a model without dimensions
            raise DimensionError(msg("array_no_dims", func=up, owner="?"))
        code = _call("_F_" + up, args)
        return code if up in _GIVES_DOUBLE or (tested and up in _LOGICAL) else _as_double(code)


def _table(call: ir.Call) -> ast.expr:
    """The lookup or the series of the data variable that the first argument of ``call``
    names, as the generated code knows it (``_lk_<name>``, ``_dy_<name>``)."""
    first = call.args[0]
    assert isinstance(first, ir.Name)  # resolve_names checked it
    kind = F.BUILTINS[call.func.upper()].kind
    return _name(("_lk_" if kind == "table" else "_dy_") + code_name(first.id))


def _truth(code: ast.expr, tested: bool) -> ast.expr:
    """The code of a truth value: as it is where it is only tested, else the double 1 or
    0 (SEM-VAL-3)."""
    return code if tested else _as_double(code)


class _DimCodeGen(_CodeGen):
    """The code generator of a model with dimensions.

    Every operand gets the layout of the operation's result: an operand without one of
    its dimensions gets an axis of length 1 there (``_F__AL``), so NumPy combines the
    operands by the names of their dimensions, whatever their order and whether or not
    an axis of runs comes first.

    The values follow the rules of :class:`_CodeGen`. The code of an expression computes
    doubles, an array of them for a value with dimensions, or is a number literal, and a
    truth value is the double 1 or 0 except where it is only tested (SEM-VAL-1,
    SEM-VAL-3).
    """

    def __init__(self, comp: CompiledModel, context: tuple[str, ...] = ()):
        super().__init__(comp)
        self.space = comp.space
        self.context = context
        self.marks: set[str] | None = None

    def fitted(self, expr: ir.Expr, fill: bool = False, whole: bool = False) -> ast.expr:
        """The code of ``expr`` laid out along the dimensions of its variable.

        With ``fill`` the code has one value for every element. With ``whole`` it is the
        whole value of a variable: a double also where the equation is one number.
        """
        code, dims = self.dimmed(expr)
        code = self.align(code, dims, self.context, expr)
        if fill and self.context and not self.full(expr, dims, self.context):
            # _F__FILL makes doubles of what it gets
            return _call("_F__FILL", [code, _shape_ast(self.space.shape(self.context))])
        if whole and ir.literal_number(expr) is not None:
            code = _double(code)
        return code

    def full(self, expr: ir.Expr, dims: tuple[str, ...], target: tuple[str, ...]) -> bool:
        """True when the value of ``expr`` is known to have one value for every element."""
        return dims == target and isinstance(expr, (ir.Name, ir.Subscript))

    def align(
        self, code: ast.expr, dims: tuple[str, ...], target: tuple[str, ...], expr: ir.Expr
    ) -> ast.expr:
        if dims == target or ir.literal_number(expr) is not None:
            return code
        spec = tuple(dims.index(d) if d in dims else -1 for d in target)
        return _call("_F__AL", [code, _shape_ast(spec)])

    def visit(self, expr: ir.Expr) -> ast.expr:
        return self.dimmed(expr)[0]

    def value(self, expr: ir.Expr) -> ast.expr:
        return self.fitted(expr, fill=bool(self.context), whole=True)

    def truth(self, expr: ir.Expr) -> ast.expr:
        return self.dimmed(expr, tested=True)[0]

    def operands(
        self, parts: tuple[ir.Expr, ...], tested: tuple[bool, ...] | bool = False
    ) -> tuple[list[ast.expr], tuple[str, ...]]:
        """The code of several operands, laid out along the dimensions they have together.

        ``tested`` says, for all of them or for each, whether the value is only tested
        for being true.
        """
        flags = (tested,) * len(parts) if isinstance(tested, bool) else tested
        done = [self.dimmed(p, t) for p, t in zip(parts, flags)]
        dims = union(*(d for _, d in done))
        return [self.align(c, d, dims, p) for (c, d), p in zip(done, parts)], dims

    def argued(self, expr: ir.Expr, tested: bool = False) -> tuple[ast.expr, tuple[str, ...]]:
        """:meth:`dimmed` for the argument of a function (:meth:`argument`)."""
        return self.dimmed(expr if tested else _argument(expr), tested)

    def dimmed(self, expr: ir.Expr, tested: bool = False) -> tuple[ast.expr, tuple[str, ...]]:
        """The code of ``expr`` and its dimensions.

        With ``tested`` the value is only tested for being true, and a truth value stays
        what NumPy makes of it.
        """
        if isinstance(expr, ir.Number):
            return super().visit(expr), ()
        if isinstance(expr, ir.Name):
            return super().visit(expr), self.space.of.get(expr.id, ())
        if isinstance(expr, ir.Subscript):
            return self.subscript(expr)
        if isinstance(expr, ir.Call):
            return self.call_dimmed(expr, tested)
        if isinstance(expr, ir.Unary):
            if expr.op == "not":
                code, dims = self.dimmed(expr.operand, tested=True)
                return _truth(_call("_F_NOT", [code]), tested), dims
            code, dims = self.dimmed(expr.operand)
            op = ast.USub() if expr.op == "-" else ast.UAdd()
            return ast.UnaryOp(op=op, operand=code), dims
        if isinstance(expr, ir.Binary):
            if expr.op in ("and", "or"):
                codes, dims = self.operands(tuple(chain(expr.op, expr)), tested=True)
                fn = "_F_AND" if expr.op == "and" else "_F_OR"
                return _truth(_call(fn, codes), tested), dims
            (left, right), dims = self.operands((expr.left, expr.right))
            if _literal(expr) and ir.literal_number(expr.left) is not None:
                left = _double(left)  # arithmetic on literals alone, as in _CodeGen.visit
            return ast.BinOp(left=left, op=binary_op(expr.op), right=right), dims
        if isinstance(expr, ir.Compare):
            codes, dims = self.operands(expr.operands)
            parts: list[ast.expr] = [
                ast.Compare(left=a, ops=[compare_op(op)], comparators=[b])
                for a, op, b in zip(codes, expr.ops, codes[1:])
            ]
            code = parts[0] if len(parts) == 1 else _call("_F_AND", parts)
            return _truth(code, tested), dims
        if isinstance(expr, ir.Conditional):
            parts3 = (expr.test, _argument(expr.then), _argument(expr.orelse))
            codes, dims = self.operands(parts3, tested=(True, False, False))
            return _as_double(_call("_F_IF_THEN_ELSE", codes)), dims
        raise EquationError(msg("equation_unsupported", owner="?", what=type(expr).__name__))

    def subscript(self, expr: ir.Subscript) -> tuple[ast.expr, tuple[str, ...]]:
        index, stay, marked = self.space.resolve(expr, "?")
        if self.marks is not None:
            self.marks.update(marked)
        code = super().visit(expr.value)
        if all(i is None for i in index):
            return code, stay
        items: list[ast.expr] = [ast.Constant(Ellipsis)]
        items += [ast.Slice() if i is None else ast.Constant(i) for i in index]
        picked = ast.Subscript(
            value=code, slice=ast.Tuple(elts=items, ctx=ast.Load()), ctx=ast.Load()
        )
        return picked, stay

    def reduction(self, up: str, expr: ir.Call) -> tuple[ast.expr, tuple[str, ...]]:
        outer, context = self.marks, self.context
        self.marks, self.context = set(), ()
        arg = expr.args[0]
        code, dims = self.argued(arg)
        marks, self.marks, self.context = self.marks, outer, context
        if not self.full(arg, dims, dims):
            code = _call("_F__FILL", [code, _shape_ast(self.space.shape(dims))])
        axes = tuple(i - len(dims) for i, d in enumerate(dims) if d in marks)
        stay = tuple(d for d in dims if d not in marks)
        return _as_double(_call("_F_" + up, [code, _shape_ast(axes)])), stay

    def filled(self, expr: ir.Expr, code: ast.expr, dims, target) -> ast.expr:
        """``code`` with one value for every element of ``target``."""
        code = self.align(code, dims, target, expr)
        if self.full(expr, dims, target):
            return code
        return _call("_F__FILL", [code, _shape_ast(self.space.shape(target))])

    def marked(self, parts: tuple[ir.Expr, ...]) -> tuple[list, set[str]]:
        """The code and dimensions of the arguments in which a function reads its
        marks, and the dimensions marked with ``!`` in them."""
        outer, context = self.marks, self.context
        self.marks, self.context = set(), ()
        done = [self.argued(p) for p in parts]
        marks, self.marks, self.context = self.marks, outer, context
        return done, marks

    def selection(self, expr: ir.Call) -> tuple[ast.expr, tuple[str, ...]]:
        """``VECTOR_SELECT``: the selected values over the marked dimensions."""
        done, marks = self.marked(expr.args[:2])
        dims = union(*(d for _, d in done))
        sel, x = (self.filled(p, c, d, dims) for (c, d), p in zip(done, expr.args[:2]))
        axes = tuple(i - len(dims) for i, d in enumerate(dims) if d in marks)
        stay = tuple(d for d in dims if d not in marks)
        missing, have = self.argued(expr.args[2])
        missing = self.align(missing, have, stay, expr.args[2])
        action = ast.Constant(int(ir.literal_number(expr.args[3]) or 0))
        code = _call("_F_VECTOR_SELECT", [sel, x, _shape_ast(axes), missing, action])
        return _as_double(code), stay

    def along(self, up: str, expr: ir.Call) -> tuple[ast.expr, tuple[str, ...]]:
        """A function that works along one dimension and keeps it."""
        axis_dim, _ = self.space.along(expr, "?", set())
        if up == "ALLOCATE_BY_PRIORITY":
            first = expr.args[:2]
            rest = expr.args[-2:]  # the width and the supply; a size between is not used
        else:
            first, rest = expr.args[:1], expr.args[1:]
        done, _ = self.marked(first)
        others = [self.argued(p) for p in rest]
        dims = union(*(d for _, d in done), *(d for _, d in others))
        args = [self.filled(p, c, d, dims) for (c, d), p in zip(done, first)]
        args += [self.align(c, d, dims, p) for (c, d), p in zip(others, rest)]
        args.append(ast.Constant(dims.index(axis_dim) - len(dims)))
        return _as_double(_call("_F_" + up, args)), dims

    def call_dimmed(self, expr: ir.Call, tested: bool = False) -> tuple[ast.expr, tuple[str, ...]]:
        """The code of a call and its dimensions; with ``tested`` its value is only tested
        for being true."""
        fname = expr.func
        hidden = expr.site is not None
        up = None if fname in self.comp.lookups else F.canonical(fname, hidden=hidden)
        if up in REDUCERS:
            return self.reduction(up, expr)
        if up == "ELMCOUNT":
            arg = expr.args[0]
            assert isinstance(arg, ir.Name)
            return _double(ast.Constant(len(self.space.labels[arg.id]))), ()
        if up == "VECTOR_SELECT":
            return self.selection(expr)
        if up in F.ALONG:
            return self.along(up, expr)
        named = up is not None and F.BUILTINS[up].kind in ("table", "data")
        if up in _LOGICAL:
            flags = [True] * len(expr.args)
        else:
            flags = [up == "IF_THEN_ELSE" and i == 0 for i in range(len(expr.args))]
        done = [self.argued(p, t) for p, t in zip(expr.args, flags)]
        if named:  # the first argument names a lookup or a data variable: no value
            done[0] = (_table(expr), ())
        dims = union(*(d for _, d in done))
        random = up is not None and F.BUILTINS[up].kind == "random"
        if random:  # one draw for every element of the equation it is written in
            dims = union(self.context, dims)
        args = [self.align(c, d, dims, p) for (c, d), p in zip(done, expr.args)]
        if fname in self.comp.lookups:
            return _as_double(_call("_lk_" + code_name(fname), args)), dims
        if up is None:
            if fname not in self.comp.functions:  # as in _CodeGen.call
                raise UndefinedNameError(msg("unknown_function", name=fname, owner="?", hint=""))
            return _as_double(_call("_U_" + fname, args)), dims
        b = F.BUILTINS[up]
        if b.kind == "time":
            args = [_name("t"), _name("_ctx"), *args]
        elif b.kind == "random":
            if expr.site is None:  # the passes number a random call wherever they allow one
                raise EquationError(msg("random_here", name=up, owner="?"))
            site: ast.expr = ast.Constant(expr.site)
            if dims:
                site = ast.Tuple(elts=[site, _shape_ast(self.space.shape(dims))], ctx=ast.Load())
            args = [_name("t"), _name("_ctx"), site, *args]
        code = _call("_F_" + up, args)
        if up in _GIVES_DOUBLE or (tested and up in _LOGICAL):
            return code, dims
        return _as_double(code), dims


def _shape_ast(values: tuple[int, ...]) -> ast.expr:
    """A tuple of whole numbers as a literal."""
    return ast.Tuple(elts=[number_ast(v) for v in values], ctx=ast.Load())
