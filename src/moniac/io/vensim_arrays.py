"""Subscripts of Vensim models: ranges, subscripted equations and their parts.

A subscript range (``region: seoul, busan``, ``(a1-a5)``) becomes a dimension of the
model when a variable has it, and a subscripted variable becomes one element with
``dims``. An equation whose subscripts name the dimensions of the variables they stand
on is kept as one equation, because moniac matches values by the name of their
dimensions as Vensim does. Every other use is written out over the elements, which
needs no more than the IR has (:mod:`moniac.ir`):

- an equation for a single element, or for a subrange, becomes parts (``cases``);
- a subscript that is a subrange of the dimension it stands on, or a range that is
  mapped onto one (``b1, b2 -> DimC``, ``DimB <-> DimA``), becomes the element it means
  in each part;
- ``SUM``, ``PROD``, ``VMIN`` and ``VMAX`` over a subrange (``x[sub!]``) become the sum,
  product, ``MIN`` or ``MAX`` of the elements;
- ``:EXCEPT:`` leaves the excepted elements out of the parts.

What cannot be written this way is an entry of the import report and the variable is
left out: a variable that is not defined for every element of a range of the file, a
mapping with elements given one by one, a lookup with subscripts, the name of a range
used as a number, and an element picked by a name that two dimensions of the variable
share.

A file is untrusted input: the names of elements pass the rule of the language or are an
error (:func:`moniac.io.arrays.element_label`), and the number of elements and of parts
is counted before a list is built (:data:`moniac.io.arrays.MAX_ELEMENTS`,
:data:`moniac.io.arrays.MAX_PARTS`).
"""

from __future__ import annotations

import itertools
import math
import re
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field, replace

from .. import ir
from ..core.dims import MARKED, MAX_DIMS, REDUCERS, shown_count, shown_text
from ..core.expr import is_number, number_value, reserved_kind
from ..core.functions import ALONG
from ..dsl.parser import split_top_level
from ..errors import ParseError
from ..i18n import msg
from ..ir.nodes import is_label, label_text
from .arrays import (
    MAX_CELLS,
    MAX_ELEMENTS,
    MAX_LISTED,
    MAX_RANGE_DEPTH,
    MAX_RANGE_DIGITS,
    PART_COST,
    Budget,
    check_count,
    check_depth,
    element_label,
    name_size,
    numbered,
)
from .naming import canonical
from .report import ImportReport

# possessive, as in vensim.py: no memory for each character of a long name
_QUOTED = r'"[^"\\]*+(?:\\.[^"\\]*+)*+"'
# A name in quotes, or the subscripts of a variable: text in quotes or anything but a
# bracket, up to the closing bracket
_GROUP = re.compile(rf'{_QUOTED}|\s*\[((?:{_QUOTED}|[^\[\]"]++)*+)\]')
_ITEM = re.compile(rf'(?:{_QUOTED}|[^,"]++)++')
_OPERATOR = re.compile(r":\s*[A-Za-z ]+\s*:")  # :EXCEPT:, :AND:, :NA: and the like
_EXCEPT = re.compile(r":\s*EXCEPT\s*:", re.IGNORECASE)
_SEPARATOR = re.compile(r"[,;]")
_CODE = "s_"


#: No range is written out.
NOTHING: dict[str, str] = {}


class Skip(Exception):
    """A use of subscripts that cannot be written with the IR; ``what`` is the code of
    the report entry and ``params`` fill its message."""

    def __init__(self, what: str, **params: str):
        super().__init__(what)
        self.what = what
        self.params = params


@dataclass
class Range:
    """One subscript range of the file."""

    name: str  # as written
    key: str
    line: int
    items: list[str] = field(default_factory=list)
    maps: set[str] = field(default_factory=set)  # the ranges it is mapped onto
    source: str | None = None  # the range it copies (``A <-> B``)
    ident: str = ""
    elements: tuple[str, ...] | None = None
    used: bool = False  # a variable has it as a dimension
    depth: int = 1  # 1, or one more than the deepest range among its items


def plain(name: str) -> str:
    """A name without the double quotes around it, with one blank between its words."""
    text = name.strip()
    if len(text) > 1 and text[0] == text[-1] == '"':
        text = text[1:-1]
    return " ".join(text.replace("\\n", " ").split())


def range_head(body: str) -> tuple[str, str, bool] | None:
    """``(name, rest, copy)`` when ``body`` defines a subscript range, else None.

    ``name: a, b -> other`` gives the rest after the colon, and ``A <-> B`` the other
    range with ``copy`` set.
    """
    quoted = re.match(_QUOTED, body)
    head = quoted.end() if quoted else 0
    if "<->" in body and "=" not in body.replace("<->", ""):
        left, right = body.split("<->", 1)
        return left.strip(), right.strip(), True
    first = re.search(r"[:=(\[]", body[head:])
    if first is None or first.group() != ":":
        return None
    at = head + first.start()
    if body[at : at + 2] == ":=" or _OPERATOR.match(body, at):
        return None
    return body[:at].strip(), body[at + 1 :].strip(), False


