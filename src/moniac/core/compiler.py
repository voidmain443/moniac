"""Compile a :class:`~moniac.core.model.Model` into plain Python code.

Steps
-----
1. Parse every equation into a checked AST (:mod:`moniac.core.expr`).
2. Expand stateful built-ins (``SMOOTH``, ``DELAY3``, ``TREND`` ...) into
   hidden stocks and auxiliaries, exactly as Vensim defines them.
3. Check every name and call; suggest close matches for typos.
4. Order auxiliaries so each is computed after its inputs (this also finds
   algebraic loops), and order the initial-value computation.
5. Generate one Python function that computes all rates for a given state.
   The generated source is kept in :attr:`CompiledModel.sources` so learners
   can read exactly what the simulator does.
"""

from __future__ import annotations

import ast
import copy
import difflib
import heapq
import itertools
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from types import CodeType

from ..errors import AlgebraicLoopError, EquationError, ModelError, UndefinedNameError
from ..i18n import msg
from . import functions as F
from .expr import (
    call_name,
    literal_number,
    literal_points,
    names_and_calls,
    parse_expr,
    reserved_kind,
)

_RESERVED_CODE = {
    "time": "t",
    "dt": "_DT",
    "t0": "_T0",
    "t1": "_T1",
    "saveper": "_SAVEPER",
    "pi": "_PI",
}

STOCK_KINDS = ("stock", "hstock")
EVAL_KINDS = ("flow", "aux", "data", "haux", "dfixed")


@dataclass
class Node:
    """A compiled variable (user-defined or hidden)."""

    name: str
    kind: str  # stock flow aux data const cexpr hstock haux dfixed
    expr: ast.AST | None = None
    init: ast.AST | None = None
    rate: ast.AST | None = None
    owner: str | None = None
    site: int | None = None
    df_input: ast.AST | None = None
    df_delay: ast.AST | None = None
    df_init: ast.AST | None = None
    user: bool = True

    def trees(self, *, init: bool = False, eval_: bool = False):
        """Expression trees that this node's value depends on."""
        if self.kind == "dfixed":
            return [t for t in (self.df_delay, self.df_init) if t is not None]
        if self.kind in STOCK_KINDS:
            if init:
                return [self.init] if self.init is not None else []
            if eval_:
                return []
            return [t for t in (self.init, self.rate) if t is not None]
        if self.kind in ("data", "const"):
            return []
        return [self.expr] if self.expr is not None else []


def _P(text: str) -> ast.AST:
    """Parse internal (already valid) expression text."""
    return ast.parse(text, mode="eval").body


def _src(node: ast.AST) -> str:
    return ast.unparse(node)


def _name(identifier: str) -> ast.Name:
    return ast.Name(id=identifier, ctx=ast.Load())


def did_you_mean(name: str, pool) -> str:
    """A "did you mean ...?" hint with up to three close matches of ``name`` in ``pool``.

    Empty when nothing is close. Error messages about unknown names end with it.
    """
    options = difflib.get_close_matches(name, list(pool), n=3, cutoff=0.6)
    if not options:
        options = [p for p in pool if p.lower() == name.lower()][:3]
    if not options:
        return ""
    return msg("did_you_mean", options=", ".join(f"'{o}'" for o in options))


