"""Expression nodes of the model IR.

An equation is a tree of nine node types and no others: :class:`Number`,
:class:`Name`, :class:`Subscript`, :class:`Call`, :class:`Unary`, :class:`Binary`,
:class:`Compare`, :class:`Conditional` and :class:`Points`. The set is closed: a program
that handles these nine handles every equation moniac can read. Nodes are frozen dataclasses, so two trees
are equal when they have the same structure, and a tree can be shared between elements.

``str(node)`` gives the equation in the moniac language (``population * birth_rate``),
which reads back to the same tree.
"""

from __future__ import annotations

import ast
import keyword
import math
import re
import unicodedata
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import ClassVar

from ..errors import EquationError, ModelError
from ..i18n import msg

#: Operators of :class:`Unary`: plus, minus and logical negation.
UNARY_OPS = ("+", "-", "not")
#: Operators of :class:`Binary`: arithmetic, then the logical ``and`` and ``or``.
BINARY_OPS = ("+", "-", "*", "/", "//", "%", "**", "and", "or")
#: Operators of :class:`Compare`.
COMPARE_OPS = ("==", "!=", "<", "<=", ">", ">=")


class Expr:
    """Base class of the expression nodes."""

    __slots__ = ()
    #: The node's name in the JSON form (``"number"``, ``"call"``, ...).
    type: ClassVar[str] = ""

    def children(self) -> tuple[Expr, ...]:
        """The node's sub-expressions, in the order they are written."""
        return ()

    def __copy__(self) -> Expr:
        return self

    def __deepcopy__(self, memo: dict) -> Expr:
        return self  # a node cannot change, so a copy of a model shares its trees

    def __str__(self) -> str:
        return unparse(to_ast(self))


@dataclass(frozen=True, slots=True)
class Number(Expr):
    """A number literal.

    Attributes
    ----------
    value:
        The number. An integer literal stays an ``int`` (``2``) and a decimal one a
        ``float`` (``2.0``); both mean the same value, and the difference only keeps the
        form it was written in. A minus sign in an equation is a :class:`Unary` node.
    """

    value: int | float
    type: ClassVar[str] = "number"


@dataclass(frozen=True, slots=True)
class Name(Expr):
    """A reference to a model element or to a reserved name (``time``, ``dt``, ``PI``).

    Attributes
    ----------
    id:
        The name as written.
    """

    id: str
    type: ClassVar[str] = "name"


@dataclass(frozen=True, slots=True)
class Subscript(Expr):
    """A variable with subscripts: ``population[seoul, age]`` or ``population[region!]``.

    Each subscript is the name of one of the variable's dimensions, which stays, or an
    element of one of them, which selects that element and removes the dimension. A
    dimension not named stays as well. A dimension marked with ``!`` is the one that the
    enclosing ``SUM``, ``PROD``, ``VMIN`` or ``VMAX`` removes.

    Attributes
    ----------
    value:
        The variable.
    subs:
        The subscripts as written: dimension names and elements.
    reduce:
        The dimension names among ``subs`` that are marked with ``!``.
    """

    value: Name
    subs: tuple[str, ...]
    reduce: tuple[str, ...] = ()
    type: ClassVar[str] = "subscript"

    def children(self) -> tuple[Expr, ...]:
        return (self.value,)


@dataclass(frozen=True, slots=True)
class Call(Expr):
    """A call of a built-in function, a lookup or a Python function of the model.

    Attributes
    ----------
    func:
        The function's name as written; built-in names are case-insensitive
        (``smooth`` and ``SMOOTH`` are the same function).
    args:
        The arguments, in order.
    site:
        In the expanded IR only: the number of the call's random stream (random
        functions), history (``DELAY_FIXED``), held value (``SAMPLE_IF_TRUE``) or kept
        amounts (``DELAY_CONVEYOR``, ``QUEUE_FIFO``), and of an ``ACTIVE_INITIAL``. None
        before expansion.
    """

    func: str
    args: tuple[Expr, ...] = ()
    site: int | None = None
    type: ClassVar[str] = "call"

    def children(self) -> tuple[Expr, ...]:
        return self.args


