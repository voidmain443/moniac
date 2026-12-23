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
import bisect
import itertools
import math
import re
from typing import cast

from .. import ir
from ..errors import SHOWN, EquationError, shown_text
from ..i18n import msg
from ..ir.nodes import LABEL, dotted_name, number_ast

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
    "DELAY CONVEYOR",
    "QUEUE FIFO",
    "ACTIVE INITIAL",
    "LOOKUP FORWARD",
    "LOOKUP BACKWARD",
    "LOOKUP INVERT",
    "LOOKUP AREA",
    "ALLOCATE BY PRIORITY",
    "RANDOM POISSON",
    "RANDOM EXPONENTIAL",
    "RANDOM GAMMA",
    "RANDOM BETA",
    "RANDOM TRIANGULAR",
    "RANDOM BINOMIAL",
    "RANDOM WEIBULL",
    "VECTOR SELECT",
    "VECTOR SORT ORDER",
    "VECTOR RANK",
    "GET DATA AT TIME",
)
# Those of them that are names of values, not functions.
_MULTIWORD_NAMES = ("TIME STEP", "INITIAL TIME", "FINAL TIME")
_MULTIWORD_RE = [
    (
        re.compile(r"(?<!\w)" + r"[ \t]+".join(word.split()) + r"(?!\w)", re.IGNORECASE),
        word.replace(" ", "_"),
    )
    for word in _MULTIWORD
]
#: A number as SD-Markdown writes it (LANG-LEX-6, the token ``NUMBER`` of the grammar):
#: decimal, with an optional fraction and exponent; an underscore may separate two digits.
# A group that is repeated costs Python's ``re`` memory for every repetition unless the
# repetition is possessive (``*+``, ``++``): it then keeps nothing to come back to. The
# patterns that run over the text of a file are written so; each matches what the plain
# form matches, because no shorter match of a repetition could let the rest go on.
_DIGITS = r"[0-9]++(?:_[0-9]++)*+"  # digits, with at most one underscore between two
NUMBER = rf"(?:{_DIGITS}(?:\.(?:{_DIGITS})?)?|\.{_DIGITS})(?:[eE][+-]?{_DIGITS})?"
#: The signs the grammar allows in front of a number: plus, minus and the minus sign.
SIGNS = "+-−"
#: A pattern for one of :data:`SIGNS`.
SIGN = r"[+\-−]"
# A number or INF (infinity), with at most a sign directly in front (LANG-DEF-3, LANG-LEX-7)
_NUMBER_RE = re.compile(rf"{SIGN}?(?:{NUMBER}|INF(?!\w))")
_SIGNED_RE = re.compile(rf"{SIGN}?[ \t]*{NUMBER}")
# Text that Python or the grammar may read as one number: a digit (or a point and a digit)
# not inside a name, and the letters, digits, underscores and points that follow it, with
# the sign of an exponent. 0x10, 1__0, 1j and 1if are such runs; the grammar refuses them.
_NUMBERISH_RE = re.compile(r"(?<![\w.])(?:\d|\.\d)(?:[\w.]++|(?<=[eE])[+-](?=\d))*+")
# Typographic operators; the blanks keep two of them apart (2 ·× 3 is not 2 ** 3)
_CHAR_MAP = str.maketrans({"−": " -", "×": " * ", "÷": " / ", "·": " * "})
# A Vensim function name with blanks is one only where a call follows, and the names
# with blanks, TIME STEP and the others, are never called (LANG-EXPR-6, LANG-EXPR-7)
_MULTIWORD_NOT_CALLED_RE = re.compile(
    "|".join(
        r"(?<!\w)" + r"[ \t]+".join(word.split()) + r"(?!\w)(?![ \t]*\()"
        for word in _MULTIWORD
        if word not in _MULTIWORD_NAMES  # TIME STEP and the others are names
    )
    + "|"
    + "|".join(
        r"(?<!\w)" + r"[ \t]+".join(word.split()) + r"(?!\w)(?=[ \t]*\()"
        for word in _MULTIWORD
        if word in _MULTIWORD_NAMES  # ... and not functions
    ),
    re.IGNORECASE,
)

