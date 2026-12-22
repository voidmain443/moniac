"""Read Vensim ``.mdl`` models (the common subset).

Supported: stocks (``INTEG``), constants, auxiliaries, lookups (standalone and
``WITH LOOKUP``), the usual built-ins, names with spaces or quotes, Korean
names, and the control section (``INITIAL TIME``, ``FINAL TIME``,
``TIME STEP``, ``SAVEPER``). Flows are recovered from ``INTEG(inflow -
outflow, ...)`` so diagrams show proper stocks and flows.

Not supported yet: subscripts (arrays), macros, data equations
(``:=``, ``GET XLS DATA``), time settings that change during a run, and the sketch
(diagram layout). For complete Vensim coverage run the model with PySD; this importer
is for moving models into the moniac text format.

The reader builds the model IR (:mod:`moniac.ir`): every equation is parsed into an
expression tree, the flows are recovered from the tree of each ``INTEG`` rate, and the
:class:`Model` it returns is ``mn.from_ir`` of that IR. What the reader changed or left
out is in ``model.meta["import"]``, with line numbers (:mod:`moniac.io.report`).
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from .. import ir
from ..core.expr import is_number, join_multiword, number_value, parse_ir, read_points
from ..core.lowering import from_ir
from ..core.model import Model
from ..dsl.parser import split_top_level
from ..errors import MoniacError, ParseError
from ..i18n import msg
from .naming import canonical, identifier
from .report import ImportReport
from .source import NOT_GIVEN, read_source

# The line that starts the sketch: three backslashes, or two in files that passed through
# a tool that read the backslash as an escape
_SKETCH = re.compile(r"\\{2,3}---///")
_LOOKUP_DEF = re.compile(r"^(?P<name>[^=()]+?|\"(?:\\.|[^\"\\])*\")\s*\((?P<body>.*)\)\s*$", re.S)
_CONTROL = {"initial time": "start", "final time": "stop", "time step": "dt", "saveper": "saveper"}
# The range [(x0,y0)-(x1,y1)] in front of a lookup's points, with the reference points that
# Vensim's graph editor may keep inside its brackets after it, [(0,0)-(2,10),(-1,10),...];
# neither changes the table, so both go, with the comma after the brackets
_POINT = r"\(\s*[^()\[\]]*?\s*\)"
_RANGE = re.compile(rf"\[\s*{_POINT}\s*-\s*{_POINT}(?:\s*,\s*{_POINT})*\s*\]\s*,?")
_UNIT_RANGE = re.compile(r"\s*\[[^\]]*\]\s*$")
_QUOTED = re.compile(r'"(?:\\.|[^"\\])*"')
# Vensim writes these two with a blank before the N; moniac's names are DELAYN and SMOOTHN
_ORDER_N = re.compile(r"(?<![\w\"])(DELAY|SMOOTH)[ \t]+N(?=[ \t]*\()", re.IGNORECASE)


def _several_lines(text: str) -> bool:
    return "\n" in text or "\r" in text


def _source(path_or_text, text) -> tuple[str, Path | None]:
    """The text of the model, and the file it came from (None when text was given).

    A string of several lines is the text of a model and a string of one line is the path
    of a file, whatever files exist (:mod:`moniac.io.source`).
    """
    raw, path = read_source(
        path_or_text, text, reader="read_vensim", is_text=_several_lines, no_file="vensim_no_file"
    )
    if isinstance(raw, str):
        return raw, path
    for enc in ("utf-8-sig", "utf-8", "cp949"):
        try:
            return raw.decode(enc), path
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1"), path


@dataclass
class _Definition:
    """One equation of the file, split into its parts."""

    kind: str  # "eq" or "lookup"
    name: str  # as written
    body: str
    unit: str | None
    doc: str | None
    line: int


def _fields(text: str) -> Iterator[tuple[list[str], int]]:
    """The equations of ``text``: the fields that ``~`` separates, and the first line.

    ``|`` ends an equation. Neither character counts inside a quoted name of the equation
    itself (quotes in a unit or a description are plain text), and comments in braces
    are dropped.
    """
    fields: list[str] = [""]
    line, start, i, depth = 1, None, 0, 0
    while i < len(text):
        ch = text[i]
        if ch == '"' and depth == 0 and len(fields) == 1:
            m = _QUOTED.match(text, i)
            end = m.end() if m else len(text)
            fields[-1] += text[i:end]
            start = start or line
            line += text.count("\n", i, end)
            i = end
            continue
        if ch == "{":
            depth += 1
        elif ch == "}" and depth:
            depth -= 1
        elif depth:
            pass
        elif ch == "~":
            fields.append("")
        elif ch == "|":
            yield fields, start or line
            fields, start = [""], None
        else:
            fields[-1] += ch
            if start is None and not ch.isspace():
                start = line
        line += ch == "\n"
        i += 1
    if any(f.strip() for f in fields):
        yield fields, start or line


def _plain(name: str) -> str:
    """A name as written, without the double quotes around a quoted name."""
    name = name.strip()
    return name[1:-1] if len(name) > 1 and name[0] == name[-1] == '"' else name


class _Reader:
    def __init__(self, text: str, report: ImportReport):
        self.report = report
        self.defs: list[_Definition] = []
        self.controls: dict[str, tuple[str, str, int]] = {}  # setting -> (text, unit, line)
        text = text.replace("{UTF-8}", "", 1)
        sketch = _SKETCH.search(text)
        if sketch:
            line = text.count("\n", 0, sketch.start()) + 1
            report.ignored("layout", f"line {line}")
            text = text[: sketch.start()]
        macro = text.upper().find(":MACRO:")
        if macro >= 0:
            line = text.count("\n", 0, macro) + 1
            raise ParseError(msg("vensim_macro", line=line), line)
        for fields, line in _fields(text):
            self.definition(fields, line)

    # ---- splitting ------------------------------------------------------
    def definition(self, fields: list[str], line: int) -> None:
        body = re.sub(r"\s+", " ", re.sub(r"\\\s*\n", " ", fields[0])).strip()
        if not body:
            return
        if body.startswith("*"):
            group = body.strip("* ").lstrip(".").strip()
            self.report.ignored("group", f"line {line}", group)
            return
        unit = fields[1].strip() if len(fields) > 1 else ""
        doc = fields[2].strip() if len(fields) > 2 else ""
        where = f"line {line}"
        if ":=" in _QUOTED.sub("", body) or re.search(r"GET\s+\w+\s+DATA", body, re.I):
            raise ParseError(msg("vensim_data", line=line, text=body[:60]), line)
        name, rhs = self.split(body, line)
        if _UNIT_RANGE.search(unit):
            unit = _UNIT_RANGE.sub("", unit).strip()
            self.report.ignored("unit_range", where, name)
        for flag in fields[3:]:
            if flag.strip():
                self.report.ignored("flag", where, name, flag=flag.strip())
        if rhs is None:
            m = _LOOKUP_DEF.match(body)
            assert m is not None
            self.defs.append(_Definition("lookup", name, m.group("body"), unit, doc, line))
        elif canonical(name) in _CONTROL and not name.startswith('"'):
            self.controls[_CONTROL[canonical(name)]] = (rhs, unit, line)
        else:
            self.defs.append(_Definition("eq", name, rhs, unit or None, doc or None, line))

    def split(self, body: str, line: int) -> tuple[str, str | None]:
        """The name and the right side of an equation; None for a lookup's points."""
        quoted = _QUOTED.match(body)
        head = quoted.end() if quoted else 0
        eq = body.find("=", head)
        if eq < 0 or (not quoted and "(" in body[:eq]):
            m = _LOOKUP_DEF.match(body)
            if not m and not quoted and re.match(r"[^=(]*:", body):  # "dim: a, b"
                raise ParseError(msg("vensim_subscript", line=line, text=body[:60]), line)
            if not m:
                raise ParseError(msg("vensim_equation", line=line, text=body[:80]), line)
            return m.group("name").strip(), None
        name = body[:eq].strip()
        if "[" in name and not quoted:
            raise ParseError(msg("vensim_subscript", line=line, text=name), line)
        if ":" in name and not quoted:  # a subscript range or a mapping
            raise ParseError(msg("vensim_subscript", line=line, text=name), line)
        rhs = body[eq + 1 :].strip()
        # "==" marks a constant that the user may not change; the value is the same
        return name, rhs[1:].strip() if rhs.startswith("=") else rhs

    # ---- names ----------------------------------------------------------
    def names(self) -> None:
        used: set[str] = set()
        self.idents: dict[str, str] = {}
        for d in self.defs:
            key = canonical(d.name)
            if key in self.idents:
                raise ParseError(msg("vensim_duplicate", line=d.line, name=d.name), d.line)
            self.idents[key] = identifier(d.name, used)
        self.patterns = []
        for key in sorted(self.idents, key=len, reverse=True):
            words = key.split(" ")
            rx = r"(?<![\w\"])" + r"[\s_]+".join(re.escape(w) for w in words) + r"(?![\w\"])"
            self.patterns.append((re.compile(rx, re.IGNORECASE), self.idents[key]))

    def rename(self, expr: str) -> str:
        """``expr`` with every name of the model written as its identifier."""
        out, pos = [], 0
        for m in _QUOTED.finditer(expr):
            out.append(self.plain(expr[pos : m.start()]))
            out.append(self.idents.get(canonical(m.group()), m.group()))
            pos = m.end()
        out.append(self.plain(expr[pos:]))
        return "".join(out)

    def plain(self, expr: str) -> str:
        expr = join_multiword(_ORDER_N.sub(lambda m: m.group(1) + "N", expr))
        for rx, ident in self.patterns:
            expr = rx.sub(ident, expr)
        return expr

    # ---- settings -------------------------------------------------------
    def settings(self) -> ir.Settings:
        values: dict[str, float | None] = {}
        for key in ("start", "stop", "dt", "saveper"):
            if key not in self.controls:
                continue
            text, _, line = self.controls[key]
            if is_number(text):
                values[key] = number_value(text)
            elif key == "saveper" and canonical(text) in ("time step", "dt"):
                values[key] = None  # every step
            else:
                values[key] = self.constant(key, text, line)
        units = [self.controls[k][1] for k in ("stop", "start", "dt") if k in self.controls]
        unit = next((u for u in units if u), None)
        return ir.Settings(
            start=values.get("start") or 0.0,
            stop=100.0 if values.get("stop") is None else float(values["stop"] or 0.0),
            dt=values.get("dt") or 1.0,
            saveper=values.get("saveper"),
            method="euler",
            time_unit=unit,
        )

    def constant(self, key: str, text: str, line: int) -> float:
        """The value of a time setting written as the name of a constant of the model."""
        target = canonical(text)
        for d in self.defs:
            if d.kind == "eq" and canonical(d.name) == target and is_number(d.body):
                return number_value(d.body)
        name = next(k for k, v in _CONTROL.items() if v == key).upper()
        raise ParseError(msg("vensim_control", line=line, name=name, text=text[:60]), line)

    # ---- elements -------------------------------------------------------
    def element(self, d: _Definition) -> ir.Element:
        ident = self.idents[canonical(d.name)]
        common: dict[str, Any] = {"unit": d.unit or None, "doc": d.doc or None}
        if d.kind == "lookup":
            points = read_points(_RANGE.sub("", d.body.strip(), count=1))
            if points is None:
                raise ParseError(msg("vensim_lookup", line=d.line, name=d.name), d.line)
            return ir.Element(ident, "lookup", points=points, **common)
        text = self.rename(_RANGE.sub("", d.body))  # WITH LOOKUP(x, ([range], points))
        integ = re.match(r"^INTEG\s*\((.*)\)\s*$", text, re.IGNORECASE)
        if integ:
            parts = split_top_level(integ.group(1))
            if len(parts) != 2:
                raise ParseError(msg("vensim_integ", line=d.line, name=d.name), d.line)
            rate, initial = (self.expression(p, ident, d) for p in parts)
            return ir.Element(ident, "stock", equation=initial, rate=rate, **common)
        if is_number(text):
            return ir.Element(ident, "const", value=number_value(text), **common)
        return ir.Element(ident, "aux", equation=self.expression(text, ident, d), **common)

    def expression(self, text: str, ident: str, d: _Definition) -> ir.Expr:
        tree = parse_ir(text, ident)

        def game(node: ir.Expr) -> ir.Expr:
            if isinstance(node, ir.Call) and node.func.upper() == "GAME" and len(node.args) == 1:
                self.report.changed("game", f"line {d.line}", d.name)
                return node.args[0]
            return node

        return ir.transform(tree, game)

    def read(self) -> ir.Model:
        self.names()
        settings = self.settings()
        elements = {e.name: e for e in (self.element(d) for d in self.defs)}
        for d in self.defs:
            ident = self.idents[canonical(d.name)]
            if ident != d.name.strip():
                self.report.changed("name", f"line {d.line}", _plain(d.name), ident=ident)
        return ir.Model("vensim_model", settings, tuple(recover_flows(elements).values()))