@dataclass(frozen=True, slots=True)
class Unary(Expr):
    """A unary operation: ``-x``, ``+x`` or ``not x``.

    Attributes
    ----------
    op:
        One of :data:`UNARY_OPS`.
    operand:
        The operand.
    """

    op: str
    operand: Expr
    type: ClassVar[str] = "unary"

    def children(self) -> tuple[Expr, ...]:
        return (self.operand,)


@dataclass(frozen=True, slots=True)
class Binary(Expr):
    """A binary operation: arithmetic, or the logical ``and`` and ``or``.

    ``a and b and c`` is ``(a and b) and c``: chains nest to the left.

    Attributes
    ----------
    op:
        One of :data:`BINARY_OPS`.
    left:
        The left operand.
    right:
        The right operand.
    """

    op: str
    left: Expr
    right: Expr
    type: ClassVar[str] = "binary"

    def children(self) -> tuple[Expr, ...]:
        return (self.left, self.right)


@dataclass(frozen=True, slots=True)
class Compare(Expr):
    """A comparison, possibly chained: ``a < b`` or ``0 <= x < 1``.

    A chain means every neighbouring pair holds (``0 <= x and x < 1``), with each operand
    computed once.

    Attributes
    ----------
    ops:
        The operators, each one of :data:`COMPARE_OPS`.
    operands:
        The operands, one more than ``ops``.
    """

    ops: tuple[str, ...]
    operands: tuple[Expr, ...]
    type: ClassVar[str] = "compare"

    def children(self) -> tuple[Expr, ...]:
        return self.operands


@dataclass(frozen=True, slots=True)
class Conditional(Expr):
    """``then if test else orelse``, the inline form of ``IF_THEN_ELSE(test, then, orelse)``.

    Attributes
    ----------
    test:
        The condition (non-zero is true).
    then:
        The value where the condition holds.
    orelse:
        The value elsewhere.
    """

    test: Expr
    then: Expr
    orelse: Expr
    type: ClassVar[str] = "conditional"

    def children(self) -> tuple[Expr, ...]:
        return (self.test, self.then, self.orelse)


@dataclass(frozen=True, slots=True)
class Points(Expr):
    """A literal table of ``(x, y)`` points: the second argument of ``WITH_LOOKUP``.

    Attributes
    ----------
    points:
        The points, in the order written.
    """

    points: tuple[tuple[float, float], ...]
    type: ClassVar[str] = "points"


#: Every node type, by its JSON name.
NODE_TYPES: dict[str, type[Expr]] = {
    cls.type: cls
    for cls in (Number, Name, Subscript, Call, Unary, Binary, Compare, Conditional, Points)
}


# --------------------------------------------------------------------------
# walking trees
# --------------------------------------------------------------------------


#: The most levels that an equation of a model in JSON form is nested, and the most
#: terms on the way from the whole equation to one name or number (IR-DOC-5). Python's
#: parser takes 200 parentheses inside one another, and the code of a level has up to
#: two; with 250 terms an equation takes 750 of the 1000 frames of Python's stack.
MAX_LEVELS = 100
MAX_TERMS = 250


def walk(expr: Expr) -> Iterator[Expr]:
    """Every node of ``expr``, parents before children, in written order."""
    stack = [expr]
    while stack:
        node = stack.pop()
        yield node
        stack.extend(reversed(node.children()))


def names(expr: Expr) -> list[str]:
    """The names ``expr`` reads, in written order, each once (function names excluded)."""
    seen: dict[str, None] = {}
    for node in walk(expr):
        if isinstance(node, Name):
            seen.setdefault(node.id)
    return list(seen)


def calls(expr: Expr) -> list[Call]:
    """The calls in ``expr``, outer calls before the calls in their arguments."""
    return [node for node in walk(expr) if isinstance(node, Call)]


