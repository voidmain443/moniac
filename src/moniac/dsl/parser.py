"""The moniac model language.

A model is a Markdown document: prose for people, equations in fenced code
blocks marked ``sd``. A plain string with no code fences is read as model
code directly, which is handy in notebooks.

Example::

    ---
    title: {ko: 인구 모델, en: Population}
    time: {start: 0, stop: 100, dt: 0.25, unit: year}
    method: rk4
    ---

    출생과 사망이 인구를 바꾼다.

    ```sd
    stock 인구 = 1000                      [명]
    flow  출생: -> 인구 = 인구 * 출생률      [명/년]   # 강화 루프
    flow  사망: 인구 -> = 인구 / 평균수명    [명/년]   # 균형 루프
    const 출생률 = 0.03                    [1/년]
    const 평균수명 = 70                    [년]
    ```

Line forms
----------
``stock NAME = INITIAL [unit]``         stock with an initial value
``NAME = INTEG(net, initial)``          stock, Vensim style
``flow NAME: FROM -> TO = RATE [unit]`` flow (FROM/TO are stocks; empty = cloud)
``const NAME = 0.03 [unit]``            constant (may be an expression of constants)
``aux NAME = EXPR [unit]``              auxiliary (the keyword is optional)
``lookup NAME = (0, 0), (1, 0.5)``      table function, used as ``NAME(x)``
``data NAME [unit]``                    exogenous time series supplied at run time
``dim NAME: a, b, c``                   named dimension; ``stock x[NAME] = 1`` uses it
``@sim start=0 stop=100 dt=0.25``       time settings (also ``method``, ``time_unit``, ``saveper``)

Korean keywords work too: ``저량``, ``유량``, ``보조``, ``상수``, ``표``, ``자료``, ``차원``.
A ``#`` starts a comment; a comment after a definition becomes its description.
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterator, Mapping
from pathlib import Path

import yaml

from ..core.dims import Dim, check_dims, not_too_deep, shown_text
from ..core.elements import Element, normalize_name
from ..core.expr import NUMBER, SIGN, is_number, is_signed_number, number_value, parse_expr
from ..core.expr import read_points as _read_points
from ..core.frontmatter import FrontMatterError, read_experiments, read_game
from ..core.integrator import METHODS
from ..core.model import Model
from ..errors import DimensionError, EquationError, ModelError, ParseError
from ..files import read_utf8
from ..i18n import msg
from .blocks import Reader
from .subscripts import (
    DimTable,
    Parts,
    Subscripts,
    parse_dimension,
    read_subscripts,
    read_values,
    values_array,
)

MODEL_LANGS = {"sd", "moniac", "stockflow"}
CLD_LANGS = {"cld"}

KIND_WORDS = {
    "stock": "stock",
    "flow": "flow",
    "aux": "aux",
    "const": "const",
    "constant": "const",
    "lookup": "lookup",
    "table": "lookup",
    "data": "data",
    "저량": "stock",
    "유량": "flow",
    "보조": "aux",
    "보조변수": "aux",
    "상수": "const",
    "표": "lookup",
    "자료": "data",
}

# Every line of a document meets the expressions below, and a line can be long. They read
# it in time in proportion to its length: a run of blanks or of letters is possessive
# (``*+``), and no two runs stand side by side that could share it, also not when an
# optional part between them is absent. Such a pair tries every way to share the run
# before the line is refused.
_IDENT = r"[^\W\d]\w*+"
# the stock at an end of a flow may be one of a module (LANG-MOD-4)
_PATH = rf"{_IDENT}(?:\s*+\.\s*+{_IDENT})*+"
_KIND_ALT = "|".join(sorted(map(re.escape, KIND_WORDS), key=len, reverse=True))
_KIND = rf"^(?:(?P<kind>{_KIND_ALT})\s++)?(?P<name>{_IDENT})"
_ENDS = (  # the arrow of a flow, its unit in front of "=", and the right side
    rf"(?P<arrow>\s*+:\s*+(?:(?P<src>{_PATH})\s*+)?(?:->|→)(?:\s*+(?P<dst>{_PATH}))?+)?"
    r"(?:\s*+\[(?P<unit1>[^\[\]]*+)\])?+"
    r"\s*+(?:=\s*+(?P<rhs>.*))?$"
)
DEF_RE = re.compile(_KIND + _ENDS)
# In a model with dimensions a bracket directly after the name holds subscripts (LANG-DIM-2).
DEF_DIM_RE = re.compile(_KIND + r"(?:\[(?P<subs>[^\[\]]*+)\])?+" + _ENDS)
SETTING_RE = re.compile(
    r"^(?P<key>INITIAL[ _]TIME|FINAL[ _]TIME|TIME[ _]STEP|SAVEPER)\s*+=\s*+(?P<value>.+)$",
    re.IGNORECASE,
)
DIRECTIVE_RE = re.compile(r"^@(?P<name>\w+)\s*(?P<rest>.*)$")
# the settings of @sim (LANG-SET-1): key=value, blanks allowed around "="
SETTING_KEY_RE = re.compile(r"[ \t]*(\w+)[ \t]*=[ \t]*")
SETTING_VALUE_RE = {
    "number": re.compile(rf"{SIGN}?[ \t]*{NUMBER}(?!\S)"),
    "method": re.compile(r"\S+"),
    "text": re.compile(r"\"[^\"]*\"|'[^']*'|[^\s\"']\S*"),
}
SETTING_KEYS = {
    **dict.fromkeys(("start", "stop", "dt", "saveper"), "number"),
    **dict.fromkeys(("method", "integration"), "method"),
    **dict.fromkeys(("unit", "time_unit", "units"), "text"),
}
UNIT_TAIL_RE = re.compile(r"\s\[(?P<unit>[^\[\]]*)\]\s*$")
INTEG_RE = re.compile(r"^INTEG\s*\(", re.IGNORECASE)
FENCE_RE = re.compile(r"^\s{0,3}(?P<fence>`{3,}|~{3,})\s*(?P<info>[^\s`]*)")


# --------------------------------------------------------------------------
# document structure
# --------------------------------------------------------------------------


class _PlainYaml(yaml.SafeLoader):
    """YAML without anchors and aliases: a value of the front matter is written where it
    stands. An alias lets a few lines stand for millions of values, which every writer
    of a model would then write out."""

    first = 0  # the number of the line that opens the front matter

    def compose_node(self, parent, index):
        event = self.peek_event()
        if isinstance(event, yaml.AliasEvent) or getattr(event, "anchor", None) is not None:
            raise ParseError(
                msg("front_matter_alias", line=self.first + event.start_mark.line + 1),
                line=self.first + event.start_mark.line + 1,
            )
        return super().compose_node(parent, index)


def _front_matter(text: str, first: int) -> dict:
    """The front matter ``text`` as a mapping (LANG-DOC-2); ``first`` is the number of
    the line that opens it. Whatever the text holds, an error is a ``ParseError``."""
    try:
        loader = _PlainYaml(text)  # refuses a character that YAML does not allow
        loader.first = first
        try:
            front = loader.get_single_data()
        finally:
            loader.dispose()
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None) or getattr(exc, "context_mark", None)
        line = first + (mark.line + 1 if mark is not None else 1)
        problem = getattr(exc, "problem", None) or str(exc).splitlines()[0]
        error = shown_text(problem)
        raise ParseError(msg("front_matter_yaml", line=line, error=error), line=line) from None
    except (ValueError, TypeError, OverflowError, RecursionError) as exc:
        # a value that YAML's own types refuse (a date of month 13), or brackets nested
        # deeper than the reader of YAML goes
        error = shown_text(f"{type(exc).__name__}: {exc}")
        line = first + 1
        raise ParseError(msg("front_matter_yaml", line=line, error=error), line=line) from None
    if front is None:
        return {}
    if not isinstance(front, dict):
        raise ParseError("front matter must be a YAML mapping", line=first + 1)
    return front


def split_document(text: str):
    """Return ``(front_matter, model_lines, cld_blocks, had_fences)``.

    ``model_lines`` is a list of ``(line_number, text)``; ``cld_blocks`` a list
    of such lists.
    """
    lines = text.splitlines()
    front: dict = {}
    start = 0
    first = next((i for i, ln in enumerate(lines) if ln.strip()), None)
    if first is not None and lines[first].strip() == "---":
        for j in range(first + 1, len(lines)):
            # nothing stands before the mark: an indented line belongs to a value
            if lines[j].rstrip(" \t") in ("---", "..."):
                front = _front_matter("\n".join(lines[first + 1 : j]), first + 1)
                start = j + 1
                break
    model_lines: list[tuple[int, str]] = []
    cld_blocks: list[list[tuple[int, str]]] = []
    had_fences = False
    inside: str | None = None
    fence = ""
    block: list[tuple[int, str]] = []
    for i in range(start, len(lines)):
        ln = lines[i]
        m = FENCE_RE.match(ln)
        if inside is None:
            if m:
                had_fences = True
                fence = m.group("fence")
                inside = m.group("info").lower()
                block = []
            continue
        if (
            m
            and m.group("fence").startswith(fence[0])
            and len(m.group("fence")) >= len(fence)
            and not m.group("info")
        ):
            if inside in MODEL_LANGS:
                model_lines.extend(block)
            elif inside in CLD_LANGS:
                cld_blocks.append(block)
            inside = None
            continue
        block.append((i + 1, ln))
    if inside is not None and inside in MODEL_LANGS:  # unterminated block: take it anyway
        model_lines.extend(block)
    if not had_fences:
        model_lines = [(i + 1, lines[i]) for i in range(start, len(lines))]
    return front, model_lines, cld_blocks, had_fences


def _strip_comment(text: str) -> tuple[str, str | None]:
    pos = text.find("#")
    if pos < 0:
        return text, None
    return text[:pos], text[pos + 1 :].strip() or None


def logical_lines(numbered: list[tuple[int, str]]) -> Iterator[tuple[int, str, str | None]]:
    """Join continuation lines (open brackets, a trailing comma or a trailing backslash).

    Yields ``(number of the first line, joined text, first comment)``.
    """
    buf: list[str] = []  # the pieces of the line, joined once: a line may have thousands
    doc: str | None = None
    first: int | None = None
    depth = 0
    for number, raw in numbered:
        code, comment = _strip_comment(raw)
        if not buf and not code.strip():
            continue
        if first is None:
            first = number
        if comment and doc is None:
            doc = comment
        piece = code.rstrip()
        cont = piece.endswith("\\") or piece.endswith(",")
        if piece.endswith("\\"):
            piece = piece[:-1]
        if buf or piece.strip():
            buf.append(piece.strip())
        depth += piece.count("(") + piece.count("[") - piece.count(")") - piece.count("]")
        if depth > 0 or cont:
            continue
        assert first is not None  # set by the first line of this logical line
        yield first, " ".join(buf).strip(), doc
        buf, doc, first, depth = [], None, None, 0
    if buf:
        assert first is not None
        yield first, " ".join(buf).strip(), doc


# --------------------------------------------------------------------------
# definitions
# --------------------------------------------------------------------------


def split_top_level(text: str) -> list[str]:
    """Split ``text`` at the commas that are outside brackets: ``"f(a, b), c"`` gives two parts."""
    parts, depth, cur = [], 0, []
    for ch in text:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur).strip())
    return parts


def _try_points(text: str):
    """The points of a lookup definition (LANG-DEF-8), or None."""
    return _read_points(text)


def _integ(text: str) -> list[str] | None:
    """The two arguments of ``INTEG(rate, initial)`` when it is the whole text, else None."""
    if not INTEG_RE.match(text):
        return None
    depth = 0
    for i, ch in enumerate(text):
        depth += (ch in "([") - (ch in ")]")
        if depth == 0 and ch == ")":
            if text[i + 1 :].strip():
                return None  # INTEG(...) is only part of the text
            return split_top_level(text[text.index("(") + 1 : i].replace(";", ","))
    return None


def _split_unit(text: str) -> tuple[str, str | None]:
    """The value of a setting and the unit in brackets that may end it: ``"100"`` and
    ``"year"`` for ``100 [year]``. The brackets are found from the end of the text."""
    text = text.rstrip()
    start = text.rfind("[")
    if start > 0 and text.find("]", start) == len(text) - 1:
        return text[:start].rstrip(), text[start + 1 : -1]
    return text, None


def _setting_value(value: str, settings: dict) -> float:
    v = value.strip()
    if re.fullmatch(r"(TIME[ _]STEP|DT)", v, re.IGNORECASE):
        return settings.get("dt", 1.0)
    if is_signed_number(v):
        return number_value(v)
    raise ValueError(v)


def _checked(text: str, owner: str, line: int) -> str:
    """``text`` after reading it as an expression; an error names the line (LANG-LEX-4)."""
    try:
        parse_expr(text, owner)
    except EquationError as exc:
        raise EquationError(msg("line_error", line=line, error=exc), line=line) from None
    return text


def parse_definition(
    text: str, line: int, doc: str | None = None, dims: Mapping[str, Dim] | None = None
) -> Element:
    """Parse one logical line into an :class:`Element`.

    ``dims`` are the dimensions of the model. With them, a line that defines one part
    of a variable (``aux x[seoul] = 1``) gives an element with that one case.
    """
    part = _definition(text, line, doc, dims or {})
    return part.finish(dims or {}) if isinstance(part, Parts) else part


def _definition(text: str, line: int, doc: str | None, dims: Mapping[str, Dim]) -> Element | Parts:
    """The element of one logical line, or the part of one (LANG-DIM-5)."""
    m = (DEF_DIM_RE if dims else DEF_RE).match(text.strip())
    if not m:
        raise ParseError(msg("parse_line", line=line, text=shown_text(text)), line=line)
    kind = KIND_WORDS.get(m.group("kind")) if m.group("kind") else None
    raw_name = m.group("name")
    rhs = m.group("rhs")
    unit = m.group("unit1")
    expr = None
    if rhs is not None:
        tail = UNIT_TAIL_RE.search(" " + rhs)
        if tail:
            if unit is not None:  # a unit before "=" and another at the end (LANG-DEF-10)
                raise ParseError(
                    msg("parse_unit_twice", line=line, text=shown_text(text)), line=line
                )
            unit = tail.group("unit").strip()
            expr = (" " + rhs)[: tail.start()].strip()
        else:
            expr = rhs.strip()
        if expr == "":
            expr = None
    unit = unit.strip() if unit else None
    try:
        name = normalize_name(raw_name)
    except ModelError as exc:
        raise ParseError(f"line {line}: {exc}", line=line) from None
    sub: Subscripts | None = None
    if dims:
        raw = m.group("subs")
        sub = Subscripts((), ()) if raw is None else read_subscripts(raw, name, dims, line)
    common: dict = {"unit": unit, "doc": doc, "line": line}
    if sub is not None:
        common["dims"] = sub.dims

    def need_expr():
        if expr is None:
            raise ParseError(msg("parse_line", line=line, text=shown_text(text)), line=line)
        return expr

    def equation():
        return _checked(need_expr(), name, line)

    def whole(element: Element) -> Element | Parts:
        """``element``, or the part it defines when a subscript names an element."""
        if sub is None or not sub.partial:
            return element
        value = element.equation if element.value is None else _number_text(element.value)
        element.equation, element.value = None, None
        return Parts(element, sub.dims, [(sub.subs, value or "", line)])

    def listed(values: tuple[float, ...], element: Element) -> Element | Parts:
        """``element`` with a list of values, for all its elements or for a part."""
        if sub is None or not sub.dims:
            error = msg("dims_needed", owner=name)
            raise DimensionError(msg("line_error", line=line, error=error), name=name, line=line)
        if sub.partial:
            return Parts(element, sub.dims, [(sub.subs, values, line)])
        element.value = values_array(values, sub.dims, dims, name, line)
        return element

    if m.group("arrow") is not None:
        if kind not in (None, "flow"):
            raise ParseError(msg("parse_line", line=line, text=shown_text(text)), line=line)
        src, dst = m.group("src"), m.group("dst")
        try:
            src = normalize_name(re.sub(r"\s+", "", src)) if src else None
            dst = normalize_name(re.sub(r"\s+", "", dst)) if dst else None
        except ModelError as exc:
            raise ParseError(f"line {line}: {exc}", line=line) from None
        return whole(Element(name, "flow", equation=equation(), source=src, target=dst, **common))

    values = read_values(expr) if expr is not None and sub is not None and sub.dims else None
    if kind is None:
        if expr is None:
            raise ParseError(msg("parse_line", line=line, text=shown_text(text)), line=line)
        if _integ(expr) is not None:
            kind = "stock"
        elif is_number(expr) or values is not None:
            kind = "const"
        elif _try_points(expr) is not None:
            kind = "lookup"
        else:
            kind = "aux"

    if kind == "stock":
        parts = _integ(expr) if expr else None
        if parts is not None:
            if sub is not None and sub.partial:
                raise ParseError(msg("parse_case_integ", line=line, name=name), line=line)
            initial = read_values(", ".join(parts[1:])) if len(parts) > 2 else None
            if initial is not None:
                net = _checked(parts[0], name, line)
                return listed(initial, Element(name, "stock", net=net, **common))
            if len(parts) != 2:
                raise ParseError(msg("parse_line", line=line, text=shown_text(text)), line=line)
            net, initial = (_checked(part, name, line) for part in parts)
            return Element(name, "stock", equation=initial, net=net, **common)
        if values is not None:
            return listed(values, Element(name, "stock", **common))
        return whole(Element(name, "stock", equation=equation(), **common))
    if kind == "flow":
        return whole(Element(name, "flow", equation=equation(), **common))
    if kind == "const":
        e = need_expr()
        if values is not None:
            return listed(values, Element(name, "const", **common))
        if is_number(e):
            return whole(Element(name, "const", value=number_value(e), **common))
        return whole(Element(name, "const", equation=equation(), **common))
    if kind == "lookup":
        points = _try_points(need_expr())
        if points is None:
            raise ParseError(msg("parse_points", line=line, text=shown_text(text)), line=line)
        return Element(name, "lookup", points=tuple(points), **common)
    if kind == "data":
        if rhs is not None and (expr is None or not is_signed_number(expr)):
            raise ParseError(
                msg("parse_data_value", line=line, name=name, text=shown_text(expr or "")),
                line=line,
            )
        series = number_value(expr) if expr is not None else None
        return Element(name, "data", series=series, **common)
    return whole(Element(name, "aux", equation=equation(), **common))


def _number_text(value: float) -> str:
    """A number as text that reads back to the same number, infinity as a number too
    large for a double (LANG-LEX-7): Python's ``inf`` is a name here."""
    return repr(float(value)) if math.isfinite(value) else ("1e309" if value > 0 else "-1e309")