class CompiledModel:
    """A model turned into generated Python functions.

    Use :meth:`simulate` (normally through :meth:`Model.run`) to run it.
    """

    def __init__(self, model):
        self.model = model
        # Python functions the equations call (moniac.vectorize), by name
        self.functions: dict = dict(getattr(model, "functions", None) or {})
        self.nodes: dict[str, Node] = {}
        self.lookups: dict[str, F.LookupTable] = {}
        self.user_trees: dict[str, ast.AST] = {}
        self.inflows: dict[str, list[str]] = {}
        self.outflows: dict[str, list[str]] = {}
        self.sources: dict[frozenset, str] = {}
        self._factories: dict[frozenset, Callable] = {}
        self._k = itertools.count(1)
        self._site = itertools.count(1)
        self._build()

    # ------------------------------------------------------------------
    # building
    # ------------------------------------------------------------------
    def _add(self, node: Node) -> None:
        self.nodes[node.name] = node

    def _build(self) -> None:
        elements = self.model.elements
        for e in elements.values():
            if e.kind == "lookup":
                self.lookups[e.name] = F.LookupTable(e.points or (), e.extrapolate)
        for e in elements.values():
            if e.kind == "const":
                if e.value is not None:
                    self._add(Node(e.name, "const"))
                else:
                    tree = parse_expr(e.equation, e.name)
                    self._reject_stateful(tree, e.name)
                    self._add(Node(e.name, "cexpr", expr=tree))
            elif e.kind == "data":
                self._add(Node(e.name, "data"))
        for e in elements.values():
            if e.kind in ("aux", "flow"):
                tree = parse_expr(e.equation, e.name)
                self.user_trees[e.name] = tree
                self._add(Node(e.name, e.kind, expr=self._expand(copy.deepcopy(tree), e.name)))
        for e in elements.values():
            if e.kind == "stock":
                init = parse_expr(e.equation if e.equation not in (None, "") else "0", e.name)
                self._reject_stateful(init, e.name)
                self._add(Node(e.name, "stock", init=init))
        self._wire(elements)
        for fname in self.functions:
            if fname in elements:
                raise ModelError(msg("function_clash", name=fname))
        self._validate()
        self.stock_names = [n for n, v in self.nodes.items() if v.kind == "stock"] + [
            n for n, v in self.nodes.items() if v.kind == "hstock"
        ]
        self.user_stocks = [n for n, v in self.nodes.items() if v.kind == "stock"]
        self.record_names = [
            e.name for e in elements.values() if e.kind in ("stock", "flow", "aux", "data")
        ]
        eval_names = [n for n, v in self.nodes.items() if v.kind in EVAL_KINDS]
        self.eval_order = self._toposort(
            eval_names, lambda n: self._deps(n, eval_=True), "algebraic_loop"
        )
        init_names = [n for n, v in self.nodes.items() if v.kind in EVAL_KINDS + STOCK_KINDS]
        self.init_order = self._toposort(
            init_names, lambda n: self._deps(n, init=True), "init_loop"
        )
        cexprs = [n for n, v in self.nodes.items() if v.kind == "cexpr"]
        self.const_order = self._toposort(cexprs, lambda n: self._deps(n), "init_loop")
        self.dfixed = [n for n, v in self.nodes.items() if v.kind == "dfixed"]

    def _wire(self, elements) -> None:
        stocks = {n for n, e in elements.items() if e.kind == "stock"}
        self.inflows = {s: [] for s in stocks}
        self.outflows = {s: [] for s in stocks}
        for e in elements.values():
            if e.kind != "flow":
                continue
            for end, bucket in ((e.target, self.inflows), (e.source, self.outflows)):
                if end is None:
                    continue
                if end not in stocks:
                    raise ModelError(msg("flow_endpoint", flow=e.name, name=end))
                if e.name not in bucket[end]:
                    bucket[end].append(e.name)
        for s in stocks:
            e = elements[s]
            for f in e.inflows:
                if f not in elements or elements[f].kind != "flow":
                    raise ModelError(msg("flow_endpoint", flow=f, name=s))
                if f not in self.inflows[s]:
                    self.inflows[s].append(f)
            for f in e.outflows:
                if f not in elements or elements[f].kind != "flow":
                    raise ModelError(msg("flow_endpoint", flow=f, name=s))
                if f not in self.outflows[s]:
                    self.outflows[s].append(f)
        for s in stocks:
            e = elements[s]
            node = self.nodes[s]
            if e.net is not None:
                if self.inflows[s] or self.outflows[s]:
                    raise ModelError(msg("stock_both", name=s))
                tree = parse_expr(e.net, s)
                self.user_trees[s] = tree
                node.rate = self._expand(copy.deepcopy(tree), s)
            else:
                ins = " + ".join(self.inflows[s]) or "0"
                outs = " + ".join(self.outflows[s]) or "0"
                node.rate = _P(f"({ins}) - ({outs})")

    # ------------------------------------------------------------------
    # stateful functions
    # ------------------------------------------------------------------
    def _reject_stateful(self, tree: ast.AST, owner: str) -> None:
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                if node.func.id in self.lookups:
                    continue
                up = F.canonical(node.func.id)
                if up and F.BUILTINS[up].kind in ("stateful", "special") and up != "WITH_LOOKUP":
                    raise EquationError(msg("stateful_here", name=up, owner=owner))

    def _expand(self, tree: ast.AST, owner: str) -> ast.AST:
        comp = self

        class _Expander(ast.NodeTransformer):
            def visit_Call(self, node):
                self.generic_visit(node)
                fname = call_name(node)
                if fname in comp.lookups:
                    return node
                up = F.canonical(fname)
                if up is None:
                    return node
                b = F.BUILTINS[up]
                comp._check_arity(b, node, owner)
                if b.kind == "stateful":
                    return comp._stateful(up, node.args, owner)
                if up == "WITH_LOOKUP":
                    points = literal_points(node.args[1], owner)
                    name = f"__wl{next(comp._k)}"
                    comp.lookups[name] = F.LookupTable(points)
                    return ast.Call(func=_name(name), args=[node.args[0]], keywords=[])
                if up == "INTEG":
                    raise EquationError(msg("stateful_here", name=up, owner=owner))
                if b.kind == "random":
                    node._moniac_site = next(comp._site)  # pyright: ignore[reportAttributeAccessIssue]
                return node

        return _Expander().visit(tree)

    def _check_arity(self, b: F.Builtin, node: ast.Call, owner: str) -> None:
        n = len(node.args)
        hi = b.max_args
        if n < b.min_args or (hi is not None and n > hi):
            expected = (
                str(b.min_args)
                if hi == b.min_args
                else f"{b.min_args}–{hi if hi is not None else '…'}"
            )
            raise EquationError(msg("arity", name=b.name, expected=expected, got=n, owner=owner))

    def _int_arg(self, node: ast.AST, owner: str, fname: str) -> int:
        value = literal_number(node)
        if value is None and isinstance(node, ast.Name):
            e = self.model.elements.get(node.id)
            if e is not None and e.kind == "const" and e.value is not None:
                value = e.value
        if value is None or value < 1 or int(value) != value:
            raise EquationError(
                msg(
                    "equation_unsupported",
                    owner=owner,
                    what=f"{fname}: order must be a positive whole number",
                )
            )
        return int(value)

    def _stateful(self, up: str, args: list[ast.expr], owner: str) -> ast.expr:
        """Expand one stateful call into hidden nodes; return the expression replacing it."""
        expand = STATEFUL_EXPANDERS.get(up)
        if expand is None:  # pragma: no cover - every stateful built-in has an expander
            raise EquationError(msg("unknown_function", name=up, owner=owner, hint=""))
        return expand(Expansion(self, owner), up, args)

    # ------------------------------------------------------------------
    # validation and ordering
    # ------------------------------------------------------------------
    def _visible_names(self) -> list[str]:
        return [n for n, v in self.nodes.items() if v.user] + list(self.model.lookup_names)

    def _validate(self) -> None:
        for node in list(self.nodes.values()):
            owner = node.owner or node.name
            trees = [node.expr, node.init, node.rate, node.df_input, node.df_delay, node.df_init]
            for tree in trees:
                if tree is None:
                    continue
                names, calls = names_and_calls(tree)
                for nm in names:
                    if reserved_kind(nm):
                        continue
                    if nm in self.lookups:
                        raise ModelError(msg("lookup_as_value", name=nm, owner=owner))
                    if nm not in self.nodes:
                        raise UndefinedNameError(
                            msg(
                                "undefined_name",
                                name=nm,
                                owner=owner,
                                hint=did_you_mean(nm, self._visible_names()),
                            )
                        )
                for call in calls:
                    fname = call_name(call)
                    if fname in self.lookups:
                        if len(call.args) != 1:
                            raise EquationError(
                                msg(
                                    "arity", name=fname, expected=1, got=len(call.args), owner=owner
                                )
                            )
                        continue
                    up = F.canonical(fname)
                    if up is None and fname in self.functions:
                        lo, hi = self.functions[fname].arity
                        n = len(call.args)
                        if n < lo or (hi is not None and n > hi):
                            expected = (
                                str(lo) if hi == lo else f"{lo}–{hi if hi is not None else '…'}"
                            )
                            raise EquationError(
                                msg("arity", name=fname, expected=expected, got=n, owner=owner)
                            )
                        continue
                    if up is None:
                        if fname in self.nodes:
                            raise ModelError(msg("not_a_function", name=fname, owner=owner))
                        raise UndefinedNameError(
                            msg(
                                "unknown_function",
                                name=fname,
                                owner=owner,
                                hint=did_you_mean(fname.upper(), F.PUBLIC_FUNCTIONS),
                            )
                        )
                    b = F.BUILTINS[up]
                    if b.kind in ("stateful", "special"):
                        raise EquationError(msg("stateful_here", name=up, owner=owner))
                    self._check_arity(b, call, owner)
            if node.kind == "cexpr":
                assert node.expr is not None  # a computed constant always has its expression
                names, _ = names_and_calls(node.expr)
                for nm in names:
                    rk = reserved_kind(nm)
                    if rk in ("t0", "t1", "dt", "pi", "saveper"):
                        continue
                    if rk == "time" or self.nodes[nm].kind not in ("const", "cexpr"):
                        raise ModelError(msg("const_depends", name=node.name, dep=nm))

    def _deps(self, name: str, *, init: bool = False, eval_: bool = False) -> list[str]:
        node = self.nodes[name]
        out: list[str] = []
        for tree in node.trees(init=init, eval_=eval_):
            names, _ = names_and_calls(tree)
            out.extend(n for n in names if n in self.nodes)
        return out

    def _toposort(self, names: list[str], deps_fn, err_key: str) -> list[str]:
        index = {n: i for i, n in enumerate(names)}
        deps = {n: {d for d in deps_fn(n) if d in index} for n in names}
        indeg = {n: len(ds) for n, ds in deps.items()}
        users = defaultdict(list)
        for n, ds in deps.items():
            for d in ds:
                users[d].append(n)
        heap = [(index[n], n) for n in names if indeg[n] == 0]
        heapq.heapify(heap)
        order: list[str] = []
        while heap:
            _, n = heapq.heappop(heap)
            order.append(n)
            for m in users[n]:
                indeg[m] -= 1
                if indeg[m] == 0:
                    heapq.heappush(heap, (index[m], m))
        if len(order) < len(names):
            left = {n for n in names if indeg[n] > 0}
            cycle = self._find_cycle(left, deps)
            shown = " → ".join(self._display(n) for n in cycle)
            raise AlgebraicLoopError(msg(err_key, cycle=shown))
        return order

    def _display(self, name: str) -> str:
        node = self.nodes.get(name)
        if node is not None and not node.user and node.owner:
            return f"{node.owner}(…)"
        return name

    @staticmethod
    def _find_cycle(left: set[str], deps: dict[str, set[str]]) -> list[str]:
        start = sorted(left)[0]
        path, seen = [start], {start: 0}
        current = start
        while True:
            nxt = next((d for d in sorted(deps[current]) if d in left), None)
            if nxt is None:
                return path
            if nxt in seen:
                return path[seen[nxt] :] + [nxt]
            seen[nxt] = len(path)
            path.append(nxt)
            current = nxt

    # ------------------------------------------------------------------
    # code generation
    # ------------------------------------------------------------------
    def code(self, tree: ast.AST | None) -> str:
        """Python source for a checked equation tree, as the generated functions use it."""
        assert tree is not None, "a compiled node is missing its equation"
        return ast.unparse(_CodeGen(self).visit(copy.deepcopy(tree)))

    def compile_expr(self, tree: ast.AST, filename: str = "<moniac expr>") -> CodeType:
        """A code object for one equation tree, for ``eval`` in :meth:`namespace`.

        Variables are read as ``v_<name>`` and lookups as ``_lk_<name>``; the caller puts
        them in the namespace. :mod:`moniac.analysis.loops` uses it to evaluate single
        equations.
        """
        return compile(self.code(tree), filename, "eval")

    def _stmt(self, name: str) -> str:
        node = self.nodes[name]
        if node.kind in STOCK_KINDS:
            return f"v_{name} = _as_float({self.code(node.init)})"
        if node.kind == "data":
            return f"v_{name} = _dy_{name}(t)"
        if node.kind == "dfixed":
            return f"v_{name} = _ctx.df_get({node.site}, t, {self.code(node.df_delay)}, {self.code(node.df_init)})"
        return f"v_{name} = {self.code(node.expr)}"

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
        L.append(
            "    _DT = _ctx.dt; _T0 = _ctx.t0; _T1 = _ctx.t1; _SAVEPER = _ctx.saveper; _PI = 3.141592653589793"
        )
        for c in consts:
            if c not in dyn:
                L.append(f"    v_{c} = _p[{c!r}]")
        for c in self.const_order:
            if c not in dyn:
                L.append(
                    f"    v_{c} = _p[{c!r}] if {c!r} in _p else ({self.code(self.nodes[c].expr)})"
                )
        for lk in self.lookups:
            L.append(f"    _lk_{lk} = _lk[{lk!r}]")
        for d in dyn_literal + data_vars:
            L.append(f"    _dy_{d} = _dyn[{d!r}]")
        per_time = [f"v_{c} = _dy_{c}(t)" for c in dyn_literal]
        per_time += [f"v_{c} = {self.code(self.nodes[c].expr)}" for c in dyn_computed]
        L.append("    def __init(t):")
        L.extend("        " + s for s in per_time)
        L.extend("        " + self._stmt(n) for n in self.init_order)
        L.append(f"        return [{', '.join('v_' + s for s in self.stock_names)}]")
        L.append("    def __eval(t, _s):")
        if self.stock_names:
            L.append(f"        {', '.join('v_' + s for s in self.stock_names)}, = _s")
        L.extend("        " + s for s in per_time)
        L.extend("        " + self._stmt(n) for n in self.eval_order)
        for n in self.dfixed:
            node = self.nodes[n]
            L.append(
                f"        if _ctx.primary: _ctx.df_put({node.site}, {self.code(node.df_input)})"
            )
        rates = ", ".join(self.code(self.nodes[s].rate) for s in self.stock_names)
        recs = ", ".join("v_" + r for r in self.record_names)
        L.append(f"        return [{rates}], ({recs}{',' if recs else ''})")
        L.append("    return __init, __eval")
        return "\n".join(L) + "\n"

    def step_features(self, dynamic: frozenset = frozenset()) -> list[str]:
        """Step-based features that rule out adaptive solvers (empty list = none)."""
        body = self.source(frozenset(dynamic)).split("\n", 2)[2]
        found = []
        if "_DT" in body:
            found.append("TIME_STEP (or SAMPLE_IF_TRUE)")
        if "_F_RANDOM" in body or "_F__PINK_WHITE" in body:
            found.append("random functions")
        if self.dfixed:
            found.append("DELAY_FIXED")
        return found

    def factory(self, dynamic: frozenset = frozenset()) -> Callable[..., tuple[Callable, Callable]]:
        """Compiled factory ``f(params, lookups, dynamic, ctx) -> (init, eval)``."""
        key = frozenset(dynamic)
        fn = self._factories.get(key)
        if fn is None:
            src = self.source(key)
            namespace = self.namespace()
            exec(compile(src, f"<moniac model {self.model.name!r}>", "exec"), namespace)  # noqa: S102
            fn = namespace["__factory"]
            self._factories[key] = fn
            self.sources[key] = src
        return fn

    def namespace(self) -> dict:
        """Globals for generated code: the built-ins and the model's Python functions."""
        ns = F.namespace()
        for name, fn in self.functions.items():
            ns["_U_" + name] = fn.evaluate
        return ns


