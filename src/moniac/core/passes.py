"""The compiler's passes over the model IR.

:class:`~moniac.core.compiler.CompiledModel` runs them in this order, each a separate
function of the IR:

1. :func:`resolve_names`: every name refers to an element, every call to a built-in, a
   lookup or a Python function of the model, with the right number of arguments and no
   comparison where a stateful function takes a time (``SMOOTH(x, time=3)``); flows
   name stocks. Close matches are suggested for typos.
2. Unit inference: :func:`moniac.core.units.infer_units` (run by ``m.check()`` and
   ``m.explain()``, as it reports and never stops a run).
3. :func:`~moniac.core.stateful.expand_stateful`: stateful functions (``SMOOTH``,
   ``DELAY3``, ``TREND`` ...) become hidden stocks and auxiliaries, and every stock gets
   its rate of change.
4. :func:`sort_equations`: the order of the computed constants, the initial values and
   the equations of each step.
5. :func:`find_loop`: when no order exists, the cycle of equations that prevents it (an
   algebraic loop), for the error message.

The code generator reads the expanded IR and the order.
"""

from __future__ import annotations

import heapq
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from .. import ir
from ..errors import (
    AlgebraicLoopError,
    DimensionError,
    EquationError,
    ModelError,
    UndefinedNameError,
)
from ..i18n import msg
from . import functions as F
from .dims import did_you_mean, shown_text
from .expr import reserved_kind

#: Node kinds whose value is computed from an expression at every step.
EVAL_KINDS = ("flow", "aux", "data", "haux", "dfixed", "sample", "ainit", "conveyor", "queue")
#: The kind of the hidden element that keeps a call, by the function it calls.
CALL_KINDS = {
    "DELAY_FIXED": "dfixed",
    "SAMPLE_IF_TRUE": "sample",
    "ACTIVE_INITIAL": "ainit",
    "DELAY_CONVEYOR": "conveyor",
    "QUEUE_FIFO": "queue",
}
#: Node kinds that hold state.
STOCK_KINDS = ("stock", "hstock")
#: Reserved names a computed constant may use.
CONST_RESERVED = ("t0", "t1", "dt", "pi", "inf", "saveper")


_TIME, _INIT, _ORDER = ("time", "τ"), ("initial", "init"), ("order", "n")
#: The arguments after the input of the stateful built-ins that take a time, an initial
#: value, an order or a rate: ``(role, placeholder)`` by position. A comparison is never
#: one of them, but equations have no keyword arguments, so ``SMOOTH(x, time=3)`` reads
#: as ``SMOOTH(x, time = 3)``: :func:`resolve_names` refuses a comparison there.
PARAMETERS: dict[str, tuple[tuple[str, str], ...]] = {
    **dict.fromkeys(("SMOOTH", "SMOOTH3", "DELAY1", "DELAY3"), (_TIME,)),
    **dict.fromkeys(("SMOOTHI", "SMOOTH3I", "DELAY1I", "DELAY3I", "DELAY_FIXED"), (_TIME, _INIT)),
    **dict.fromkeys(("SMOOTHN", "DELAYN"), (_TIME, _INIT, _ORDER)),
    "TREND": (_TIME, ("initial", "init_trend")),
    "FORECAST": (_TIME, ("time", "horizon")),
    "NPV": (("rate", "rate"), _INIT, ("factor", "factor")),
    "DELAY_CONVEYOR": (_TIME, _INIT, ("capacity", "capacity")),
    "QUEUE_FIFO": (("flow", "rate"), _INIT),
}


def check_arity(b: F.Builtin, call: ir.Call, owner: str) -> None:
    """Raise :class:`EquationError` when ``call`` gives the built-in ``b`` too few or too many arguments."""
    n = len(call.args)
    hi = b.max_args
    if n < b.min_args or (hi is not None and n > hi):
        expected = (
            str(b.min_args) if hi == b.min_args else f"{b.min_args}–{hi if hi is not None else '…'}"
        )
        raise EquationError(msg("arity", name=b.name, expected=expected, got=n, owner=owner))