def read_vensim(
    path_or_text=NOT_GIVEN,
    name: str | None = None,
    *,
    text: str | None = None,
    strict: bool = False,
) -> Model:
    """Convert a Vensim ``.mdl`` file, or the text of one, into a :class:`Model`.

    ``path_or_text`` is the path of a file. A string of several lines is read as the
    text of a model; a string of one line is always a path, whatever files exist. Pass
    text that comes from somewhere else (a form, a message, another program) as
    ``text=``: it is then never used as a path.

    The model is called ``name``, or else after the file (``teacup`` for
    ``teacup.mdl``), as models read from ``.md`` files are; text gets
    ``vensim_model``.

    What the reader changed or left out is in ``model.meta["import"]``, a dictionary
    with ``format`` and ``entries``; each entry has ``action`` (``"skipped"``,
    ``"changed"`` or ``"ignored"``), ``what``, ``where`` (``"line 12"``), ``name`` and
    ``message``. With ``strict=True`` a skipped part raises :class:`~moniac.ParseError`.
    Subscripts, macros and data equations are errors in either case.
    """
    text, source = _source(path_or_text, text)
    report = ImportReport("vensim", strict=strict)
    model_ir = _Reader(text, report).read()
    report.check()
    model = from_ir(
        replace(
            model_ir,
            name=name or (source.stem.split(".")[0] if source is not None else "vensim_model"),
            meta={"import": report.as_meta()},
        )
    )
    if source is not None:
        model.path = source.resolve()
    return model