# --------------------------------------------------------------------------
# stateful functions: one expander per function (or family of orders)
# --------------------------------------------------------------------------
class Expansion:
    """The hidden stocks and auxiliaries that one stateful call adds to a compiled model.

    Hidden names start with ``__<k>`` (``k`` counts the stateful calls), so they never
    clash with user names, and they keep the call's owner for error messages.
    """

    def __init__(self, comp: CompiledModel, owner: str):
        self.comp = comp
        self.owner = owner
        self.base = f"__{next(comp._k)}"

    def ref(self, arg: ast.expr, suffix: str) -> ast.expr:
        """``arg`` itself when it is a name or a number, else a hidden auxiliary for it."""
        if isinstance(arg, ast.Name) or literal_number(arg) is not None:
            return arg
        name = f"{self.base}_{suffix}"
        self.haux(name, arg)
        return _name(name)

    def hstock(self, name: str, init: ast.AST, rate: ast.AST) -> None:
        """Add a hidden stock with an initial value and a rate of change."""
        self.comp._add(
            Node(name, "hstock", init=copy.deepcopy(init), rate=rate, owner=self.owner, user=False)
        )

    def haux(self, name: str, expr: ast.AST) -> None:
        """Add a hidden auxiliary."""
        self.comp._add(Node(name, "haux", expr=expr, owner=self.owner, user=False))

    def order(self, up: str, args: list[ast.expr], fixed: dict[str, int]) -> int:
        """The number of stages: fixed by the function's name, or its fourth argument."""
        return fixed.get(up) or self.comp._int_arg(args[3], self.owner, up)


