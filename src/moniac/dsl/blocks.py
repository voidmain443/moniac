"""Modules and macros in SD-Markdown: the lines that open and close a block.

A module is a block of definitions whose names live under the module's name::

    module retailer:                       # a stage of the supply chain
      input demand = customer_demand
      stock inventory = 12
      flow shipments: inventory -> = MIN(demand, inventory)
      output shipments
    end

    module labour from "population" (birth_rate = fertility * 0.5)

Inside the block a name is looked up in the module first, then in the module around it
and at last in the model (LANG-MOD-3); the equation of an ``input`` is read outside the
module. ``module NAME from "ID"`` copies a module that the document defined above, or
adds a model of the library under the name; the arguments replace constants and
auxiliaries of the copy. The text in quotes is a name and never a path: a library model
is one of ``moniac.library.names()`` (LANG-MOD-6).

A macro is a block with parameters, definitions and a ``return`` line (LANG-MACRO-1).

:class:`Reader` collects the lines of a document in order and then adds what they
define to a model.
"""

from __future__ import annotations

import contextvars
import difflib
import math
import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field

from .. import ir
from ..core.dims import Dim, check_values
from ..core.elements import Element, normalize_name
from ..core.expr import element_ir, parse_ir
from ..core.lowering import element_to_ir
from ..core.model import Model
from ..core.modules import (
    copy_module,
    include_model,
    not_inside,
    rename,
    rename_element,
    resolve,
    scopes,
)
from ..errors import DimensionError, EquationError, ModelError, ParseError, shown_text
from ..i18n import msg
from ..ir.nodes import code_name
from .subscripts import Parts

_IDENT = r"[^\W\d]\w*"
MODULE_OPEN_RE = re.compile(rf"^(?:module|모듈)\s+(?P<name>{_IDENT})\s*:$")
MODULE_FROM_RE = re.compile(
    rf"^(?:module|모듈)\s+(?P<name>{_IDENT})\s+from\s+"
    r"(?:\"(?P<id1>[^\"]*)\"|'(?P<id2>[^']*)')\s*(?:\((?P<args>.*)\))?$"
)
MACRO_OPEN_RE = re.compile(rf"^(?:macro|매크로)\s+(?P<name>{_IDENT})\s*\((?P<params>[^()]*)\)\s*:$")
INPUT_RE = re.compile(rf"^(?:input|입력)\s+(?P<rest>{_IDENT}.*)$")
OUTPUT_RE = re.compile(rf"^(?:output|출력)\s+(?P<names>{_IDENT}(?:\s*,\s*{_IDENT})*+)\s*,?$")
RETURN_RE = re.compile(r"^(?:return|반환)\s+(?P<expr>\S.*)$")
END_RE = re.compile(r"^(?:end|끝)$")
_BLOCK_WORD_RE = re.compile(rf"^(?:module|모듈|macro|매크로|input|입력|output|출력)\s+{_IDENT}")

#: The most elements and modules that the ``from`` lines of one document may add
#: together (LANG-MOD-8).
MAX_COPIED = 100_000
#: The most characters that the text of what the ``from`` lines add may have together:
#: the paths, the units, descriptions and labels, and the names, subscripts and numbers
#: of the equations (LANG-MOD-8).
MAX_COPIED_CHARS = 5_000_000
#: The most nodes that the equations of what the ``from`` lines add may have together,
#: the points of lookups and the values of arrays counted (LANG-MOD-8).
MAX_COPIED_NODES = 300_000

# the library models that are being read as modules, to find two that include each other
_including: contextvars.ContextVar[tuple[str, ...]] = contextvars.ContextVar(
    "moniac_including", default=()
)


def _name(raw: str, line: int) -> str:
    try:
        name = normalize_name(raw)
    except ModelError as exc:
        raise ParseError(f"line {line}: {exc}", line=line) from None
    if "__" in name:  # two underscores join the parts of a path in the model's code
        raise ParseError(f"line {line}: {msg('module_bad_name', name=raw)}", line=line)
    return name