def _keyword_value(arg: ir.Expr) -> ir.Expr | None:
    """``3`` for ``time = 3``, a comparison that reads like a keyword argument."""
    if isinstance(arg, ir.Compare) and arg.ops == ("==",) and isinstance(arg.operands[0], ir.Name):
        return arg.operands[1]
    return None


def check_parameters(up: str, call: ir.Call, owner: str) -> None:
    """Raise :class:`EquationError` when a time, an initial value, an order or a rate of the
    stateful built-in ``up`` is a comparison (see :data:`PARAMETERS`)."""
    params = PARAMETERS.get(up)
    if params is None:
        return
    bad = [i for i, a in enumerate(call.args[1:], 1) if isinstance(a, ir.Compare)]
    if not bad:
        return
    parts = [str(call.args[0])]
    for (_, placeholder), arg in zip(params, call.args[1:]):
        value = _keyword_value(arg) if isinstance(arg, ir.Compare) else arg
        parts.append(placeholder if value is None else str(value))
    i = bad[0]
    raise EquationError(
        msg(
            "comparison_argument",
            name=up,
            owner=owner,
            pos=i + 1,
            role=msg("arg_" + params[i - 1][0]),
            arg=str(call.args[i]),
            form=f"{up}({', '.join(parts)})",
        )
    )


def postorder(expr: ir.Expr) -> list[ir.Expr]:
    """The nodes of ``expr``, children before their parent, in written order."""
    out: list[ir.Expr] = []

    def visit(node: ir.Expr) -> None:
        for child in node.children():
            visit(child)
        out.append(node)

    visit(expr)
    return out


# --------------------------------------------------------------------------
# 1. names
# --------------------------------------------------------------------------


def wiring(model: ir.Model) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    """``(inflows, outflows)``: the flows into and out of every stock, by stock name.

    A flow counts once per stock, whether it names the stock (``target=``, ``source=``)
    or the stock names it (``inflows=``, ``outflows=``); flows that name the stock come
    first. Raises :class:`ModelError` for a flow end that is not a stock, a listed flow
    that is not a flow, and a stock with both flows and a rate of its own.
    """
    elements = {e.name: e for e in model.elements}
    stocks = [e for e in model.elements if e.kind == "stock"]
    inflows: dict[str, list[str]] = {e.name: [] for e in stocks}
    outflows: dict[str, list[str]] = {e.name: [] for e in stocks}
    for e in model.elements:
        if e.kind != "flow":
            continue
        for end, bucket in ((e.target, inflows), (e.source, outflows)):
            if end is None:
                continue
            if end not in inflows:
                raise ModelError(msg("flow_endpoint", flow=e.name, name=end))
            if e.name not in bucket[end]:
                bucket[end].append(e.name)
    for s in stocks:
        for listed, bucket in ((s.inflows, inflows), (s.outflows, outflows)):
            for f in listed:
                if f not in elements or elements[f].kind != "flow":
                    raise ModelError(msg("flow_endpoint", flow=f, name=s.name))
                if f not in bucket[s.name]:
                    bucket[s.name].append(f)
    for s in stocks:
        if s.rate is not None and (inflows[s.name] or outflows[s.name]):
            raise ModelError(msg("stock_both", name=s.name))
    return inflows, outflows


def _no_stateful(
    tree: ir.Expr, owner: str, lookups: set[str], macros: Mapping[str, Any] | None = None
) -> None:
    """Computed constants and initial values take no stateful function and no macro."""
    for node in postorder(tree):
        if isinstance(node, ir.Call) and node.func not in lookups:
            if macros and node.func in macros:
                raise EquationError(msg("stateful_here", name=node.func, owner=owner))
            up = F.canonical(node.func)
            if up and F.BUILTINS[up].kind in ("stateful", "special"):
                raise EquationError(msg("stateful_here", name=up, owner=owner))


def _shape(tree: ir.Expr, owner: str, lookups: set[str]) -> None:
    """Built-in calls of an equation have the right number of arguments, no comparison
    where a stateful function takes a time (:func:`check_parameters`), and no ``INTEG``."""
    for node in postorder(tree):
        if not isinstance(node, ir.Call) or node.func in lookups:
            continue
        up = F.canonical(node.func)
        if up is None:
            continue
        check_arity(F.BUILTINS[up], node, owner)
        check_parameters(up, node, owner)
        if up == "INTEG":
            raise EquationError(msg("stateful_here", name=up, owner=owner))
        if up == "WITH_LOOKUP" and not isinstance(node.args[1], ir.Points):
            raise EquationError(msg("equation_unsupported", owner=owner, what="lookup points"))