def check_names(raw: str, line: int) -> None:
    """Refuse a name of a subscript range that cannot name an element as it is written.

    The reader folds blanks and line breaks of an equation into one blank, as Vensim does.
    For the names of elements that would put a name into the model that nobody wrote, so
    each name is checked before: a name with a line break, a tab, two blanks or another
    character that an element may not have (LANG-DIM-1) is an error that shows it. A
    backslash at the end of a line is Vensim's way to go on in the next line, and stays
    one blank.
    """
    raw = re.sub(r"\\[ \t\r]*\n\s*", " ", raw)
    for piece in re.split(r"<->|->|[,:()]", raw):
        text = piece.strip()
        if len(text) >= 2 and text[0] == text[-1] == '"':
            text = text[1:-1]
        if text and not is_label(label_text(text)):
            where = f"line {line}"
            raise ParseError(msg("import_bad_element", where=where, text=shown_text(text)), line)


def split_name(
    text: str, line: int
) -> tuple[str, tuple[str, ...] | None, tuple[tuple[str, ...], ...]]:
    """The name, the subscripts and the excepted subscripts of the left side of an
    equation: ``x[a, b] :EXCEPT: [a1, b1], [a2, b2]``."""
    quoted = re.match(_QUOTED, text)
    start = text.find("[", quoted.end() if quoted else 0)
    if start < 0:
        return text.strip(), None, ()
    name, rest = text[:start].strip(), text[start:]
    parts = _EXCEPT.split(rest)
    groups = [re.findall(r"\[([^\[\]]*)\]", p) for p in parts]
    leftover = re.sub(r"\[[^\[\]]*\]|[\s,]", "", "".join(parts))
    if len(parts) > 2 or len(groups[0]) != 1 or leftover or (len(parts) == 2 and not groups[1]):
        raise ParseError(msg("vensim_equation", line=line, text=text[:80]), line)

    def keys(group: str) -> tuple[str, ...]:
        return tuple(canonical(item) for item in group.split(","))

    return name, keys(groups[0][0]), tuple(keys(g) for g in (groups[1] if len(parts) == 2 else []))


def is_vensim_number(text: str) -> bool:
    """Whether ``text`` is one number as Vensim writes it: as moniac does, without an
    underscore between the digits."""
    return "_" not in text and is_number(text)


def read_numbers(text: str) -> tuple[float, ...] | None:
    """The numbers of a list ``1, 2; 3, 4;``, or None when ``text`` is not such a list."""
    cells = [c.strip() for c in _SEPARATOR.split(text)]
    cells = [c for c in cells if c]
    if not cells or not all(is_vensim_number(c) for c in cells):
        return None
    return tuple(number_value(c) for c in cells)


def _children(node: ir.Expr, fn: Callable[[ir.Expr], ir.Expr]) -> ir.Expr:
    """``node`` with ``fn`` applied to each of its children."""
    if isinstance(node, ir.Call):
        return ir.Call(node.func, tuple(fn(a) for a in node.args), node.site)
    if isinstance(node, ir.Unary):
        return ir.Unary(node.op, fn(node.operand))
    if isinstance(node, ir.Binary):
        return ir.Binary(node.op, fn(node.left), fn(node.right))
    if isinstance(node, ir.Compare):
        return ir.Compare(node.ops, tuple(fn(o) for o in node.operands))
    if isinstance(node, ir.Conditional):
        return ir.Conditional(fn(node.test), fn(node.then), fn(node.orelse))
    return node


def _is_reducer(node: ir.Expr) -> bool:
    return isinstance(node, ir.Call) and node.func.upper() in REDUCERS and len(node.args) == 1


def _removes(node: ir.Expr) -> bool:
    """Whether a mark inside ``node`` belongs to it and to nothing around it."""
    return isinstance(node, ir.Call) and node.func.upper() in MARKED


def _own_subscripts(node: ir.Expr) -> Iterator[ir.Subscript]:
    """The subscripted variables of ``node`` that are not inside a function over
    dimensions of their own."""
    if isinstance(node, ir.Subscript):
        yield node
    elif not _removes(node):
        for child in node.children():
            yield from _own_subscripts(child)


# A sum or a product written out has at most this many terms in a row; more of them
# become a tree of such rows, whose depth does not grow with the number of terms
_ROW = 16


def _combine(func: str, terms: list[ir.Expr]) -> ir.Expr:
    if len(terms) == 1:
        return terms[0]
    name = func.upper()
    if name in ("VMIN", "VMAX"):
        return ir.Call(name[1:], tuple(terms))
    op = "+" if name == "SUM" else "*"
    while len(terms) > 1:
        rows = []
        for start in range(0, len(terms), _ROW):
            out = terms[start]
            for term in terms[start + 1 : start + _ROW]:
                out = ir.Binary(op, out, term)
            rows.append(out)
        terms = rows
    return terms[0]