def split_arguments(text: str, line: int) -> dict[str, str]:
    """``{"birth_rate": "fertility * 0.5"}`` for the arguments of ``module ... from``:
    ``name = expression``, separated by commas outside brackets."""
    from .parser import split_top_level

    out: dict[str, str] = {}
    if not text.strip():
        return out
    parts = split_top_level(text)
    if parts and not parts[-1]:  # a comma at the end
        parts.pop()
    for part in parts:
        m = re.match(rf"^(?P<name>{_IDENT}(?:\s*\.\s*{_IDENT})*+)\s*=(?!=)\s*(?P<expr>\S.*)$", part)
        if not m:
            raise ParseError(msg("parse_line", line=line, text=shown_text(part)), line=line)
        try:
            name = normalize_name(re.sub(r"\s+", "", m.group("name")))
        except ModelError as exc:
            raise ParseError(f"line {line}: {exc}", line=line) from None
        if name in out:
            raise ParseError(msg("parse_duplicate", name=name, first=line, second=line), line=line)
        out[name] = m.group("expr").strip()
    return out


@dataclass
class _Macro:
    name: str
    params: tuple[str, ...]
    line: int
    doc: str | None
    elements: list[Element] = field(default_factory=list)
    result: ir.Expr | None = None


@dataclass
class _From:
    path: str
    source: str
    arguments: dict[str, str]
    scope: str
    line: int


@dataclass
class _Member:
    name: str  # the full name
    module: str
    item: Element | Parts
    input: bool = False