def _method(value: str, line: int) -> str:
    """An integration method by name, in any case (LANG-SET-4)."""
    if value.lower() not in METHODS:
        raise ParseError(
            msg("parse_method", line=line, text=shown_text(value), methods=", ".join(METHODS)),
            line=line,
        )
    return value.lower()


def _apply_settings(name: str, rest: str, settings: dict, line: int) -> None:
    """The ``key=value`` settings of ``@sim`` (LANG-SET-1); any other text is an error."""
    pos, rest = 0, rest.rstrip()
    while pos < len(rest):
        m = SETTING_KEY_RE.match(rest, pos)
        if not m:
            raise ParseError(
                msg("parse_setting", line=line, text=shown_text(rest[pos:].strip())), line=line
            )
        key, pos = m.group(1).lower(), m.end()
        kind = SETTING_KEYS.get(key)
        if kind is None:
            raise ParseError(
                msg("parse_directive", line=line, text=shown_text(f"@{name} {key}")), line=line
            )
        value = SETTING_VALUE_RE[kind].match(rest, pos)
        if not value:
            text = rest[pos:].split(maxsplit=1)[0] if rest[pos:].strip() else ""
            raise ParseError(
                msg("parse_setting_value", line=line, setting=m.group(1), text=shown_text(text)),
                line=line,
            )
        pos, v = value.end(), value.group()
        if kind == "number":
            settings[key] = number_value(v)
        elif kind == "method":
            settings["method"] = _method(v, line)
        else:
            quoted = len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'"
            settings["time_unit"] = v[1:-1] if quoted else v