# Reserved names (case-insensitive except PI and INF).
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
    if name == "INF":
        return "inf"
    return _RESERVED.get(name.lower())


#: An element in a subscript, in quotes: the token ``STRING`` of the grammar. No backslash
#: is in it, so Python reads the text between the quotes as it is written.
STRING = rf"\"{LABEL}\"|'{LABEL}'"
_STRING_SPLIT_RE = re.compile(f"({STRING})")
_IDENT = r"[^\W\d]\w*+"  # possessive, as the runs of blanks below: no two share a run
# name! in a subscript marks a dimension that a function removes; Python reads *name.
# Every name is matched, with the mark or without it, so that none is read from each of
# its letters again.
_BANG_RE = re.compile(rf"({_IDENT})([ \t]*+!(?=[ \t]*[,\]]))?")
_STAR_RE = re.compile(r"[\[,][ \t]*\*")  # Python's own *name, which the grammar does not have
_SUB = rf"(?:\*[ \t]*+{_IDENT}|{_IDENT}(?:[ \t]*+!)?+|{STRING})"
# The inside of a subscript (the rule ``subscript`` of the grammar), after ! became *
_SUBS_RE = re.compile(rf"[ \t]*+{_SUB}(?:[ \t]*+,[ \t]*+{_SUB})*+(?:[ \t]*+,)?+[ \t]*+")

# The path of a member of a module: names with dots between them (LANG-MOD-4)
_PATH_RE = re.compile(rf"{_IDENT}(?:[ \t]*+\.[ \t]*+{_IDENT})++")