class Reader:
    """Reads the definitions, modules and macros of a document, line by line.

    ``definition`` is the parser's function for one definition line. :meth:`line` takes
    every logical line that is no directive, setting or dimension; :meth:`build` adds
    what they defined to a model, in the order of the document.
    """

    def __init__(self, definition: Callable[..., Element | Parts], dims: Mapping[str, Dim]):
        self.definition = definition
        self.dims = dims
        self.stack: list[tuple[str, int]] = []  # the open modules: path and line
        self.macro: _Macro | None = None
        self.order: list[_Member | _From | str] = []  # a str is the path of a module
        self.members: dict[str, _Member] = {}
        self.seen: dict[str, tuple[str, int]] = {}  # code name -> name and line
        self.modules: dict[str, dict] = {}
        self.macros: dict[str, _Macro] = {}
        self.lines_of: dict[str, int] = {}
        self.values = 0  # the values of the variables with dimensions made so far

    @property
    def module(self) -> str:
        return self.stack[-1][0] if self.stack else ""

    def line_of(self, name: str) -> int | None:
        """The line that defines ``name``; for an element that a copy brought, the
        ``from`` line of the copy."""
        if name in self.lines_of:
            return self.lines_of[name]
        copies = {item.path: item.line for item in self.order if isinstance(item, _From)}
        while "." in name:
            name = name.rpartition(".")[0]
            if name in copies:
                return copies[name]
        return None

    # ------------------------------------------------------------------
    def line(self, text: str, line: int, doc: str | None) -> None:
        """Read one logical line."""
        if self.macro is not None:
            return self._macro_line(text, line, doc)
        if END_RE.match(text):
            if not self.stack:
                raise ParseError(msg("parse_block_end", line=line), line=line)
            self.stack.pop()
            return None
        if m := MACRO_OPEN_RE.match(text):
            if self.stack:
                where = msg("where_in_module")
                raise ParseError(
                    msg("parse_block_line", line=line, where=where, text=shown_text(text)),
                    line=line,
                )
            return self._open_macro(m, line, doc)
        if m := MODULE_OPEN_RE.match(text):
            return self._open_module(_name(m.group("name"), line), line, doc)
        if m := MODULE_FROM_RE.match(text):
            return self._from(m, line, doc)
        if m := INPUT_RE.match(text):
            if not self.stack:
                where = msg("where_outside_module")
                raise ParseError(
                    msg("parse_block_line", line=line, where=where, text=shown_text(text)),
                    line=line,
                )
            return self._define("aux " + m.group("rest"), line, doc, input_=True)
        if m := OUTPUT_RE.match(text):
            if not self.stack:
                where = msg("where_outside_module")
                raise ParseError(
                    msg("parse_block_line", line=line, where=where, text=shown_text(text)),
                    line=line,
                )
            ports = self.modules[self.module]["outputs"]
            for raw in re.split(r"\s*,\s*", m.group("names")):
                port = _name(raw, line)
                if port not in ports:
                    ports.append(port)
            return None
        if RETURN_RE.match(text) or _BLOCK_WORD_RE.match(text):
            where = msg("where_outside_macro") if RETURN_RE.match(text) else ""
            if where:
                raise ParseError(
                    msg("parse_block_line", line=line, where=where, text=shown_text(text)),
                    line=line,
                )
            raise ParseError(msg("parse_line", line=line, text=shown_text(text)), line=line)
        return self._define(text, line, doc)

    def _open_module(self, name: str, line: int, doc: str | None) -> None:
        _check_path(self.module, name, line)
        path = f"{self.module}.{name}" if self.module else name
        if path not in self.modules:
            self._claim(path, line)
            self.modules[path] = {"inputs": [], "outputs": [], "doc": doc, "from": False}
            self.order.append(path)
        elif doc and not self.modules[path]["doc"]:
            self.modules[path]["doc"] = doc
        self.stack.append((path, line))

    def _from(self, m: re.Match, line: int, doc: str | None) -> None:
        name = _name(m.group("name"), line)
        _check_path(self.module, name, line)
        path = f"{self.module}.{name}" if self.module else name
        if path in self.modules:
            raise ParseError(f"line {line}: {msg('module_twice', name=path)}", line=line)
        self._claim(path, line)
        source = m.group("id1") if m.group("id1") is not None else m.group("id2")
        arguments = split_arguments(m.group("args") or "", line)
        for expr in arguments.values():
            _checked(expr, path, line)
        self.modules[path] = {"inputs": [], "outputs": [], "doc": doc, "from": True}
        self.order.append(_From(path, source, arguments, self.module, line))

    def _claim(self, name: str, line: int) -> None:
        """Note that ``name`` is defined at ``line``; a name defined before is an error."""
        key = code_name(name)
        if key in self.seen:
            first = self.seen[key]
            raise ParseError(
                msg("parse_duplicate", name=name, first=first[1], second=line), line=line
            )
        self.seen[key] = (name, line)

    def _define(self, text: str, line: int, doc: str | None, input_: bool = False) -> None:
        from .parser import add_part

        part = self.definition(text, line, doc, self.dims)
        element = part.element if isinstance(part, Parts) else part
        local = element.name
        full = f"{self.module}.{local}" if self.module else local
        known = self.members.get(full)
        if known is not None:  # another part of a variable, or a name defined twice
            add_part(known.item, part, full, self.lines_of[full], line)
            return
        if input_ and (isinstance(part, Parts) or element.kind != "aux"):
            raise ParseError(msg("parse_line", line=line, text=shown_text(text)), line=line)
        self._claim(full, line)
        self.lines_of[full] = line
        member = _Member(full, self.module, part, input_)
        self.members[full] = member
        self.order.append(member)
        if input_:
            self.modules[self.module]["inputs"].append(local)

    # ------------------------------------------------------------------
    def _open_macro(self, m: re.Match, line: int, doc: str | None) -> None:
        name = _name(m.group("name"), line)
        if name in self.macros:
            raise ParseError(f"line {line}: {msg('macro_twice', name=name)}", line=line)
        raw = [p.strip() for p in m.group("params").split(",")]
        if raw and not raw[-1]:
            raw.pop()
        params = tuple(_name(p, line) for p in raw)
        self.macro = _Macro(name, params, line, doc)

    def _macro_line(self, text: str, line: int, doc: str | None) -> None:
        macro = self.macro
        assert macro is not None
        if END_RE.match(text):
            if macro.result is None:
                error = msg("macro_no_result", macro=macro.name)
                raise ParseError(f"line {line}: {error}", line=line)
            self.macros[macro.name] = macro
            self.macro = None
            return
        if m := RETURN_RE.match(text):
            if macro.result is not None:
                where = msg("where_in_macro")
                raise ParseError(
                    msg("parse_block_line", line=line, where=where, text=shown_text(text)),
                    line=line,
                )
            macro.result = _checked(m.group("expr"), macro.name, line)
            return
        if _BLOCK_WORD_RE.match(text) or macro.result is not None:
            where = msg("where_in_macro")
            raise ParseError(
                msg("parse_block_line", line=line, where=where, text=shown_text(text)), line=line
            )
        part = self.definition(text, line, doc, self.dims)
        if isinstance(part, Parts) or part.dims:
            name = part.element.name if isinstance(part, Parts) else part.name
            error = msg("macro_subscript", macro=macro.name, name=name)
            raise ParseError(f"line {line}: {error}", line=line)
        macro.elements.append(part)

    # ------------------------------------------------------------------
    def finish(self) -> None:
        """Every block is closed at the end of the document."""
        if self.macro is not None:
            raise ParseError(
                msg("parse_block_open", line=self.macro.line, name=self.macro.name),
                line=self.macro.line,
            )
        if self.stack:
            path, line = self.stack[-1]
            raise ParseError(msg("parse_block_open", line=line, name=path), line=line)

    def build(self, model: Model) -> None:
        """Add the modules, elements and macros of the document to ``model``."""
        known, plans, brought = self._plan()
        for macro in self.macros.values():
            elements = tuple(element_to_ir(e) for e in macro.elements)
            assert macro.result is not None
            model.add_macro(ir.Macro(macro.name, macro.params, elements, macro.result, macro.doc))
        for item in self.order:
            if isinstance(item, str):
                if item in brought:  # a later block of a module that a copy brought
                    continue
                info = self.modules[item]
                model.add_module(
                    item, inputs=info["inputs"], outputs=info["outputs"], doc=info["doc"]
                )
            elif isinstance(item, _From):
                self._include(model, item, known, plans[item.path])
            else:
                model.add(self._element(item, known))
        for path in (*plans, *brought):
            # the ports that later blocks of a module made with "from" declare
            info, record = self.modules.get(path), model.module_records[path]
            if info is None or not (info["inputs"] or info["outputs"]):
                continue
            model.add_module(
                path,
                inputs=dict.fromkeys((*record.inputs, *info["inputs"])),
                outputs=dict.fromkeys((*record.outputs, *info["outputs"])),
                replace=True,
            )
        for item in self.order:
            if isinstance(item, _From):
                self._check_functions(model, item, plans[item.path])

    def _plan(self) -> tuple[set[str], dict[str, _Plan], set[str]]:
        """What every ``from`` line will bring, found before anything is copied.

        Gives the names of all the elements and modules that the model will have, by
        which names are resolved (LANG-MOD-3: a later block of a module made with
        ``from`` sees the members that the copy brought); the source of each ``from``
        line; and the modules that copies brought and later blocks go on with. Raises
        the errors of LANG-MOD-6 and LANG-MOD-8: a module that would hold a copy of
        itself, a name that a copy brought and a later line defines again, and copies
        that add more than :data:`MAX_COPIED` elements and modules, equations of more
        than :data:`MAX_COPIED_NODES` nodes or text of more than
        :data:`MAX_COPIED_CHARS` characters, before any of them is made.
        """
        under: dict[str, list[str]] = {}  # module -> the names of the elements in it, at any depth
        inner: dict[str, list[str]] = {}  # module -> the modules in it, at any depth
        modules: set[str] = set()
        names: set[str] = set()
        came: dict[str, int] = {}  # code name of what a copy brought -> line of the "from"
        plans: dict[str, _Plan] = {}
        reopened: set[str] = set()
        libraries: dict[str, _Plan] = {}
        copied = 0
        letters = 0
        nodes = 0
        # module -> the size of what a copy of it writes besides paths, at any depth:
        # nodes, names, and the characters of the text (ir.Element.measure). Counted only
        # where a "from" line may copy them
        sizes: dict[str, list[int]] = {}
        copies = any(isinstance(item, _From) for item in self.order)

        def own(path: str) -> tuple[int, int, int]:
            # what the lines of the document give the module itself: a description, ports
            info = self.modules.get(path)
            if info is None:
                return (0, 0, 0)
            return (0, 0, ir.model.text_size(info["doc"], *info["inputs"], *info["outputs"]))

        def add_size(path: str, size: tuple[int, int, int]) -> None:
            for outer in scopes(path)[:-1]:
                if outer in sizes:
                    total = sizes[outer]
                    total[0] += size[0]
                    total[1] += size[1]
                    total[2] += size[2]

        def add_module(path: str) -> None:
            modules.add(path)
            under.setdefault(path, [])
            inner.setdefault(path, [])
            sizes.setdefault(path, [0, 0, 0])
            for outer in scopes(path)[1:-1]:
                inner[outer].append(path)

        def add_name(name: str) -> None:
            names.add(name)
            for outer in scopes(name)[1:-1]:
                under[outer].append(name)

        def twice(name: str, line: int) -> ParseError:
            first = came[code_name(name)]
            return ParseError(
                msg("parse_duplicate", name=name, first=first, second=line), line=line
            )

        for item in self.order:
            if isinstance(item, str):
                if item in modules:
                    reopened.add(item)
                elif code_name(item) in came:
                    raise twice(item, self.seen[code_name(item)][1])
                else:
                    add_module(item)
                    if copies:
                        add_size(item, own(item))
                continue
            if isinstance(item, _Member):
                if code_name(item.name) in came:
                    raise twice(item.name, self.lines_of[item.name])
                add_name(item.name)
                if copies and item.module:
                    add_size(item.module, self._size(item))
                continue
            source = resolve(item.source, item.scope, modules)
            try:
                if source in modules and normalize_name(item.source) == item.source:
                    not_inside(source, item.path)
                    plan = _Plan(
                        source,
                        None,
                        [n[len(source) + 1 :] for n in under[source]],
                        [n[len(source) + 1 :] for n in inner[source]],
                        size=(sizes[source][0], sizes[source][1], sizes[source][2]),
                        inner={n[len(source) + 1 :]: tuple(sizes[n]) for n in inner[source]},
                    )
                    longer = max(0, len(item.path) - len(source))
                else:
                    plan = libraries.get(item.source) or _library_plan(item, modules)
                    libraries[item.source] = plan
                    longer = len(item.path) + 1
            except ParseError:
                raise
            except ModelError as exc:
                raise _at_line(exc, item.line) from None
            # the new module, and the elements and the modules that it brings: modules
            # that hold nothing but modules double as elements do
            copied += 1 + len(plan.names) + len(plan.modules)
            if copied > MAX_COPIED:
                raise ParseError(
                    msg("module_copies", line=item.line, limit=MAX_COPIED, asked=copied),
                    line=item.line,
                )
            # the equations and the text that come with them: each copy holds its own,
            # with the paths of the copy in the names. The arguments of the line are
            # equations of the new module too
            size = _grown(plan.size, longer)
            if item.arguments:
                given = self._given(item)
                size = (size[0] + given[0], size[1] + given[1], size[2] + given[2])
            nodes += size[0]
            if nodes > MAX_COPIED_NODES:
                raise ParseError(
                    msg("module_copy_nodes", line=item.line, limit=MAX_COPIED_NODES, asked=nodes),
                    line=item.line,
                )
            # their paths: a long name of the new module, or of a module around it, is
            # written once in the document and stands in every path under it and in
            # every name that an equation of the copy writes. With them the rest of the
            # text of the copy: units, descriptions, labels, subscripts, numbers
            brought = len(plan.names) + len(plan.modules)
            letters += len(item.path) * (1 + brought) + brought + plan.letters + size[2]
            # and what the document itself gives the new modules: a description, ports
            letters += own(item.path)[2] + sum(own(f"{item.path}.{m}")[2] for m in plan.modules)
            if letters > MAX_COPIED_CHARS:
                raise ParseError(
                    msg(
                        "module_copy_names",
                        line=item.line,
                        limit=MAX_COPIED_CHARS,
                        asked=letters,
                    ),
                    line=item.line,
                )
            plans[item.path] = plan
            add_module(item.path)
            add_size(item.path, size)
            add_size(item.path, own(item.path))
            came[code_name(item.path)] = item.line
            for local in plan.modules:
                _check_path(item.path, local, item.line)
                add_module(f"{item.path}.{local}")
                # a module that came inside the copy may be copied in its turn
                sizes[f"{item.path}.{local}"] = list(_grown(plan.inner[local], longer))
                came[code_name(f"{item.path}.{local}")] = item.line
            for local in plan.modules:  # and what later blocks of the document give them
                add_size(f"{item.path}.{local}", own(f"{item.path}.{local}"))
            for local in plan.names:
                add_name(f"{item.path}.{local}")
                came[code_name(f"{item.path}.{local}")] = item.line
        return names | modules, plans, reopened

    def _given(self, item: _From) -> tuple[int, int, int]:
        """The size of the arguments of a ``from`` line. They are equations of the new
        module, so a copy of that module, or of a module around it, brings them."""
        nodes = named = letters = 0
        for text in item.arguments.values():
            a, b, c = ir.measure(_checked(text, item.path, item.line))
            nodes, named, letters = nodes + a, named + b, letters + c
        # a name is written with the path of what it means: at most that of the line
        return nodes, named, letters + named * (len(item.scope) + 1)

    def _size(self, member: _Member) -> tuple[int, int, int]:
        """The size of what a copy of a member of a module writes besides its own name,
        as :meth:`moniac.ir.Element.measure` counts it: the nodes of its equations with
        the points of a lookup and the values of an array, the names it uses, and the
        characters of its text."""
        item = member.item
        e = item.element if isinstance(item, Parts) else item
        ends = [n for n in (e.source, e.target, *e.inflows, *e.outflows) if n]
        nodes, named = len(e.points or ()), len(ends)
        letters = ir.model.text_size(e.unit, e.doc, e.label, *(e.dims or ()), *ends)
        letters += sum(len(s) for subs in (e.cases or {}) for s in subs)
        if e.is_array:
            nodes += int(e.value.size)
        try:
            trees = [element_ir(e, t) for t in (e.equation, e.net, *(e.cases or {}).values()) if t]
            if isinstance(item, Parts):
                array = item.numeric
                if array:  # the parts make an array, and a copy holds each of its values
                    nodes += math.prod(len(self.dims[d]) for d in item.dims)
                for subs, part, _ in item.parts:
                    letters += sum(map(len, subs))
                    if array:
                        continue
                    if isinstance(part, str):
                        trees.append(parse_ir(part, e.name))
                    else:
                        nodes += len(part)
        except EquationError as exc:
            line = self.lines_of.get(member.name, 0)
            raise EquationError(msg("line_error", line=line, error=exc), line=line) from None
        for tree in trees:
            a, b, c = ir.measure(tree)
            nodes, named, letters = nodes + a, named + b, letters + c
        # the line writes a name as the module sees it, and the model writes it with the
        # path of what it means: at most the path of the module, and a dot
        return nodes, named, letters + named * (len(member.module) + 1)

    def _hold(self, member: _Member) -> None:
        """Count the values of ``member`` with those of the variables before it
        (SEM-DIM-8). The count comes from the sizes of the dimensions: a document that
        asks for too many values is refused before an array of any of them is made."""
        item = member.item
        dims = item.dims if isinstance(item, Parts) else tuple(item.dims or ())
        if dims:
            count = math.prod(len(self.dims[d]) for d in dims if d in self.dims)
            self.values = check_values(count, self.values, member.name, dims)

    def _element(self, member: _Member, known: set[str]) -> Element:
        item = member.item
        self._hold(member)
        e = item.finish(self.dims) if isinstance(item, Parts) else item
        if not member.module:
            return e
        # the equation of an input is written outside the module (LANG-MOD-2)
        scope = ir.split_path(member.module)[0] if member.input else member.module
        new = rename_element(e, member.name, lambda n: resolve(n, scope, known))
        if not member.input:  # a flow of the module names stocks of the module
            for end in ("source", "target"):
                value = getattr(e, end)
                if value:
                    setattr(new, end, resolve(value, member.module, known))
        return new

    def _include(self, model: Model, item: _From, known: set[str], plan: _Plan) -> None:
        doc = self.modules[item.path]["doc"]
        arguments = {
            name: str(rename(parse_ir(text, item.path), lambda n: resolve(n, item.scope, known)))
            for name, text in item.arguments.items()
        }
        try:
            if plan.library is None:
                copy_module(
                    model,
                    plan.source,
                    item.path,
                    arguments,
                    names=plan.names,
                    modules=plan.modules,
                )
            else:
                include_model(model, item.path, plan.library, arguments)
        except ParseError:
            raise
        except ModelError as exc:
            if getattr(exc, "line", None) is not None:
                raise
            raise _at_line(exc, item.line) from None
        if doc:
            model.add_module(item.path, doc=doc, replace=True, **_ports(model, item.path))

    def _check_functions(self, model: Model, item: _From, plan: _Plan) -> None:
        """A function that a library model calls is the function it called in the library
        (LANG-MOD-6): a lookup of the document that the copy would find under the name
        of one, in the modules around it or in the model, is an error."""
        for scope in scopes(item.scope):
            for func in plan.functions:
                name = f"{scope}.{func}" if scope else func
                e = model.elements.get(name)
                if e is not None and e.kind == "lookup":
                    raise ParseError(
                        msg(
                            "module_lookup",
                            line=item.line,
                            module=item.path,
                            source=item.source,
                            func=func,
                            lookup=name,
                        ),
                        line=item.line,
                    )