def _apply_directive(name: str, rest: str, settings: dict, meta: dict, line: int) -> None:
    name = name.lower()
    if name in ("sim", "time", "settings"):
        _apply_settings(name, rest, settings, line)
    elif name == "method":
        settings["method"] = _method(rest.strip(), line)
    elif name == "title":
        meta["title"] = rest.strip()
    else:
        raise ParseError(msg("parse_directive", line=line, text=shown_text(f"@{name}")), line=line)


def _front_line(text: str, path: tuple) -> int | None:
    """The number of the line of the document ``text`` where the value of the front matter
    stands to which ``path`` leads, or the last value on the way that there is."""
    lines = text.splitlines()
    first = next(i for i, ln in enumerate(lines) if ln.strip())
    last = next(j for j in range(first + 1, len(lines)) if lines[j].rstrip(" \t") in ("---", "..."))
    loader = _PlainYaml("\n".join(lines[first + 1 : last]))
    try:
        node, line = loader.get_single_node(), None
        for step in path:
            if isinstance(node, yaml.MappingNode):
                pair = next((p for p in node.value if p[0].value == str(step)), None)
                if pair is None:
                    break
                line, node = pair[0].start_mark.line, pair[1]
            elif isinstance(node, yaml.SequenceNode) and isinstance(step, int):
                node = node.value[step]
                line = node.start_mark.line
            else:
                break
        return None if line is None else first + line + 2
    finally:
        loader.dispose()