def _is_path(name: str) -> bool:
    """True for names with dots between them, none starting with two underscores."""
    parts = name.split(".")
    return all(p.isidentifier() and not p.startswith("__") for p in parts)


def check_modules(model: ir.Model) -> None:
    """Check the modules of ``model`` and the names of its elements (IR-MOD-1 to IR-MOD-3).

    Raises :class:`ModelError` for a module that is listed twice or before the module
    it is in, a name that an element and a module share, an element named under a
    module that the model does not list, a port that is no element of its module, an
    input port that is no auxiliary, and two elements that generated code would give
    one name (``retailer.orders`` and ``retailer__orders``).
    """
    clash = ir.model.name_clash([e.name for e in model.elements]) or ir.model.path_clash(
        [m.name for m in model.modules], [e.name for e in model.elements]
    )
    if clash is not None:
        raise ModelError(msg("name_clash", first=clash[0], second=clash[1]))
    if not model.modules and not any("." in e.name for e in model.elements):
        return
    elements = {e.name: e for e in model.elements}
    modules: dict[str, ir.Module] = {}
    for m in model.modules:
        parent = ir.split_path(m.name)[0]
        if not _is_path(m.name) or (parent and parent not in modules):
            raise ModelError(msg("module_bad_name", name=m.name))
        if m.name in modules:
            raise ModelError(msg("module_twice", name=m.name))
        if m.name in elements:
            raise ModelError(msg("module_name_taken", name=m.name))
        modules[m.name] = m
    for name in elements:
        module = ir.split_path(name)[0]
        if module and module not in modules:
            raise ModelError(msg("module_unknown", name=name, module=module))
    for m in modules.values():
        for port in (*m.inputs, *m.outputs):
            e = elements.get(f"{m.name}.{port}") if port.isidentifier() else None
            if e is None:
                raise ModelError(msg("module_port", module=m.name, port=port))
            if port in m.inputs and e.kind != "aux":
                raise ModelError(msg("module_input_kind", module=m.name, port=port, kind=e.kind))
        if len(set(m.inputs)) < len(m.inputs) or len(set(m.outputs)) < len(m.outputs):
            raise ModelError(msg("module_port_twice", module=m.name))


@dataclass
class _Scope:
    elements: dict[str, ir.Element]
    lookups: set[str]
    functions: Mapping[str, Any]
    visible: list[str]
    dims: frozenset[str] = frozenset()
    macros: Mapping[str, ir.Macro] = field(default_factory=dict)
    #: what the parameters of each macro stand for (:func:`param_kinds`)
    kinds: Mapping[str, tuple[str, ...]] = field(default_factory=dict)


def _counted(tree: ir.Expr, scope: _Scope) -> set[str]:
    """The dimensions that ``ELMCOUNT`` counts in ``tree``: names, but not variables."""
    if not scope.dims:
        return set()
    return {
        call.args[0].id
        for call in ir.calls(tree)
        if F.canonical(call.func) == "ELMCOUNT"
        and call.func not in scope.lookups
        and len(call.args) == 1
        and isinstance(call.args[0], ir.Name)
        and call.args[0].id in scope.dims
    }


def named_table(call: ir.Call, lookups: Iterable[str]) -> str | None:
    """The kind of thing that the first argument of ``call`` names instead of a value:
    ``"table"`` (a lookup) or ``"data"`` (a data variable); None for any other call."""
    up = None if call.func in lookups else F.canonical(call.func)
    kind = F.BUILTINS[up].kind if up is not None else None
    return kind if kind in ("table", "data") else None