@dataclass
class _Plan:
    """What a ``from`` line copies: a module of the document (``source``) or a model of
    the library, with the names of the elements and modules it brings, as the copy
    writes them, and the functions that a library model calls."""

    source: str
    library: Model | None
    names: list[str]
    modules: list[str]
    functions: frozenset[str] = frozenset()
    #: the size of what it brings besides paths (:meth:`moniac.ir.Element.measure`), as
    #: the source writes it
    size: tuple[int, int, int] = (0, 0, 0)
    #: the same for each module that it brings, by the path inside the source
    inner: dict[str, tuple[int, ...]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        #: the characters of the names it brings, without the path of the new module
        self.letters = sum(map(len, self.names)) + sum(map(len, self.modules))


def _grown(size: tuple[int, ...], longer: int) -> tuple[int, int, int]:
    """A size after each of its names became ``longer`` characters longer."""
    return (size[0], size[1], size[2] + size[1] * longer)


def _library_plan(item: _From, modules: set[str]) -> _Plan:
    lib = library_model(item, modules)
    elements = lib.to_ir().elements
    functions = {call.func for e in elements for tree in e.equations() for call in ir.calls(tree)}
    # the size of the model and of each of its modules, at any depth
    total = [0, 0, 0]
    inner = {path: [0, 0, 0] for path in lib.module_records}

    def add(name: str, size: tuple[int, int, int]) -> None:
        for into in (total, *(inner[s] for s in scopes(name)[:-1] if s in inner)):
            for k in range(3):
                into[k] += size[k]

    for e in elements:
        add(ir.split_path(e.name)[0], e.measure())
    for path, record in lib.module_records.items():
        add(path, (0, 0, ir.model.text_size(record.doc, *record.inputs, *record.outputs)))
    return _Plan(
        item.source,
        lib,
        list(lib.elements),
        list(lib.module_records),
        frozenset(functions - set(lib.elements)),
        (total[0], total[1], total[2]),
        {path: tuple(size) for path, size in inner.items()},
    )


def _check_path(outer: str, name: str, line: int) -> None:
    """Refuse, with the line, a module ``name`` inside ``outer`` that would stand too
    deep or have too long a path (LANG-MOD-8), before its path is made."""
    try:
        ir.model.check_module_path(outer, name)
    except ModelError as exc:
        raise ParseError(msg("line_error", line=line, error=exc), line=line) from None


def _at_line(exc: ModelError, line: int) -> ModelError:
    """``exc`` with the line of the ``from`` that raised it, once."""
    text = msg("line_error", line=line, error=exc)
    if isinstance(exc, DimensionError):
        return DimensionError(text, name=exc.name, line=line)
    return type(exc)(text)


def _ports(model: Model, path: str) -> dict:
    record = model.module_records[path]
    return {"inputs": record.inputs, "outputs": record.outputs}


def read_library(name: str) -> Model:
    """A model of the library, to be added as a module.

    A library model that is being read as a module already, which this one would
    include again, is an error that names the chain (LANG-MOD-6).
    """
    from .. import library
    from .parser import parse

    chain = _including.get()
    if name in chain:
        raise ModelError(msg("module_cycle", path=" → ".join([*chain, shown_text(name)])))
    token = _including.set((*chain, name))
    try:
        return parse(library.read(name), name=name)
    finally:
        _including.reset(token)


def include(model: Model, name: str, source, bindings: Mapping | None = None):
    """Add ``source`` to ``model`` as the module ``name`` (:meth:`moniac.Model.module`).

    ``source`` is a model, the id of a library model, or the path of a model file
    (``.md``, or ``.json`` for a saved IR). A path comes from the program that calls
    this function, never from the text of a model.
    """
    from os import PathLike
    from pathlib import Path

    from .. import library
    from ..core.lowering import read_json
    from .parser import parse_file

    if isinstance(source, Model):
        return include_model(model, name, source, bindings)
    if isinstance(source, str) and source in library.names():
        return include_model(model, name, read_library(source), bindings)
    if not isinstance(source, (str, PathLike)):
        raise ModelError(msg("module_source", module=name, source=source))
    path = Path(source)
    if not path.is_file():
        raise ModelError(msg("module_source", module=name, source=str(source)))
    read = read_json if path.suffix.lower() == ".json" else parse_file
    return include_model(model, name, read(path), bindings)


def library_model(item: _From, modules: Iterable[str]) -> Model:
    """The library model that ``module NAME from "ID"`` names.

    The id is one of the names of the library and nothing else (LANG-MOD-6): no file
    is looked for under it. A library model that is being read as a module already,
    which this one would include again, is an error that names the chain.
    """
    from .. import library

    names = library.names()
    if item.source not in names:
        options = difflib.get_close_matches(item.source, [*names, *modules], n=3, cutoff=0.5)
        hint = msg("did_you_mean", options=", ".join(map(repr, options))) if options else ""
        shown = item.source[:60].encode("unicode_escape").decode("ascii")
        raise ParseError(
            msg("module_from_unknown", line=item.line, module=item.path, source=shown, hint=hint),
            line=item.line,
        )
    return read_library(item.source)


def _checked(text: str, owner: str, line: int) -> ir.Expr:
    try:
        return parse_ir(text, owner)
    except EquationError as exc:
        raise EquationError(msg("line_error", line=line, error=exc), line=line) from None