Expander = Callable[[Expansion, str, list[ast.expr]], ast.expr]


def _smooth(ex: Expansion, up: str, args: list[ast.expr]) -> ast.expr:
    """SMOOTH, SMOOTHI, SMOOTH3, SMOOTH3I, SMOOTHN: a chain of first-order smooths."""
    x = ex.ref(args[0], "in")
    tau = ex.ref(args[1], "tau")
    init = x if up in ("SMOOTH", "SMOOTH3") else ex.ref(args[2], "init")
    n = ex.order(up, args, {"SMOOTH": 1, "SMOOTHI": 1, "SMOOTH3": 3, "SMOOTH3I": 3})
    prev = x
    for i in range(1, n + 1):
        s = ex.base if n == 1 else f"{ex.base}_s{i}"
        ex.hstock(s, init, _P(f"({_src(prev)} - {s}) / (({_src(tau)}) / {n})"))
        prev = _name(s)
    return prev


def _delay(ex: Expansion, up: str, args: list[ast.expr]) -> ast.expr:
    """DELAY1, DELAY1I, DELAY3, DELAY3I, DELAYN: a chain of first-order material delays."""
    x = ex.ref(args[0], "in")
    tau = ex.ref(args[1], "tau")
    init = x if up in ("DELAY1", "DELAY3") else ex.ref(args[2], "init")
    n = ex.order(up, args, {"DELAY1": 1, "DELAY1I": 1, "DELAY3": 3, "DELAY3I": 3})
    stage = f"(({_src(tau)}) / {n})"
    inflow = x
    for i in range(1, n + 1):
        s, o = f"{ex.base}_s{i}", f"{ex.base}_o{i}"
        ex.hstock(s, _P(f"({_src(init)}) * {stage}"), _P(f"{_src(inflow)} - {o}"))
        ex.haux(o, _P(f"{s} / {stage}"))
        inflow = _name(o)
    return inflow