def measure(expr: Expr) -> tuple[int, int, int]:
    """The size of ``expr``: its nodes, the names of variables and functions among them,
    and the characters of what it writes besides operators and brackets: those names,
    the subscripts and the numbers.

    The limits on what copies bring count these (LANG-MOD-8, SEM-MACRO-3): they do not
    depend on how an equation is spelled. A node of any other kind writes a few
    characters, so the nodes bound the rest of the text.
    """
    nodes = named = letters = 0
    for node in walk(expr):
        nodes += 1
        if isinstance(node, Name):
            named += 1
            letters += len(node.id)
        elif isinstance(node, Call):
            named += 1
            letters += len(node.func)
        elif isinstance(node, Number):
            letters += _written(node.value)
        elif isinstance(node, Subscript):
            letters += sum(map(len, node.subs))
        elif isinstance(node, Points):
            nodes += len(node.points)
    return nodes, named, letters


def _written(value: int | float) -> int:
    """The characters that a number takes when it is written. A whole number is written
    with all its digits, which may be thousands: past 64 bits their number is found from
    the bits, at most one too many, and the number is not written to count them."""
    if isinstance(value, float):
        return len(repr(value))
    if value.bit_length() <= 64:
        return len(str(value))
    return value.bit_length() * 30103 // 100000 + 1


def literal_number(expr: Expr) -> float | None:
    """The value of a number literal, with any signs in front (``-0.5``), else None.

    A whole number too large for a double gives an infinity.
    """
    if isinstance(expr, Number):
        try:
            return float(expr.value)
        except OverflowError:
            return math.inf
    if isinstance(expr, Unary) and expr.op in ("-", "+"):
        inner = literal_number(expr.operand)
        if inner is not None:
            return -inner if expr.op == "-" else inner
    return None


def transform(expr: Expr, fn: Callable[[Expr], Expr]) -> Expr:
    """Rebuild ``expr`` bottom-up: ``fn`` gets each node after its children were rebuilt.

    Children are visited in written order, so side effects in ``fn`` (numbering, say)
    happen in the order a reader meets the nodes.
    """
    if isinstance(expr, Call):
        new: Expr = Call(expr.func, tuple(transform(a, fn) for a in expr.args), expr.site)
    elif isinstance(expr, Subscript):
        value = transform(expr.value, fn)
        # a subscripted name stays one; anything else has lost its subscripts' meaning
        new = Subscript(value, expr.subs, expr.reduce) if isinstance(value, Name) else value
    elif isinstance(expr, Unary):
        new = Unary(expr.op, transform(expr.operand, fn))
    elif isinstance(expr, Binary):
        new = Binary(expr.op, transform(expr.left, fn), transform(expr.right, fn))
    elif isinstance(expr, Compare):
        new = Compare(expr.ops, tuple(transform(o, fn) for o in expr.operands))
    elif isinstance(expr, Conditional):
        new = Conditional(
            transform(expr.test, fn), transform(expr.then, fn), transform(expr.orelse, fn)
        )
    else:
        new = expr
    return fn(new)


# --------------------------------------------------------------------------
# Python syntax trees
# --------------------------------------------------------------------------

_UNARY_AST: dict[str, type[ast.unaryop]] = {"+": ast.UAdd, "-": ast.USub, "not": ast.Not}
_BINARY_AST: dict[str, type[ast.operator]] = {
    "+": ast.Add,
    "-": ast.Sub,
    "*": ast.Mult,
    "/": ast.Div,
    "//": ast.FloorDiv,
    "%": ast.Mod,
    "**": ast.Pow,
}
_BOOL_AST: dict[str, type[ast.boolop]] = {"and": ast.And, "or": ast.Or}
_COMPARE_AST: dict[str, type[ast.cmpop]] = {
    "==": ast.Eq,
    "!=": ast.NotEq,
    "<": ast.Lt,
    "<=": ast.LtE,
    ">": ast.Gt,
    ">=": ast.GtE,
}
_AST_OP = {
    cls: op
    for table in (_UNARY_AST, _BINARY_AST, _BOOL_AST, _COMPARE_AST)
    for op, cls in table.items()
}


def _operator(table, op: object):
    """A new node for ``op``, one of the operators of ``table``; any other is an error,
    never another operator."""
    cls = table.get(op) if isinstance(op, str) else None
    if cls is None:
        raise ModelError(msg("ir_bad", what=f"the operator {str(op)[:20]!r}"))
    return cls()


