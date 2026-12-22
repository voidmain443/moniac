"""Named dimensions in Python expressions: what ``Expr.sel`` and ``Expr.sum`` build.

An expression is a Python syntax tree whose names are model variables. The functions
here rewrite such a tree the way the model language writes dimensions: ``x.sel(region=
"seoul")`` gives ``x[seoul]`` and ``x.sum("age")`` gives ``SUM(x[age!])``.

A dimension of an expression is *free* at a variable when no enclosing ``SUM``, ``PROD``,
``VMIN`` or ``VMAX`` removes it there. Selecting an element and marking a dimension
change the variables at which the dimension is free.
"""

from __future__ import annotations

import ast
from collections.abc import Mapping, Sequence
from typing import Any

from .. import ir
from ..errors import DimensionError
from ..i18n import msg
from . import functions as F
from .dims import MARKED, Space, did_you_mean, dim_name, shown_names


def space_of(model: Any, node: ast.AST) -> Space:
    """The dimensions of ``model`` and of the variables that ``node`` names."""
    names = {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}
    of = {n: model.dims_of(n) for n in names if n in model.elements}
    return Space((d.to_ir() for d in model.dims.values()), of, model.lookup_names)


def dims_of(model: Any, node: ast.expr) -> tuple[str, ...]:
    """The dimensions of the expression ``node`` in ``model``."""
    if model is None or not model.dims:
        return ()
    return space_of(model, node).infer(ir.from_ast(node), ir.unparse(node))


def _reducer(node: ast.AST, space: Space) -> str | None:
    """The name of the function, if ``node`` calls one that removes dimensions."""
    if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
        return None
    if node.func.id in space.lookups:
        return None
    up = F.canonical(node.func.id)
    return up if up in MARKED else None


def _marks(node: ast.AST, space: Space) -> set[str]:
    """The dimensions marked with ``!`` in ``node``, outside the functions nested in it."""
    if _reducer(node, space):
        return set()
    if isinstance(node, ast.Starred) and isinstance(node.value, ast.Name):
        return {node.value.id}
    out: set[str] = set()
    for child in ast.iter_child_nodes(node):
        out |= _marks(child, space)
    return out


class _Rewrite:
    """Rewrites the variables of a tree at which a dimension is free.

    ``change(name, subs, marked, free)`` gets a variable, its subscripts as written, the
    dimensions among them marked with ``!`` and the dimensions free at it; it returns
    the new subscripts and marks, or None to leave the variable as it is. ``nested`` is
    set when a variable inside a nested function was changed.
    """

    def __init__(self, space: Space, change):
        self.space = space
        self.change = change
        self.nested = False

    def visit(self, node: Any, blocked: frozenset[str] = frozenset(), depth: int = 0) -> Any:
        if isinstance(node, ast.Call):
            func = node.func
            if _reducer(node, self.space):
                inner = blocked | set().union(*(_marks(a, self.space) for a in node.args))
                args = [self.visit(a, inner, depth + 1) for a in node.args]
            elif isinstance(func, ast.Name) and F.canonical(func.id) == "ELMCOUNT":
                return node  # its argument is the name of a dimension
            else:
                args = [self.visit(a, blocked, depth) for a in node.args]
            return ast.Call(func=func, args=args, keywords=[])
        if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name):
            sub = ir.from_ast(node)
            assert isinstance(sub, ir.Subscript)
            return self.variable(node, sub.value.id, sub.subs, sub.reduce, blocked, depth)
        if isinstance(node, ast.Name):
            return self.variable(node, node.id, (), (), blocked, depth)
        if not isinstance(node, ast.expr):
            return node
        fields = {}
        for name, value in ast.iter_fields(node):
            if isinstance(value, list):
                value = [
                    self.visit(v, blocked, depth) if isinstance(v, ast.AST) else v for v in value
                ]
            elif isinstance(value, ast.AST):
                value = self.visit(value, blocked, depth)
            fields[name] = value
        return type(node)(**fields)

    def variable(self, node, name, subs, marked, blocked, depth):
        have = self.space.of.get(name, ())
        if not have:
            return node
        if subs:
            _, stay, _ = self.space.resolve(ir.Subscript(ir.Name(name), subs, marked), name)
        else:
            stay = have
        free = tuple(d for d in stay if d not in blocked and d not in marked)
        new = self.change(name, tuple(subs), tuple(marked), free)
        if new is None:
            return node
        if depth:
            self.nested = True
        new_subs, new_marked = new
        if not new_subs:
            return ast.Name(id=name, ctx=ast.Load())
        return ir.to_ast(ir.Subscript(ir.Name(name), tuple(new_subs), tuple(new_marked)))


def _need(model: Any, node: ast.expr, dims: Sequence[str]) -> tuple[Space, tuple[str, ...]]:
    """The space of ``node``, after checking that it has every one of ``dims``."""
    space = space_of(model, node) if model is not None else Space((), {})
    have = space.infer(ir.from_ast(node), ir.unparse(node)) if space else ()
    for d in dims:
        if d not in have:
            shown = ", ".join(have) or msg("dim_none")
            raise DimensionError(
                msg("expr_no_dim", expr=ir.unparse(node), dim=d, dims=shown) + did_you_mean(d, have)
            )
    return space, have