def _trend(ex: Expansion, up: str, args: list[ast.expr]) -> ast.expr:
    """TREND: fractional growth rate of the input against its smoothed value."""
    x, avg, g0 = ex.ref(args[0], "in"), ex.ref(args[1], "avg"), ex.ref(args[2], "init")
    base = ex.base
    ex.hstock(
        base,
        _P(f"{_src(x)} / (1 + ({_src(g0)}) * ({_src(avg)}))"),
        _P(f"({_src(x)} - {base}) / ({_src(avg)})"),
    )
    ex.haux(f"{base}_o", _P(f"ZIDZ({_src(x)} - {base}, {base} * ({_src(avg)}))"))
    return _name(f"{base}_o")


def _forecast(ex: Expansion, up: str, args: list[ast.expr]) -> ast.expr:
    """FORECAST: extrapolate the input's trend over a horizon."""
    x, avg, h = ex.ref(args[0], "in"), ex.ref(args[1], "avg"), ex.ref(args[2], "horizon")
    base = ex.base
    ex.hstock(base, x, _P(f"({_src(x)} - {base}) / ({_src(avg)})"))
    ex.haux(
        f"{base}_o",
        _P(f"{_src(x)} * (1 + ZIDZ({_src(x)} - {base}, {base} * ({_src(avg)})) * ({_src(h)}))"),
    )
    return _name(f"{base}_o")


