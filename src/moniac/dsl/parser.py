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
``@sim start=0 stop=100 dt=0.25``       time settings (also ``method``, ``time_unit``, ``saveper``)

Korean keywords work too: ``저량``, ``유량``, ``보조``, ``상수``, ``표``, ``자료``.
A ``#`` starts a comment; a comment after a definition becomes its description.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

import yaml

from ..core.elements import Element, normalize_name
from ..core.expr import NUMBER, SIGN, is_number, is_signed_number, number_value, parse_expr
from ..core.expr import read_points as _read_points
from ..core.integrator import METHODS
from ..core.model import Model
from ..errors import EquationError, ModelError, ParseError
from ..i18n import msg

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

_IDENT = r"[^\W\d]\w*"
_KIND_ALT = "|".join(sorted(map(re.escape, KIND_WORDS), key=len, reverse=True))
DEF_RE = re.compile(
    rf"^(?:(?P<kind>{_KIND_ALT})\s+)?"
    rf"(?P<name>{_IDENT})"
    rf"(?P<arrow>\s*:\s*(?P<src>{_IDENT})?\s*(?:->|→)\s*(?P<dst>{_IDENT})?)?"
    rf"\s*(?:\[(?P<unit1>[^\[\]]*)\])?"
    rf"\s*(?:=\s*(?P<rhs>.*))?$"
)
SETTING_RE = re.compile(
    r"^(?P<key>INITIAL[ _]TIME|FINAL[ _]TIME|TIME[ _]STEP|SAVEPER)\s*=\s*(?P<value>.+?)\s*(?:\[(?P<unit>[^\[\]]*)\])?\s*$",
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
            if lines[j].strip() in ("---", "..."):
                front = yaml.safe_load("\n".join(lines[first + 1 : j])) or {}
                if not isinstance(front, dict):
                    raise ParseError("front matter must be a YAML mapping", line=first + 1)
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
    buf: str = ""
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
        buf = f"{buf} {piece.strip()}" if buf else piece.strip()
        depth += piece.count("(") + piece.count("[") - piece.count(")") - piece.count("]")
        if depth > 0 or cont:
            continue
        assert first is not None  # set by the first line of this logical line
        yield first, buf.strip(), doc
        buf, doc, first, depth = "", None, None, 0
    if buf.strip():
        assert first is not None
        yield first, buf.strip(), doc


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
            return split_top_level(text[text.index("(") + 1 : i])
    return None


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


def parse_definition(text: str, line: int, doc: str | None = None) -> Element:
    """Parse one logical line into an :class:`Element`."""
    m = DEF_RE.match(text.strip())
    if not m:
        raise ParseError(msg("parse_line", line=line, text=text), line=line)
    kind = KIND_WORDS.get(m.group("kind")) if m.group("kind") else None
    raw_name = m.group("name")
    rhs = m.group("rhs")
    unit = m.group("unit1")
    expr = None
    if rhs is not None:
        tail = UNIT_TAIL_RE.search(" " + rhs)
        if tail:
            if unit is not None:  # a unit before "=" and another at the end (LANG-DEF-10)
                raise ParseError(msg("parse_unit_twice", line=line, text=text), line=line)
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

    def need_expr():
        if expr is None:
            raise ParseError(msg("parse_line", line=line, text=text), line=line)
        return expr

    def equation():
        return _checked(need_expr(), name, line)

    if m.group("arrow") is not None:
        if kind not in (None, "flow"):
            raise ParseError(msg("parse_line", line=line, text=text), line=line)
        src, dst = m.group("src"), m.group("dst")
        try:
            src = normalize_name(src) if src else None
            dst = normalize_name(dst) if dst else None
        except ModelError as exc:
            raise ParseError(f"line {line}: {exc}", line=line) from None
        return Element(
            name,
            "flow",
            equation=equation(),
            source=src,
            target=dst,
            unit=unit,
            doc=doc,
            line=line,
        )

    if kind is None:
        if expr is None:
            raise ParseError(msg("parse_line", line=line, text=text), line=line)
        if _integ(expr) is not None:
            kind = "stock"
        elif is_number(expr):
            kind = "const"
        elif _try_points(expr) is not None:
            kind = "lookup"
        else:
            kind = "aux"

    if kind == "stock":
        parts = _integ(expr) if expr else None
        if parts is not None:
            if len(parts) != 2:
                raise ParseError(msg("parse_line", line=line, text=text), line=line)
            net, initial = (_checked(part, name, line) for part in parts)
            return Element(name, "stock", equation=initial, net=net, unit=unit, doc=doc, line=line)
        return Element(name, "stock", equation=equation(), unit=unit, doc=doc, line=line)
    if kind == "flow":
        return Element(name, "flow", equation=equation(), unit=unit, doc=doc, line=line)
    if kind == "const":
        e = need_expr()
        if is_number(e):
            return Element(name, "const", value=number_value(e), unit=unit, doc=doc, line=line)
        return Element(name, "const", equation=equation(), unit=unit, doc=doc, line=line)
    if kind == "lookup":
        points = _try_points(need_expr())
        if points is None:
            raise ParseError(msg("parse_points", line=line, text=text), line=line)
        return Element(name, "lookup", points=tuple(points), unit=unit, doc=doc, line=line)
    if kind == "data":
        if rhs is not None and (expr is None or not is_signed_number(expr)):
            raise ParseError(
                msg("parse_data_value", line=line, name=name, text=expr or ""), line=line
            )
        series = number_value(expr) if expr is not None else None
        return Element(name, "data", series=series, unit=unit, doc=doc, line=line)
    return Element(name, "aux", equation=equation(), unit=unit, doc=doc, line=line)


def _method(value: str, line: int) -> str:
    """An integration method by name, in any case (LANG-SET-4)."""
    if value.lower() not in METHODS:
        raise ParseError(
            msg("parse_method", line=line, text=value, methods=", ".join(METHODS)), line=line
        )
    return value.lower()


def _apply_settings(name: str, rest: str, settings: dict, line: int) -> None:
    """The ``key=value`` settings of ``@sim`` (LANG-SET-1); any other text is an error."""
    pos, rest = 0, rest.rstrip()
    while pos < len(rest):
        m = SETTING_KEY_RE.match(rest, pos)
        if not m:
            raise ParseError(msg("parse_setting", line=line, text=rest[pos:].strip()), line=line)
        key, pos = m.group(1).lower(), m.end()
        kind = SETTING_KEYS.get(key)
        if kind is None:
            raise ParseError(msg("parse_directive", line=line, text=f"@{name} {key}"), line=line)
        value = SETTING_VALUE_RE[kind].match(rest, pos)
        if not value:
            text = rest[pos:].split(maxsplit=1)[0] if rest[pos:].strip() else ""
            raise ParseError(
                msg("parse_setting_value", line=line, setting=m.group(1), text=text), line=line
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
        raise ParseError(msg("parse_directive", line=line, text=f"@{name}"), line=line)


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
            settings[key] = float(value)
    unit = time.get("unit") or time.get("time_unit") or front.get("time_unit")
    if unit:
        settings["time_unit"] = str(unit)
    method = time.get("method") or front.get("method")
    if method:
        settings["method"] = str(method).lower()
    return settings


def parse(text: str, name: str | None = None) -> Model:
    """Read a model from moniac text or a Markdown document."""
    front, numbered, _cld, had_fences = split_document(text)
    if had_fences and not numbered:
        raise ParseError(msg("parse_no_blocks"))
    settings = _front_settings(front)
    meta = dict(front)
    elements: list[Element] = []
    seen: dict[str, int] = {}
    for line, logical, doc in logical_lines(numbered):
        d = DIRECTIVE_RE.match(logical)
        if d:
            _apply_directive(d.group("name"), d.group("rest"), settings, meta, line)
            continue
        s = SETTING_RE.match(logical)
        if s:
            key = s.group("key").upper().replace(" ", "_")
            try:
                value = _setting_value(s.group("value"), settings)
            except ValueError:
                raise ParseError(msg("parse_line", line=line, text=logical), line=line) from None
            settings[
                {
                    "INITIAL_TIME": "start",
                    "FINAL_TIME": "stop",
                    "TIME_STEP": "dt",
                    "SAVEPER": "saveper",
                }[key]
            ] = value
            if s.group("unit") and key in ("INITIAL_TIME", "FINAL_TIME", "TIME_STEP"):
                settings.setdefault("time_unit", s.group("unit").strip())
            continue
        element = parse_definition(logical, line, doc)
        if element.name in seen:
            raise ParseError(
                msg("parse_duplicate", name=element.name, first=seen[element.name], second=line),
                line=line,
            )
        seen[element.name] = line
        elements.append(element)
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
    for e in elements:
        model.add(e)
    return model


def parse_file(path) -> Model:
    """Read a model from a ``.md`` / ``.sd`` file."""
    p = Path(path)
    model = parse(p.read_text(encoding="utf-8"), name=None)
    if model.name == "model":
        model.name = p.stem.split(".")[0]
    model.path = p.resolve()
    return model