_ALLOWED_NODES = (
    ast.Expression,
    ast.Subscript,
    ast.Starred,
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
    """True if ``text`` is a number with at most a sign directly in front, such as ``0.03``,
    ``-1e3`` or ``1_000`` (LANG-LEX-6), or ``INF`` (infinity, LANG-LEX-7): the right side
    of a definition that gives a constant its value (LANG-DEF-3)."""
    return bool(_NUMBER_RE.fullmatch(text.strip()))


def is_signed_number(text: str) -> bool:
    """True if ``text`` is a number with an optional sign, which blanks may separate from
    it (``- 5``): the ``signed_number`` of the grammar, for settings and data values."""
    return bool(_SIGNED_RE.fullmatch(text.strip()))


def number_value(text: str) -> float:
    """The value of a number that :func:`is_number` or :func:`is_signed_number` accepts.

    Its value is the nearest double; a number too large for one is an infinity, as is
    ``INF``.
    """
    s = text.strip().replace("−", "-").replace(" ", "").replace("\t", "")
    if s.lstrip("+-") == "INF":
        return -math.inf if s.startswith("-") else math.inf
    return float(s.replace("_", ""))


def _python_number(text: str, owner: str) -> str:
    """A number of the grammar as Python reads it, or an :class:`EquationError`.

    Python refuses leading zeros in a whole number (``007``, ``0_7``), which the grammar
    accepts; it accepts ``0x10``, ``0b11`` and ``1j``, which the grammar refuses.
    """
    if not re.fullmatch(NUMBER, text):
        raise EquationError(msg("equation_number", owner=owner, text=shown_text(text)))
    if any(c in text for c in ".eE"):
        return text  # Python's floats allow leading zeros and the same underscores
    digits = text.replace("_", "").lstrip("0") or "0"
    # Python reads whole numbers of at most 4300 digits; a longer one is beyond any double
    return digits if len(digits) <= 4300 else digits + ".0"


def join_multiword(text: str) -> str:
    """Write Vensim function names that contain spaces with underscores.

    ``IF THEN ELSE(a, b, c)`` becomes ``IF_THEN_ELSE(a, b, c)``; other text is unchanged.
    """
    for rx, rep in _MULTIWORD_RE:
        text = rx.sub(rep, text)
    return text


def preprocess(text: str, owner: str = "?") -> str:
    """Rewrite Vensim spellings and typographic symbols into Python syntax.

    Numbers must be written as the grammar writes them (LANG-LEX-6): ``0x10`` or ``1__0``
    raise an :class:`EquationError` that names ``owner``, and ``007`` becomes ``7``.
    """
    text = text.strip()
    if '"' not in text and "'" not in text:
        return _preprocess(text, text, owner)
    # an element in quotes ("0-14") is kept as written; the text around it is rewritten
    parts = _STRING_SPLIT_RE.split(text)
    for i in range(0, len(parts), 2):
        lead = " " if parts[i][:1].isspace() else ""
        tail = " " if parts[i][-1:].isspace() else ""
        parts[i] = lead + _preprocess(parts[i], text, owner) + tail if parts[i].strip() else ""
    return "".join(parts).strip()


def _preprocess(s: str, text: str, owner: str) -> str:
    s = _NUMBERISH_RE.sub(lambda m: _python_number(m.group(), owner), s)
    _check_with_lookup(s, owner)
    s = s.translate(_CHAR_MAP)
    s = s.replace("≤", "<=").replace("≥", ">=").replace("≠", "!=")
    if bad := _MULTIWORD_NOT_CALLED_RE.search(s):
        shown = _piece(s, bad.start(), text)
        raise EquationError(msg("equation_syntax", owner=owner, text=f"{shown} ({bad.group()})"))
    s = join_multiword(s)
    s = re.sub(r":AND:", " and ", s, flags=re.IGNORECASE)
    s = re.sub(r":OR:", " or ", s, flags=re.IGNORECASE)
    s = re.sub(r":NOT:", " not ", s, flags=re.IGNORECASE)
    s = s.replace("<>", "!=")
    s = s.replace("^", "**")
    if star := _STAR_RE.search(s):
        shown = _piece(s, star.start(), text)
        raise EquationError(msg("equation_syntax", owner=owner, text=f"{shown} (*)"))
    if "!" in s:
        s = _BANG_RE.sub(lambda m: "*" + m.group(1) if m.group(2) else m.group(), s)
    # a lone "=" is a comparison (Vensim style)
    s = re.sub(r"(?<![<>=!])=(?!=)", "==", s)
    return s.strip()  # ":NOT: a" became " not a" (LANG-EXPR-2)


def _piece(source: str, place: int, text: str) -> str:
    """``text``, an equation, as an error shows it: whole when it is short, else a piece
    of ``source``, which is the equation as Python reads it, around ``place``. A message
    is short whatever the equation holds. No name is cut that ends near the piece."""
    if len(text) <= SHOWN:
        return text
    room = SHOWN - 6  # for the dots at both ends
    start = max(0, min(place - room // 2, len(source) - room))
    end = min(len(source), start + room)
    # a word that the cut goes through is left out, unless it is long or holds the place
    first, last = start, end
    while 0 < first < len(source) and _in_word(source, first) and first < start + 20:
        first += 1
    while last < len(source) and _in_word(source, last) and last > end - 20:
        last -= 1
    start = first if first <= place and not _in_word(source, first) else start
    end = last if last > place and not _in_word(source, last) else end
    shown = shown_text(source[start:end])
    return ("..." if start else "") + shown + ("..." if end < len(source) else "")


def _in_word(text: str, place: int) -> bool:
    """Whether a word of ``text`` goes on from the character before ``place``."""
    return 0 < place < len(text) and all(
        c == "_" or c.isalnum() for c in text[place - 1 : place + 1]
    )


def parse_expr(text: str, owner: str = "?") -> ast.AST:
    """Parse one equation and return the checked expression node."""
    owner = shown_text(owner)
    if text is None or not str(text).strip():
        raise EquationError(msg("equation_syntax", owner=owner, text="(empty)"))
    source = preprocess(str(text), owner)
    try:
        tree = ast.parse(source, mode="eval")
    except SyntaxError as exc:
        shown = _piece(source, (exc.offset or 1) - 1, str(text))
        raise EquationError(
            msg("equation_syntax", owner=owner, text=f"{shown} ({exc.msg})")
        ) from None
    except ValueError as exc:  # text Python cannot encode: half of a surrogate pair
        whole = source.encode("utf-8", "replace").decode("utf-8")
        shown = _piece(whole, whole.find("?"), str(text).encode("utf-8", "replace").decode("utf-8"))
        raise EquationError(msg("equation_syntax", owner=owner, text=f"{shown} ({exc})")) from None
    except (RecursionError, MemoryError):
        # the parser of Python 3.11 and 3.12 stops here, at a sum of some hundreds of terms
        raise EquationError(msg("equation_deep", owner=owner)) from None
    try:
        return _checked_tree(tree, source, text, owner)
    except RecursionError:  # a sum of hundreds of terms is a tree hundreds of levels deep
        raise EquationError(msg("equation_deep", owner=owner)) from None


def _checked_tree(tree: ast.Expression, source: str, text: str, owner: str) -> ast.AST:
    if any(isinstance(node, ast.Attribute) for node in ast.walk(tree)):
        tree = _PathJoiner(source).visit(tree)
    tables = _read_tables(tree, source, owner)
    inside = _check_subscripts(tree, source, owner)
    known = tables | inside  # made once: a table may have many points
    for node in ast.walk(tree):  # a tuple or list anywhere else (LANG-EXPR-8)
        if isinstance(node, (ast.Tuple, ast.List)) and id(node) not in known:
            raise EquationError(msg("equation_unsupported", owner=owner, what="lookup points"))
    for node in ast.walk(tree):
        if id(node) in inside:
            continue
        if not isinstance(node, _ALLOWED_NODES) or isinstance(node, ast.Starred):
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
                raise EquationError(
                    msg("equation_unsupported", owner=owner, what=shown_text(repr(node.value)))
                )
    return tree.body


class _PathJoiner(ast.NodeTransformer):
    """Makes one name of the path of a member of a module (LANG-MOD-4).

    ``labour.population`` parses as an attribute of a name; here it becomes the name
    ``labour.population``, which the compiler writes as ``labour__population``. An
    attribute of anything else stays what it is, and so does a part that starts with
    two underscores: the whitelist refuses both, so no attribute reaches generated code.
    """

    def __init__(self, source: str):
        self.source = source
        self.places = _Places(source)

    def visit_Attribute(self, node: ast.Attribute) -> ast.AST:
        path = dotted_name(node)
        if path is None or not self._written_as_path(node):
            return self.generic_visit(node)
        return ast.copy_location(ast.Name(id=path, ctx=ast.Load()), node)

    def _written_as_path(self, node: ast.Attribute) -> bool:
        """True when the text of ``node`` is names and dots alone: ``(a).b`` is not."""
        assert node.end_lineno is not None and node.end_col_offset is not None
        start = self.places.index(node.lineno, node.col_offset)
        end = self.places.index(node.end_lineno, node.end_col_offset)
        return bool(_PATH_RE.fullmatch(self.source[start:end]))


def parse_ir(text: str, owner: str = "?") -> ir.Expr:
    """Parse one equation into an expression of the model IR (:mod:`moniac.ir`).

    The text goes through :func:`parse_expr`, so the same spellings are accepted and the
    same whitelist applies.
    """
    tree = parse_expr(text, owner)
    try:
        return ir.from_ast(tree, owner)
    except RecursionError:
        raise EquationError(msg("equation_deep", owner=owner)) from None


def element_ir(e, text: str) -> ir.Expr:
    """The tree of ``text``, an equation of the element ``e``, read once.

    The element remembers the tree under the text. What it remembers is the result of
    :func:`parse_ir` for that text, or a tree that was made from such a result by giving
    its names other names and whose text this is (a copy of a module): the whitelist has
    seen every tree, and an equation that is changed is another text and is read anew.
    """
    known = e.__dict__.get("_trees")
    if known is None:
        known = e.__dict__["_trees"] = {}
    tree = known.get(text)
    if tree is None:
        tree = parse_ir(text, e.name)
        if len(known) > 4 + len(e.cases or ()):  # texts that the element had before
            known.clear()
        known[text] = tree
    return tree


def remember_ir(e, trees: dict[str, ir.Expr]) -> None:
    """Let ``e`` know the trees of its equations, by their text (:func:`element_ir`)."""
    e.__dict__["_trees"] = dict(trees)


def call_name(node: ast.Call) -> str:
    """The name of the function a checked call node calls.

    :func:`parse_expr` lets through only calls of plain names, so ``node.func`` is an
    :class:`ast.Name`.
    """
    return cast(ast.Name, node.func).id


def _check_subscripts(tree: ast.AST, source: str, owner: str) -> set[int]:
    """Check every subscript against the grammar and return the ids of the nodes inside
    the brackets, which the whitelist does not see.

    A subscript follows a name without a blank and holds names, names with ``!`` and
    elements in quotes, separated by commas (the rule ``subscript`` of the grammar).
    """
    inside: set[int] = set()
    places = _Places(source)
    for node in ast.walk(tree):
        if not isinstance(node, ast.Subscript):
            continue
        value = node.value
        ok = isinstance(value, ast.Name)
        if ok:
            assert value.end_lineno is not None and value.end_col_offset is not None
            assert node.end_lineno is not None and node.end_col_offset is not None
            start = places.index(value.end_lineno, value.end_col_offset)
            end = places.index(node.end_lineno, node.end_col_offset)
            ok = source[start : start + 1] == "[" and bool(
                _SUBS_RE.fullmatch(source[start + 1 : end - 1])
            )
        if not ok:
            raise EquationError(msg("equation_unsupported", owner=owner, what="subscript"))
        inside.update(id(n) for n in ast.walk(node.slice))
    return inside


def _outside_subscripts(tree: ast.AST):
    """The nodes of ``tree`` without what is inside the brackets of a subscript."""
    stack = [tree]
    while stack:
        node = stack.pop()
        yield node
        if isinstance(node, ast.Subscript):
            stack.append(node.value)
        else:
            stack.extend(ast.iter_child_nodes(node))


def names_and_calls(tree: ast.AST) -> tuple[list[str], list[ast.Call]]:
    """Variable names (in order, unique) and call nodes used in an expression.

    The dimensions and elements inside a subscript are not variable names.
    """
    nodes = list(ast.walk(tree))
    if any(isinstance(n, ast.Subscript) for n in nodes):
        keep = {id(n) for n in _outside_subscripts(tree)}
        nodes = [n for n in nodes if id(n) in keep]
    calls = [n for n in nodes if isinstance(n, ast.Call)]
    func_ids = {id(c.func) for c in calls}
    names: list[str] = []
    seen: set[str] = set()
    for node in nodes:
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
    """The text of a checked syntax tree in the moniac language (``region!`` and all)."""
    return ir.unparse(node)


# --------------------------------------------------------------------------
# lookup points, as the grammar writes them
# --------------------------------------------------------------------------

_POINT_TOKEN_RE = re.compile(rf"[ \t]*(?:({NUMBER})(?!\w)|([()\[\],]|{SIGN}))")


class _PointReader:
    """Reads the rules ``points`` and ``table`` of the grammar (LANG-DEF-8, LANG-EXPR-5).

    ``points``, after ``=`` in a lookup definition: an optional Vensim range
    ``[(x0, y0)-(x1, y1)]`` and an optional comma, then points ``(x, y)`` separated by
    commas, with an optional comma at the end. ``table``, the second argument of
    ``WITH_LOOKUP``: the same in parentheses or square brackets, where a point may also
    be written ``[x, y]`` except first in parentheses, and one point in parentheses needs
    the comma after it. Every coordinate is a number with an optional sign.
    """

    def __init__(self, text: str):
        self.tokens: list[str] = []
        self.numbers: list[str | None] = []
        pos, text = 0, text.rstrip()
        while pos < len(text):
            m = _POINT_TOKEN_RE.match(text, pos)
            if not m:
                raise ValueError(text[pos:])
            pos = m.end()
            self.tokens.append("n" if m.group(1) else m.group(2))
            self.numbers.append(m.group(1))
        self.i = 0

    def peek(self, ahead: int = 0) -> str:
        i = self.i + ahead
        return self.tokens[i] if i < len(self.tokens) else ""

    def take(self, token: str) -> bool:
        if self.peek() == token:
            self.i += 1
            return True
        return False

    def expect(self, token: str) -> None:
        if not self.take(token):
            raise ValueError(token)

    def number(self) -> float:
        sign = -1.0 if self.peek() in ("-", "−") else 1.0
        if self.peek() in SIGNS:
            self.i += 1
        if self.peek() != "n":
            raise ValueError("number")
        text = self.numbers[self.i]
        assert text is not None
        self.i += 1
        return sign * number_value(text)

    def point(self, open_: str = "(", close: str = ")") -> tuple[float, float]:
        self.expect(open_)
        x = self.number()
        self.expect(",")
        y = self.number()
        self.expect(close)
        return (x, y)

    def any_point(self) -> tuple[float, float]:
        return self.point("[", "]") if self.peek() == "[" else self.point()

    def range_(self) -> bool:
        """An optional range and the comma after it."""
        if not (self.peek() == "[" and self.peek(1) == "("):
            return False
        self.expect("[")
        self.point()
        self.expect("-")
        self.point()
        self.expect("]")
        self.take(",")
        return True

    def points(self) -> list[tuple[float, float]]:
        self.range_()
        out = [self.point()]
        while self.take(","):
            if not self.peek():
                break
            out.append(self.point())
        return self.end(out)

    def table(self) -> list[tuple[float, float]]:
        if self.take("("):
            self.range_()
            out = [self.point()]
            self.expect(",")
            while self.peek() != ")":
                out.append(self.any_point())
                if not self.take(","):
                    break
            self.expect(")")
        else:
            self.expect("[")
            self.range_()
            out = [self.any_point()]
            while self.take(","):
                if self.peek() == "]":
                    break
                out.append(self.any_point())
            self.expect("]")
        return self.end(out)

    def end(self, out: list[tuple[float, float]]) -> list[tuple[float, float]]:
        if self.peek():
            raise ValueError(self.peek())
        return out


def read_points(text: str, *, table: bool = False) -> tuple[tuple[float, float], ...] | None:
    """The points of a lookup written as the grammar writes them, or None.

    ``table=False`` reads the right side of a lookup definition,
    ``(0, 1), (5, 6)`` with an optional Vensim range in front; ``table=True`` reads the
    second argument of ``WITH_LOOKUP``, ``((0, 1), (5, 6))`` or ``[[0, 1], [5, 6]]``.
    A range is checked and then ignored.
    """
    try:
        reader = _PointReader(text.strip())
        return tuple(reader.table() if table else reader.points())
    except ValueError:
        return None


_WITH_LOOKUP_BLANK_RE = re.compile(r"(?<!\w)WITH[ \t]+LOOKUP[ \t]*\(", re.IGNORECASE)


def _check_with_lookup(text: str, owner: str) -> None:
    """``WITH LOOKUP``, written with a blank, takes an input and a table and nothing else.

    ``WITH_LOOKUP`` with an underscore is also a name, so a call of it with other
    arguments is a call like any other, which the compiler refuses; the grammar has no
    such call for the name with a blank.
    """
    calls = {m.end() - 1 for m in _WITH_LOOKUP_BLANK_RE.finditer(text)}
    if not calls:
        return
    # one pass over the text, whatever calls stand inside each other: the open brackets,
    # each with the place of the first comma that is directly in it
    brackets: list[list[int]] = []
    for m in re.finditer(r"[(\[)\],]", text):
        i, ch = m.start(), m.group()
        if ch in "([":
            brackets.append([i, -1])
        elif brackets and ch == ",":
            if brackets[-1][1] < 0:
                brackets[-1][1] = i
        elif brackets:
            start, comma = brackets.pop()
            if start not in calls:
                continue
            if comma < 0 or read_points(text[comma + 1 : i], table=True) is None:
                break
            calls.remove(start)
    if calls:  # one without a table, or without its closing bracket
        raise EquationError(msg("equation_unsupported", owner=owner, what="lookup points"))


def _is_table(node: ast.AST) -> bool:
    """A node that only a table of points parses to: a tuple or list, or a Vensim range
    followed by a point without a comma between them (a call or a subscript of a list)."""
    if isinstance(node, (ast.Tuple, ast.List)):
        return True
    return isinstance(node, ast.Call) and isinstance(node.func, ast.List)


class _Places:
    """Finds a position of a syntax tree (a line and an offset in bytes of UTF-8) in the
    text that the tree was read from.

    The lines are those that Python's parser counts. ``str.splitlines`` also ends a line
    at a form feed and at seven other characters, and the place that it leads to would be
    another one than the parser read.
    """

    def __init__(self, source: str):
        self.source = source
        self.starts: list[int] | None = None  # found when the first position is asked
        self.bytes: dict[int, list[int]] = {}

    def index(self, lineno: int, col: int) -> int:
        """The index in the text of the character at ``col`` of the line ``lineno``."""
        if self.starts is None:
            self.starts = [0, *(m.end() for m in re.finditer(r"\r\n|\r|\n", self.source))]
        start = self.starts[lineno - 1]
        if self.source.isascii():
            return start + col
        if lineno not in self.bytes:  # the byte at which each character of the line starts
            end = self.starts[lineno] if lineno < len(self.starts) else len(self.source)
            sizes = (len(c.encode("utf-8")) for c in self.source[start:end])
            self.bytes[lineno] = [0, *itertools.accumulate(sizes)]
        return start + bisect.bisect_left(self.bytes[lineno], col)


def _table_text(source: str, places: _Places, call: ast.Call) -> str | None:
    """The text of the table of ``WITH_LOOKUP(x, table)``, or None when it has brackets
    of its own around it or a comma after it, which the grammar does not allow."""
    table = call.args[1]
    assert table.end_lineno is not None and table.end_col_offset is not None
    assert call.end_lineno is not None and call.end_col_offset is not None
    start = places.index(table.lineno, table.col_offset)
    end = places.index(table.end_lineno, table.end_col_offset)
    close = places.index(call.end_lineno, call.end_col_offset) - 1  # the call's ")"
    before = start - 1
    while before >= 0 and source[before].isspace():
        before -= 1
    if before < 0 or source[before] != "," or source[end:close].strip():
        return None
    return source[start:end]


def _read_tables(tree: ast.Expression, source: str, owner: str) -> set[int]:
    """Replace the table of every ``WITH_LOOKUP(x, table)`` with a tuple of number pairs,
    read from its text, and return the ids of the nodes of these tuples."""
    tables: set[int] = set()
    places = _Places(source)
    for node in ast.walk(tree):
        if not (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id.upper() == "WITH_LOOKUP"
            and len(node.args) == 2
            and _is_table(node.args[1])
        ):
            continue
        text = _table_text(source, places, node)
        points = None if text is None else read_points(text, table=True)
        if points is None:
            raise EquationError(msg("equation_unsupported", owner=owner, what="lookup points"))
        pairs: list[ast.expr] = [
            ast.Tuple([number_ast(x), number_ast(y)], ast.Load()) for x, y in points
        ]
        node.args[1] = ast.Tuple(pairs, ast.Load())
        tables.add(id(node.args[1]))
        tables.update(id(p) for p in pairs)
    return tables