def param_kinds(macros: Mapping[str, ir.Macro]) -> dict[str, tuple[str, ...]]:
    """For every macro, what each of its parameters stands for: ``"table"`` when the
    macro uses it as a lookup (calls it, or names it as the table of ``LOOKUP_INVERT``
    and the like), ``"data"`` when it names it as the data of ``GET_DATA_AT_TIME``,
    else ``"value"``.

    A parameter handed on to such a parameter of another macro is one too. A call of
    the macro takes the name of a lookup or of a data variable there (LANG-MACRO-2).
    Each macro is read again only when a macro it calls has changed, so the work grows
    with the text of the macros and not with what they expand to.
    """
    kinds = {name: dict.fromkeys(m.params, "value") for name, m in macros.items()}
    calls: dict[str, list[ir.Call]] = {}
    callers: dict[str, set[str]] = {name: set() for name in macros}
    for name, macro in macros.items():
        trees = [t for e in macro.elements for t in e.equations()]
        if macro.result is not None:
            trees.append(macro.result)
        calls[name] = [c for t in trees for c in ir.calls(t)]
        for call in calls[name]:
            if call.func in macros and F.canonical(call.func) is None:
                callers[call.func].add(name)
    todo = list(macros)
    while todo:
        name = todo.pop()
        mine, changed = kinds[name], False
        for call in calls[name]:
            if call.func in mine and mine[call.func] == "value":
                mine[call.func], changed = "table", True
            if call.func in macros and F.canonical(call.func) is None:
                taken: tuple[str, ...] = tuple(kinds[call.func].values())
            else:
                taken = (named_table(call, ()) or "value",)
            for arg, kind in zip(call.args, taken):
                if kind != "value" and isinstance(arg, ir.Name) and mine.get(arg.id) == "value":
                    mine[arg.id], changed = kind, True
        if changed:
            todo.extend(callers[name])
    return {name: tuple(k.values()) for name, k in kinds.items()}


def _read_tables(tree: ir.Expr, scope: _Scope) -> set[str]:
    """The lookups that ``tree`` names only as the table of ``LOOKUP_INVERT`` and the
    like, where a lookup stands without an input."""
    as_table: dict[str, int] = {}
    for call in ir.calls(tree):
        first = call.args[0] if call.args else None
        if named_table(call, scope.lookups) == "table" and isinstance(first, ir.Name):
            as_table[first.id] = as_table.get(first.id, 0) + 1
        if call.func in scope.macros and F.canonical(call.func) is None:
            for arg, kind in zip(call.args, scope.kinds[call.func]):  # the table it is given
                if kind == "table" and isinstance(arg, ir.Name):
                    as_table[arg.id] = as_table.get(arg.id, 0) + 1
    if not as_table:
        return set()
    seen: dict[str, int] = {}
    for node in ir.walk(tree):
        if isinstance(node, ir.Name) and node.id in as_table:
            seen[node.id] = seen.get(node.id, 0) + 1
    return {name for name, n in as_table.items() if seen.get(name) == n}


def _check_names(tree: ir.Expr, owner: str, scope: _Scope) -> None:
    counted = _counted(tree, scope) | (_read_tables(tree, scope) & scope.lookups)
    for nm in ir.names(tree):
        if reserved_kind(nm) or nm in counted:
            continue
        if nm in scope.lookups:
            raise ModelError(msg("lookup_as_value", name=nm, owner=owner))
        if nm in scope.dims and nm not in scope.elements:
            raise DimensionError(msg("dim_as_value", name=nm, owner=owner), name=owner)
        if nm not in scope.elements:
            hint = did_you_mean(nm, scope.visible)
            raise UndefinedNameError(
                msg("undefined_name", name=shown_text(nm), owner=shown_text(owner), hint=hint)
            )


def _check_named(
    arg: ir.Expr, kind: str, func: str, owner: str, scope: _Scope, place: int = 1
) -> None:
    """An argument that names a lookup (``kind`` "table") or a data variable ("data")
    instead of giving a value: anything else there is an error that names ``func`` and
    the place of the argument, counted from 1."""
    if kind == "table" and not (isinstance(arg, ir.Name) and arg.id in scope.lookups):
        raise EquationError(
            msg("table_argument", name=func, owner=owner, arg=str(arg), place=place)
        )
    if kind == "data" and not (
        isinstance(arg, ir.Name)
        and arg.id in scope.elements
        and scope.elements[arg.id].kind == "data"
    ):
        raise EquationError(msg("data_argument", name=func, owner=owner, arg=str(arg), place=place))


