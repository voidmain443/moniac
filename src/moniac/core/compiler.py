"""Compile a :class:`~moniac.core.model.Model` into plain Python code.

Steps
-----
1. Lower the model to its IR (:meth:`Model.to_ir`): every equation becomes an
   expression tree, checked against a whitelist (:mod:`moniac.core.expr`).
2. Run the passes of :mod:`moniac.core.passes` on the IR: resolve names (with close
   matches for typos), expand stateful built-ins (``SMOOTH``, ``DELAY3``, ``TREND`` ...)
   into hidden stocks and auxiliaries exactly as Vensim defines them, and order the
   equations, which also finds algebraic loops.
3. Generate one Python function from the expanded IR that computes all rates for a
   given state. The generated source is kept in :attr:`CompiledModel.sources` so
   learners can read exactly what the simulator does.
"""

from __future__ import annotations

import ast
import math
from collections.abc import Callable
from dataclasses import dataclass
from functools import cached_property
from types import CodeType

import numpy as np

from .. import ir
from ..errors import EquationError, UndefinedNameError
from ..i18n import msg
from ..ir.nodes import binary_op, chain, compare_op, number_ast
from . import functions as F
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
from .stateful import STATEFUL_EXPANDERS, Expanded, expand_stateful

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


@dataclass
class Node:
    """A compiled variable (user-defined or hidden), read from the expanded IR.

    ``kind`` is one of ``stock flow aux data const cexpr hstock haux dfixed sample`` (see
    :func:`moniac.core.passes.node_kind`); the trees are IR expressions.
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


def _node(e: ir.Element, kind: str) -> Node:
    node = Node(e.name, kind, owner=e.owner, user=e.owner is None)
    if kind in STOCK_KINDS:
        node.init, node.rate = e.equation, e.rate
    elif kind == "dfixed":
        assert isinstance(e.equation, ir.Call)
        node.site = e.equation.site
        node.df_input, node.df_delay, node.df_init = e.equation.args
    else:
        node.expr = e.equation
        if kind == "sample":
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
    """

    def __init__(self, model):
        self.model = model
        # Python functions the equations call (moniac.vectorize), by name
        self.functions: dict = dict(getattr(model, "functions", None) or {})
        self.sources: dict[frozenset, str] = {}
        self._factories: dict[frozenset, Callable] = {}
        self.ir: ir.Model = model_to_ir(model, full=False)
        resolve_names(self.ir, self.functions)
        self.expanded: Expanded = expand_stateful(self.ir)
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

    @cached_property
    def user_trees(self) -> dict[str, ast.AST]:
        """The equations of the auxiliaries, flows and ``INTEG`` stocks as Python syntax
        trees, before expansion (for :mod:`moniac.analysis.loops` and the diagrams)."""
        out: dict[str, ast.AST] = {}
        for e in self.ir.elements:
            if e.kind in ("aux", "flow") and e.equation is not None:
                out[e.name] = ir.to_ast(e.equation)
        for e in self.ir.elements:
            if e.kind == "stock" and e.rate is not None:
                out[e.name] = ir.to_ast(e.rate)
        return out

    # ------------------------------------------------------------------
    # code generation
    # ------------------------------------------------------------------
    def code(self, tree: ir.Expr | ast.AST | None) -> str:
        """Python source for an IR expression (or a checked Python syntax tree), as the
        generated functions use it."""
        assert tree is not None, "a compiled node is missing its equation"
        if isinstance(tree, ast.AST):
            tree = ir.from_ast(tree)
        return ast.unparse(_CodeGen(self).visit(tree))

    def value(self, tree: ir.Expr | None) -> str:
        """Python source for the whole value of a variable, which is a double also when
        the equation is one number (SEM-VAL-1)."""
        assert tree is not None, "a compiled node is missing its equation"
        return ast.unparse(_CodeGen(self).value(tree))

    def compile_expr(self, tree: ir.Expr | ast.AST, filename: str = "<moniac expr>") -> CodeType:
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
            return f"v_{name} = _as_float(_dy_{name}(t))"
        if node.kind == "dfixed":
            got = f"_ctx.df_get({node.site}, t, {self.code(node.df_delay)}, {self.code(node.df_init)})"
            return f"v_{name} = _as_float({got})"
        if node.kind == "sample":
            assert isinstance(node.expr, ir.Call)
            args = ", ".join(self.code(a) for a in node.expr.args)
            return f"v_{name} = _as_float(_ctx.sample({node.site}, {args}))"
        return f"v_{name} = {self.value(node.expr)}"

    def _deps(self, name: str) -> list[str]:
        node = self.nodes[name]
        assert node.expr is not None
        return [n for n in ir.names(node.expr) if n in self.nodes]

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
            L.append(f"    _lk_{lk} = _lk[{lk!r}]")
        # whoever calls hands over the constants and the time: doubles from here on
        for c in consts:
            if c not in dyn:
                L.append(f"    v_{c} = _as_float(_p[{c!r}])")
        for c in self.const_order:
            if c not in dyn:
                given = f"_as_float(_p[{c!r}]) if {c!r} in _p"
                L.append(f"    v_{c} = {given} else ({self.value(self.nodes[c].expr)})")
        for d in dyn_literal + data_vars:
            L.append(f"    _dy_{d} = _dyn[{d!r}]")
        per_time = [f"v_{c} = _as_float(_dy_{c}(t))" for c in dyn_literal]
        per_time += [f"v_{c} = {self.value(self.nodes[c].expr)}" for c in dyn_computed]
        L.append("    def __init(t):")
        L.append("        t = _as_float(t)")
        L.extend("        " + s for s in per_time)
        L.extend("        " + self._stmt(n) for n in self.init_order)
        L.append(f"        return [{', '.join('v_' + s for s in self.stock_names)}]")
        L.append("    def __eval(t, _s):")
        L.append("        t = _as_float(t)")
        if self.stock_names:
            L.append(f"        {', '.join('v_' + s for s in self.stock_names)}, = _s")
        L.extend("        " + s for s in per_time)
        L.extend("        " + self._stmt(n) for n in self.eval_order)
        for n in self.dfixed:
            node = self.nodes[n]
            L.append(
                f"        if _ctx.primary: _ctx.df_put({node.site}, {self.code(node.df_input)})"
            )
        for n in self.samples:
            L.append(f"        if _ctx.primary: _ctx.hold({self.nodes[n].site}, v_{n})")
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
            found.append("TIME_STEP")
        if self.samples:
            found.append("SAMPLE_IF_TRUE")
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
            fn = _quiet(namespace["__factory"])
            self._factories[key] = fn
            self.sources[key] = src
        return fn

    def namespace(self) -> dict:
        """Globals for generated code: the built-ins and the model's Python functions."""
        ns = F.namespace()
        for name, fn in self.functions.items():
            ns["_U_" + name] = fn.evaluate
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
        return math.inf
    return value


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
            return _name(_RESERVED_CODE[rk] if rk else "v_" + expr.id)
        if isinstance(expr, ir.Call):
            return self.call(expr)
        if isinstance(expr, ir.Unary):
            if expr.op == "not":
                return _as_double(self.truth(expr))
            op = ast.USub() if expr.op == "-" else ast.UAdd()
            return ast.UnaryOp(op=op, operand=self.visit(expr.operand))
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
            args = [self.truth(expr.test), self.visit(expr.then), self.visit(expr.orelse)]
            return _as_double(_call("_F_IF_THEN_ELSE", args))
        raise EquationError(msg("equation_unsupported", owner="?", what=type(expr).__name__))

    def compare(self, expr: ir.Compare) -> ast.expr:
        # a < b < c becomes AND(a < b, b < c); each operand's code appears where it is used
        parts: list[ast.expr] = [
            ast.Compare(left=self.visit(a), ops=[compare_op(op)], comparators=[self.visit(b)])
            for a, op, b in zip(expr.operands, expr.ops, expr.operands[1:])
        ]
        return parts[0] if len(parts) == 1 else _call("_F_AND", parts)

    def call(self, expr: ir.Call, tested: bool = False) -> ast.expr:
        """Code for a call; with ``tested`` its value is only tested for being true."""
        fname = expr.func
        up = F.canonical(fname)
        if fname in self.comp.lookups or (fname in self.comp.functions and up is None):
            prefix = "_lk_" if fname in self.comp.lookups else "_U_"
            return _as_double(_call(prefix + fname, [self.visit(a) for a in expr.args]))
        if up is None:  # resolve_names lets only known functions through to the model's code
            raise UndefinedNameError(msg("unknown_function", name=fname, owner="?", hint=""))
        # an argument is visited once: twice would double the work at every level of
        # calls inside calls
        if up in _LOGICAL:
            args = [self.truth(a) for a in expr.args]
        elif up == "IF_THEN_ELSE":
            args = [self.truth(a) if i == 0 else self.visit(a) for i, a in enumerate(expr.args)]
        else:
            args = [self.visit(a) for a in expr.args]
        b = F.BUILTINS[up]
        if b.kind == "time":
            args = [_name("t"), _name("_ctx"), *args]
        elif b.kind == "random":
            if expr.site is None:  # the passes number a random call wherever they allow one
                raise EquationError(msg("random_here", name=up, owner="?"))
            args = [_name("t"), _name("_ctx"), ast.Constant(expr.site), *args]
        code = _call("_F_" + up, args)
        return code if up in _GIVES_DOUBLE or (tested and up in _LOGICAL) else _as_double(code)
