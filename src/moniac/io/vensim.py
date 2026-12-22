"""Read Vensim ``.mdl`` models (the common subset).

Supported: stocks (``INTEG``), constants, auxiliaries, lookups (standalone and
``WITH LOOKUP``), the usual built-ins, names with spaces or quotes, Korean
names, and the control section (``INITIAL TIME``, ``FINAL TIME``,
``TIME STEP``, ``SAVEPER``). Flows are recovered from ``INTEG(inflow -
outflow, ...)`` so diagrams show proper stocks and flows.

Not supported yet: subscripts (arrays), macros, data equations
(``:=``, ``GET XLS DATA``), and the sketch (diagram layout). For complete
Vensim coverage run the model with PySD; this importer is for moving models
into the moniac text format.

The result is a :class:`Model` like any other, so ``read_vensim(path).to_ir()`` gives
the model IR (:mod:`moniac.ir`); the flows are recovered from the IR of each
``INTEG`` rate.
"""

from __future__ import annotations

import ast
import errno
import re
from collections.abc import Iterator
from pathlib import Path

from .. import ir
from ..core.elements import Element
from ..core.expr import is_number, join_multiword, number_value, parse_ir
from ..core.model import Model
from ..errors import MoniacError, ParseError
from ..i18n import msg

_SKETCH = re.compile(r"\\\\\\---///")
_LOOKUP_DEF = re.compile(r"^(?P<name>[^=()]+?)\s*\((?P<body>.*)\)\s*$", re.DOTALL)
_CONTROL = {"initial time": "start", "final time": "stop", "time step": "dt", "saveper": "saveper"}
# The range [(x0,y0)-(x1,y1)] in front of a lookup's points, with the reference points that
# Vensim's graph editor may keep inside its brackets after it, [(0,0)-(2,10),(-1,10),...];
# neither changes the table, so both go, with the comma after the brackets
_POINT = r"\(\s*[^()\[\]]*?\s*\)"
_RANGE = re.compile(rf"\[\s*{_POINT}\s*-\s*{_POINT}(?:\s*,\s*{_POINT})*\s*\]\s*,?")


_NOT_GIVEN = object()


def _source(path_or_text, text) -> tuple[str, Path | None]:
    """The text of the model, and the file it came from (None when text was given).

    A string of several lines is the text of a model and a string of one line is the path
    of a file. Which of the two a string is never depends on the files that exist: a
    model is text that people share, and text must not be able to name a file to read.
    """
    if text is not None:
        if path_or_text is not _NOT_GIVEN:
            raise TypeError("read_vensim() takes a path or text=, not both")
        return str(text), None
    if path_or_text is _NOT_GIVEN:
        raise TypeError("read_vensim() needs the path of a file or text=")
    if isinstance(path_or_text, str) and ("\n" in path_or_text or "\r" in path_or_text):
        return path_or_text, None
    path = Path(path_or_text)
    try:
        raw = path.read_bytes()
    except (OSError, ValueError) as exc:
        # no such file, or a name that no file can have (too long, a zero byte): this is
        # what one line of model text looks like, so the message says how to pass text
        missing = isinstance(exc, (FileNotFoundError, ValueError)) or exc.errno in (
            errno.ENAMETOOLONG,
            errno.EINVAL,
        )
        if not missing:
            raise
        shown = str(path_or_text)
        shown = shown if len(shown) <= 80 else shown[:77] + "..."
        raise FileNotFoundError(msg("vensim_no_file", path=shown)) from None
    for enc in ("utf-8-sig", "utf-8", "cp949"):
        try:
            return raw.decode(enc), path
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1"), path


def _canon(name: str) -> str:
    return re.sub(r"[\s_]+", " ", name.strip().strip('"')).lower()


def _identifier(name: str, used: set[str]) -> str:
    base = re.sub(r"\W+", "_", name.strip().strip('"')).strip("_") or "var"
    if base[0].isdigit():
        base = "v_" + base
    if base.startswith("__"):
        base = base.lstrip("_") or "var"
    ident, i = base, 2
    while ident.lower() in used:
        ident, i = f"{base}_{i}", i + 1
    used.add(ident.lower())
    return ident


def _strip_comments(text: str) -> str:
    return re.sub(r"\{[^{}]*\}", "", text)