def _check_calls(tree: ir.Expr, owner: str, scope: _Scope, *, equation: bool) -> None:
    tables: set[int] = set()
    for call in ir.calls(tree):
        fname = call.func
        if fname in scope.lookups:
            if len(call.args) != 1:
                raise EquationError(
                    msg("arity", name=fname, expected=1, got=len(call.args), owner=owner)
                )
            continue
        up = F.canonical(fname)
        if up is None and fname in scope.macros:
            n, expected = len(call.args), len(scope.macros[fname].params)
            if n != expected:
                raise EquationError(msg("arity", name=fname, expected=expected, got=n, owner=owner))
            if not equation:  # a macro has stocks of its own, as SMOOTH has
                raise EquationError(msg("stateful_here", name=fname, owner=owner))
            for place, (arg, kind) in enumerate(zip(call.args, scope.kinds[fname]), 1):
                _check_named(arg, kind, fname, owner, scope, place)
            continue
        if up is None and fname in scope.functions:
            lo, hi = scope.functions[fname].arity
            n = len(call.args)
            if n < lo or (hi is not None and n > hi):
                expected = str(lo) if hi == lo else f"{lo}–{hi if hi is not None else '…'}"
                raise EquationError(msg("arity", name=fname, expected=expected, got=n, owner=owner))
            continue
        if up is None:
            if fname in scope.elements:
                raise ModelError(msg("not_a_function", name=fname, owner=owner))
            hint = did_you_mean(fname.upper(), F.PUBLIC_FUNCTIONS)
            raise UndefinedNameError(msg("unknown_function", name=fname, owner=owner, hint=hint))
        b = F.BUILTINS[up]
        if b.kind in ("stateful", "special") and (not equation or up == "INTEG"):
            raise EquationError(msg("stateful_here", name=up, owner=owner))
        if b.kind == "random" and not equation:
            raise EquationError(msg("random_here", name=up, owner=owner))
        check_arity(b, call, owner)
        if up == "WITH_LOOKUP":
            tables.add(id(call.args[1]))
        _check_named(call.args[0], b.kind, up, owner, scope)
        if up == "VECTOR_SELECT":
            action = ir.literal_number(call.args[3])
            if action is None or action not in range(len(F.SELECT_ACTIONS)):
                raise EquationError(msg("select_action", owner=owner, arg=str(call.args[3])))
    for node in ir.walk(tree):
        if isinstance(node, ir.Points) and id(node) not in tables:
            raise EquationError(msg("equation_unsupported", owner=owner, what="lookup points"))


def _check_constant(e: ir.Element, tree: ir.Expr, scope: _Scope) -> None:
    for call in ir.calls(tree):
        up = None if call.func in scope.lookups else F.canonical(call.func)
        if up is not None and F.BUILTINS[up].kind == "time":
            # a time function changes with the time, which a constant does not see (FN-CALL-3)
            raise EquationError(msg("time_function_const", name=up, owner=e.name))
    counted = _counted(tree, scope) | (_read_tables(tree, scope) & scope.lookups)
    for nm in ir.names(tree):
        rk = reserved_kind(nm)
        if rk in CONST_RESERVED or nm in counted:
            continue
        if rk == "time" or scope.elements[nm].kind != "const":
            raise ModelError(msg("const_depends", name=e.name, dep=nm))