def _initial(ex: Expansion, up: str, args: list[ast.expr]) -> ast.expr:
    """INITIAL: the input's value at the start, held."""
    x = ex.ref(args[0], "in")
    ex.hstock(ex.base, x, _P("0.0"))
    return _name(ex.base)


def _npv(ex: Expansion, up: str, args: list[ast.expr]) -> ast.expr:
    """NPV: present value of a stream, with a discount-factor stock."""
    stream, rate, init, factor = (
        ex.ref(a, s) for a, s in zip(args, ("in", "rate", "init", "factor"))
    )
    base = ex.base
    df = f"{base}_df"
    ex.hstock(df, _P("1.0"), _P(f"-({_src(rate)}) * {df}"))
    ex.hstock(base, init, _P(f"({_src(stream)}) * {df} * ({_src(factor)})"))
    return _name(base)


def _pink_noise(ex: Expansion, up: str, args: list[ast.expr]) -> ast.expr:
    """PINK_NOISE: white noise smoothed by a first-order stock."""
    mean, sd, tau = ex.ref(args[0], "mean"), ex.ref(args[1], "sd"), ex.ref(args[2], "tau")
    seed = args[3] if len(args) > 3 else ast.Constant(0)
    white = ast.Call(func=_name("_PINK_WHITE"), args=[mean, sd, tau, seed], keywords=[])
    white._moniac_site = next(ex.comp._site)  # pyright: ignore[reportAttributeAccessIssue]
    base = ex.base
    ex.haux(f"{base}_w", white)
    ex.hstock(base, mean, _P(f"({base}_w - {base}) / ({_src(tau)})"))
    return _name(base)