def unary_op(op: str) -> ast.unaryop:
    """A new Python operator node for an operator of :class:`Unary`."""
    return _operator(_UNARY_AST, op)


def binary_op(op: str) -> ast.operator:
    """A new Python operator node for an arithmetic operator of :class:`Binary`."""
    return _operator(_BINARY_AST, op)


def compare_op(op: str) -> ast.cmpop:
    """A new Python operator node for an operator of :class:`Compare`."""
    return _operator(_COMPARE_AST, op)


def is_path(text: object) -> bool:
    """True when ``text`` can stand in an equation as the name of a variable or of a
    function: a name, or names joined by dots (LANG-MOD-4)."""
    return isinstance(text, str) and all(
        part.isidentifier() and not keyword.iskeyword(part) for part in text.split(".")
    )


def checked_name(text: object) -> str:
    """``text``, which is a name or a path; anything else is an error. Text that is
    no name would read as something else once it is written into an equation."""
    if not is_path(text):
        raise ModelError(msg("ir_bad", what=f"the name {str(text)[:60]!r}"))
    assert isinstance(text, str)
    return text


def check_compare(expr: Compare) -> None:
    """A comparison has one operator fewer than operands."""
    if not expr.ops or len(expr.operands) != len(expr.ops) + 1:
        raise ModelError(
            msg(
                "ir_bad",
                what=f"a comparison with {len(expr.ops)} operators and "
                f"{len(expr.operands)} operands",
            )
        )


def number_ast(value: float) -> ast.expr:
    """A Python literal for ``value``; a negative number gets an explicit minus sign."""
    if value < 0 or (value == 0 and math.copysign(1.0, value) < 0):
        return ast.UnaryOp(op=ast.USub(), operand=ast.Constant(-value))
    return ast.Constant(value)


_WORD = r"[^\s,\[\]!\"'#;:=\\\x00-\x1f\x7f-\x9f]++"
#: The name of an element of a dimension as the grammar reads it (the token ``STRING``,
#: without its quotes): words with one blank between them, without a comma, a square
#: bracket, a quote, a backslash, one of ``! # ; : =`` or a control character. It stays
#: on its line and reads the same in a file as in an equation. :func:`is_label` holds
#: the whole rule.
LABEL = rf"{_WORD}(?: {_WORD})*+"  # possessive: no memory for each word of a long text
_LABEL_RE = re.compile(LABEL)


def label_text(text: object) -> str:
    """An element's name as a model holds it: in the form NFKC, as a name is
    (LANG-LEX-5), and without blanks at its ends. Text that reads the same is one
    element, whatever program wrote it."""
    return unicodedata.normalize("NFKC", str(text)).strip()


def is_label(text: str) -> bool:
    """True for text that can name an element of a dimension (LANG-DIM-1).

    It is the words of :data:`LABEL`, and every character of them shows: a letter, a
    mark, a number, a punctuation mark or a symbol. A zero-width space, a mark that
    turns the direction of the text and a character that Unicode has not assigned
    are none of these, so two elements that look the same are the same, and Python
    writes such a name between quotes as it is.
    """
    return bool(_LABEL_RE.fullmatch(text)) and text.isprintable()


def is_plain_label(text: str) -> bool:
    """True when a dimension name or an element can stand in a subscript without quotes:
    it is an identifier and not a Python keyword."""
    return text.isidentifier() and not keyword.iskeyword(text)


_STAR_RE = re.compile(r"(?:(?<=\[)|(?<=, ))\*([^\W\d]\w*)")
_QUOTED_RE = re.compile(r"'([^'\n]*)'")


def unparse(node: ast.AST) -> str:
    """The text of a Python syntax tree in the moniac language.

    As ``ast.unparse``, except within subscripts: a dimension that a function removes is
    written ``region!`` (the tree holds it as a starred name) and an element in quotes
    is written with double quotes, ``"0-14"``.
    """
    text = ast.unparse(node)
    if "[" not in text:
        return text
    return _QUOTED_RE.sub(r'"\1"', _STAR_RE.sub(r"\1!", text)).replace("!,]", "!]")


