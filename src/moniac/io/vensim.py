"""Read Vensim ``.mdl`` models (the common subset).

Supported: stocks (``INTEG``), constants, auxiliaries, lookups (standalone and
``WITH LOOKUP``), the usual built-ins, names with spaces or quotes, Korean
names, and the control section (``INITIAL TIME``, ``FINAL TIME``,
``TIME STEP``, ``SAVEPER``). Flows are recovered from ``INTEG(inflow -
outflow, ...)`` so diagrams show proper stocks and flows.

Subscript ranges and subscripted variables become dimensions (:mod:`moniac.io.vensim_arrays`).

Macros (``:MACRO:``) become macros of the model (:mod:`moniac.io.vensim_macros`).

Not supported yet: data equations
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
from collections.abc import Callable, Container, Iterator
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from .. import ir
from ..core.dims import not_too_deep, shown_text
from ..core.expr import number_value, parse_ir, read_points
from ..core.lowering import from_ir
from ..core.model import Model
from ..dsl.parser import split_top_level
from ..errors import MoniacError, ParseError
from ..i18n import msg
from .arrays import PART_COST, check_depth, name_size, weight
from .naming import Used, canonical, dotted, identifier
from .report import ImportReport
from .source import NOT_GIVEN, read_source
from .vensim_arrays import (
    Arrays,
    Skip,
    check_names,
    is_vensim_number,
    range_head,
    read_numbers,
    split_name,
)
from .vensim_functions import vensim_call
from .vensim_macros import Macro, Macros
from .vensim_text import (
    OPERATOR,
    PLAIN_NAME,
    QUOTED,
    READER_FUNCTIONS,
    WORDS,
    Directive,
    called,
    function_name,
    read_directive,
    spelled,
    text_argument,
)

# The line that starts the sketch: three backslashes, or two in files that passed through
# a tool that read the backslash as an escape
_SKETCH = re.compile(r"\\{2,3}---///")
# A group that is repeated costs Python's ``re`` memory for every repetition unless the
# repetition is possessive (``*+``, ``++``): it then keeps nothing to come back to. The
# patterns that run over the text of a file are written so; each matches what the plain
# form matches, because no shorter match of a repetition could let the rest go on.
_LOOKUP_DEF = re.compile(
    r"^(?P<name>[^=()]+?|\"[^\"\\]*+(?:\\.[^\"\\]*+)*+\")\s*\((?P<body>.*)\)\s*$", re.S
)
_CONTROL = {"initial time": "start", "final time": "stop", "time step": "dt", "saveper": "saveper"}
# The range [(x0,y0)-(x1,y1)] in front of a lookup's points, with the reference points that
# Vensim's graph editor may keep inside its brackets after it, [(0,0)-(2,10),(-1,10),...];
# neither changes the table, so both go, with the comma after the brackets
_POINT = r"\(\s*[^()\[\]]*?\s*\)"
_RANGE = re.compile(rf"\[\s*{_POINT}\s*-\s*{_POINT}(?:\s*,\s*{_POINT})*+\s*\]\s*,?")
# A run of words in an equation: in Vensim one name, whatever blanks and underscores
# stand between its words
_WORDS = re.compile(WORDS)
_PLAIN = re.compile(rf"(?i:{OPERATOR})|{WORDS}")


# The characters at which the text of a file is cut into equations and fields, and the
# marks of a macro
_MARK = re.compile(r'["{}~|]|:\s*(?:MACRO|END\s+OF\s+MACRO)\s*:', re.IGNORECASE)


# a decimal digit of a script other than the digits 0 to 9
_OTHER_DIGIT = re.compile(r"(?![0-9])\d")


def _without_range(unit: str) -> str | None:
    """``unit`` without the range ``[0, 10]`` at its end, or None when it has none."""
    text = unit.rstrip()
    start = text.rfind("[")
    if not text.endswith("]") or start < 0 or "]" in text[start:-1]:
        return None
    if _OTHER_DIGIT.search(text, start):  # the numbers of a range have the digits 0 to 9
        return None
    return text[:start].strip()


_QUOTED = re.compile(QUOTED)


# What Python's parser of equations takes and Vensim does not write, outside quotes. The
# names of the file are identifiers where this is asked, so a word here is no name; the
# operators between colons, in any case, are those of Vensim
_FOREIGN = re.compile(
    rf"{QUOTED}|(?i:{OPERATOR})|(?P<mark>#|\*\*|//|==|!=|%)|(?P<comma>,\s*\))"
    r"|(?<![\w.$'])(?:(?P<number>\.?[0-9][\w.]*_[\w.]*)|(?P<word>if|else|and|or|not)(?![\w$']))"
)
_INSTEAD = {
    "**": "^",
    "//": "INTEGER(a / b)",
    "==": "=",
    "!=": "<>",
    "%": "MODULO(a, b)",
    "if": "IF THEN ELSE(c, a, b)",
    "else": "IF THEN ELSE(c, a, b)",
    "and": ":AND:",
    "or": ":OR:",
    "not": ":NOT:",
}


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
class Definition:
    """One equation of the file, split into its parts."""

    kind: str  # "eq" or "lookup"
    name: str  # as written
    body: str
    unit: str | None
    doc: str | None
    line: int
    subs: tuple[str, ...] | None = None  # the subscripts after the name, as keys
    excepts: tuple[tuple[str, ...], ...] = ()  # the subscripts after :EXCEPT:


def _closing_braces(text: str) -> dict[int, int]:
    """The place of each ``{`` of ``text`` that a ``}`` closes, and of that ``}``. A comment
    may hold others; whatever else stands in one is plain text."""
    closing: dict[int, int] = {}
    opened: list[int] = []
    for m in re.finditer(r"[{}]", text):
        if m.group() == "{":
            opened.append(m.start())
        elif opened:
            closing[opened.pop()] = m.start()
    return closing


def _fields(
    text: str, note: Callable[[str, int], None] = lambda what, line: None
) -> Iterator[tuple[list[str] | Directive, int]]:
    """The equations of ``text``: the fields that ``~`` separates, and the first line.

    ``|`` ends an equation. Neither character counts inside a quoted name of the equation
    itself (quotes in a unit or a description are plain text), and comments in braces
    are dropped. The line that opens or closes a macro stands between two equations and
    is given as a :class:`Directive`.

    A brace that nothing closes drops no equation after it. In a unit or a description
    the comment ends where its field ends, as Vensim's own separators say; in an equation
    it is an error. ``note`` is told of such a comment, and of one that opens in a unit or
    a description and closes behind the end of the equation, with the code of the entry
    in the report and the line.
    """
    # the text is cut at the characters that mean something; what lies between two of
    # them is taken as one piece, so the time grows with the length of the text
    fields: list[list[str]] = [[]]
    line, start, pos, n = 1, None, 0, len(text)
    closing = _closing_braces(text) if "{" in text else {}
    open_comment = False  # in a comment that nothing closes, up to the end of its field

    def take(piece: str) -> None:
        nonlocal line, start
        if not open_comment:
            fields[-1].append(piece)
            if start is None:
                lead = len(piece) - len(piece.lstrip())
                if lead < len(piece):
                    start = line + piece.count("\n", 0, lead)
        line += piece.count("\n")

    def done() -> list[str]:
        return ["".join(pieces) for pieces in fields]

    while pos < n:
        m = _MARK.search(text, pos)
        if m is None:
            take(text[pos:])
            break
        if m.start() > pos:
            take(text[pos : m.start()])
        ch, pos = m.group(), m.end()
        if ch == '"' and len(fields) == 1:
            quoted = _QUOTED.match(text, m.start())
            end = quoted.end() if quoted else n
            fields[-1].append(text[m.start() : end])
            start = start or line
            line += text.count("\n", m.start(), end)
            pos = end
        elif ch == "{" and m.start() in closing:
            end = closing[m.start()] + 1
            if len(fields) > 1 and "~" in text[m.start() : end].partition("|")[2]:
                note("comment_long", line)
            line += text.count("\n", m.start(), end)
            pos = end
        elif ch == "{" and len(fields) == 1:
            shown = shown_text(" ".join(text[m.start() : m.start() + 200].split()))
            raise ParseError(msg("vensim_brace", line=line, text=shown), line)
        elif ch == "{":
            if not open_comment:
                note("comment_open", line)
            open_comment = True
        elif ch == "~":
            fields.append([])
            open_comment = False
        elif ch == "|":
            yield done(), start or line
            fields, start, open_comment = [[]], None, False
        elif ch[0] == ":" and len(fields) == 1:
            if "".join(fields[0]).strip():  # an equation that no | ends
                shown = shown_text(" ".join("".join(fields[0]).split()))
                raise ParseError(
                    msg("vensim_equation", line=start or line, text=shown), start or line
                )
            found = read_directive(text, m.start(), line)
            assert found is not None
            yield found[0], line
            line += text.count("\n", m.start(), found[1])
            fields, start, pos = [[]], None, found[1]
        else:  # a quote or a mark in a unit or a description, or a brace that closes nothing
            take(ch)
    if any(f.strip() for f in done()):
        yield done(), start or line


def _same_value(a: str, b: str) -> bool:
    """Whether two right sides of a time setting are the same number or the same name."""
    if is_vensim_number(a) and is_vensim_number(b):
        return number_value(a) == number_value(b)
    return canonical(a) == canonical(b)


def _plain(name: str) -> str:
    """A name as written, without the double quotes around a quoted name."""
    name = name.strip()
    return name[1:-1] if len(name) > 1 and name[0] == name[-1] == '"' else name


class Reader:
    def __init__(self, text: str, report: ImportReport):
        self.report = report
        self.arrays = Arrays(report)
        self.defs: list[Definition] = []
        self.macros = Macros(self)
        self.arrays.weigh = self.weigh
        self.orders: dict[str, float] | None = None  # the constants of the model
        self.controls: dict[str, tuple[str, str, int]] = {}  # setting -> (text, unit, line)
        if "\0" in text:  # the reader has a use of its own for it (Macros.outputs_of)
            line = text.count("\n", 0, text.index("\0")) + 1
            raise ParseError(msg("vensim_null", line=line), line)
        text = text.replace("{UTF-8}", "", 1)
        sketch = _SKETCH.search(text)
        if sketch:
            line = text.count("\n", 0, sketch.start()) + 1
            report.ignored("layout", f"line {line}")
            text = text[: sketch.start()]

        def note(what: str, line: int) -> None:
            if what == "comment_long":  # what stands behind the end of the equation is lost
                self.report.skipped(what, f"line {line}")
            else:
                self.report.ignored(what, f"line {line}")

        for fields, line in _fields(text, note):
            if isinstance(fields, Directive):
                self.macros.directive(fields, line)
            else:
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
        head = range_head(body)
        macro = self.macros.open
        if head is not None and macro is not None:
            macro.skip = Skip("macro_subscript")
            return
        if head is not None:  # a subscript range: "region: seoul, busan"
            check_names(fields[0], line)
            self.arrays.define(*head, line)
            return
        name, rhs = self.split(body, line)
        bare = _without_range(unit)
        if bare is not None:
            unit = bare
            self.report.ignored("unit_range", where, name)
        for flag in fields[3:]:
            if flag.strip():
                self.report.ignored("flag", where, name, flag=flag.strip())
        if rhs is None:
            m = _LOOKUP_DEF.match(body)
            assert m is not None
            if macro is None and "[" in _QUOTED.sub(
                "", name
            ):  # moniac's table functions have no dimensions
                self.report.skipped("subscript_lookup", where, split_name(name, line)[0])
                return
            defs = self.defs if macro is None else macro.defs
            defs.append(Definition("lookup", name, m.group("body"), unit, doc, line))
        elif macro is None and canonical(name) in _CONTROL:  # in quotes it is the same name
            key = _CONTROL[canonical(name)]
            before = self.controls.get(key)
            if before is not None and not _same_value(before[0], rhs):
                self.report.skipped("control_twice", where, _plain(name), text=str(before[2]))
            self.controls[key] = (rhs, unit, line)
        else:
            name, subs, excepts = split_name(name, line)
            defs = self.defs if macro is None else macro.defs
            defs.append(Definition("eq", name, rhs, unit or None, doc or None, line, subs, excepts))

    def split(self, body: str, line: int) -> tuple[str, str | None]:
        """The name and the right side of an equation; None for a lookup's points."""
        quoted = _QUOTED.match(body)
        head = quoted.end() if quoted else 0
        eq = body.find("=", head)
        if eq < 0 or (not quoted and "(" in body[:eq]):
            m = _LOOKUP_DEF.match(body)
            if not m:
                raise ParseError(msg("vensim_equation", line=line, text=body[:80]), line)
            return m.group("name").strip(), None
        name = body[:eq].strip()
        rhs = body[eq + 1 :].strip()
        # "==" marks a constant that the user may not change; the value is the same
        return name, rhs[1:].strip() if rhs.startswith("=") else rhs

    # ---- names ----------------------------------------------------------
    def names(self) -> None:
        used = Used()
        self.used = used
        self.idents: dict[str, str] = {}
        self.groups: dict[str, list[Definition]] = {}  # the definitions of each variable
        whole: set[str] = set()  # the variables with a definition that has no subscripts
        for d in self.defs:
            key = canonical(d.name)
            if not d.name.startswith('"') and not PLAIN_NAME.fullmatch(key):
                # no equation could name it: Vensim reads its characters as something else
                raise ParseError(
                    msg("vensim_name_quotes", line=d.line, name=shown_text(d.name)), d.line
                )
            group = self.groups.setdefault(key, [])
            group.append(d)
            if d.subs is None:
                whole.add(key)
            # only a variable with subscripts may have an equation for each of its parts
            if key in self.arrays.ranges or (len(group) > 1 and key in whole):
                raise ParseError(
                    msg("vensim_duplicate", line=d.line, name=shown_text(d.name)), d.line
                )
            if key not in self.idents:
                # a table of moniac is called before a function of its name (FN-CALL-1),
                # so no table gets the name of a function; another variable may have it
                table = READER_FUNCTIONS if d.kind == "lookup" else None
                self.idents[key] = identifier(d.name, used, table)
        self.arrays.variables = set(self.idents.values())
        # what a call may name in place of a function: the tables of the file. Another
        # variable with the name of a function leaves the function its meaning
        self.arrays.tables = {
            self.idents[canonical(d.name)] for d in self.defs if d.kind == "lookup"
        }
        labels = set(self.arrays.labels.values())
        for r in self.arrays.ranges.values():
            r.ident = identifier(r.name, used)
            while r.ident in labels:  # no element may have the name of a dimension
                r.ident = identifier(r.ident + "_dim", used)
            self.idents[r.key] = r.ident
            self.arrays.by_ident[r.ident] = r
        # the names that an equation may write without quotes
        self.plain_names = {k: v for k, v in self.idents.items() if PLAIN_NAME.fullmatch(k)}
        self.macros.name(used)

    def rename(self, expr: str, line: int) -> str:
        """``expr`` with every name of the model written as its identifier."""

        def plain(text: str) -> str:
            return self.macros.rename_calls(text, self.plain, line)

        out, pos = [], 0
        for m in _QUOTED.finditer(expr):
            out.append(plain(expr[pos : m.start()]))
            macro = self.macros.quoted(m.group(), expr, m.end(), line)
            out.append(macro or self.idents.get(canonical(m.group()), m.group()))
            pos = m.end()
        out.append(plain(expr[pos:]))
        return "".join(out)

    def plain(self, expr: str) -> str:
        """``expr``, which has no name in quotes, with its names as identifiers.

        In Vensim a run of words is one name, so a name is replaced only where it is the
        whole run: ``x-y`` is ``x`` minus ``y`` also when the file has a variable
        ``"x-y"``, which an equation writes in quotes, and ``2`` is the number.
        """

        def name(m: re.Match) -> str:
            if m.group()[0] == ":":  # an operator, also where a variable is named ``or``
                return m.group()
            words, known = m.group(), self.plain_names.get(canonical(m.group()))
            if known is None and called(text, m.end()):
                return function_name(words, self.plain_names)
            return known or words

        text = spelled(expr)
        return _PLAIN.sub(name, text)

    # ---- settings -------------------------------------------------------
    def settings(self) -> ir.Settings:
        values: dict[str, float | None] = {}
        for key in ("start", "stop", "dt", "saveper"):
            if key not in self.controls:
                continue
            text, _, line = self.controls[key]
            if is_vensim_number(text):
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
            dt=1.0 if values.get("dt") is None else float(values["dt"] or 0.0),
            saveper=values.get("saveper"),
            method="euler",
            time_unit=unit,
        )

    def constant(self, key: str, text: str, line: int) -> float:
        """The value of a time setting written as the name of a constant of the model."""
        target = canonical(text)
        for d in self.defs:
            if d.kind == "eq" and canonical(d.name) == target and is_vensim_number(d.body):
                return number_value(d.body)
        name = next(k for k, v in _CONTROL.items() if v == key).upper()
        raise ParseError(msg("vensim_control", line=line, name=name, text=text[:60]), line)

    # ---- elements -------------------------------------------------------
    def element(self, d: Definition) -> ir.Element:
        ident = self.idents[canonical(d.name)]
        common: dict[str, Any] = {"unit": d.unit or None, "doc": d.doc or None}
        if d.kind == "lookup":
            points = read_points(_RANGE.sub("", d.body.strip(), count=1))
            if points is None or "_" in d.body:  # 1_000 is no number of Vensim
                name = shown_text(d.name)
                raise ParseError(msg("vensim_lookup", line=d.line, name=name), d.line)
            return ir.Element(ident, "lookup", points=points, **common)
        text = self.text(d)
        integ = self.integ(text, ident, d)
        self.arrays.left = set()
        self.arrays.budget.variable()
        if integ:
            rate, initial = (self.arrays.written(tree, {}, d.line, d.name) for tree in integ)
            return ir.Element(ident, "stock", equation=initial, rate=rate, **common)
        if is_vensim_number(text):
            return ir.Element(ident, "const", value=number_value(text), **common)
        equation = self.arrays.written(self.expression(text, ident, d), {}, d.line, d.name)
        return ir.Element(ident, "aux", equation=equation, **common)

    def text(self, d: Definition) -> str:
        """The right side of ``d`` with the model's names as identifiers and its
        subscripts as codes (:meth:`Arrays.encode`)."""
        body = self.without_ranges(d.body)  # WITH LOOKUP(x, ([range], points))
        out = self.arrays.encode(body, lambda text: self.rename(text, d.line), d.line)
        self.check_vensim(out, d)
        return out

    def check_vensim(self, text: str, d: Definition) -> None:
        """Refuse text that means something to the parser of moniac's equations and
        nothing in Vensim: it reads a ``#`` as the start of a comment, and the operators,
        words and numbers of Python. ``text`` has the names of the file as identifiers."""
        for m in _FOREIGN.finditer(text):
            if m.lastgroup is None:
                continue  # a name in quotes
            found, name = m.group(), shown_text(_plain(d.name))
            if found == "#":
                error = msg("vensim_hash", line=d.line, name=name)
            elif m.lastgroup == "comma":
                error = msg("vensim_comma", line=d.line, name=name)
            else:
                instead = _INSTEAD.get(found) or found.replace("_", "")
                error = msg(
                    "vensim_not_vensim",
                    line=d.line,
                    name=name,
                    text=shown_text(found),
                    instead=shown_text(instead),
                )
            raise ParseError(error, d.line)

    @staticmethod
    def without_ranges(body: str) -> str:
        return _RANGE.sub("", body)

    def integ(
        self, text: str, ident: str, d: Definition, caller: Macro | None = None
    ) -> tuple[ir.Expr, ir.Expr] | None:
        """The rate and the initial value of ``INTEG(rate, initial)``, else None."""
        integ = re.match(r"^INTEG\s*\((.*)\)\s*$", text, re.IGNORECASE)
        if not integ:
            return None
        parts = split_top_level(integ.group(1))
        if len(parts) != 2:
            raise ParseError(msg("vensim_integ", line=d.line, name=shown_text(d.name)), d.line)
        rate = self.expression(parts[0], ident, d, caller)
        initial = self.expression(parts[1], ident, d, caller)
        if self.macros.calls_macro(initial, caller):  # not allowed there (LANG-MACRO-2)
            raise Skip("macro_initial")
        return rate, initial

    def array(self, ident: str, defs: list[Definition]) -> list[ir.Element]:
        """The element of a variable with subscripts, from all its definitions; a stock
        defined part by part comes with a flow for its rates."""
        a, first = self.arrays, defs[0]
        where, name = f"line {first.line}", _plain(first.name)
        if a.family[ident] is None:
            return []
        a.budget.variable()
        dims = a.dims(ident)
        common: dict[str, Any] = {
            "unit": next((d.unit for d in defs if d.unit), None),
            "doc": next((d.doc for d in defs if d.doc), None),
            "dims": dims,
        }
        numbers = [read_numbers(d.body) for d in defs]
        ranges = tuple(a.ranges[k].key for k in a.family[ident] or ())
        if len(defs) == 1 and numbers[0] is not None and len(numbers[0]) == 1:
            if defs[0].subs == ranges and not defs[0].excepts:  # one number for every element
                return [ir.Element(ident, "const", value=numbers[0][0], **common)]
        if all(n is not None for n in numbers) and not any(d.excepts for d in defs):
            listed = [(d.subs or (), n or (), d.line) for d, n in zip(defs, numbers)]
            values = a.values(ident, listed, name)
            if values is None:
                self.report.skipped("subscript_cover", where, name)
                return []
            return [ir.Element(ident, "const", values=values, **common)]
        cases: list[ir.Case] = []
        rates: list[ir.Case] = []
        stock: bool | None = None  # what the parts with an equation are; none was read
        for d, listed_numbers in zip(defs, numbers):
            subs = d.subs or ()
            if listed_numbers is not None:  # numbers beside equations: one for each part
                every = {s: s for s in subs if s in a.ranges}
                parts = a.parts(ident, subs, d.excepts, every, d.line, name)
                a.budget.write((PART_COST + 1) * len(parts), f"line {d.line}")
                if len(listed_numbers) not in (1, len(parts)):
                    raise ParseError(
                        msg(
                            "vensim_values",
                            line=d.line,
                            name=name,
                            expected=len(parts),
                            got=len(listed_numbers),
                        ),
                        d.line,
                    )
                for n, (case, _) in enumerate(parts):
                    value = listed_numbers[n if len(listed_numbers) > 1 else 0]
                    cases.append(ir.Case(case, ir.Number(value)))
                    rates.append(ir.Case(case, ir.Number(0.0)))  # beside a stock, it stays
                continue
            text = self.text(d)
            integ = self.integ(text, ident, d)
            if stock is not None and (integ is not None) != stock:
                raise ParseError(msg("vensim_integ", line=d.line, name=shown_text(name)), d.line)
            stock = integ is not None
            trees = integ[::-1] if integ else (self.expression(text, ident, d),)
            bound: dict[str, str] = {}
            for tree in trees:
                bound.update(a.needs(tree, subs, d.line, name))
            parts = a.parts(ident, subs, d.excepts, bound, d.line, name)
            size = sum(map(self.weigh, trees))
            if len(parts) > 1 or parts and parts[0][1]:  # written for single elements
                a.budget.write(len(parts) * (size + PART_COST), f"line {d.line}")
            if len(parts) > 1:
                names = sum(name_size(tree) for tree in trees)
                a.budget.write_text(len(parts) * names, f"line {d.line}")
            for case, binding in parts:
                a.left = {s for s in case if s in a.by_ident}
                cases.append(ir.Case(case, a.written(trees[0], binding, d.line, name)))
                if integ:
                    rates.append(ir.Case(case, a.written(trees[1], binding, d.line, name)))
        if not a.covered(ident, [c.subs for c in cases]):
            self.report.skipped("subscript_cover", where, name)
            return []
        whole = len(cases) == 1 and cases[0].subs == dims
        if not stock:
            if whole:
                return [ir.Element(ident, "aux", equation=cases[0].equation, **common)]
            return [ir.Element(ident, "aux", cases=tuple(cases), **common)]
        if whole:
            return [
                ir.Element(
                    ident, "stock", equation=cases[0].equation, rate=rates[0].equation, **common
                )
            ]
        flow = identifier(f"{ident}_net_flow", self.used)
        self.report.changed("stock_parts", where, name, flow=flow)
        return [
            ir.Element(ident, "stock", cases=tuple(cases), **common),
            ir.Element(flow, "flow", cases=tuple(rates), target=ident, dims=dims),
        ]

    def expression(
        self, text: str, ident: str, d: Definition, caller: Macro | None = None
    ) -> ir.Expr:
        """The tree of an equation of the model, or of the macro ``caller``."""
        # a call names a table in place of a function; nothing that a macro calls has the
        # name of a function (Macros.body), so it has no such table
        tables: Container[str] = self.arrays.tables if caller is None else ()
        name = shown_text(_plain(d.name))
        try:
            tree = parse_ir(text, ident)
        except MoniacError as exc:  # an equation that is no equation: with its line
            if (func := text_argument(text)) is not None:
                error = msg("vensim_text_argument", name=name, func=shown_text(func))
            else:  # show the subscripts as the file has them
                error = self.arrays.shown(str(exc))
            if isinstance(exc, ParseError):
                exc.args = (error, *exc.args[1:])
                raise
            if caller is not None:
                raise  # Macros.element names the macro as well
            raise ParseError(msg("line_error", line=d.line, error=error), d.line) from None
        check_depth(tree, f"line {d.line}", name)
        if any(isinstance(node, ir.Compare) and len(node.ops) > 1 for node in ir.walk(tree)):
            # Vensim's documentation gives the comparisons one level and does not say
            # how a row of them is grouped: no silent choice
            raise ParseError(msg("vensim_comparison_row", line=d.line, name=name), d.line)

        def game(node: ir.Expr) -> ir.Expr:
            if isinstance(node, ir.Call) and node.func.upper() == "GAME" and len(node.args) == 1:
                self.report.changed("game", f"line {d.line}", d.name)
                return node.args[0]
            if isinstance(node, ir.Call) and caller is None:
                node = self.macros.call(node, d.line)
            if isinstance(node, ir.Call) and node.func not in tables:
                return vensim_call(node)  # Vensim's meaning of the name, or a Skip
            return node

        # a function that moniac writes with an argument twice is counted, and the
        # depth is that of what was rewritten
        rewritten = ir.transform(tree, game)
        check_depth(rewritten, f"line {d.line}", name, self.arrays.budget)
        return rewritten

    def weigh(self, tree: ir.Expr) -> int:
        """What ``tree`` costs each time that it is written (:func:`~arrays.weight`)."""
        return weight(tree, self.order, self.macros.cost)

    def order(self, arg: ir.Expr) -> float:
        """The order of a ``DELAY N``: a number, or a constant of the model."""
        if isinstance(arg, ir.Name):
            if self.orders is None:
                self.orders = {
                    self.idents[canonical(d.name)]: number_value(d.body)
                    for d in self.defs
                    if d.kind == "eq" and is_vensim_number(d.body)
                }
            return self.orders.get(arg.id, 1.0)
        return ir.literal_number(arg) or 1.0

    def read(self) -> ir.Model:
        self.arrays.finish()
        self.macros.finish()
        self.names()
        self.macros.read()
        settings = self.settings()
        for key, defs in self.groups.items():
            if defs[0].subs is not None:
                lhs = [(d.subs or (), d.line) for d in defs]
                self.arrays.set_family(self.idents[key], _plain(defs[0].name), lhs)
        elements: dict[str, ir.Element] = {}
        lines: dict[str, int] = {}  # of every element, for the check of the macros
        for key, defs in self.groups.items():
            ident, first = self.idents[key], defs[0]
            try:
                new = [self.element(first)] if first.subs is None else self.array(ident, defs)
            except Skip as skip:
                self.report.skipped(
                    skip.what, f"line {first.line}", _plain(first.name), **skip.params
                )
                continue
            path = next((d for d in map(dotted, new) if d), None)
            if path is not None:  # a dot is the path of a member of a module, never a name
                where = f"line {first.line}"
                self.report.skipped("dotted_name", where, _plain(first.name), text=path)
                continue
            elements.update({e.name: e for e in new})
            lines.update({e.name: first.line for e in new})
            if ident != first.name.strip():
                self.report.changed("name", f"line {first.line}", _plain(first.name), ident=ident)
        for r in self.arrays.ranges.values():
            if r.used and r.ident != r.name.strip():
                self.report.changed("name", f"line {r.line}", r.name, ident=r.ident)
        elements.update({e.name: e for e in self.macros.tables()})
        model = ir.Model(
            "vensim_model",
            settings,
            tuple(recover_flows(elements).values()),
            dims=self.arrays.dimensions(),
            macros=tuple(self.macros.models()),
        )
        self.macros.check(model, lines)
        return model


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
    Data equations are errors in either case.

    A macro of the file (``:MACRO:``) becomes a macro of the model, with one macro more for
    each output after the colon in its header (:mod:`moniac.io.vensim_macros`).

    Subscript ranges become dimensions of the model, and a variable with subscripts one
    variable with ``dims``. A use of subscripts that the model cannot hold (a variable
    defined for a part of a range only, a mapping that lists its elements, a lookup with
    subscripts) is a skipped part of the report. A dimension may have at most
    :data:`moniac.io.arrays.MAX_ELEMENTS` elements.
    """
    text, source = _source(path_or_text, text)
    report = ImportReport("vensim", strict=strict)
    with not_too_deep(ParseError):
        model_ir = Reader(text, report).read()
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