def select(model: Any, node: ast.expr, picks: Mapping[str, str]) -> ast.expr:
    """``node`` with one element selected for each dimension of ``picks``."""
    space, _ = _need(model, node, list(picks))
    for d, label in picks.items():
        if label not in space.labels[d]:
            raise DimensionError(
                msg("dim_no_label", label=label, dim=d, elements=shown_names(space.labels[d]))
                + did_you_mean(label, space.labels[d])
            )

    def change(name, subs, marked, free):
        chosen = [d for d in free if d in picks]
        if not chosen:
            return None
        new = [picks[s] if s in chosen else s for s in subs]
        new += [picks[d] for d in chosen if d not in subs]
        return new, marked

    return _Rewrite(space, change).visit(node)


def _mark(space: Space, node: ast.expr, dims: Sequence[str]) -> tuple[ast.expr, bool]:
    """``node`` with ``dims`` marked where they are free, and whether a variable inside
    a nested function was marked."""

    def change(name, subs, marked, free):
        chosen = [d for d in free if d in dims]
        if not chosen:
            return None
        return [*subs, *(d for d in chosen if d not in subs)], [*marked, *chosen]

    rewrite = _Rewrite(space, change)
    return rewrite.visit(node), rewrite.nested


def _has(space: Space, node: ast.expr, dims: Sequence[str]) -> bool:
    """True when ``node`` has one of ``dims``."""
    have = space.infer(ir.from_ast(node), ir.unparse(node))
    return any(d in have for d in dims)


def reduce(model: Any, node: ast.expr, func: str, dims: Sequence[Any] | Any = None) -> ast.expr:
    """``func(node)`` over ``dims`` (all the dimensions of ``node`` when None)."""
    if dims is None:
        wanted = None
    elif isinstance(dims, str) or not isinstance(dims, Sequence):
        wanted = [dim_name(dims)]
    else:
        wanted = [dim_name(d) for d in dims]
    space, have = _need(model, node, wanted or ())
    if wanted is None:
        wanted = list(have)
    if not wanted:
        raise DimensionError(
            msg("expr_no_dim", expr=ir.unparse(node), dim="*", dims=msg("dim_none"))
        )
    return _reduce(space, node, func, wanted)


def _reduce(space: Space, node: ast.expr, func: str, dims: Sequence[str]) -> ast.expr:
    if _reducer(node, space) == func and isinstance(node, ast.Call):
        # SUM over a SUM is one SUM over the dimensions of both
        marked, _ = _mark(space, node.args[0], dims)
        return ast.Call(func=node.func, args=[marked], keywords=[])
    if func == "SUM" and isinstance(node, ast.BinOp):
        # a factor or divisor without the dimensions comes out of the sum
        left, right = _has(space, node.left, dims), _has(space, node.right, dims)
        if isinstance(node.op, (ast.Mult, ast.Div)) and left and not right:
            return ast.BinOp(
                left=_reduce(space, node.left, func, dims), op=node.op, right=node.right
            )
        if isinstance(node.op, ast.Mult) and right and not left:
            return ast.BinOp(
                left=node.left, op=node.op, right=_reduce(space, node.right, func, dims)
            )
    marked, nested = _mark(space, node, dims)
    if nested:
        raise DimensionError(msg("expr_reduce_inside", dim=", ".join(dims), expr=ir.unparse(node)))
    return ast.Call(func=ast.Name(id=func, ctx=ast.Load()), args=[marked], keywords=[])


def mark(
    model: Any, nodes: Sequence[ast.expr], dims: Sequence[Any] | Any = None, *, one: str = ""
) -> list[ast.expr]:
    """``nodes`` with ``dims`` marked with ``!``, for a function that reads its marks.

    Without ``dims`` every dimension of the nodes is marked. With ``one``, the name of
    a function that works along one dimension, ``dims`` is that dimension; it may be
    left out when the first node has just one, and then nothing is marked.
    """
    space = space_of(model, ast.Tuple(elts=list(nodes), ctx=ast.Load())) if model else Space((), {})
    each = [space.infer(ir.from_ast(n), ir.unparse(n)) if space else () for n in nodes]
    have = tuple(dict.fromkeys(d for dims_ in each for d in dims_))
    if dims is None:
        if one and len(each[0]) == 1:
            return list(nodes)
        if one or not have:
            raise DimensionError(
                msg("along_dim", func=one or "VECTOR_SELECT", owner=ir.unparse(nodes[0]))
            )
        wanted = list(have)
    elif isinstance(dims, str) or not isinstance(dims, Sequence):
        wanted = [dim_name(dims)]
    else:
        wanted = [dim_name(d) for d in dims]
    if one and len(wanted) != 1:
        raise DimensionError(msg("along_dim", func=one, owner=ir.unparse(nodes[0])))
    for d in wanted:
        if d not in have:
            shown = ", ".join(have) or msg("dim_none")
            raise DimensionError(
                msg("expr_no_dim", expr=ir.unparse(nodes[0]), dim=d, dims=shown)
                + did_you_mean(d, have)
            )
    out = []
    for node in nodes:
        marked, nested = _mark(space, node, wanted)
        if nested:
            raise DimensionError(
                msg("expr_reduce_inside", dim=", ".join(wanted), expr=ir.unparse(node))
            )
        out.append(marked)
    return out


def count(dims: Sequence[str]) -> ast.expr:
    """The number of elements of ``dims`` together, as ``ELMCOUNT(a) * ELMCOUNT(b)``."""
    out: ast.expr | None = None
    for d in dims:
        call = ast.Call(
            func=ast.Name(id="ELMCOUNT", ctx=ast.Load()),
            args=[ast.Name(id=d, ctx=ast.Load())],
            keywords=[],
        )
        out = call if out is None else ast.BinOp(left=out, op=ast.Mult(), right=call)
    assert out is not None
    return out