def _sub_ast(sub: str, marked: bool) -> ast.expr:
    if not is_plain_label(sub):
        return ast.Constant(sub)
    name = ast.Name(id=sub, ctx=ast.Load())
    return ast.Starred(value=name, ctx=ast.Load()) if marked else name


def chain(op: str, expr: Expr) -> list[Expr]:
    """The operands of a left-nested chain of ``op`` (``a and b and c`` gives three)."""
    out: list[Expr] = []
    while isinstance(expr, Binary) and expr.op == op:
        out.append(expr.right)
        expr = expr.left
    out.append(expr)
    return out[::-1]


def to_ast(expr: Expr) -> ast.expr:
    """The Python syntax tree of ``expr``, as the moniac language writes it.

    ``ast.unparse`` of the result is the equation text; ``IF_THEN_ELSE`` stays a call and
    a :class:`Conditional` becomes Python's ``a if c else b``.
    """
    if isinstance(expr, Number):
        return number_ast(expr.value)
    if isinstance(expr, Name):
        return ast.Name(id=checked_name(expr.id), ctx=ast.Load())
    if isinstance(expr, Subscript):
        subs: list[ast.expr] = [_sub_ast(s, s in expr.reduce) for s in expr.subs]
        index = subs[0] if len(subs) == 1 else ast.Tuple(elts=subs, ctx=ast.Load())
        if isinstance(index, ast.Starred):  # a[*b] is a tuple of one in Python's syntax
            index = ast.Tuple(elts=[index], ctx=ast.Load())
        return ast.Subscript(value=to_ast(expr.value), slice=index, ctx=ast.Load())
    if isinstance(expr, Call):
        return ast.Call(
            func=ast.Name(id=checked_name(expr.func), ctx=ast.Load()),
            args=[to_ast(a) for a in expr.args],
            keywords=[],
        )
    if isinstance(expr, Unary):
        return ast.UnaryOp(op=unary_op(expr.op), operand=to_ast(expr.operand))
    if isinstance(expr, Binary):
        if isinstance(expr.op, str) and expr.op in _BOOL_AST:
            return ast.BoolOp(
                op=_BOOL_AST[expr.op](), values=[to_ast(v) for v in chain(expr.op, expr)]
            )
        return ast.BinOp(left=to_ast(expr.left), op=binary_op(expr.op), right=to_ast(expr.right))
    if isinstance(expr, Compare):
        check_compare(expr)
        return ast.Compare(
            left=to_ast(expr.operands[0]),
            ops=[compare_op(op) for op in expr.ops],
            comparators=[to_ast(o) for o in expr.operands[1:]],
        )
    if isinstance(expr, Conditional):
        return ast.IfExp(test=to_ast(expr.test), body=to_ast(expr.then), orelse=to_ast(expr.orelse))
    if isinstance(expr, Points):
        return ast.Tuple(
            elts=[
                ast.Tuple(elts=[number_ast(x), number_ast(y)], ctx=ast.Load())
                for x, y in expr.points
            ],
            ctx=ast.Load(),
        )
    raise TypeError(f"not an IR expression: {expr!r}")


def code_name(name: str) -> str:
    """The name that generated code uses for the element ``name``.

    A member of a module is named by a path with dots, ``retailer.orders``; code holds
    no attribute, so the path is written with two underscores, ``retailer__orders``. Any
    other name stays as it is.
    """
    return name.replace(".", "__")


def split_path(name: str) -> tuple[str, str]:
    """``("plant.line1", "buffer")`` for ``plant.line1.buffer``: the module of a name and
    the name inside it. The module is empty for a name of the model itself."""
    module, _, local = name.rpartition(".")
    return module, local


def dotted_name(node: ast.AST) -> str | None:
    """``"labour.population"`` for the syntax tree of that text: a name, a dot and a
    name, any number of times. None for an attribute of anything else (a call, a
    number) and for a part that starts with two underscores (``x.__class__``)."""
    parts: list[str] = []
    while isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Load):
        parts.append(node.attr)
        node = node.value
    if not parts or not isinstance(node, ast.Name) or not isinstance(node.ctx, ast.Load):
        return None
    parts.append(node.id)
    if any(part.startswith("__") for part in parts):
        return None
    return ".".join(reversed(parts))


