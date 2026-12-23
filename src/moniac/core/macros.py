"""Macros: functions that a model defines, with stocks of their own.

A macro has parameters, elements of its own and a result::

    macro SMOOTH_GROWTH(x, tau):
      stock level = x
      flow adjust: -> level = (x - level) / tau
      return level
    end

Every call gets its own copy of the elements, as a call of ``SMOOTH`` gets its own
hidden stock: :func:`expand_call` adds them to the expanded IR under hidden names
(``__3_level``) with the caller as their owner, and puts the result in place of the
call. The copy is made of expression trees; no text is put into text.

:func:`check_macros` checks the definitions before anything is expanded: the names, the
equations, that no macro calls itself, and that one call cannot grow past
:data:`MAX_BODIES` copies or :data:`MAX_DEPTH` levels (SEM-MACRO-3).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .. import ir
from ..errors import EquationError, ModelError, MoniacError, UndefinedNameError, shown_text
from ..i18n import msg
from . import functions as F
from .elements import normalize_name
from .passes import param_kinds, resolve_names, wiring

if TYPE_CHECKING:
    from .stateful import Expansion

#: The most copies of macros that one call may expand to, the macros it calls and those
#: they call included (SEM-MACRO-3).
MAX_BODIES = 1000
#: The most levels of macros that call macros (SEM-MACRO-3).
MAX_DEPTH = 20
#: The most hidden elements that the macro calls of one model may add together (SEM-MACRO-3).
MAX_ELEMENTS = 100_000
#: The most nodes that the equations which those calls copy may have together (SEM-MACRO-3).
MAX_NODES = 300_000
#: The most characters that the names of the copied elements, and the names and the
#: numbers in the copied equations, may have together (SEM-MACRO-3).
MAX_CHARS = 5_000_000
# what a hidden name has before the name of the element: "__", a number and "_"
_PREFIX = 12
#: The kinds of element a macro may hold.
KINDS = ("stock", "flow", "aux", "const")

_RESULT = "__result"


def macro_calls(macro: ir.Macro, macros: Mapping[str, ir.Macro]) -> list[str]:
    """The macros that the equations of ``macro`` call, once for each call."""
    trees = [t for e in macro.elements for t in e.equations()]
    if macro.result is not None:
        trees.append(macro.result)
    return [c.func for t in trees for c in ir.calls(t) if c.func in macros]


def _check_name(macro: ir.Macro, elements: set[str]) -> None:
    name = macro.name
    try:
        ok = normalize_name(name) == name and "." not in name
    except ModelError:
        ok = False
    if not ok:
        raise ModelError(msg("macro_bad_name", name=shown_text(name)))
    if F.canonical(name) is not None or name in elements:
        raise ModelError(msg("macro_name_taken", name=shown_text(name)))


def _check_body(
    macro: ir.Macro,
    macros: Mapping[str, ir.Macro],
    all_kinds: Mapping[str, tuple[str, ...]],
    lookups: frozenset[str] | set[str] = frozenset(),
) -> None:
    """The names and equations of one macro, as a small model of its own in which the
    parameters are inputs."""
    kinds = all_kinds[macro.name]
    shown = shown_text(macro.name)
    seen: set[str] = set()
    for name in (*macro.params, *(e.name for e in macro.elements)):
        try:
            ok = normalize_name(name) == name and "." not in name
        except ModelError:
            ok = False
        if not ok or name in seen:
            raise ModelError(msg("macro_bad_local", macro=shown, name=shown_text(name)))
        seen.add(name)
    if macro.result is None:
        raise ModelError(msg("macro_no_result", macro=shown))
    for e in macro.elements:
        if e.kind not in KINDS or e.dims or e.cases or e.values or e.owner is not None:
            raise ModelError(
                msg("macro_bad_element", macro=shown, name=shown_text(e.name), kind=e.kind)
            )
    trees = [t for e in macro.elements for t in e.equations()] + [macro.result]
    if any(isinstance(n, ir.Subscript) for t in trees for n in ir.walk(t)):
        raise ModelError(msg("macro_subscript", macro=shown))
    for call in (c for t in trees for c in ir.calls(t)):
        # a macro uses nothing of the model (LANG-MACRO-1): a lookup of the model with
        # the name of a function it calls would take the call (FN-CALL-1)
        if call.func in lookups and call.func not in macro.params:
            raise ModelError(msg("macro_lookup", macro=shown, name=shown_text(call.func)))
    written = (
        *((e.name, t) for e in macro.elements for t in e.equations()),
        ("return", macro.result),
    )
    for owner, tree in written:
        if any(isinstance(n, ir.Name) and n.id == _RESULT for n in ir.walk(tree)):
            # the element that stands for "return" below is no name of the macro
            error = msg("undefined_name", name=_RESULT, owner=shown_text(owner), hint="")
            raise UndefinedNameError(msg("macro_error", macro=shown, error=error))
    body = ir.Model(
        macro.name,
        elements=(
            # a parameter is an input: a lookup where the macro uses it as one
            *(
                ir.Element(p, "lookup", points=((0.0, 0.0), (1.0, 1.0)))
                if kind == "table"
                else ir.Element(p, "data")
                for p, kind in zip(macro.params, kinds)
            ),
            *macro.elements,
            ir.Element(_RESULT, "aux", equation=macro.result),
        ),
        # the macros it calls: the others have no part in its names
        # made unique by name: the hash of a macro is that of all its trees
        macros=tuple(macros[c] for c in dict.fromkeys(macro_calls(macro, macros))),
    )
    try:
        resolve_names(body, kinds=all_kinds)
    except MoniacError as exc:
        text = str(exc).replace(f"'{_RESULT}'", "'return'")
        raise type(exc)(msg("macro_error", macro=shown, error=text)) from None


@dataclass
class Cost:
    """What one call of a macro copies, the macros that it calls included: elements,
    the nodes of their equations, the characters of the hidden names and of the names
    and numbers in the equations, and for each parameter the number of places where its
    argument is written when the argument is a name or a number."""

    elements: int = 0
    nodes: int = 0
    chars: int = 0
    uses: tuple[int, ...] = ()

    def of_call(self, args: tuple[ir.Expr, ...]) -> tuple[int, int, int]:
        """Elements, nodes and characters of one call with ``args``."""
        chars = self.chars
        for arg, uses in zip(args, self.uses):
            chars += uses * _stands(arg)
        return self.elements, self.nodes, chars


def _stands(arg: ir.Expr) -> int:
    """The characters that ``arg`` writes wherever its parameter stands. A name or a
    number stands there itself (:meth:`moniac.core.stateful.Expansion.ref`); any other
    argument is held by one hidden auxiliary, whose name is counted with the parameter."""
    if isinstance(arg, ir.Name) or ir.literal_number(arg) is not None:
        return ir.measure(arg)[2]
    return 0


def _cost(macro: ir.Macro, costs: Mapping[str, Cost]) -> Cost:
    """The cost of one call of ``macro``; ``costs`` has the macros that it calls."""
    trees = [t for e in macro.elements for t in e.equations()]
    if macro.result is not None:
        trees.append(macro.result)
    place = {p: i for i, p in enumerate(macro.params)}
    uses = [0] * len(macro.params)
    cost = Cost(len(macro.elements))
    cost.chars = sum(len(e.name) + _PREFIX for e in macro.elements)
    for e in macro.elements:  # the ends of a flow and the flows of a stock: names again
        ends = [n for n in (e.source, e.target, *e.inflows, *e.outflows) if n]
        cost.chars += sum(len(n) + _PREFIX for n in ends)
    cost.chars += sum(len(p) + _PREFIX for p in macro.params)
    for e in macro.elements:
        cost.nodes += len(e.points) + len(e.values)
    for tree in trees:
        nodes, named, letters = ir.measure(tree)
        cost.nodes += nodes
        cost.chars += letters + named * _PREFIX
        for node in ir.walk(tree):
            if isinstance(node, ir.Name):
                if node.id in place:
                    uses[place[node.id]] += 1
            elif isinstance(node, ir.Call):
                if node.func in place:  # a lookup that the call was given
                    uses[place[node.func]] += 1
                inner = costs.get(node.func)
                if inner is None or node.func in place:
                    continue
                cost.elements += inner.elements
                cost.nodes += inner.nodes
                cost.chars += inner.chars
                for arg, times in zip(node.args, inner.uses):
                    if isinstance(arg, ir.Name) and arg.id in place:
                        # handed on: written wherever the inner macro writes it
                        uses[place[arg.id]] += times
                    elif isinstance(arg, ir.Name):
                        cost.chars += times * (len(arg.id) + _PREFIX)
                    else:
                        cost.chars += times * _stands(arg)
    cost.uses = tuple(uses)
    return cost


def _shown_path(path: list[str]) -> str:
    """A chain of macros as a message shows it: each name short, and of a long chain
    the first names and the last ones."""
    names = [shown_text(name) for name in path]
    if len(names) > 10:
        names[5:-3] = ["…"]
    return " → ".join(names)


def _check_growth(macros: Mapping[str, ir.Macro], checked: list[str]) -> dict[str, Cost]:
    """No macro calls itself, and none grows past the limits (SEM-MACRO-3). Gives what
    one call of each macro copies, the macros it calls included.

    The number of copies that one call makes is 1 and the copies of every call in the
    macro; it is counted once for each macro, so the check takes a time that grows
    with the text of the macros and not with what they would expand to.
    """
    bodies: dict[str, int] = {}
    added: dict[str, Cost] = {}
    depth: dict[str, int] = {}
    widest: dict[str, str] = {}

    def chain(name: str) -> str:
        path = [name]
        while path[-1] in widest:
            path.append(widest[path[-1]])
        return _shown_path(path)

    for start in macros:
        if start in bodies:
            continue
        # depth first without recursion: a chain of macros can be as long as a file
        stack: list[tuple[str, int]] = [(start, 0)]
        path: list[str] = []
        while stack:
            name, state = stack.pop()
            checked[:] = [name]
            if state == 0:
                if name in bodies:
                    continue
                if name in path:
                    cycle = [*path[path.index(name) :], name]
                    raise ModelError(msg("macro_cycle", path=_shown_path(cycle)))
                path.append(name)
                stack.append((name, 1))
                called = dict.fromkeys(macro_calls(macros[name], macros))
                stack.extend((c, 0) for c in called if c not in bodies)
                continue
            path.pop()
            called = macro_calls(macros[name], macros)
            bodies[name] = 1 + sum(bodies[c] for c in called)
            added[name] = _cost(macros[name], added)
            depth[name] = 1 + max((depth[c] for c in called), default=0)
            if called:
                widest[name] = max(called, key=lambda c: bodies[c])
            if bodies[name] > MAX_BODIES or depth[name] > MAX_DEPTH:
                raise ModelError(
                    msg(
                        "macro_growth",
                        macro=shown_text(name),
                        path=chain(name),
                        bodies=MAX_BODIES,
                        depth=MAX_DEPTH,
                    )
                )
    return added


def check_macros(model: ir.Model, checked: list[str] | None = None) -> dict[str, ir.Macro]:
    """The macros of ``model`` by name, after checking their definitions.

    Raises :class:`~moniac.ModelError` for a name that is no name, is defined twice or
    belongs to a built-in function or an element; for an element that a macro cannot
    hold; for a macro that calls itself, directly or through others; and for one that
    grows past the limits; for a macro that calls a function under whose name the
    model has a lookup; and for a model whose calls of macros would add more than
    :data:`MAX_ELEMENTS` hidden elements, equations of more than :data:`MAX_NODES` nodes
    or names of more than :data:`MAX_CHARS` characters. An error in an equation of a macro names the
    macro. ``checked`` is a list that then holds the name of the macro, or of the
    variable whose call passes a limit, for a reader that knows its line.
    """
    macros: dict[str, ir.Macro] = {}
    elements = {e.name for e in model.elements}
    checked = [] if checked is None else checked
    for macro in model.macros:
        checked[:] = [macro.name]
        _check_name(macro, elements)
        if macro.name in macros:
            raise ModelError(msg("macro_twice", name=shown_text(macro.name)))
        macros[macro.name] = macro
    if not macros:
        return macros
    added = _check_growth(macros, checked)
    kinds = param_kinds(macros)
    lookups = {e.name for e in model.elements if e.kind == "lookup"}
    for macro in macros.values():
        checked[:] = [macro.name]
        _check_body(macro, macros, kinds, lookups)
    # what all the calls of the model copy, counted before any copy is made: the call
    # that passes a limit is named by its variable
    asked = [0, 0, 0]
    limits = (MAX_ELEMENTS, MAX_NODES, MAX_CHARS)
    first: list[str | None] = [None, None, None]
    for e in model.elements:
        for tree in e.equations():
            for call in ir.calls(tree):
                if call.func not in added or F.canonical(call.func) is not None:
                    continue
                for k, more in enumerate(added[call.func].of_call(call.args)):
                    asked[k] += more
                    if asked[k] > limits[k] and first[k] is None:
                        first[k] = e.name
    for k, key in enumerate(("macro_total", "macro_nodes", "macro_chars")):
        if (owner := first[k]) is not None:
            checked[:] = [owner]
            raise ModelError(msg(key, limit=limits[k], asked=asked[k], owner=shown_text(owner)))
    return macros


def expand_call(ex: Expansion, macro: ir.Macro, args: list[ir.Expr]) -> ir.Expr:
    """The hidden elements of one call of ``macro``, and the expression that replaces it.

    A parameter stands for its argument: the argument itself when it is a name or a
    number, else a hidden auxiliary that holds it. A parameter that the macro uses as a
    lookup or as data stands for the name it was given. The macro's elements become hidden
    stocks and auxiliaries named after the call (``__3_level``), with the dimensions of
    the call; the calls in their equations are expanded in turn.
    """
    state, base = ex.state, ex.base
    names: dict[str, ir.Expr] = {p: ex.ref(a, p) for p, a in zip(macro.params, args)}
    for e in macro.elements:
        names[e.name] = ir.Name(f"{base}_{e.name}")
        if state.space is not None:  # known before an equation of the macro reads it
            state.space.of[f"{base}_{e.name}"] = ex.dims

    def copy(tree: ir.Expr, context: tuple[str, ...] | None) -> ir.Expr:
        def swap(n: ir.Expr) -> ir.Expr:
            if isinstance(n, ir.Name):
                return names.get(n.id, n)
            given = names.get(n.func) if isinstance(n, ir.Call) else None
            if isinstance(n, ir.Call) and isinstance(given, ir.Name) and n.func in macro.params:
                return ir.Call(given.id, n.args, n.site)  # a lookup that the call was given
            return n

        renamed = ir.transform(tree, swap)
        return state.expand_inner(renamed, ex.owner, context)

    from .stateful import net_flow  # stateful imports this module

    body = ir.Model(macro.name, elements=macro.elements)
    inflows, outflows = wiring(body)
    for e in macro.elements:
        hidden = f"{base}_{e.name}"
        if e.kind == "stock":
            rate = e.rate if e.rate is not None else net_flow(inflows[e.name], outflows[e.name])
            init = e.equation if e.equation is not None else ir.Number(0)
            ex.hstock(hidden, copy(init, ex.dims), copy(rate, ex.dims))
        else:
            value = ir.Number(e.value) if e.value is not None else e.equation
            assert value is not None  # check_macros read the equations
            ex.haux(hidden, copy(value, ex.dims))
    assert macro.result is not None
    return copy(macro.result, None)  # it stands in the equation of the caller


def arity_error(macro: ir.Macro, call: ir.Call, owner: str) -> EquationError | None:
    """The error of a call with the wrong number of arguments, or None."""
    if len(call.args) == len(macro.params):
        return None
    return EquationError(
        msg(
            "arity",
            name=shown_text(macro.name),
            expected=len(macro.params),
            got=len(call.args),
            owner=shown_text(owner),
        )
    )
