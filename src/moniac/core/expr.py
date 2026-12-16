"""Equation text -> checked Python AST.

Equations use a small Python-like language that also accepts the common
Vensim spellings, so models from the Vensim tradition can be pasted with few
edits:

========================  ==========================
Vensim                    moniac (both are accepted)
========================  ==========================
``IF THEN ELSE(c, a, b)`` ``IF_THEN_ELSE(c, a, b)``
``a :AND: b``             ``a and b``
``x ^ 2``                 ``x ** 2``
``a = b`` (comparison)    ``a == b``
``a <> b``                ``a != b``
========================  ==========================

User text is never executed: it is parsed with :mod:`ast` and every node is
checked against a whitelist before the compiler turns it into code.
"""

from __future__ import annotations

import ast
import re
from typing import cast

from .. import ir
from ..errors import EquationError
from ..i18n import msg

# Vensim function names that contain spaces.
_MULTIWORD = (
    "IF THEN ELSE",
    "DELAY FIXED",
    "RANDOM NORMAL",
    "RANDOM UNIFORM",
    "PULSE TRAIN",
    "WITH LOOKUP",
    "SAMPLE IF TRUE",
    "TIME STEP",
    "INITIAL TIME",
    "FINAL TIME",
    "PINK NOISE",
)
_MULTIWORD_RE = [
    (
        re.compile(r"(?<!\w)" + r"[ \t]+".join(word.split()) + r"(?!\w)", re.IGNORECASE),
        word.replace(" ", "_"),
    )
    for word in _MULTIWORD
]
# Vensim lookup range prefix: [(0,0)-(10,10)],
_LOOKUP_RANGE_RE = re.compile(r"\[\s*\([^\[\]]*?\)\s*-\s*\([^\[\]]*?\)\s*\]\s*,?")
_NUMBER_RE = re.compile(r"^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$")
_CHAR_MAP = str.maketrans({"−": "-", "×": "*", "÷": "/", "·": "*"})

# Reserved names (case-insensitive except PI).
_RESERVED = {
    "time": "time",
    "dt": "dt",
    "time_step": "dt",
    "initial_time": "t0",
    "final_time": "t1",
    "saveper": "saveper",
}


def reserved_kind(name: str) -> str | None:
    """Return the reserved meaning of ``name`` (``"time"``, ``"dt"``, ...) or None."""
    if name == "PI":
        return "pi"
    return _RESERVED.get(name.lower())


_ALLOWED_NODES = (
    ast.Expression,
    ast.BinOp,
    ast.UnaryOp,
    ast.BoolOp,
    ast.Compare,
    ast.IfExp,
    ast.Call,
    ast.Name,
    ast.Load,
    ast.Constant,
    ast.Tuple,
    ast.List,
    ast.Add,
    ast.Sub,
    ast.Mult,
    ast.Div,
    ast.Pow,
    ast.Mod,
    ast.FloorDiv,
    ast.UAdd,
    ast.USub,
    ast.Not,
    ast.And,
    ast.Or,
    ast.Eq,
    ast.NotEq,
    ast.Lt,
    ast.LtE,
    ast.Gt,
    ast.GtE,
)


def is_number(text: str) -> bool:
    """True if ``text`` is a plain numeric literal such as ``0.03`` or ``-1e3``."""
    return bool(_NUMBER_RE.match(text.strip().replace("_", "")))


def join_multiword(text: str) -> str:
    """Write Vensim function names that contain spaces with underscores.

    ``IF THEN ELSE(a, b, c)`` becomes ``IF_THEN_ELSE(a, b, c)``; other text is unchanged.
    """
    for rx, rep in _MULTIWORD_RE:
        text = rx.sub(rep, text)
    return text


def preprocess(text: str) -> str:
    """Rewrite Vensim spellings and typographic symbols into Python syntax."""
    s = text.strip().translate(_CHAR_MAP)
    s = s.replace("≤", "<=").replace("≥", ">=").replace("≠", "!=")
    s = join_multiword(s)
    s = _LOOKUP_RANGE_RE.sub("", s)
    s = re.sub(r":AND:", " and ", s, flags=re.IGNORECASE)
    s = re.sub(r":OR:", " or ", s, flags=re.IGNORECASE)
    s = re.sub(r":NOT:", " not ", s, flags=re.IGNORECASE)
    s = s.replace("<>", "!=")
    s = s.replace("^", "**")
    # a lone "=" is a comparison (Vensim style)
    s = re.sub(r"(?<![<>=!])=(?!=)", "==", s)
    return s.strip()  # ":NOT: a" became " not a" (LANG-EXPR-2)


def parse_expr(text: str, owner: str = "?") -> ast.AST:
    """Parse one equation and return the checked expression node."""
    if text is None or not str(text).strip():
        raise EquationError(msg("equation_syntax", owner=owner, text="(empty)"))
    source = preprocess(str(text))
    try:
        tree = ast.parse(source, mode="eval")
    except SyntaxError as exc:
        raise EquationError(
            msg("equation_syntax", owner=owner, text=f"{text!s} ({exc.msg})")
        ) from None
    for node in ast.walk(tree):
        if not isinstance(node, _ALLOWED_NODES):
            raise EquationError(msg("equation_unsupported", owner=owner, what=type(node).__name__))
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name):
                raise EquationError(msg("equation_unsupported", owner=owner, what="call"))
            if node.keywords:
                raise EquationError(
                    msg("equation_unsupported", owner=owner, what="keyword argument")
                )
        elif isinstance(node, ast.Constant):
            if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
                raise EquationError(msg("equation_unsupported", owner=owner, what=repr(node.value)))
    return tree.body


def parse_ir(text: str, owner: str = "?") -> ir.Expr:
    """Parse one equation into an expression of the model IR (:mod:`moniac.ir`).

    The text goes through :func:`parse_expr`, so the same spellings are accepted and the
    same whitelist applies.
    """
    return ir.from_ast(parse_expr(text, owner), owner)


def call_name(node: ast.Call) -> str:
    """The name of the function a checked call node calls.

    :func:`parse_expr` lets through only calls of plain names, so ``node.func`` is an
    :class:`ast.Name`.
    """
    return cast(ast.Name, node.func).id


def names_and_calls(tree: ast.AST) -> tuple[list[str], list[ast.Call]]:
    """Variable names (in order, unique) and call nodes used in an expression."""
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
    func_ids = {id(c.func) for c in calls}
    names: list[str] = []
    seen: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and id(node) not in func_ids and node.id not in seen:
            seen.add(node.id)
            names.append(node.id)
    return names, calls


def literal_number(node: ast.AST) -> float | None:
    """Return the value of a numeric literal node (``3``, ``-0.5``) or None."""
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        inner = literal_number(node.operand)
        if inner is not None:
            return -inner if isinstance(node.op, ast.USub) else inner
    return None


def literal_points(node: ast.AST, owner: str = "?") -> list[tuple[float, float]]:
    """Read ``((x1, y1), (x2, y2), ...)`` from a literal tuple/list node."""
    if not isinstance(node, (ast.Tuple, ast.List)):
        raise EquationError(msg("equation_unsupported", owner=owner, what="lookup points"))
    points = []
    for item in node.elts:
        if not isinstance(item, (ast.Tuple, ast.List)) or len(item.elts) != 2:
            raise EquationError(msg("equation_unsupported", owner=owner, what="lookup point"))
        x, y = (literal_number(e) for e in item.elts)
        if x is None or y is None:
            raise EquationError(msg("equation_unsupported", owner=owner, what="lookup point"))
        points.append((x, y))
    return points


def unparse(node: ast.AST) -> str:
    return ast.unparse(node)