def _points(node: ast.Tuple | ast.List, owner: str) -> Points:
    points = []
    for item in node.elts:
        if not isinstance(item, (ast.Tuple, ast.List)) or len(item.elts) != 2:
            raise EquationError(msg("equation_unsupported", owner=owner, what="lookup point"))
        x, y = (literal_number(from_ast(e, owner)) for e in item.elts)
        if x is None or y is None:
            raise EquationError(msg("equation_unsupported", owner=owner, what="lookup point"))
        points.append((x, y))
    return Points(tuple(points))


def _subscript(node: ast.Subscript, owner: str) -> Subscript:
    value = node.value.id if isinstance(node.value, ast.Name) else dotted_name(node.value)
    if value is None:
        raise EquationError(msg("equation_unsupported", owner=owner, what="subscript"))
    items = node.slice.elts if isinstance(node.slice, ast.Tuple) else [node.slice]
    subs: list[str] = []
    marked: list[str] = []
    for item in items:
        if isinstance(item, ast.Starred) and isinstance(item.value, ast.Name):
            subs.append(item.value.id)
            marked.append(item.value.id)
        elif isinstance(item, ast.Name):
            subs.append(item.id)
        elif isinstance(item, ast.Constant) and isinstance(item.value, str):
            label = label_text(item.value)
            if not is_label(label):
                raise EquationError(msg("equation_unsupported", owner=owner, what="subscript"))
            subs.append(label)
        else:
            raise EquationError(msg("equation_unsupported", owner=owner, what="subscript"))
    if not subs:
        raise EquationError(msg("equation_unsupported", owner=owner, what="subscript"))
    return Subscript(Name(value), tuple(subs), tuple(marked))


def from_ast(node: ast.AST, owner: str = "?") -> Expr:
    """The IR of a checked Python syntax tree (see :func:`moniac.core.expr.parse_expr`).

    ``owner`` names the element in error messages. A tuple of ``(x, y)`` pairs becomes
    :class:`Points`; any other construct outside the nine node types is an error.
    """
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        if isinstance(node.value, bool):
            raise EquationError(msg("equation_unsupported", owner=owner, what=repr(node.value)))
        return Number(node.value)
    if isinstance(node, ast.Name):
        return Name(node.id)
    if isinstance(node, ast.Attribute) and (path := dotted_name(node)) is not None:
        return Name(path)  # a member of a module: one name (LANG-MOD-4)
    if isinstance(node, ast.Subscript):
        return _subscript(node, owner)
    if isinstance(node, ast.Call) and not node.keywords:
        func = node.func.id if isinstance(node.func, ast.Name) else dotted_name(node.func)
        if func is not None:
            return Call(func, tuple(from_ast(a, owner) for a in node.args))
    if isinstance(node, ast.UnaryOp):
        return Unary(_AST_OP[type(node.op)], from_ast(node.operand, owner))
    if isinstance(node, ast.BinOp):
        return Binary(
            _AST_OP[type(node.op)], from_ast(node.left, owner), from_ast(node.right, owner)
        )
    if isinstance(node, ast.BoolOp):
        op = _AST_OP[type(node.op)]
        out = from_ast(node.values[0], owner)
        for value in node.values[1:]:
            out = Binary(op, out, from_ast(value, owner))
        return out
    if isinstance(node, ast.Compare):
        return Compare(
            tuple(_AST_OP[type(op)] for op in node.ops),
            tuple(from_ast(o, owner) for o in (node.left, *node.comparators)),
        )
    if isinstance(node, ast.IfExp):
        return Conditional(
            from_ast(node.test, owner), from_ast(node.body, owner), from_ast(node.orelse, owner)
        )
    if isinstance(node, (ast.Tuple, ast.List)):
        if not node.elts:
            raise EquationError(msg("equation_unsupported", owner=owner, what="lookup points"))
        return _points(node, owner)
    raise EquationError(msg("equation_unsupported", owner=owner, what=type(node).__name__))