def _signed_terms(tree: ir.Expr, sign: int = 1) -> Iterator[tuple[str, int]]:
    """Yield (name, sign) if ``tree`` is a sum/difference of plain names, else raise."""
    if isinstance(tree, ir.Name):
        yield tree.id, sign
    elif isinstance(tree, ir.Binary) and tree.op in ("+", "-"):
        yield from _signed_terms(tree.left, sign)
        yield from _signed_terms(tree.right, sign if tree.op == "+" else -sign)
    elif isinstance(tree, ir.Unary) and tree.op == "-":
        yield from _signed_terms(tree.operand, -sign)
    else:
        raise ValueError


def recover_flows(elements: dict[str, ir.Element]) -> dict[str, ir.Element]:
    """Turn ``INTEG(a + b - c, init)`` into explicit flows where it is unambiguous.

    A stock's rate becomes flows when it is a sum or difference of auxiliaries, each of
    which fills at most one stock and drains at most one. The stock then has no rate of
    its own, and the auxiliaries are flows with a ``source`` and a ``target``.
    """
    candidates: dict[str, list[tuple[str, int]]] = {}
    convertible: dict[str, list[tuple[str, int]]] = {}
    for s, e in elements.items():
        if e.kind != "stock" or e.rate is None:
            continue
        try:
            terms = list(_signed_terms(e.rate))
        except (ValueError, MoniacError):
            continue
        if not all(n in elements and elements[n].kind == "aux" for n, _ in terms):
            continue
        convertible[s] = terms
        for n, sg in terms:
            candidates.setdefault(n, []).append((s, sg))
    ok_flows = {
        n
        for n, uses in candidates.items()
        if sum(1 for _, sg in uses if sg > 0) <= 1 and sum(1 for _, sg in uses if sg < 0) <= 1
    }
    changed = True
    while changed:
        changed = False
        for s, terms in list(convertible.items()):
            if not all(n in ok_flows for n, _ in terms):
                del convertible[s]
                for n, _ in terms:
                    ok_flows.discard(n)
                changed = True
    out = dict(elements)
    for s, terms in convertible.items():
        for n, sg in terms:
            if sg > 0:
                out[n] = replace(out[n], kind="flow", target=s)
            else:
                out[n] = replace(out[n], kind="flow", source=s)
        out[s] = replace(out[s], rate=None)
    return out