# a decimal digit of a script other than the digits 0 to 9
_OTHER_DIGIT = re.compile(r"(?![0-9])\d")


def numbered_range(item: str) -> tuple[str, str, str, str] | None:
    """The parts of a numbered range ``(a1-a5)``: the name and the digits of its first
    and of its last element; None when ``item`` is no such range.

    Both names are the same name, so they hold as many hyphens: the hyphen between the
    two elements is the middle one of the text before the last number. The text is read
    once, whatever it holds.
    """
    text = item.strip()
    if len(text) < 2 or text[0] != "(" or text[-1] != ")":
        return None
    text = text[1:-1].strip()
    head = text.rstrip("0123456789")
    last = text[len(head) :]
    hyphens = [i for i, c in enumerate(head) if c == "-"]
    if not last or not last.isascii() or len(hyphens) % 2 == 0:
        return None
    middle = hyphens[len(hyphens) // 2]
    left, name_last = head[:middle].rstrip(), head[middle + 1 :].strip()
    name_first = left.rstrip("0123456789")
    first = left[len(name_first) :]
    if not first or not first.isascii():
        return None
    return name_first.strip(), first, name_last, last


class Arrays:
    """The subscript ranges of one file and the subscripted variables written with them."""

    def __init__(self, report: ImportReport):
        self.report = report
        self.ranges: dict[str, Range] = {}
        self.copies: list[tuple[str, str, int]] = []
        self.labels: dict[str, str] = {}  # canonical name of an element -> its name
        self.family: dict[str, tuple[str, ...] | None] = {}  # identifier -> its ranges
        self.table: list[tuple[str, str]] = []  # the subscripts met in equations
        self.by_ident: dict[str, Range] = {}
        self.variables: set[str] = set()  # the identifiers of the model's variables
        self.tables: set[str] = set()  # those of its tables, which a call may name
        self.places: dict[str, dict[str, int]] = {}  # range -> element -> its number
        self.numbers: dict[str, int] = {}  # element -> its number as a value
        self.sets: dict[str, frozenset[str]] = {}  # range -> its elements
        self.holders: dict[str, list[Range]] | None = None  # element -> ranges, largest first
        self.equal: dict[frozenset[str], list[str]] | None = None  # elements -> their ranges
        self.reserved: set[str] = set()  # the reserved names reported as elements
        self.budget = Budget()
        # what an equation costs each time it is written (the reader knows the macros)
        self.weigh: Callable[[ir.Expr], int] = lambda tree: sum(1 for _ in ir.walk(tree))
        #: The dimensions that the part being written has as a whole (set by the reader).
        self.left: set[str] = set()

    # ---- ranges ---------------------------------------------------------
    def define(self, name: str, rest: str, copy: bool, line: int) -> None:
        """Record the range that one definition of the file gives."""
        key = canonical(name)
        if copy:
            self.copies.append((name, rest, line))
            return
        if key in self.ranges:
            raise ParseError(msg("vensim_duplicate", line=line, name=name), line)
        items, _, mapping = rest.partition("->")
        new = Range(name, key, line, [i for i in split_top_level(items) if i])
        for target in split_top_level(mapping) if mapping.strip() else []:
            if "(" in target or ":" in target:
                self.report.skipped("mapping", f"line {line}", plain(name), text=target[:60])
            else:
                new.maps.add(canonical(target))
        if not new.items:
            raise ParseError(msg("vensim_equation", line=line, text=f"{name}: {rest}"[:80]), line)
        self.ranges[key] = new

    def finish(self) -> None:
        """Give every range its elements, after the whole file was read."""
        for left, right, line in self.copies:
            a, b = canonical(left), canonical(right)
            if b not in self.ranges or a in self.ranges:
                a, b, left = b, a, right
            if b not in self.ranges or a in self.ranges:
                raise ParseError(
                    msg("vensim_equation", line=line, text=f"{left} <-> {right}"), line
                )
            self.ranges[a] = Range(left, a, line, maps={b}, source=b)
            self.ranges[b].maps.add(a)
        for key in self.ranges:
            self.elements(key, ())

    def elements(self, key: str, stack: tuple[str, ...]) -> tuple[str, ...]:
        r = self.ranges[key]
        if r.elements is not None:
            return r.elements
        where = f"line {r.line}"
        too_deep = ParseError(
            msg("vensim_range_depth", line=r.line, name=r.name[:80], limit=MAX_RANGE_DEPTH),
            r.line,
        )
        if key in stack or len(stack) >= MAX_RANGE_DEPTH:  # inside itself, or too deep
            raise too_deep
        out: list[str] = []
        for item in [self.ranges[r.source].name] if r.source else r.items:
            m = numbered_range(item)
            if m is not None:
                name, first, name_last, last = m
                if canonical(name) != canonical(name_last):
                    raise ParseError(msg("vensim_equation", line=r.line, text=item[:80]), r.line)
                if max(len(first), len(last)) > MAX_RANGE_DIGITS:
                    raise ParseError(
                        msg(
                            "vensim_range_digits",
                            line=r.line,
                            text=item.strip()[:40],
                            limit=MAX_RANGE_DIGITS,
                            most=MAX_ELEMENTS,
                        ),
                        r.line,
                    )
                # Vensim keeps the zeros in front of a number: (a01-a03) is a01, a02, a03
                width = len(first) if len(first) == len(last) and first[0] == "0" else 0
                self.budget.dimension(len(out) + max(int(last) - int(first) + 1, 0), where)
                new = numbered(name, int(first), int(last), where, width)
                new = [self.label(n, where) for n in new]
            elif canonical(item) in self.ranges:
                self.budget.pending += len(out)  # counted while the inner range is read
                new = list(self.elements(canonical(item), (*stack, key)))
                self.budget.pending -= len(out)
                # the depth is that of the ranges, in whatever order the file has them
                r.depth = max(r.depth, self.ranges[canonical(item)].depth + 1)
                if r.depth > MAX_RANGE_DEPTH:
                    raise too_deep
            else:
                text = item.strip()
                if text[:1] == "(" and text[-1:] == ")" and _OTHER_DIGIT.search(text):
                    # (a١-a٣) is no range of numbers and no name of an element
                    raise ParseError(
                        msg("vensim_range_number", line=r.line, text=shown_text(text)), r.line
                    )
                new = [self.label(item, where)]
            self.budget.dimension(len(out) + len(new), where)
            out += new
        self.budget.add_dimension(len(out), where)
        if len(set(out)) != len(out):
            seen: set[str] = set()
            twice = next(x for x in out if x in seen or seen.add(x))
            raise ParseError(
                msg("vensim_element_twice", line=r.line, name=r.name, text=twice), r.line
            )
        r.elements = tuple(out)
        return r.elements

    def label(self, text: str, where: str) -> str:
        label = element_label(plain(text), where)
        return self.labels.setdefault(canonical(label), label)

    def members(self, key: str, line: int) -> tuple[str, ...]:
        """The elements that a subscript on the left side stands for."""
        if key in self.ranges:
            return self.ranges[key].elements or ()
        if key not in self.labels:
            raise ParseError(msg("vensim_subscript_unknown", line=line, text=key), line)
        return (self.labels[key],)

    def dimensions(self) -> tuple[ir.Dimension, ...]:
        """The ranges that a variable has as a dimension, in the order of the file."""
        return tuple(
            ir.Dimension(r.ident, r.elements or ()) for r in self.ranges.values() if r.used
        )

    # ---- the dimensions of a variable ------------------------------------
    def set_family(self, ident: str, name: str, lhs: Sequence[tuple[tuple[str, ...], int]]) -> None:
        """Find the ranges that the variable ``ident`` has as dimensions from the
        subscripts of its definitions, each given with its line."""
        first, line = lhs[0]
        if any(len(subs) != len(first) for subs, _ in lhs):
            raise ParseError(msg("vensim_subscript_count", line=lhs[-1][1], name=name), lhs[-1][1])
        if len(first) > MAX_DIMS:  # asked before a range is looked for (SEM-DIM-9)
            raise ParseError(
                msg(
                    "import_too_many_dims",
                    where=f"line {line}",
                    name=name,
                    count=len(first),
                    limit=MAX_DIMS,
                ),
                line,
            )
        family: list[str] = []
        for i in range(len(first)):
            keys = [subs[i] for subs, _ in lhs]
            if len(set(keys)) == 1 and keys[0] in self.ranges:
                family.append(keys[0])
                continue
            covered: set[str] = set()
            for key, (_, at) in zip(keys, lhs):
                covered.update(self.members(key, at))
            same = self.with_elements(frozenset(covered))
            named = [k for k in same if k in keys]
            if not same:
                self.family[ident] = None
                self.report.skipped("subscript_cover", f"line {line}", name)
                return
            family.append((named or same)[0])
        if len(set(family)) != len(family):  # a variable has each dimension once
            self.family[ident] = None
            twice = next(k for i, k in enumerate(family) if k in family[:i])
            self.report.skipped(
                "subscript_twice", f"line {line}", name, text=self.ranges[twice].name
            )
            return
        for key in family:
            self.ranges[key].used = True
        cells = math.prod(len(self.ranges[k].elements or ()) for k in family)
        if cells > MAX_CELLS:
            raise ParseError(
                msg(
                    "import_too_many_cells",
                    where=f"line {line}",
                    name=name,
                    count=shown_count(cells),
                    limit=MAX_CELLS,
                ),
                line,
            )
        self.family[ident] = tuple(family)

    def shown(self, text: str) -> str:
        """``text`` of an error with the subscripts as the file writes them."""
        # the text of a subscript has its mark; the parser of equations writes it as ! after
        # the code, or as * in front of it
        return re.sub(
            rf"(?:(?<=\[)\*|(?<=, )\*)?\b{_CODE}([0-9]+)\b!?",
            lambda m: (
                shown_text(self.table[int(m.group(1))][1])
                if len(m.group(1)) < 10 and int(m.group(1)) < len(self.table)
                else m.group()
            ),
            text,
        )

    def dims(self, ident: str) -> tuple[str, ...]:
        return tuple(self.ranges[k].ident for k in self.family[ident] or ())

    # ---- equations ------------------------------------------------------
    def encode(self, text: str, rename: Callable[[str], str], line: int) -> str:
        """``text`` with its names written as identifiers and every subscript written as
        a code that :meth:`write` reads back; nothing of a subscript reaches the parser
        of equations as it stands in the file."""
        out: list[str] = []
        pos = 0
        for m in _GROUP.finditer(text):
            if m.group(1) is None:
                continue  # a quoted name: part of the text around it
            out.append(rename(text[pos : m.start()]))
            codes = []
            count = m.group(1).count(",") + 1
            if count > MAX_DIMS:  # before anything is built for each subscript
                name = text[pos : m.start()].split()[-1:] or [""]
                raise ParseError(
                    msg(
                        "import_too_many_dims",
                        where=f"line {line}",
                        name=shown_text(name[0]),
                        count=count,
                        limit=MAX_DIMS,
                    ),
                    line,
                )
            items = _ITEM.findall(m.group(1))
            if m.group(1).count(",") + 1 != len(items):  # nothing between two commas
                raise ParseError(msg("vensim_equation", line=line, text=text[:80]), line)
            for item in items:
                item = item.strip()
                marked = item.endswith("!")
                key = canonical(item[:-1] if marked else item)
                if not key:
                    raise ParseError(msg("vensim_equation", line=line, text=text[:80]), line)
                codes.append(f"{_CODE}{len(self.table)}" + ("!" if marked else ""))
                self.table.append((key, plain(item)))
            out.append("[" + ", ".join(codes) + "]")
            pos = m.end()
        out.append(rename(text[pos:]))
        return "".join(out)

    def _items(self, node: ir.Subscript, line: int, name: str):
        """For each subscript of ``node``: its key, its text, whether it is marked, and
        the range of the variable at its place."""
        var = node.value.id
        family = self.family.get(var, ())
        if family is None:
            raise Skip("subscript_use", text=var)  # the variable itself was left out
        # a subscript is the code that encode() gave it, never text of the file
        codes = [re.fullmatch(rf"{_CODE}([0-9]{{1,9}})", s) for s in node.subs]
        strange = next((s for s, c in zip(node.subs, codes) if c is None), None)
        if strange is None:
            strange = next(
                (s for s, c in zip(node.subs, codes) if c and int(c.group(1)) >= len(self.table)),
                None,
            )
        if strange is not None:
            raise ParseError(msg("vensim_subscript_unknown", line=line, text=strange), line)
        items = [self.table[int(s[len(_CODE) :])] for s in node.subs]
        if not family or len(items) != len(family):
            raise ParseError(msg("vensim_subscript_use", line=line, name=name, var=var), line)
        return [
            (key, text, code in node.reduce, self.ranges[p])
            for (key, text), code, p in zip(items, node.subs, family)
        ]

    def needs(self, tree: ir.Expr, subs: tuple[str, ...], line: int, name: str) -> dict[str, str]:
        """The ranges that ``tree`` has to be written out over: a range of the left side
        stands for itself, and a range mapped onto one of them for that one."""
        bound: dict[str, str] = {}
        counted: set[int] = set()  # the arguments of ELMCOUNT name a range, not a number
        for node in ir.walk(tree):
            if isinstance(node, ir.Call) and node.func.upper() == "ELMCOUNT":
                counted.update(id(arg) for arg in node.args)
            if _removes(node):
                bound.update((key, key) for key in self._both(node, line, name) if key in subs)
            if isinstance(node, ir.Name) and node.id in self.by_ident and id(node) not in counted:
                key = self.by_ident[node.id].key  # a range as a number: the place of the element
                if key in subs:
                    bound[key] = key
            if not isinstance(node, ir.Subscript):
                continue
            for key, _, marked, own in self._items(node, line, name):
                if key not in self.ranges or marked:
                    continue
                if key in subs:
                    if key != own.key:
                        bound[key] = key
                    continue
                onto = [s for s in subs if s in self.ranges[key].maps]
                if onto and len(self.ranges[onto[0]].elements or ()) == len(
                    self.ranges[key].elements or ()
                ):
                    bound[key] = onto[0]
        return bound

    def _both(self, call: ir.Expr, line: int, name: str) -> set[str]:
        """The ranges that stand in ``call`` with its mark and without one, as ``r`` in
        ``SUM(v[r!] * w[r])``: the function removes the first ``r``, and the second is
        that of the left side. moniac has one name for both, so the second one has to be
        an element."""
        own = [sub for child in call.children() for sub in _own_subscripts(child)]
        marked = {k for sub in own for k, _, mark, _ in self._items(sub, line, name) if mark}
        if not marked:
            return set()
        inside = (node for node in ir.walk(call) if isinstance(node, ir.Subscript))
        return {
            k
            for sub in inside
            for k, _, mark, _ in self._items(sub, line, name)
            if not mark and k in marked
        }

    def set_of(self, r: Range) -> frozenset[str]:
        """The elements of ``r`` as a set, made once."""
        if r.key not in self.sets:
            self.sets[r.key] = frozenset(r.elements or ())
        return self.sets[r.key]

    def with_elements(self, labels: frozenset[str]) -> list[str]:
        """The ranges that have the elements ``labels`` and no others, in the order of the
        file. The table is made once: a file may ask this for every variable."""
        if self.equal is None:
            self.equal = {}
            for r in self.ranges.values():
                self.equal.setdefault(self.set_of(r), []).append(r.key)
        return self.equal.get(labels, [])

    def holds(self, r: Range, label: str) -> bool:
        """Whether ``label`` is an element of ``r`` (asked once for each part)."""
        return label in self.set_of(r)

    def holding(self, label: str) -> list[Range]:
        """The ranges that hold the element ``label``, the largest first and those of one
        size in the order of the file. The table is made once."""
        if self.holders is None:
            self.holders = {}
            for r in sorted(self.ranges.values(), key=self._size, reverse=True):
                for x in r.elements or ():
                    self.holders.setdefault(x, []).append(r)
        return self.holders.get(label, [])

    @staticmethod
    def _size(r: Range) -> int:
        return len(r.elements or ())

    def place(self, r: Range, label: str) -> int:
        """The number that Vensim gives an element when it or its range is used as a
        value: its place, counted from 1, in the largest range that holds the range (the
        first of them in the file when several are as large)."""
        places = self.places.get(r.key)
        if places is None:
            own = self.set_of(r)
            # the ranges that hold one element of r are the only ones that can hold r:
            # those of the element that the fewest ranges hold, in the same order. A
            # range of the size of r holds r only when it has the same elements.
            around = min((self.holding(x) for x in r.elements or ("",)), key=len)
            first = next(
                (
                    o
                    for o in around
                    if (len(self.set_of(o)) > len(own) and own <= self.set_of(o))
                    or self.set_of(o) == own
                ),
                r,
            )
            places = {x: n for n, x in enumerate(first.elements or (), start=1)}
            self.places[r.key] = places
        return places[label]

    def write(
        self,
        node: ir.Expr,
        binding: dict[str, str],
        line: int,
        name: str,
        over: dict[str, str] = NOTHING,
    ) -> ir.Expr:
        """``node`` with its subscripts written for moniac: ``binding`` gives the element
        that each range written out stands for in this part.

        A subscript with a mark is the dimension that the function around it removes, so
        it never takes an element from ``binding``. ``over`` has the element of each
        subrange that this function is written out over, and belongs to it alone: a
        function inside it starts with none."""
        if isinstance(node, ir.Subscript):
            return self._subscript(node, binding, line, name, over=over)
        if isinstance(node, ir.Name) and node.id in self.by_ident:
            r = self.by_ident[node.id]
            if r.key not in binding:
                raise Skip("subscript_value", text=r.name)
            return ir.Number(float(self.place(r, binding[r.key])))
        if isinstance(node, ir.Name) and node.id not in self.variables:
            key = canonical(node.id)
            if key in self.labels and reserved_kind(node.id.replace(" ", "_")) is not None:
                # Time, FINAL TIME, PI and the like keep their meaning in an equation
                if key not in self.reserved:
                    self.reserved.add(key)
                    self.report.skipped(
                        "element_reserved", f"line {line}", name, text=self.labels[key]
                    )
                return node
            if key in self.labels:  # an element as a value: its number
                if key not in self.numbers:
                    label = self.labels[key]
                    self.numbers[key] = self.place(self.holding(label)[0], label)
                return ir.Number(float(self.numbers[key]))
        if isinstance(node, ir.Call) and node.func.upper() == "ELMCOUNT" and len(node.args) == 1:
            arg = node.args[0]
            if isinstance(arg, ir.Name) and arg.id in self.by_ident:
                r = self.by_ident[arg.id]
                return node if r.used else ir.Number(len(r.elements or ()))
        if isinstance(node, ir.Call) and node.func.upper() in ALONG and node.args:
            if node.func not in self.tables:  # Vensim works along the last subscript
                first, rest = node.args[0], node.args[1:]
                if not isinstance(first, ir.Subscript):
                    raise Skip("vector_along", text=node.func.upper().replace("_", " "))
                along = self._subscript(first, binding, line, name, node.func)
                others = tuple(self.write(arg, binding, line, name, over) for arg in rest)
                return ir.Call(node.func, (along, *others), node.site)
        if _is_reducer(node):
            assert isinstance(node, ir.Call)
            loose: list[str] = []
            for sub in _own_subscripts(node.args[0]):
                for key, _, marked, own in self._items(sub, line, name):
                    if marked and key in self.ranges and key != own.key:
                        loose += [key] if key not in loose else []
            if not loose:
                return ir.Call(node.func, (self.write(node.args[0], binding, line, name),))
            lists = [self.ranges[k].elements or () for k in loose]
            count = math.prod(len(x) for x in lists)
            self.budget.part(count, f"line {line}")
            size = self.weigh(node.args[0])
            self.budget.write(count * (size + PART_COST), f"line {line}")
            self.budget.write_text(count * name_size(node.args[0]), f"line {line}")
            terms = [
                self.write(node.args[0], binding, line, name, dict(zip(loose, combo)))
                for combo in itertools.product(*lists)
            ]
            joined = _combine(node.func, terms)
            marks = any(s.reduce for s in _own_subscripts(joined))
            return ir.Call(node.func, (joined,)) if marks else joined
        if _removes(node):
            over = NOTHING
        return _children(node, lambda child: self.write(child, binding, line, name, over))

    def written(self, node: ir.Expr, binding: dict[str, str], line: int, name: str) -> ir.Expr:
        """:meth:`write`, with the depth of what was written checked: a function over
        a range written out is a sum where a call stood."""
        out = self.write(node, binding, line, name)
        check_depth(out, f"line {line}", name)
        return out

    def _subscript(
        self,
        node: ir.Subscript,
        binding: dict[str, str],
        line: int,
        name: str,
        along: str | None = None,
        over: dict[str, str] = NOTHING,
    ) -> ir.Expr:
        """``node`` for moniac, with ``over`` as in :meth:`write`. ``along`` names a
        function that works along one dimension: Vensim takes the last subscript, which
        is then a whole range of the variable that the left side has too, and gets the
        mark."""
        subs: list[str] = []
        marks: list[str] = []
        picked: list[tuple[str, Range]] = []
        items = self._items(node, line, name)
        if along is not None:
            key, _, _, own = items[-1]
            whole = key == own.key and key not in binding and own.ident in self.left
            if not whole or any(marked for _, _, marked, _ in items):
                raise Skip("vector_along", text=along.upper().replace("_", " "))
            items[-1] = (key, items[-1][1], True, own)
        for key, text, marked, own in items:
            given = over if marked else binding
            if key in given:
                subs.append(given[key])
                picked.append((given[key], own))
            elif key == own.key:
                if not marked and own.ident not in self.left:
                    raise Skip("subscript_use", text=text)  # a range the left side lacks
                subs.append(own.ident)
                marks += [own.ident] if marked else []
            elif key in self.ranges:
                raise Skip("subscript_use", text=text)
            elif key in self.labels and not marked:
                subs.append(self.labels[key])
                picked.append((self.labels[key], own))
            else:
                raise ParseError(msg("vensim_subscript_unknown", line=line, text=text), line)
        for label, own in picked:
            if not self.holds(own, label):
                raise ParseError(
                    msg("vensim_subscript_element", line=line, text=label, name=own.name), line
                )
            if any(r is not own and self.holds(r, label) for _, _, _, r in items):
                raise Skip("subscript_shared", text=label)
        if not picked and not marks:
            return node.value  # every dimension of the variable, by its name
        return ir.Subscript(node.value, tuple(subs), tuple(marks))

    # ---- parts ----------------------------------------------------------
    def parts(
        self,
        ident: str,
        subs: tuple[str, ...],
        excepts: Sequence[tuple[str, ...]],
        needs: dict[str, str],
        line: int,
        name: str = "",
    ) -> list[tuple[tuple[str, ...], dict[str, str]]]:
        """The parts that one definition gives: for each the subscripts of the part and
        the element of every range that is written out (``needs``, from :meth:`needs`)."""
        family = self.family[ident] or ()
        bound = set(needs.values())
        bound |= {s for s, own in zip(subs, family) if s in self.ranges and s != own}
        if excepts:
            bound |= {s for s in subs if s in self.ranges}
        order = [s for s in subs if s in bound]
        lists = [self.ranges[k].elements or () for k in order]
        self.budget.part(math.prod(len(x) for x in lists), f"line {line}")
        # an exception has a subscript for each one of the left side, inside it. Each
        # pair of an exception's subscript and its left subscript is looked at once. A
        # definition without exceptions looks at no element here, and the set of a range
        # is made once: a file may have an equation over a large range on every line.
        groups = list(dict.fromkeys(excepts))
        whole = [
            self.set_of(self.ranges[s]) if s in self.ranges else frozenset(self.members(s, line))
            for s in (subs if groups else ())
        ]
        inside: dict[tuple[int, str], bool] = {}
        for group in groups:
            fits = len(group) == len(subs)
            for i, key in enumerate(group if fits else ()):
                if (i, key) not in inside:
                    inside[i, key] = whole[i].issuperset(self.members(key, line))
                fits = fits and inside[i, key]
            if not fits:
                raise ParseError(
                    msg("vensim_except", line=line, name=name, text=", ".join(group)), line
                )
        # a subscript that stays a whole dimension of the part is in every exception
        named = {*order, *needs}
        live = [i for i, s in enumerate(subs) if s in named or s not in self.ranges]
        # for each place: the subscripts of the exceptions that hold an element
        holders: list[dict[str, set[str]]] = [{} for _ in subs]
        for i, key in inside:
            if i in live:
                for x in self.members(key, line):
                    holders[i].setdefault(x, set()).add(key)
        # the exceptions are looked up by the place that tells most of them apart
        first = max(live, key=lambda i: len(holders[i]), default=None)
        by_key: dict[str, list[tuple[str, ...]]] = {}
        for group in groups if first is not None else ():
            by_key.setdefault(group[first], []).append(group)
        nothing: set[str] = set()

        def left_out(case: tuple[str, ...]) -> bool:
            if first is None:
                return bool(groups)
            return any(
                all(group[i] in holders[i].get(case[i], nothing) for i in live if i != first)
                for key in holders[first].get(case[first], nothing)
                for group in by_key[key]
            )

        at = {
            target: {x: n for n, x in enumerate(self.ranges[target].elements or ())}
            for key, target in needs.items()
            if key != target
        }
        out = []
        for combo in itertools.product(*lists):
            binding = dict(zip(order, combo))
            for key, target in needs.items():  # a mapped range: the element at the same place
                if key != target:
                    place = at[target][binding[target]]
                    binding[key] = (self.ranges[key].elements or ())[place]
            case = tuple(
                binding[s] if s in binding else self.ranges[own].ident if s in self.ranges
                else self.members(s, line)[0]
                for s, own in zip(subs, family)
            )  # fmt: skip
            if excepts and left_out(case):
                continue
            out.append((case, binding))
        return out

    def covered(self, ident: str, cases: Sequence[tuple[str, ...]]) -> bool:
        """Whether ``cases`` hold as many elements as the variable has."""
        sizes = {
            self.ranges[k].ident: len(self.ranges[k].elements or ())
            for k in self.family[ident] or ()
        }
        return sum(math.prod(sizes.get(s, 1) for s in case) for case in cases) == math.prod(
            sizes.values()
        )

    def values(
        self, ident: str, defs: Sequence[tuple[tuple[str, ...], tuple[float, ...], int]], name: str
    ) -> tuple[float, ...] | None:
        """The numbers of a variable whose definitions are all lists of numbers, the last
        dimension fastest; None when an element has no number."""
        family = [self.ranges[k] for k in self.family[ident] or ()]
        shape = [len(r.elements or ()) for r in family]
        check_count(math.prod(shape), MAX_LISTED, f"line {defs[0][2]}", "numbers")
        self.budget.number(math.prod(shape), f"line {defs[0][2]}")
        cells: dict[tuple[int, ...], float] = {}
        at = [{x: i for i, x in enumerate(own.elements or ())} for own in family]
        for subs, numbers, line in defs:
            places = []
            for s, own, place in zip(subs, family, at):
                members = self.members(s, line)
                strange = next((x for x in members if x not in place), None)
                if strange is not None:
                    raise ParseError(
                        msg("vensim_subscript_element", line=line, text=strange, name=own.name),
                        line,
                    )
                places.append([place[x] for x in members])
            count = math.prod(len(p) for p in places)
            if len(numbers) not in (1, count):
                raise ParseError(
                    msg("vensim_values", line=line, name=name, expected=count, got=len(numbers)),
                    line,
                )
            for n, index in enumerate(itertools.product(*places)):
                if index in cells:
                    raise ParseError(msg("vensim_duplicate", line=line, name=name), line)
                cells[index] = numbers[n if len(numbers) > 1 else 0]
        if len(cells) != math.prod(shape):
            return None
        return tuple(cells[index] for index in itertools.product(*(range(n) for n in shape)))


def stock_parts(element: ir.Element, flow: str, cases: tuple[ir.Case, ...]) -> ir.Element:
    """The flow ``flow`` that carries the rates of a stock defined part by part."""
    return replace(element, name=flow, kind="flow", cases=cases, target=element.name, doc=None)