def _check_front(model: Model, text: str) -> None:
    """The thought experiments and the game of the document fit the model (LANG-FM-3,
    LANG-FM-4)."""
    try:
        read_experiments(model)
        read_game(model)
    except FrontMatterError as exc:
        line = _front_line(text, exc.path)
        error = msg("line_error", line=line, error=exc) if line else str(exc)
        raise ParseError(error, line=line) from None


def _setting_number(key: str, value: object) -> float:
    """The number of a time setting of the front matter: a number of YAML, or text that
    is a number of SD-Markdown (LANG-LEX-6). Anything else is an error that names it."""
    if isinstance(value, str) and is_signed_number(value):
        return number_value(value)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        try:
            return float(value)
        except OverflowError:  # a whole number too large for a double
            pass
    raise ParseError(msg("front_matter_setting", setting=key, text=shown_text(value)))


def _front_settings(front: dict) -> dict:
    settings: dict = {}
    time = front.get("time") or {}
    if not isinstance(time, dict):
        raise ParseError(
            "'time' in the front matter must be a mapping such as {start: 0, stop: 100, dt: 1}"
        )
    for key in ("start", "stop", "dt", "saveper"):
        value = time.get(key, front.get(key))
        if value is not None:
            settings[key] = _setting_number(key, value)
    unit = time.get("unit") or time.get("time_unit") or front.get("time_unit")
    if unit:
        settings["time_unit"] = str(unit)
    method = time.get("method") or front.get("method")
    if method:
        settings["method"] = str(method).lower()
    return settings