def resolve_names(
    model: ir.Model,
    functions: Mapping[str, Any] | None = None,
    kinds: Mapping[str, tuple[str, ...]] | None = None,
) -> None:
    """Pass 1: check that every name and call of ``model`` can be resolved.

    ``functions`` are the Python functions the equations may call, by name (their
    ``arity`` is checked); ``kinds`` is the result of :func:`param_kinds` for the
    macros of the model, where the caller has it already. Raises :class:`~moniac.UndefinedNameError` for an unknown
    name or function (with close matches), :class:`~moniac.EquationError` for a wrong
    number of arguments or a stateful function where none is allowed, and
    :class:`~moniac.ModelError` for flows that do not connect stocks, lookups used as
    values and computed constants that depend on variables.
    """
    functions = functions or {}
    check_modules(model)
    macros = {m.name: m for m in model.macros}
    elements = {e.name: e for e in model.elements if e.kind != "lookup"}
    lookups = {e.name for e in model.elements if e.kind == "lookup"}
    computed = [e for e in model.elements if e.kind == "const" and e.value is None and not e.values]
    equations = [e for e in model.elements if e.kind in ("aux", "flow")]
    stocks = [e for e in model.elements if e.kind == "stock"]

    def written(e: ir.Element) -> list[ir.Expr]:
        """The equation of ``e``, or the equations of its parts."""
        if e.cases:
            return [c.equation for c in e.cases]
        if e.equation is None:
            if e.kind == "stock":
                return []
            raise EquationError(msg("equation_syntax", owner=e.name, text="(empty)"))
        return [e.equation]

    for e in computed:
        for tree in written(e):
            _no_stateful(tree, e.name, lookups, macros)
    for e in equations:
        for tree in written(e):
            _shape(tree, e.name, lookups)
    for e in stocks:
        for tree in written(e):
            _no_stateful(tree, e.name, lookups, macros)
    wiring(model)
    for e in stocks:
        if e.rate is not None:
            _shape(e.rate, e.name, lookups)
    for fname in functions:
        if fname in elements or fname in lookups or fname in macros:
            raise ModelError(msg("function_clash", name=fname))
    visible = [e.name for e in model.elements if e.kind in ("const", "data")]
    visible += [e.name for e in equations] + [e.name for e in stocks]
    visible += [e.name for e in model.elements if e.kind == "lookup"]
    scope = _Scope(
        elements,
        lookups,
        functions,
        visible,
        frozenset(d.name for d in model.dims),
        macros,
        kinds if kinds is not None else param_kinds(macros),
    )
    for e in computed:
        for tree in written(e):
            _check_names(tree, e.name, scope)
            _check_calls(tree, e.name, scope, equation=False)
            _check_constant(e, tree, scope)
    for e in equations:
        for tree in written(e):
            _check_names(tree, e.name, scope)
            _check_calls(tree, e.name, scope, equation=True)
    for e in stocks:
        for tree in written(e):
            _check_names(tree, e.name, scope)
            _check_calls(tree, e.name, scope, equation=False)
        if e.rate is not None:
            _check_names(e.rate, e.name, scope)
            _check_calls(e.rate, e.name, scope, equation=True)


# --------------------------------------------------------------------------
# 4. order and 5. algebraic loops
# --------------------------------------------------------------------------


def _hidden_call(e: ir.Element, function: str) -> bool:
    eq = e.equation
    return (
        e.owner is not None
        and isinstance(eq, ir.Call)
        and eq.site is not None
        and F.canonical(eq.func) == function
    )


def call_kind(e: ir.Element) -> str | None:
    """The kind of a hidden element that keeps the call of its function
    (:data:`CALL_KINDS`), or None."""
    eq = e.equation
    if e.owner is None or not isinstance(eq, ir.Call) or eq.site is None:
        return None
    return CALL_KINDS.get(F.canonical(eq.func) or "")


def is_delay_fixed(e: ir.Element) -> bool:
    """True for the hidden element of a ``DELAY_FIXED`` call in the expanded IR."""
    return _hidden_call(e, "DELAY_FIXED")


def is_sample(e: ir.Element) -> bool:
    """True for the hidden element of a ``SAMPLE_IF_TRUE`` call in the expanded IR."""
    return _hidden_call(e, "SAMPLE_IF_TRUE")


def node_kind(e: ir.Element) -> str | None:
    """The compiler's kind of an expanded element, or None for a lookup.

    ``const`` (a number), ``cexpr`` (a computed constant), ``data``, ``aux``, ``flow``,
    ``stock``, and for hidden elements ``hstock``, ``haux``, ``dfixed`` (the
    history of a ``DELAY_FIXED``), ``sample`` (the held value of a ``SAMPLE_IF_TRUE``),
    ``ainit`` (an ``ACTIVE_INITIAL``), ``conveyor`` (the belt of a ``DELAY_CONVEYOR``)
    and ``queue`` (what waits in a ``QUEUE_FIFO``).
    """
    if e.kind == "lookup":
        return None
    if e.kind == "const":
        return "const" if e.value is not None or e.values else "cexpr"
    if e.owner is not None:
        if e.kind == "stock":
            return "hstock"
        return call_kind(e) or "haux"
    return e.kind