def read_vensim(
    path_or_text=_NOT_GIVEN, name: str | None = None, *, text: str | None = None
) -> Model:
    """Convert a Vensim ``.mdl`` file, or the text of one, into a :class:`Model`.

    ``path_or_text`` is the path of a file. A string of several lines is read as the
    text of a model; a string of one line is always a path, whatever files exist. Pass
    text that comes from somewhere else (a form, a message, another program) as
    ``text=``: it is then never used as a path.

    The model is called ``name``, or else after the file (``teacup`` for
    ``teacup.mdl``), as models read from ``.md`` files are; text gets
    ``vensim_model``.
    """
    text, source = _source(path_or_text, text)
    text = text.replace("{UTF-8}", "", 1)
    text = _SKETCH.split(text)[0]
    if ":MACRO:" in text.upper():
        raise ParseError("Vensim macros are not supported yet")
    text = _strip_comments(text)
    chunks = [c for c in text.split("|")]
    raw_eqs = []
    for chunk in chunks:
        if not chunk.strip():
            continue
        parts = chunk.split("~")
        body = parts[0].strip()
        if not body or body.lstrip().startswith("*"):
            continue
        units = parts[1].strip() if len(parts) > 1 else ""
        comment = parts[2].strip() if len(parts) > 2 else ""
        units = re.sub(r"\s*\[[^\]]*\]\s*$", "", units).strip()
        body = re.sub(r"\\\s*\n", " ", body)
        body = re.sub(r"\s+", " ", body)
        raw_eqs.append((body, units, comment))

    settings: dict = {}
    defs = []
    for body, units, comment in raw_eqs:
        if ":=" in body or re.search(r"GET\s+\w+\s+DATA", body, re.I):
            raise ParseError(f"Vensim data equations are not supported yet: {body[:60]}")
        if "=" in body:
            lhs, rhs = body.split("=", 1)
        else:
            m = _LOOKUP_DEF.match(body)
            if not m:
                raise ParseError(f"cannot read Vensim equation: {body[:80]}")
            lhs, rhs = m.group("name"), None
            defs.append(("lookup", lhs.strip(), m.group("body"), units, comment))
            continue
        lhs = lhs.strip()
        if "[" in lhs:
            raise ParseError(f"subscripted variables are not supported yet: {lhs}")
        key = _canon(lhs)
        if key in _CONTROL:
            value = rhs.strip()
            if _canon(value) in ("time step", "dt"):
                settings[_CONTROL[key]] = settings.get("dt", 1.0)
            elif is_number(value):
                settings[_CONTROL[key]] = number_value(value)
            if units and key in ("final time", "initial time", "time step"):
                settings.setdefault("time_unit", units)
            continue
        defs.append(("eq", lhs, rhs.strip(), units, comment))

    used: set[str] = set()
    idents = {_canon(d[1]): _identifier(d[1], used) for d in defs}
    patterns = []
    for d in sorted(defs, key=lambda d: -len(d[1])):
        original = d[1].strip()
        ident = idents[_canon(original)]
        if original.startswith('"'):
            patterns.append((re.compile(re.escape(original)), ident))
        words = _canon(original).split(" ")
        rx = r"(?<![\w\"])" + r"[\s_]+".join(re.escape(w) for w in words) + r"(?![\w\"])"
        patterns.append((re.compile(rx, re.IGNORECASE), ident))

    def rename(expr: str) -> str:
        expr = join_multiword(expr)
        for rx, ident in patterns:
            expr = rx.sub(ident, expr)
        return expr

    model = Model(
        name or (source.stem.split(".")[0] if source is not None else "vensim_model"),
        start=settings.get("start", 0.0),
        stop=settings.get("stop", 100.0),
        dt=settings.get("dt", 1.0),
        saveper=settings.get("saveper"),
        time_unit=settings.get("time_unit"),
        method="euler",
    )
    for kind, lhs, rhs, units, comment in defs:
        ident = idents[_canon(lhs)]
        unit = units or None
        doc = comment or None
        if kind == "lookup":
            points = _RANGE.sub("", rhs.strip(), count=1)
            try:
                pts = ast.literal_eval("[" + points + "]")
            except (ValueError, SyntaxError) as exc:
                raise ParseError(f"cannot read lookup '{lhs}'") from exc
            model.add(
                Element(
                    ident,
                    "lookup",
                    points=tuple((float(x), float(y)) for x, y in pts),
                    unit=unit,
                    doc=doc,
                )
            )
            continue
        expr = rename(_RANGE.sub("", rhs))  # WITH LOOKUP(x, ([range], points))
        integ = re.match(r"^INTEG\s*\((.*)\)\s*$", expr, re.IGNORECASE)
        if integ:
            from ..dsl.parser import split_top_level

            parts = split_top_level(integ.group(1))
            if len(parts) != 2:
                raise ParseError(f"cannot read INTEG of '{lhs}'")
            model.add(Element(ident, "stock", equation=parts[1], net=parts[0], unit=unit, doc=doc))
        elif is_number(expr):
            model.add(Element(ident, "const", value=number_value(expr), unit=unit, doc=doc))
        else:
            model.add(Element(ident, "aux", equation=expr, unit=unit, doc=doc))
    _recover_flows(model)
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


def _recover_flows(model: Model) -> None:
    """Turn INTEG(a + b - c, init) into explicit flows where it is unambiguous."""
    candidates: dict[str, list[tuple[str, int]]] = {}
    convertible: dict[str, list[tuple[str, int]]] = {}
    for s in model.stocks:
        e = model.elements[s]
        if e.net is None:
            continue
        try:
            terms = list(_signed_terms(parse_ir(e.net, s)))
        except (ValueError, MoniacError):
            continue
        if not all(n in model.elements and model.elements[n].kind == "aux" for n, _ in terms):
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
    for s, terms in convertible.items():
        for n, sg in terms:
            e = model.elements[n]
            if e.kind == "aux":
                e.kind = "flow"
            if sg > 0:
                e.target = s
            else:
                e.source = s
        model.elements[s].net = None
    model.invalidate()