def parse(text: str, name: str | None = None) -> Model:
    """Read a model from moniac text or a Markdown document."""
    # an equation that parse_expr reads may still be too long for a pass that follows:
    # the copy of a module, or the check of the dimensions
    with not_too_deep(EquationError, "model_deep"):
        return _parse(text, name)


def _parse(text: str, name: str | None) -> Model:
    front, numbered, _cld, had_fences = split_document(text)
    if had_fences and not numbered:
        raise ParseError(msg("parse_no_blocks"))
    settings = _front_settings(front)
    meta = dict(front)
    lines = list(logical_lines(numbered))
    dims: dict[str, Dim] = DimTable()
    for line, logical, _ in lines:  # the dimensions first: a definition may come before them
        dim = parse_dimension(logical, line)
        if dim is not None:
            if dim.name in dims:
                error = msg("dim_redefined", dim=dim.name)
                raise DimensionError(msg("line_error", line=line, error=error), line=line)
            dims[dim.name] = dim
    reader = Reader(_definition, dims)
    for line, logical, doc in lines:
        d = DIRECTIVE_RE.match(logical)
        if d:
            _apply_directive(d.group("name"), d.group("rest"), settings, meta, line)
            continue
        s = SETTING_RE.match(logical)
        if s:
            key = s.group("key").upper().replace(" ", "_")
            shown, unit = _split_unit(s.group("value"))
            try:
                value = _setting_value(shown, settings)
            except ValueError:
                raise ParseError(
                    msg("parse_line", line=line, text=shown_text(logical)), line=line
                ) from None
            settings[
                {
                    "INITIAL_TIME": "start",
                    "FINAL_TIME": "stop",
                    "TIME_STEP": "dt",
                    "SAVEPER": "saveper",
                }[key]
            ] = value
            if unit and key in ("INITIAL_TIME", "FINAL_TIME", "TIME_STEP"):
                settings.setdefault("time_unit", unit.strip())
            continue
        if dims and parse_dimension(logical, line) is not None:
            continue
        reader.line(logical, line, doc)
    reader.finish()
    model_name = name or str(front.get("id") or front.get("name") or "model")
    model = Model(
        model_name,
        start=settings.get("start", 0.0),
        stop=settings.get("stop", 100.0),
        dt=settings.get("dt", 1.0),
        saveper=settings.get("saveper"),
        method=settings.get("method", "euler"),
        time_unit=settings.get("time_unit"),
        meta=meta,
    )
    try:
        for dim in dims.values():
            model.dim(dim)
        reader.build(model)
        if dims:
            check_dims(model.to_ir())
    except DimensionError as exc:
        if exc.line is not None:
            raise
        where = reader.line_of(exc.name or "")
        if where is None:
            where = next((n for n, text, _ in lines if parse_dimension(text, n)), 1)
        raise DimensionError(
            msg("line_error", line=where, error=exc), name=exc.name, line=where
        ) from None
    _check_front(model, text)
    return model


def add_part(first: Element | Parts, new: Element | Parts, name: str, first_line: int, line: int):
    """Add a line that defines another part of ``name`` (LANG-DIM-5), or refuse a name
    that is defined twice."""
    if isinstance(first, Parts) and isinstance(new, Parts):
        first.add(new, line)
    elif isinstance(first, Parts) or isinstance(new, Parts):
        raise ParseError(
            msg("parse_case_whole", line=line, name=name, first_line=first_line), line=line
        )
    else:
        raise ParseError(
            msg("parse_duplicate", name=name, first=first_line, second=line), line=line
        )


def parse_file(path) -> Model:
    """Read a model from a ``.md`` / ``.sd`` file."""
    p = Path(path)
    model = parse(read_utf8(p), name=None)
    if model.name == "model":
        model.name = p.stem.split(".")[0]
    model.path = p.resolve()
    return model