def trees(e: ir.Element, *, init: bool = False, step: bool = False) -> list[ir.Expr]:
    """The expressions an element's value depends on: at the start (``init``), within a
    step (``step``) or over the whole run (neither)."""
    kind = node_kind(e)
    if kind in ("dfixed", "conveyor"):
        # the value comes from what was stored at earlier steps: only the time and
        # the initial value are read now
        assert isinstance(e.equation, ir.Call)
        return [e.equation.args[1], e.equation.args[2]]
    if kind == "ainit":
        assert isinstance(e.equation, ir.Call)
        active, initial = e.equation.args
        return [initial] if init else [active] if step else [active, initial]
    written = [c.equation for c in e.cases] if e.cases else []
    if e.equation is not None:
        written.append(e.equation)
    if kind in STOCK_KINDS:
        if init:
            return written
        if step:
            return []
        return written + ([e.rate] if e.rate is not None else [])
    if kind in ("data", "const"):
        return []
    return written


@dataclass(frozen=True)
class Order:
    """The order in which the generated code computes the values of a model.

    Attributes
    ----------
    constants:
        Computed constants, each after the constants it uses.
    initial:
        Stocks and the values computed at every step, in the order the initial values
        are computed.
    step:
        The values computed at every step, each after its inputs; stocks are the state
        and come before all of them.
    """

    constants: tuple[str, ...]
    initial: tuple[str, ...]
    step: tuple[str, ...]


def find_loop(left: Iterable[str], deps: Mapping[str, set[str]]) -> list[str]:
    """Pass 5: a cycle among the names ``left`` that a sort could not order.

    ``deps`` gives the names each one depends on. The cycle starts and ends at the same
    name (``a → b → a``); it is the first one found from the alphabetically first name.
    """
    left = set(left)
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


def toposort(
    names: list[str],
    deps_fn: Callable[[str], list[str]],
    err_key: str,
    display: Callable[[str], str],
) -> list[str]:
    """Order ``names`` so each comes after its dependencies, ties in the given order.

    Raises :class:`~moniac.AlgebraicLoopError` with the message ``err_key`` and the
    cycle (names shown through ``display``) when there is none.
    """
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
        cycle = find_loop({n for n in names if indeg[n] > 0}, deps)
        raise AlgebraicLoopError(msg(err_key, cycle=" → ".join(display(n) for n in cycle)))
    return order


def sort_equations(expanded: ir.Model) -> Order:
    """Pass 4: the evaluation order of an expanded IR.

    Raises :class:`~moniac.AlgebraicLoopError` when equations depend on each other in a
    cycle within a step (or at the start), naming the cycle (:func:`find_loop`). A hidden
    element shows as its owner, ``expected_demand(…)``.
    """
    by_name = {e.name: e for e in expanded.elements}
    kinds = {e.name: k for e in expanded.elements if (k := node_kind(e)) is not None}

    def deps(name: str, **mode: bool) -> list[str]:
        out: list[str] = []
        for tree in trees(by_name[name], **mode):
            out.extend(n for n in ir.names(tree) if n in kinds)
        return out

    def display(name: str) -> str:
        owner = by_name[name].owner
        return f"{owner}(…)" if owner else name

    evals = [n for n, k in kinds.items() if k in EVAL_KINDS]
    step = toposort(evals, lambda n: deps(n, step=True), "algebraic_loop", display)
    inits = [n for n, k in kinds.items() if k in EVAL_KINDS + STOCK_KINDS]
    initial = toposort(inits, lambda n: deps(n, init=True), "init_loop", display)
    cexprs = [n for n, k in kinds.items() if k == "cexpr"]
    constants = toposort(cexprs, deps, "init_loop", display)
    return Order(tuple(constants), tuple(initial), tuple(step))