def _sample_if_true(ex: Expansion, up: str, args: list[ast.expr]) -> ast.expr:
    """SAMPLE_IF_TRUE: take the input while the condition holds, keep it otherwise."""
    cond, x, init = ex.ref(args[0], "cond"), ex.ref(args[1], "in"), ex.ref(args[2], "init")
    base = ex.base
    ex.hstock(base, init, _P(f"IF_THEN_ELSE({_src(cond)}, ({_src(x)} - {base}) / DT, 0.0)"))
    ex.haux(f"{base}_o", _P(f"IF_THEN_ELSE({_src(cond)}, {_src(x)}, {base})"))
    return _name(f"{base}_o")


def _delay_fixed(ex: Expansion, up: str, args: list[ast.expr]) -> ast.expr:
    """DELAY_FIXED: a pipeline that returns the input exactly ``delay`` time units later."""
    x, d, init = ex.ref(args[0], "in"), ex.ref(args[1], "delay"), ex.ref(args[2], "init")
    ex.comp._add(
        Node(
            ex.base,
            "dfixed",
            owner=ex.owner,
            user=False,
            site=next(ex.comp._site),
            df_input=x,
            df_delay=d,
            df_init=init,
        )
    )
    return _name(ex.base)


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
}


class _CodeGen(ast.NodeTransformer):
    """Rewrite a checked equation AST into executable Python."""

    def __init__(self, comp: CompiledModel):
        self.comp = comp

    def visit_Name(self, node: ast.Name):
        rk = reserved_kind(node.id)
        if rk:
            return _name(_RESERVED_CODE[rk])
        return _name("v_" + node.id)

    def visit_Call(self, node: ast.Call):
        fname = call_name(node)
        args = [self.visit(a) for a in node.args]
        if fname in self.comp.lookups:
            return ast.Call(func=_name("_lk_" + fname), args=args, keywords=[])
        if fname in self.comp.functions and F.canonical(fname) is None:
            return ast.Call(func=_name("_U_" + fname), args=args, keywords=[])
        up = F.canonical(fname)
        assert up is not None  # _validate let only known functions through
        b = F.BUILTINS[up]
        if b.kind == "time":
            args = [_name("t"), _name("_ctx"), *args]
        elif b.kind == "random":
            site = node._moniac_site  # pyright: ignore[reportAttributeAccessIssue]
            args = [_name("t"), _name("_ctx"), ast.Constant(site), *args]
        return ast.Call(func=_name("_F_" + up), args=args, keywords=[])

    def visit_IfExp(self, node: ast.IfExp):
        return ast.Call(
            func=_name("_F_IF_THEN_ELSE"),
            args=[self.visit(node.test), self.visit(node.body), self.visit(node.orelse)],
            keywords=[],
        )

    def visit_BoolOp(self, node: ast.BoolOp):
        fn = "_F_AND" if isinstance(node.op, ast.And) else "_F_OR"
        return ast.Call(func=_name(fn), args=[self.visit(v) for v in node.values], keywords=[])

    def visit_UnaryOp(self, node: ast.UnaryOp):
        if isinstance(node.op, ast.Not):
            return ast.Call(func=_name("_F_NOT"), args=[self.visit(node.operand)], keywords=[])
        node.operand = self.visit(node.operand)
        return node

    def visit_Compare(self, node: ast.Compare):
        if len(node.ops) == 1:
            node.left = self.visit(node.left)
            node.comparators = [self.visit(c) for c in node.comparators]
            return node
        parts = []
        left = node.left
        for op, right in zip(node.ops, node.comparators):
            parts.append(
                ast.Compare(
                    left=self.visit(copy.deepcopy(left)),
                    ops=[op],
                    comparators=[self.visit(copy.deepcopy(right))],
                )
            )
            left = right
        return ast.Call(func=_name("_F_AND"), args=parts, keywords=[])
