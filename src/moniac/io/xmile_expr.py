"""XMILE equations: text to the model IR and back.

XMILE has its own equation syntax (section 3 of the standard): ``IF c THEN a ELSE b``,
``=`` and ``<>`` for comparisons, ``^`` for powers, ``MOD`` as an operator, names in double
quotes and comments in braces. :func:`parse` reads it with a tokenizer and a
recursive-descent parser of its own and builds expression nodes of :mod:`moniac.ir`
directly, so no text of a file is ever evaluated; what a name or a call means is decided
by the :class:`Scope` the reader passes in. :func:`write` prints an expression of the IR
as XMILE text.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable
from typing import Protocol

from .. import ir
from ..errors import ModelError
from ..i18n import msg


class XmileSyntaxError(ValueError):
    """An equation that is not XMILE syntax."""


class ArrayError(XmileSyntaxError):
    """An equation that uses an array in a way moniac does not read: a subscript that
    is an expression, or a subscript on a variable that is no array."""


class ModuleError(XmileSyntaxError):
    """An equation that names a variable of a module (``module.variable``)."""


class Scope(Protocol):
    """What the names and calls of an equation mean (the reader implements it)."""

    def name(self, text: str, quoted: bool) -> ir.Expr:
        """The expression for a name as written."""
        ...

    def call(self, text: str, args: tuple[ir.Expr, ...], quoted: bool = False) -> ir.Expr:
        """The expression for a call of ``text`` with ``args``. A name in quotes is the
        name of a variable, never of a function."""
        ...

    def subscript(self, text: str, items: list[tuple[str, str]]) -> ir.Expr:
        """The expression for ``text[...]``. Each item is ``(text, kind)``: ``"name"`` for
        the name of a dimension or an element, ``"mark"`` for a name with ``!`` after
        it, and ``("*", "all")`` for every element of the dimension at that place."""
        ...


# The repetitions of a group are possessive: Python's ``re`` keeps memory for each one
# otherwise, and a name may be as long as the file
_TOKEN = re.compile(
    r"""
    (?P<space>\s+|\{[^{}]*\})
  | (?P<number>(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)
  | (?P<quoted>"[^"\\]*+(?:\\.[^"\\]*+)*+")
  | (?P<ident>\.?[^\W\d][\w$]*+(?:\.[^\W\d][\w$]*+)*+)
  | (?P<op><=|>=|<>|!=|==|&&|\|\||[-+*/^(),<>=\[\]!&|])
    """,
    re.VERBOSE,
)
_KEYWORDS = {"if", "then", "else", "and", "or", "not", "mod"}
_ALIASES = {"&&": "and", "&": "and", "||": "or", "|": "or", "!": "not", "==": "=", "!=": "<>"}
_COMPARE = {"=": "==", "<>": "!=", "<": "<", "<=": "<=", ">": ">", ">=": ">="}


def _tokens(text: str) -> list[tuple[str, str]]:
    """``(kind, text)`` pairs: ``number``, ``quoted``, ``ident``, ``kw`` or ``op``."""
    out, pos = [], 0
    while pos < len(text):
        m = _TOKEN.match(text, pos)
        if not m:
            raise XmileSyntaxError(text[pos : pos + 20])
        pos = m.end()
        kind = m.lastgroup
        value = m.group()
        if kind == "space":
            continue
        if kind == "ident" and value.lower() in _KEYWORDS:
            out.append(("kw", value.lower()))
        elif kind == "op" and value in _ALIASES:
            alias = _ALIASES[value]
            out.append(("kw" if alias in _KEYWORDS else "op", alias))
        else:
            assert kind is not None
            out.append((kind, value))
    return out


#: The most levels that the text of an XMILE equation may be nested, parentheses that mean
#: nothing included. The parser calls itself for each, so it counts them; the levels of
#: the equation itself have the limit of both readers (:data:`moniac.io.arrays.MAX_NESTED`).
MAX_NESTING = 200
#: The most digits of a whole number in an equation.
MAX_DIGITS = 300


class _Parser:
    """Recursive descent over the tokens, lowest precedence first."""

    def __init__(self, text: str, scope: Scope):
        self.tokens = _tokens(text)
        self.scope = scope
        self.i = 0
        self.depth = 0
        self.bare: ir.Expr | None = None  # what the last row of operators built
        self.chained = False  # a comparison of a comparison, without parentheses

    def deeper(self) -> None:
        self.depth += 1
        if self.depth > MAX_NESTING:
            raise XmileSyntaxError(f"nested more than {MAX_NESTING} levels deep")

    def peek(self) -> tuple[str, str]:
        return self.tokens[self.i] if self.i < len(self.tokens) else ("end", "")

    def take(self, kind: str, value: str | None = None) -> bool:
        k, v = self.peek()
        if k == kind and (value is None or v == value):
            self.i += 1
            return True
        return False

    def expect(self, kind: str, value: str) -> None:
        if not self.take(kind, value):
            raise XmileSyntaxError(f"{value!r} expected before {self.peek()[1]!r}")

    def expression(self) -> ir.Expr:
        self.deeper()
        if self.take("kw", "if"):
            test = self.expression()
            self.expect("kw", "then")
            then = self.expression()
            self.expect("kw", "else")
            out: ir.Expr = ir.Call("IF_THEN_ELSE", (test, then, self.expression()))
        else:
            out = self.binary(1)
        self.depth -= 1
        return out

    # operators from the lowest precedence to the highest
    LEVELS: tuple[tuple[str, ...], ...] = (
        ("or",),
        ("and",),
        ("=", "<>"),
        ("<", "<=", ">", ">="),
        ("+", "-"),
        ("*", "/", "mod"),
    )
    PRECEDENCE = {op: level for level, ops in enumerate(LEVELS, start=1) for op in ops}

    def binary(self, level: int) -> ir.Expr:
        """Operators of ``level`` and above, each joining to the left. One call reads a
        whole row of operators, so a sum of many terms is no deeper than a sum of two."""
        left = self.unary()
        built = False
        while True:
            kind, op = self.peek()
            found = self.PRECEDENCE.get(op, 0) if kind in ("kw", "op") else 0
            if found < level:
                self.bare = left if built else None
                return left
            self.i += 1
            right = self.binary(found + 1)
            if op in _COMPARE:
                # a > b > c is (a > b) > c: operators of one level join to the left
                # (XMILE 1.0, section 3.3.1), where the same text in moniac is a chain
                for side, is_bare in ((left, built), (right, self.bare is right)):
                    self.chained |= is_bare and isinstance(side, ir.Compare)
                left = ir.Compare((_COMPARE[op],), (left, right))
            elif op == "mod":
                left = ir.Call("MODULO", (left, right))
            else:
                left = ir.Binary(op, left, right)
            built = True

    def unary(self) -> ir.Expr:
        # the operators in front of a value are read in a row and applied from the last
        ops: list[str] = []
        while True:
            if self.take("op", "-"):
                ops.append("-")
            elif self.take("op", "+"):
                ops.append("+")
            elif self.take("kw", "not"):
                ops.append("not")
            else:
                break
        base = self.primary()
        if self.take("op", "^"):  # right to left, and above the unary operators
            self.deeper()
            base = ir.Binary("**", base, self.unary())
            self.depth -= 1
        for op in reversed(ops):
            base = ir.Unary(op, base)
        return base

    def primary(self) -> ir.Expr:
        kind, value = self.peek()
        if kind == "number":
            self.i += 1
            if value.isdigit() and len(value) <= 15:
                return ir.Number(int(value))
            digits = len(value.split("e")[0].split("E")[0])
            number = float(value) if digits <= MAX_DIGITS else math.inf
            if math.isinf(number):
                raise XmileSyntaxError(f"the number {value[:20]}... is too large")
            return ir.Number(number)
        if kind == "op" and value == "(":
            self.i += 1
            inner = self.expression()
            self.expect("op", ")")
            return inner
        if kind == "kw" and value == "if":
            return self.expression()
        if kind in ("ident", "quoted"):
            self.i += 1
            if self.peek() == ("op", "["):
                return self.scope.subscript(value, self.subscripts(value))
            if self.take("op", "("):
                args: list[ir.Expr] = []
                if not self.take("op", ")"):
                    args.append(self.expression())
                    while self.take("op", ","):
                        args.append(self.expression())
                    self.expect("op", ")")
                return self.scope.call(value, tuple(args), kind == "quoted")
            return self.scope.name(value, kind == "quoted")
        raise XmileSyntaxError(f"unexpected {value!r}" if value else "the equation ends early")

    def subscripts(self, owner: str) -> list[tuple[str, str]]:
        """The items between ``[`` and ``]`` after the name ``owner``."""
        self.expect("op", "[")
        items: list[tuple[str, str]] = []
        while True:
            kind, value = self.peek()
            if (kind, value) == ("op", "*"):
                self.i += 1
                items.append(("*", "all"))
            elif kind in ("ident", "quoted", "number"):
                self.i += 1
                items.append((value, "mark" if self.take("kw", "not") else "name"))
            else:
                raise ArrayError(owner)
            if self.take("op", "]"):
                return items
            if not self.take("op", ","):
                raise ArrayError(owner)  # an expression as a subscript


def map_references(expr: ir.Expr, fn: Callable[[ir.Expr], ir.Expr]) -> ir.Expr:
    """Rebuild ``expr`` with ``fn`` applied to every reference of a variable: a name, or
    a name with subscripts as one node (:func:`moniac.ir.transform` visits the name
    inside a subscript on its own)."""
    hidden: list[ir.Expr] = []

    def hide(node: ir.Expr) -> ir.Expr:
        if isinstance(node, ir.Subscript):
            hidden.append(node)
            return ir.Name(f"\x00{len(hidden) - 1}")
        return node

    def show(node: ir.Expr) -> ir.Expr:
        if isinstance(node, ir.Name):
            return fn(hidden[int(node.id[1:])] if node.id.startswith("\x00") else node)
        return node

    return ir.transform(ir.transform(expr, hide), show)


def parse(text: str, scope: Scope) -> ir.Expr:
    """The IR of an XMILE equation; ``scope`` resolves its names and calls.

    Raises :class:`XmileSyntaxError` (or its subclasses for arrays and modules) for text
    that is not an equation moniac can read.
    """
    parser = _Parser(text, scope)
    if not parser.tokens:
        raise XmileSyntaxError("the equation is empty")
    try:
        expr = parser.expression()
    except RecursionError:  # the caller's own stack was deep already
        raise XmileSyntaxError(f"nested more than {MAX_NESTING} levels deep") from None
    if parser.i != len(parser.tokens):
        raise XmileSyntaxError(f"unexpected {parser.peek()[1]!r}")
    if parser.chained:
        note = getattr(scope, "compared_in_a_row", None)
        if note is not None:
            note()
    return expr


# --------------------------------------------------------------------------
# writing
# --------------------------------------------------------------------------

#: Words an XMILE equation reads as something else than a variable; a variable with such
#: a name is written in double quotes.
RESERVED_WORDS = frozenset(
    {"if", "then", "else", "and", "or", "not", "mod", "time", "dt", "starttime", "stoptime"}
    | {"pi", "inf", "self"}
)

_PRECEDENCE = {"or": 1, "and": 2, "==": 3, "!=": 3, "<": 4, "<=": 4, ">": 4, ">=": 4}
_PRECEDENCE.update({"+": 5, "-": 5, "*": 6, "/": 6, "%": 6, "unary": 7, "**": 8})
_COMPARE_TEXT = {"==": "=", "!=": "<>"}
_BINARY_TEXT = {"%": "MOD", "**": "^", "and": "AND", "or": "OR"}
_ATOM = 9
_LOWEST = 0
#: The most characters that :func:`~moniac.io.xmile_write.to_xmile` writes a second time
#: for one document, where XMILE has no function that names an argument once: a chain of
#: comparisons, ``INTEGER``, ``XIDZ``, ``ZIDZ`` and ``PULSE``.
MAX_REPEATED = 1_000_000


def number_text(value: float) -> str:
    """A number as XMILE writes it: every digit it needs, ``INF`` for infinity."""
    if isinstance(value, int):
        return str(value)
    if value in (float("inf"), float("-inf")):
        return "INF" if value > 0 else "-INF"
    return repr(float(value))


class Writer:
    """Prints expressions of the IR as XMILE text.

    ``name`` gives the text of a name, ``call`` the text of a call and ``subscript`` the
    text of a variable with subscripts: ``call`` gets the call and a function that writes
    an argument (the function table of the XMILE writer decides which arguments to
    write). Operators are written here.
    """

    def __init__(
        self,
        name: Callable[[str], str],
        call: Callable[[ir.Call, Callable[[ir.Expr], str]], str],
        subscript: Callable[[ir.Subscript], str] | None = None,
    ):
        self.name = name
        self.call = call
        self.subscript = subscript
        self.repeated = 0

    def repeat(self, count: int) -> None:
        """``count`` more characters that are written a second time: asked before they
        are written."""
        self.repeated += count
        if self.repeated > MAX_REPEATED:
            raise ModelError(msg("xmile_too_much_again", limit=MAX_REPEATED))

    def text(self, expr: ir.Expr) -> str:
        """``expr`` as XMILE text."""
        return self._write(expr)[0]

    def _wrap(self, expr: ir.Expr, level: int, strict: bool = False) -> str:
        text, own = self._write(expr)
        return f"({text})" if own < level or (strict and own == level) else text

    def _write(self, expr: ir.Expr) -> tuple[str, int]:
        if isinstance(expr, ir.Number):
            signed = expr.value < 0 or str(expr.value).startswith("-")
            return number_text(expr.value), _PRECEDENCE["unary"] if signed else _ATOM
        if isinstance(expr, ir.Name):
            return self.name(expr.id), _ATOM
        if isinstance(expr, ir.Subscript) and self.subscript is not None:
            return self.subscript(expr), _ATOM
        if isinstance(expr, ir.Call):
            return self.call(expr, self.text), _ATOM
        if isinstance(expr, ir.Unary):
            # two signs in a row and a NOT beside an operator mean the same to every reader
            # only in parentheses of their own (PySD 3.15 reads --a as -a, and NOT a + b
            # as NOT (a + b))
            level = _PRECEDENCE["unary"]
            if expr.op == "not":
                return "NOT " + self._wrap(expr.operand, level, strict=True), _LOWEST
            return expr.op + self._wrap(expr.operand, level, strict=True), level
        if isinstance(expr, ir.Binary):
            if expr.op == "//" and expr.right == ir.Number(1):
                return f"INT({self.text(expr.left)})", _ATOM  # XMILE's INT rounds down
            if expr.op == "//":
                both = f"{self.text(expr.left)}, {self.text(expr.right)}"
                return f"moniac.FLOORDIV({both})", _ATOM
            level = _PRECEDENCE[expr.op]
            symbol = _BINARY_TEXT.get(expr.op, expr.op)
            if expr.op == "**":  # right to left; a signed base or exponent in brackets
                left = self._wrap(expr.left, level, strict=True)
                return f"{left} ^ {self._wrap(expr.right, level)}", level
            left = self._wrap(expr.left, level)
            if level > _PRECEDENCE["<"]:  # a - (-b): no sign behind an operator
                right, own = self._write(expr.right)
                if own <= level or own == _PRECEDENCE["unary"]:
                    right = f"({right})"
                return f"{left} {symbol} {right}", level
            return f"{left} {symbol} {self._wrap(expr.right, level, strict=True)}", level
        if isinstance(expr, ir.Compare):
            written = [self._write(operand) for operand in expr.operands]  # each once
            self.repeat(sum(len(text) for text, _ in written[1:-1]))  # a < b < c has b twice
            parts = []
            for op, left, right in zip(expr.ops, written, written[1:]):
                # a comparison of a comparison in parentheses, whichever binds tighter
                level = _PRECEDENCE["<"]
                a, b = (f"({text})" if own <= level else text for text, own in (left, right))
                parts.append(f"{a} {_COMPARE_TEXT.get(op, op)} {b}")
            if len(parts) == 1:
                return parts[0], _PRECEDENCE[expr.ops[0]]
            return " AND ".join(f"({p})" for p in parts), _PRECEDENCE["and"]
        if isinstance(expr, ir.Conditional):
            test, then, orelse = (self.text(e) for e in (expr.test, expr.then, expr.orelse))
            return f"(IF {test} THEN {then} ELSE {orelse})", _ATOM
        raise TypeError(f"not an expression XMILE can write: {expr!r}")
