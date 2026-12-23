"""Read XMILE models (``.xmile``, and ``.stmx`` and ``.itmx`` as Stella writes them).

XMILE 1.0 is the OASIS standard for exchanging system dynamics models. The reader takes
stocks, flows (in one direction or both), auxiliaries, graphical functions, units,
documentation and the simulation settings, and maps the standard functions that moniac
has onto moniac's names (:mod:`moniac.io.xmile_functions`).

Dimensions become dimensions of the model, and an arrayed stock, flow or auxiliary one
variable with ``dims``: one equation for all its elements, or an equation for each
``<element>``. Subscripts stand in the order of the variable's dimensions; ``*`` and a
name with ``!`` after it mean every element, for ``SUM``, ``PROD``, ``MIN``, ``MAX``,
``MEAN`` and ``SIZE`` of an array. A dimension may have at most
:data:`moniac.io.arrays.MAX_ELEMENTS` elements.

A non-negative stock limits its outflows, as XMILE defines it (sections 3.6.2 and 4.8.4):
the reader writes the limit into their equations (:meth:`_Reader.limit_outflows`), as it
writes ``MAX(flow, 0)`` for a flow that goes one way only, and the report says so for
each flow.

A ``<module>`` and the ``<model>`` of the same file that it names become a module of
moniac (sections 3.7.4 and 4.7), with its ``<connect>``s and qualified names, and a
``<macro>`` becomes a macro of moniac (section 4.8), under the limits that the readers
share (:mod:`moniac.io.macros`). A module of another file is never opened.

Not read: arrayed graphical functions, subscripts that are expressions, modules of other
files, option filters and what else a macro of moniac cannot hold, conveyors and queues,
discrete graphical functions and the diagram. Each of these becomes an entry of the
import report
in ``model.meta["import"]`` (:mod:`moniac.io.report`), and ``strict=True`` raises an error
instead of leaving a part of the model out. A function that moniac lacks is always an
error, which names the function.

The file is read as data: its XML is parsed without entities or a document type, and its
equations by a parser of their own (:mod:`moniac.io.xmile_expr`); nothing in the file is
evaluated.
"""

from __future__ import annotations

import functools
import itertools
import math
import re
import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from os import PathLike
from typing import Any

from .. import ir
from ..core.dims import MAX_DIMS, REDUCERS, not_too_deep, shown_count, shown_text
from ..core.integrator import ADAPTIVE
from ..core.integrator import METHODS as MONIAC_METHODS
from ..core.lowering import from_ir
from ..core.macros import MAX_DEPTH
from ..core.model import Model
from ..errors import ModelError, ParseError
from ..i18n import msg
from ..ir.model import check_module_path
from .arrays import (
    MAX_CELLS,
    MAX_LISTED,
    NAME_FREE,
    Budget,
    Sizes,
    check_count,
    check_depth,
    element_label,
)
from .macros import MAX_MACRO_PARAMS, MAX_MACROS, call_order, check
from .naming import Local, Used, canonical, identifier, is_function, plain_identifier
from .report import ImportReport, kept
from .source import NOT_GIVEN, read_source
from .xmile_expr import ArrayError, ModuleError, XmileSyntaxError, map_references, parse
from .xmile_functions import (
    MONIAC_NAMESPACE,
    READ_NAMES,
    BadArguments,
    UnknownFunction,
    read_call,
)

#: The integration methods a file may name, in lower case: those of XMILE that moniac
#: has (``euler``, ``rk2``, ``rk4``, ``rk45``) and moniac's other methods.
METHODS = {name: name for name in MONIAC_METHODS}
# Names that an equation writes for a setting of the run (XMILE section 3.5.5, and the
# names Vensim's converter keeps as variables)
_BUILTIN_NAMES = {
    "time": "time",
    "dt": "dt",
    "starttime": "initial_time",
    "stoptime": "final_time",
    "pi": "PI",
    "inf": "INF",
}
_CONTROL = {
    "time step": "time_step",
    "initial time": "initial_time",
    "final time": "final_time",
    "saveper": "saveper",
}
_PREFIX = re.compile(r"[<\s]([A-Za-z_][\w.-]*):[A-Za-z_]")
# an equation of blanks and comments in braces only; each character is looked at once
_COMMENTS = re.compile(r"(?:\s|\{[^{}]*\})*")
# a number as XMILE writes one: the digits 0 to 9, with a point and an exponent. The
# digits before the point are matched in one way only, so text that is no number is
# refused in time that grows with its length
_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _namespace(tag: str) -> str:
    return tag[1:].split("}", 1)[0] if tag.startswith("{") else ""


#: The encodings that :func:`read_xmile` reads, with the names that the first line of a
#: document may give each of them. The reader decodes the bytes itself, so the check for
#: a document type and the XML parser read the same text.
ENCODINGS = {
    "utf-8": ("utf-8", "utf8", "us-ascii", "ascii"),
    "utf-16": ("utf-16", "utf16", "utf-16le", "utf-16be", "utf-16-le", "utf-16-be"),
    "utf-32": ("utf-32", "utf32", "utf-32le", "utf-32be", "utf-32-le", "utf-32-be", "ucs-4"),
}
# the name of the encoding in the declaration; each part is read once, whatever its length
_DECLARED = re.compile(r"""(?<![\w.-])encoding\s*=\s*(?:"([^"]*)"|'([^']*)')""")
_BOMS = (
    (b"\xef\xbb\xbf", "utf-8", "utf-8"),
    (b"\xff\xfe\x00\x00", "utf-32", "utf-32-le"),
    (b"\x00\x00\xfe\xff", "utf-32", "utf-32-be"),
    (b"\xff\xfe", "utf-16", "utf-16-le"),
    (b"\xfe\xff", "utf-16", "utf-16-be"),
)


def _encoding(data: bytes) -> tuple[str, str, int]:
    """The encoding of ``data`` as its first bytes show it: the family, the codec and the
    length of the byte-order mark. A document without a mark starts with a character of
    markup or a blank, whose zero bytes tell UTF-16 and UTF-32 from UTF-8."""
    for mark, family, codec in _BOMS:
        if data.startswith(mark):
            return family, codec, len(mark)
    zero = [byte == 0 for byte in data[:4]] + [False] * 4
    if zero[:4] == [False, True, True, True]:
        return "utf-32", "utf-32-le", 0
    if zero[:4] == [True, True, True, False]:
        return "utf-32", "utf-32-be", 0
    if zero[:2] == [False, True]:
        return "utf-16", "utf-16-le", 0
    if zero[:2] == [True, False]:
        return "utf-16", "utf-16-be", 0
    return "utf-8", "utf-8", 0


def decode_xml(data: bytes) -> str:
    """The text of an XMILE document given as bytes.

    The document is in UTF-8, UTF-16 or UTF-32, with or without a byte-order mark, and
    the encoding that its first line names is one of the names of that encoding
    (:data:`ENCODINGS`). Any other encoding, and bytes that are no text in the encoding,
    are a :class:`~moniac.ParseError`: no codec is looked up under a name from the file.
    """
    family, codec, mark = _encoding(data)
    try:
        text = data[mark:].decode(codec)
    except UnicodeDecodeError:
        raise ParseError(msg("xmile_not_text", encoding=family.upper())) from None
    if text.startswith("<?xml") and not text[5:6].isalnum():
        end = text.find("?>")
        declaration = text[5 : end if end >= 0 else len(text)]
        if "encoding" in declaration:
            # a declaration that names an encoding names the one of the bytes, byte
            # order included; a name that cannot be read is not passed over
            found = _DECLARED.search(declaration)
            name = (found.group(1) or found.group(2) or "") if found else declaration.strip()
            key = name.strip().lower()
            order = codec.rsplit("-", 1)[-1]  # le or be, or 8 for UTF-8
            other = {"le": "be", "be": "le"}.get(order, "")
            if found is None or key not in ENCODINGS[family] or (other and key.endswith(other)):
                raise ParseError(
                    msg("xmile_encoding", declared=shown_text(name), encoding=family.upper())
                )
    return text


class _NoDoctype(ET.TreeBuilder):
    """Builds the tree of a document, and refuses a document type where the parser
    meets one."""

    def doctype(self, name, pubid, system):
        raise ParseError(msg("xmile_doctype"))


def _tree(text: str) -> ET.Element:
    # the parser reads text as it is, whatever encoding its first line names
    parser = ET.XMLParser(target=_NoDoctype())  # noqa: S314 - refuses a document type
    try:
        parser.feed(text)
        return parser.close()
    except UnicodeEncodeError as exc:  # half of a surrogate pair: no text of a file
        raise ET.ParseError(exc.reason) from None


def parse_xml(data: bytes | str) -> ET.Element:
    """The root element of an XMILE document, given as bytes or as text.

    A document type or an entity declaration is refused: a model file needs neither, and
    both can make a parser read other files or use unbounded memory. The check reads the
    text that the parser reads: bytes are decoded here (:func:`decode_xml`), and the
    parser itself refuses a document type as well. Stella and Vensim's converter write
    the prefix ``isee:`` without declaring it; such prefixes are declared here so the
    document parses.
    """
    text = decode_xml(data) if isinstance(data, bytes) else data.removeprefix("\ufeff")
    if re.search(r"<!(DOCTYPE|ENTITY)", text, re.IGNORECASE):
        raise ParseError(msg("xmile_doctype"))
    try:
        return _tree(text)
    except ET.ParseError as first:
        prefixes = {m.group(1) for m in _PREFIX.finditer(text)} - {"xml", "xmlns"}
        declared = set(re.findall(r"xmlns:([\w.-]+)\s*=", text))
        missing = sorted(prefixes - declared)
        root = re.search(r"<xmile\b", text)
        if not missing or root is None:
            raise ParseError(msg("xmile_xml", error=str(first))) from None
        extra = "".join(f' xmlns:{p}="urn:moniac:undeclared:{p}"' for p in missing)
        patched = text[: root.end()] + extra + text[root.end() :]
        try:
            return _tree(patched)
        except ET.ParseError as second:
            raise ParseError(msg("xmile_xml", error=str(second))) from None


@dataclass
class _Dim:
    """One ``<dim>`` of the document."""

    name: str  # as written
    ident: str
    elements: tuple[str, ...]
    keys: dict[str, str]  # canonical name of an element -> the element


#: The functions of moniac that remove the dimensions marked in their argument.
_REMOVE = frozenset(REDUCERS)


class _UnknownName(XmileSyntaxError):
    """A name in an equation that no variable of the file has."""


class _Shared(XmileSyntaxError):
    """A subscript that names an element which two dimensions of the variable share."""


class _LeftOut(XmileSyntaxError):
    """An equation that moniac cannot hold for a reason of macros: ``what`` is the kind
    of the entry of the report, ``params`` the words that it shows."""

    def __init__(self, what: str, **params: str):
        super().__init__(what)
        self.what, self.params = what, params


#: The array functions of XMILE (section 3.7.1) and of Stella that moniac reads, with
#: moniac's function; ``MEAN`` and ``SIZE`` are written with ``SUM`` and ``ELMCOUNT``.
#: The most parts for a whole dimension (``moniac:part``) that one variable may have.
MAX_WHOLE_PARTS = 1000
ARRAY_FUNCTIONS = {"SUM": "SUM", "PROD": "PROD", "MIN": "VMIN", "MAX": "VMAX"}
#: The names that a call in an XMILE equation gives a function, besides the functions of
#: moniac: no variable that the reader names may have one of them.
FUNCTION_NAMES = frozenset({*READ_NAMES, *ARRAY_FUNCTIONS, "MEAN", "SIZE", "LOOKUP"})
ARRAY_FUNCTIONS.update({"VMIN": "VMIN", "VMAX": "VMAX", "MEAN": "MEAN", "SIZE": "SIZE"})


@dataclass
class _Scope:
    """A model of the file, the root or a submodel: the variables that its equations name
    (XMILE 3.7.4: the names of a model are its own), and the module of moniac that it
    becomes."""

    node: ET.Element  # the <model>
    path: str  # the path of its module in moniac, "" for the root
    base: str  # the XML path of its variables, for the report and errors
    used: Used
    variables: dict[str, _Variable] = field(default_factory=dict)  # by canonical name
    taken: list[_Variable] = field(default_factory=list)
    module: ET.Element | None = None  # the <module> that holds it
    where: str = ""  # the XML path of that <module>
    name: str = ""  # the name of the <module> as the file writes it
    parent: _Scope | None = None

    def full(self, local: str) -> str:
        """The name in moniac of the element ``local`` of this model."""
        return f"{self.path}.{local}" if self.path else local


@dataclass
class _Variable:
    """One child of ``<variables>`` that the reader takes."""

    node: ET.Element
    tag: str
    key: str  # canonical name
    ident: str  # the name in moniac, with the path of its module
    where: str
    scope: _Scope
    local: str = ""  # the name inside its module
    points: tuple[tuple[float, float], ...] | None = None
    table: str | None = None  # the lookup made of the points, when an equation calls them
    gf_type: str = "continuous"
    dims: tuple[_Dim, ...] = ()
    connected: _Variable | None = None  # what a <connect> gives this input


@dataclass
class _Macro:
    """One ``<macro>`` of the file (XMILE 4.8)."""

    node: ET.Element
    name: str  # as the file writes it
    key: str  # canonical
    where: str
    arity: int  # the number of its parameters
    optional: int = 0  # how many of the last ones have a default value
    ident: str = ""  # its name in moniac
    skip: str | None = None  # the kind of the entry that left it out
    calls: dict[str, None] = field(default_factory=dict)  # the keys of the macros it calls
    built: ir.Macro | None = None


class _Reader:
    def __init__(self, root: ET.Element, report: ImportReport):
        self.root = root
        self.ns = _namespace(root.tag)
        self.report = report
        self.dims: dict[str, _Dim] = {}
        self.used = Used()
        self.scope = _Scope(root, "", "/xmile/model/variables", self.used)
        self.scopes: list[_Scope] = []
        self.models: dict[str, ET.Element] = {}  # the named <model> by canonical name
        self.by_model: dict[str, _Scope] = {}  # the scope of each model that a module uses
        self.budget = Budget()
        # the references of an equation that name every dimension of an array, x[region];
        # with the node, whose id is then its own as long as the equation is read
        self.by_name: dict[int, tuple[ir.Name, tuple[str, ...]]] = {}
        self.sizes = Sizes(self.budget)
        self.chains: set[tuple[str, str | None]] = set()  # the equations that compare a comparison
        self.owner: str | None = None
        self.macros: dict[str, _Macro] = {}  # the first macro of each name
        self.macro_list: list[_Macro] = []  # every macro of the file
        self.macro_idents: dict[str, _Macro] = {}
        self.macro: _Macro | None = None  # the macro whose equations are being read
        self.shared: set[str] = set()  # what no name in a macro may be (Local)
        self.behaviors: dict[tuple[int, str], bool | None] = {}  # see default_non_negative
        self.method_where = "/xmile/sim_specs"  # where the file names its method
        self.method_told = False  # the entry non_negative_method is given once
        self.marks: set[int] = set()  # the <non_negative> whose text has had its entry
        self.current = ""  # the element being read, for error messages
        self.where = ""
        self._by_ident: dict[str, _Variable] | None = None
        self.has_modules = False  # the file has a <module>: see ident()
        self.tables: list[str] = []  # the tables made of the points of variables
        self.order: list[_Variable] = []  # the variables of every model that take() took

    @property
    def variables(self) -> dict[str, _Variable]:
        """The variables of the model whose equations are being read, by canonical name."""
        return self.scope.variables

    def by_ident(self) -> dict[str, _Variable]:
        """The variables of every model by their names in moniac, made once when the
        equations are read."""
        if self._by_ident is None:
            self._by_ident = {v.ident: v for s in self.scopes for v in s.variables.values()}
        return self._by_ident

    @functools.cached_property
    def shapes(self) -> dict[str, tuple[str, ...]]:
        return {v.ident: tuple(d.ident for d in v.dims) for v in self.by_ident().values()}

    @functools.cached_property
    def dim_idents(self) -> set[str]:
        return {d.ident for d in self.dims.values()}

    @functools.cached_property
    def dim_keys(self) -> set[str]:
        """The identifiers of the dimensions in lower case, as :class:`Used` holds them."""
        return {d.ident.lower() for d in self.dims.values()}

    # ---- XML helpers ----------------------------------------------------
    def children(self, node: ET.Element, tag: str | None = None) -> list[ET.Element]:
        """Child elements in the document's own namespace (vendor elements left out)."""
        return [
            c
            for c in node
            if isinstance(c.tag, str)
            and _namespace(c.tag) == self.ns
            and (tag is None or _local(c.tag) == tag)
        ]

    def child(self, node: ET.Element, tag: str) -> ET.Element | None:
        found = self.children(node, tag)
        return found[0] if found else None

    def text(self, node: ET.Element, tag: str) -> str | None:
        found = self.child(node, tag)
        if found is None or found.text is None or not found.text.strip():
            return None
        return found.text.strip()

    def once(self, node: ET.Element, tag: str, where: str, name: str | None = None) -> None:
        """An entry when ``node`` has several ``<tag>`` that do not say the same: only the
        first one is read."""
        texts = {(c.text or "").strip() for c in self.children(node, tag)}
        if len(texts) > 1:
            self.report.skipped("twice", where, name, tag=tag)

    def number(self, node: ET.Element, tag: str, where: str) -> float | None:
        text = self.text(node, tag)
        if text is None:
            return None
        if not _NUMBER.fullmatch(text):
            raise ParseError(msg("xmile_number", where=f"{where}/{tag}", text=text))
        return float(text)

    # ---- settings -------------------------------------------------------
    def settings(self) -> ir.Settings:
        # the model may have settings of its own, and each of them replaces the one of the
        # file (XMILE 1.0, section 2.3); what the model leaves out is the file's
        found = [
            (specs, where)
            for parent, where in (
                (self.model, "/xmile/model/sim_specs"),
                (self.root, "/xmile/sim_specs"),
            )
            if (specs := self.child(parent, "sim_specs")) is not None
        ]
        for specs, where in found:
            for tag in ("start", "stop", "dt"):
                self.once(specs, tag, where)

        def first(read: Callable[[ET.Element, str], Any]) -> Any:
            return next((v for v in (read(*f) for f in found) if v is not None), None)

        def step(specs: ET.Element, where: str) -> float | None:
            dt, node = self.number(specs, "dt", where), self.child(specs, "dt")
            reciprocal = node is not None and node.get("reciprocal", "").lower() == "true"
            return 1.0 / dt if dt and reciprocal else dt

        def interval(specs: ET.Element, where: str) -> float | None:
            saveper = None
            for key, value in specs.attrib.items():
                if _local(key) in ("saveper", "save_interval"):
                    if not _NUMBER.fullmatch(value.strip()):
                        place = f"{where}/@{_local(key)}"
                        raise ParseError(msg("xmile_number", where=place, text=shown_text(value)))
                    saveper = float(value)
            return saveper

        start = first(lambda specs, where: self.number(specs, "start", where))
        stop = first(lambda specs, where: self.number(specs, "stop", where))
        dt, saveper = first(step), first(interval)
        method = "euler"
        named = next(((s, w) for s, w in found if s.get("method") is not None), None)
        if named is not None:
            # "gear, rk4" names a method and the one to fall back on
            written = named[0].get("method", "")
            ours = (METHODS.get(m.strip().lower()) for m in written.split(","))
            method = next((m for m in ours if m is not None), "")
            self.method_where = named[1]
            if not method:
                method = "euler"
                self.report.changed("method", named[1], None, method=written)
        return ir.Settings(
            start=0.0 if start is None else start,
            stop=100.0 if stop is None else stop,
            dt=1.0 if dt is None else dt,
            saveper=saveper if saveper and saveper != dt else None,
            method=method,
            time_unit=first(lambda specs, where: specs.get("time_units") or None),
        )

    def default_non_negative(self, kind: str, scope: _Scope) -> bool:
        """Whether ``<behavior>`` makes every stock or every flow of the model of
        ``scope`` non-negative (XMILE 2.6). What a model or the file says is looked up
        once: the children of a model in the old layout, and of the file, are many."""
        for parent in (scope.node, self.root):  # the model's own setting comes first
            if (id(parent), kind) not in self.behaviors:
                head = "/xmile" if parent is self.root else scope.base.removesuffix("/variables")
                self.behaviors[id(parent), kind] = self.behavior(parent, kind, head)
            result = self.behaviors[id(parent), kind]
            if result is not None:
                return result
        return False

    def behavior(self, parent: ET.Element, kind: str, head: str) -> bool | None:
        """What the ``<behavior>`` of ``parent`` says of every ``kind``, or None. ``head``
        is the XML path of ``parent``."""
        behavior = self.child(parent, "behavior")
        if behavior is None:
            return None
        section = self.child(behavior, kind)
        where = f"{head}/behavior"
        own = (
            None
            if section is None
            else self.mark(self.child(section, "non_negative"), f"{where}/{kind}")
        )
        return self.mark(self.child(behavior, "non_negative"), where) if own is None else own

    # ---- the model ------------------------------------------------------
    def root_model(self) -> ET.Element:
        """The root model: the one without a name, or else the first that no module of
        the file names. Every named model is kept for the modules that name it."""
        models = self.children(self.root, "model")
        if not models:
            raise ParseError(msg("xmile_no_model"))
        for i, model in enumerate(models, start=1):
            name = model.get("name", "")
            if name.strip():
                if canonical(name) in self.models:
                    where = f"/xmile/model[{i}]"
                    raise ParseError(msg("xmile_duplicate", where=where, name=shown_text(name)))
                self.models[canonical(name)] = model
        named = {
            canonical(node.get("name", ""))
            for model in models
            for box in (self.child(model, "variables"), model)
            if box is not None
            for node in self.children(box, "module")
        }
        self.has_modules = bool(named)
        main = next((m for m in models if not m.get("name", "").strip()), None)
        if main is None:
            main = next((m for m in models if canonical(m.get("name", "")) not in named), models[0])
        return main

    def ident(
        self, name: str, used: Used, translated: frozenset[str] | None = None, plain: bool = False
    ) -> str:
        """An identifier for a name of the file. In a file with modules none has two
        underscores in a row: moniac writes a path with them (LANG-MOD-5), and a name
        ``a__b`` of the root would be the element ``b`` of the module ``a``. With
        ``plain``, the names of macros and of their parameters and variables, it has
        none in any file (LANG-MACRO-1)."""
        if not (self.has_modules or plain):
            return identifier(name, used, translated)
        return plain_identifier(name.strip().strip('"').replace("\\n", " "), used, translated)

    def members(self, scope: _Scope) -> list[ET.Element]:
        """The children of the model's ``<variables>`` that the reader looks at, in file
        order; drafts of XMILE put the variables directly into ``<model>``."""
        box = self.child(scope.node, "variables")
        legacy = box is None
        if box is None:
            box = scope.node
        if self.child(scope.node, "views") is not None:
            self.report.ignored("layout", scope.base.removesuffix("/variables") + "/views")
        return [
            node
            for node in self.children(box)
            if _local(node.tag) != "group"
            and (not legacy or _local(node.tag) in ("stock", "flow", "aux", "gf", "module"))
        ]

    def collect(self, root: _Scope) -> None:
        """The variables of the root model and of every model that a module uses, in file
        order, the variables of a module's model in the place of the module; the rest go
        to the report. A module nests at most :data:`moniac.ir.model.MAX_NESTING` deep,
        which :meth:`submodel` asks before it goes one level further."""
        self.scopes.append(root)
        stack = [(root, iter(self.members(root)))]
        while stack:
            scope, members = stack[-1]
            node = next(members, None)
            if node is None:
                stack.pop()
                continue
            self.scope = scope
            if _local(node.tag) == "module":
                sub = self.submodel(scope, node)
                if sub is not None:
                    self.scopes.append(sub)
                    stack.append((sub, iter(self.members(sub))))
            else:
                self.take(scope, node)
        self.scope = root

    def take(self, scope: _Scope, node: ET.Element) -> None:
        """One child of the ``<variables>`` of ``scope``: a variable of the model, or an
        entry of the report."""
        tag = _local(node.tag)
        name = node.get("name", "")
        where = f"{scope.base}/{tag}[@name='{kept(name)}']"
        if tag not in ("stock", "flow", "aux", "gf"):
            self.report.skipped("element", where, name, tag=tag)
        elif (dims := self.variable_dims(node)) is None or (
            dims and (tag == "gf" or self.child(node, "gf") is not None)
        ):  # a dimension the file does not define, or a table function with dimensions
            self.report.skipped("array", where, name)
        elif self.child(node, "conveyor") is not None or self.child(node, "queue") is not None:
            self.report.skipped("conveyor", where, name)
        elif canonical(name) in _CONTROL and tag == "aux" and not scope.path:
            self.control(node, canonical(name), where, name)
        elif canonical(name) in scope.variables:
            raise ParseError(msg("xmile_duplicate", where=where, name=shown_text(name)))
        else:
            key = canonical(name)
            # a table of moniac is called before a function of its name (FN-CALL-1),
            # so no table gets the name of a function; another variable may have it
            local = self.ident(name, scope.used, FUNCTION_NAMES if tag == "gf" else None)
            if len(dims) > MAX_DIMS:  # asked before the sizes are multiplied (SEM-DIM-9)
                raise ParseError(
                    msg(
                        "import_too_many_dims",
                        where=where,
                        name=shown_text(name),
                        count=len(dims),
                        limit=MAX_DIMS,
                    )
                )
            cells = math.prod(len(d.elements) for d in dims)
            if cells > MAX_CELLS:
                raise ParseError(
                    msg(
                        "import_too_many_cells",
                        where=where,
                        name=shown_text(name),
                        count=shown_count(cells),
                        limit=MAX_CELLS,
                    )
                )
            var = _Variable(node, tag, key, scope.full(local), where, scope, local, dims=dims)
            if local != name.strip():
                self.report.changed("name", where, name, ident=local)
            scope.variables[key] = var
            scope.taken.append(var)
            self.order.append(var)

    def submodel(self, parent: _Scope, node: ET.Element) -> _Scope | None:
        """The model that the ``<module>`` ``node`` of ``parent`` holds, as a module of
        moniac; None when the module is left out (XMILE 4.7). The model is one of the
        same file: a module that names another file is never opened."""
        name = node.get("name", "")
        where = f"{parent.base}/module[@name='{kept(name)}']"
        resource = node.get("resource", "").strip()
        if resource:  # the end of a long path names the file
            shown = (
                shown_text(resource) if len(resource) <= 60 else "..." + shown_text(resource[-57:])
            )
            self.report.skipped("module_resource", where, name, resource=shown)
            return None
        model = self.models.get(canonical(name)) if name.strip() else None
        if model is None:
            self.report.skipped("module_missing", where, name)
            return None
        outer: _Scope | None = parent
        while outer is not None:
            if outer.node is model:
                raise ParseError(msg("xmile_module_cycle", where=where, name=shown_text(name)))
            outer = outer.parent
        if canonical(name) in self.by_model:
            raise ParseError(msg("xmile_module_twice", where=where, name=shown_text(name)))
        local = self.ident(name, parent.used)
        given = node.get(f"{{{MONIAC_NAMESPACE}}}name", "")
        if given and given.lower() not in parent.used and plain_identifier(given, Used()) == given:
            local = given  # the name of the module in moniac, where it is not its model's
            parent.used.add(given.lower())
        try:  # asked before the module is made, and before the variables of its model
            check_module_path(parent.path, local)
        except ModelError as exc:
            raise ParseError(msg("xmile_module_path", where=where, error=str(exc))) from None
        if local != name.strip():
            self.report.changed("name", where, name, ident=local)
        head = f"/xmile/model[@name='{kept(name)}']"
        base = f"{head}/variables" if self.child(model, "variables") is not None else head
        # the dimensions stand in every module: no element there has the name of one
        scope = _Scope(model, parent.full(local), base, Local(self.dim_keys), module=node)
        scope.where = where
        scope.name, scope.parent = name, parent
        self.by_model[canonical(name)] = scope
        self.own_settings(scope, head)
        return scope

    def own_settings(self, scope: _Scope, head: str) -> None:
        """An entry when the model of a module has simulation settings of its own that
        differ from those of the whole model (XMILE 3.7.4): moniac runs every module
        with the settings of the model."""
        specs = self.child(scope.node, "sim_specs")
        if specs is None:
            return
        where = f"{head}/sim_specs"
        dt = self.number(specs, "dt", where)
        node = self.child(specs, "dt")
        if dt and node is not None and node.get("reciprocal", "").lower() == "true":
            dt = 1.0 / dt
        given = {
            "start": self.number(specs, "start", where),
            "stop": self.number(specs, "stop", where),
            "dt": dt,
        }
        differ = any(v is not None and v != getattr(self.sim, k) for k, v in given.items())
        written = specs.get("method")
        if written is not None:
            ours = (METHODS.get(m.strip().lower()) for m in written.split(","))
            differ = differ or next((m for m in ours if m is not None), None) != self.sim.method
        if differ:
            self.report.skipped("module_sim_specs", scope.where, scope.name)

    def find(self, text: str, scope: _Scope) -> _Variable | None:
        """The variable that a qualified name names (XMILE 3.7.4): ``.x`` the variable
        ``x`` of the root model, ``m.x`` the one of the model of the module ``m``, and a
        name without a dot the one of ``scope``; None for no such variable."""
        text = text.strip()
        if text.startswith("."):
            return self.scopes[0].variables.get(canonical(text[1:]))
        head, dot, rest = text.partition(".")
        if not dot:
            return scope.variables.get(canonical(text))
        owner = self.by_model.get(canonical(head))
        return None if owner is None else owner.variables.get(canonical(rest))

    def connect(self) -> None:
        """The ``<connect>`` of every module (XMILE 4.7.1): the input that ``to`` names,
        in the model of the module, takes the value of the variable that ``from`` names
        as a qualified name, and its own equation is not used."""
        flowing: dict[int, bool] = {}  # whether a stock lists flows, looked up once
        for scope in self.scopes[1:]:
            assert scope.module is not None and scope.parent is not None
            for node in self.children(scope.module, "connect"):
                to, source = node.get("to", ""), node.get("from", "")
                where = f"{scope.where}/connect[@to='{kept(to)}']"
                shown = {"to": shown_text(to), "source": shown_text(source)}
                target, given = self.find(to, scope), self.find(source, scope.parent)
                if target is None or given is None:
                    self.report.skipped("connect_missing", where, scope.name, **shown)
                    continue
                if target.connected is not None:
                    raise ParseError(msg("xmile_connect_twice", where=where, name=shown_text(to)))
                if target.tag == "stock" and id(target) not in flowing:
                    flowing[id(target)] = any(
                        self.children(target.node, tag) for tag in ("inflow", "outflow")
                    )
                tables = "gf" in (target.tag, given.tag)
                flows = target.tag == "stock" and flowing[id(target)]
                if tables or flows or target.dims != given.dims:
                    self.report.skipped("connect_kind", where, scope.name, **shown)
                    continue
                target.connected = given

    def unused_models(self) -> None:
        """An entry for each named model that no module holds: it has no part in the
        simulation (XMILE 4.7)."""
        held = {id(s.node) for s in self.scopes}
        for model in self.models.values():
            if id(model) not in held:
                name = model.get("name", "")
                self.report.ignored("model_unused", f"/xmile/model[@name='{kept(name)}']", name)
        # a file has one root model (XMILE 4.7): of several without a name the first is
        # read, and no module can name the others
        for i, model in enumerate(self.children(self.root, "model"), start=1):
            if model is not self.model and not model.get("name", "").strip():
                self.report.skipped("model_unnamed", f"/xmile/model[{i}]", None)

    def ports(self, elements: dict[str, ir.Element]) -> tuple[ir.Module, ...]:
        """The modules of moniac, one for each model that a module holds, with its inputs
        (``access="input"`` or connected, auxiliaries) and its outputs
        (``access="output"``)."""
        modules: list[ir.Module] = []
        for scope in self.scopes[1:]:
            inputs: list[str] = []
            outputs: list[str] = []
            for var in scope.taken:
                e = elements.get(var.ident)
                if e is None:
                    continue
                access = var.node.get("access", "").strip().lower()
                if access == "input" or var.connected is not None:
                    if e.kind == "const" and e.value is not None and not e.dims:
                        # an input is an auxiliary, which the connection may replace
                        e = replace(e, kind="aux", equation=ir.Number(e.value), value=None)
                        elements[var.ident] = e
                    if e.kind == "aux":
                        inputs.append(var.local)
                elif access == "output":
                    outputs.append(var.local)
            node = scope.module
            doc = self.text(node, "doc") if node is not None else None
            inputs = _ordered(
                inputs, node.get(f"{{{MONIAC_NAMESPACE}}}inputs") if node is not None else None
            )
            outputs = _ordered(
                outputs, node.get(f"{{{MONIAC_NAMESPACE}}}outputs") if node is not None else None
            )
            modules.append(ir.Module(scope.path, tuple(inputs), tuple(outputs), doc or None))
        return tuple(modules)

    def control(self, node: ET.Element, key: str, where: str, name: str) -> None:
        """A variable that repeats a setting of the run (``TIME STEP`` and the like).

        Vensim's converter keeps these as auxiliaries; in moniac they are reserved names
        whose values come from the settings, so the variable is dropped.
        """
        text = self.text(node, "eqn") or ""
        s = self.sim
        settings = {
            "time_step": s.dt,
            "dt": s.dt,
            "initial_time": s.start,
            "final_time": s.stop,
            "saveper": s.saveper if s.saveper is not None else s.dt,
        }
        if _NUMBER.fullmatch(text):
            value: float | None = float(text)
        else:  # the name of a setting, this one or another, has the value of that setting
            named = _CONTROL.get(canonical(text.strip('"'))) or _BUILTIN_NAMES.get(text.lower())
            value = settings.get(named or "")
        if value == settings[_CONTROL[key]]:
            self.report.changed("control", where, name, setting=_CONTROL[key])
        else:
            self.report.skipped("control_value", where, name, setting=_CONTROL[key], text=text)

    # ---- equations ------------------------------------------------------
    def name(self, text: str, quoted: bool) -> ir.Expr:
        key = canonical(text)
        if key in self.variables:
            return ir.Name(self.variables[key].ident)
        if key in self.dims:  # the argument of ELMCOUNT
            if self.macro is not None:
                raise _LeftOut("macro_subscript")
            return ir.Name(self.dims[key].ident)
        if not quoted:
            if text.lower() in _BUILTIN_NAMES:
                return ir.Name(_BUILTIN_NAMES[text.lower()])
            if text.lower() == "moniac.saveper":
                return ir.Name("saveper")
            if "." in text:  # a qualified name: a variable of another model of the file
                if self.macro is not None:  # a macro reads nothing of the models
                    raise _UnknownName(text)
                found = self.find(text, self.scope)
                if found is None:
                    raise ModuleError(text)
                return ir.Name(found.ident)
        if key in _CONTROL:
            return ir.Name(_CONTROL[key])
        raise _UnknownName(text)  # no made-up identifier: it could be another variable's

    def call(self, text: str, args: tuple[ir.Expr, ...], quoted: bool = False) -> ir.Expr:
        key = canonical(text)
        macro = None if quoted else self.macros.get(key)
        if macro is not None:  # the file's own macro, before a function of its name
            return self.macro_call(macro, text, args)
        if self.macro is not None and (quoted or text.upper() == "LOOKUP"):
            raise _LeftOut("macro_graphical")  # no variable of a macro is a table
        if quoted:  # the name of a variable: the table of that name, or nothing
            var = self.variables.get(key)
            if var is None:
                raise _UnknownName(text)
            return self.lookup(var, args)
        if text.upper() == "LOOKUP" and len(args) == 2 and key not in self.variables:
            table = args[0]
            target = self.by_ident().get(table.id) if isinstance(table, ir.Name) else None
            if target is None:
                raise BadArguments("LOOKUP", "the first argument names no graphical function")
            return self.lookup(target, args[1:])
        var = self.variables.get(key)
        # the name of a function means the function; the table of that name, which the
        # reader gave another name, is called by its name in quotes (FN-CALL-1)
        named = is_function(text.strip(), FUNCTION_NAMES)
        if var is not None and not named and (var.tag == "gf" or var.points is not None):
            return self.lookup(var, args)  # a variable that is no table leaves the function
        if "." in text and not text.lower().startswith(("std.", "moniac.")):
            other = self.macros.get(canonical(text.rpartition(".")[2]))
            if other is not None and other.skip == "macro_namespace":
                raise _LeftOut("macro_call", text=shown_text(other.name))
            if self.macro is not None:  # a macro reads nothing of the models
                raise _UnknownName(text)
            found = self.find(text, self.scope)  # the table of another model of the file
            if found is None or (found.tag != "gf" and found.points is None):
                raise ModuleError(text)
            return self.lookup(found, args)
        upper = text.upper().removeprefix("STD.")
        if upper in ARRAY_FUNCTIONS and len(args) == 1 and self.dims and self.macro is None:
            return self.array_call(upper, args[0])
        built = read_call(text, args)
        # DELAY(x, t) is DELAY_FIXED(x, t, INITIAL(x)): the second x is counted here,
        # before anything walks the equation that holds it twice
        self.sizes.charge(built, args, self.where)
        return built

    # ---- arrays ---------------------------------------------------------
    def dimensions(self) -> tuple[ir.Dimension, ...]:
        """Read ``<dimensions>`` of the document: every ``<dim>`` with its ``<elem>``
        children, or with ``size`` for elements numbered from 1."""
        box = self.child(self.root, "dimensions")
        for node in [] if box is None else self.children(box, "dim"):
            name = node.get("name", "")
            where = f"/xmile/dimensions/dim[@name='{shown_text(name)}']"
            key = canonical(name)
            if key in self.dims:
                raise ParseError(msg("xmile_duplicate", where=where, name=shown_text(name)))
            named = self.children(node, "elem")
            self.budget.dimension(len(named), where)
            labels = [element_label(e.get("name", ""), where) for e in named]
            size = node.get("size", "").strip()
            if not labels:
                if not (size.isascii() and size.isdigit()) or len(size) > 12 or int(size) < 1:
                    detail = f"size={shown_text(size)!r}"
                    raise ParseError(msg("xmile_dim", where=where, detail=detail))
                self.budget.dimension(int(size), where)
                labels = [str(i) for i in range(1, int(size) + 1)]
            self.budget.add_dimension(len(labels), where)
            keys = {canonical(x): x for x in labels}
            if len(keys) != len(labels):
                raise ParseError(msg("xmile_dim", where=where, detail="an element twice"))
            self.dims[key] = _Dim(name, "", tuple(labels), keys)
        every = {x for d in self.dims.values() for x in d.elements}
        for d in self.dims.values():
            d.ident = identifier(d.name, self.used)
            while d.ident in every:  # no element may have the name of a dimension
                d.ident = identifier(d.ident + "_dim", self.used)
            if d.ident != d.name.strip():
                where = f"/xmile/dimensions/dim[@name='{shown_text(d.name)}']"
                self.report.changed("name", where, shown_text(d.name), ident=d.ident)
        return tuple(ir.Dimension(d.ident, d.elements) for d in self.dims.values())

    def variable_dims(self, node: ET.Element) -> tuple[_Dim, ...] | None:
        """The dimensions of a variable; None when it names one the file does not define."""
        box = self.child(node, "dimensions")
        out: list[_Dim] = []
        for dim in [] if box is None else self.children(box, "dim"):
            found = self.dims.get(canonical(dim.get("name", "")))
            if found is None or found in out:
                return None
            out.append(found)
        return tuple(out)

    def subscript(self, text: str, items: list[tuple[str, str]]) -> ir.Expr:
        """``text[...]``: the subscripts stand in the order of the variable's dimensions."""
        if self.macro is not None:
            raise _LeftOut("macro_subscript")
        var = self.variables.get(canonical(text))
        if var is None and "." in text:
            var = self.find(text, self.scope)
        if var is None or not var.dims or len(items) != len(var.dims):
            raise ArrayError(text)
        subs: list[str] = []
        marks: list[str] = []
        picked = False
        for (item, kind), dim in zip(items, var.dims):
            key = canonical(item)
            if kind == "all" or key == canonical(dim.name):
                subs.append(dim.ident)
                marks += [dim.ident] if kind != "name" else []
            elif kind == "name" and key in dim.keys:
                if any(key in other.keys for other in var.dims if other is not dim):
                    raise _Shared(dim.keys[key])
                subs.append(dim.keys[key])
                picked = True
            else:
                raise ArrayError(text)
        if not picked and not marks:  # every dimension of the variable, by its name
            node = ir.Name(var.ident)
            self.by_name[id(node)] = (node, tuple(subs))
            return node
        return ir.Subscript(ir.Name(var.ident), tuple(subs), tuple(marks))

    def array_call(self, name: str, arg: ir.Expr) -> ir.Expr:
        """A function over the elements of an array: ``SUM(x[*])``, ``MEAN(x)``."""
        idents = self.by_ident()

        def marks(tree: ir.Expr) -> list[str]:
            """The dimensions marked for this function: not those that a function inside
            ``tree`` removes itself."""
            found: list[str] = []
            stack = [tree]
            while stack:
                node = stack.pop()
                if isinstance(node, ir.Subscript):
                    found += [d for d in node.reduce if d not in found]
                elif not (isinstance(node, ir.Call) and node.func in _REMOVE):
                    stack.extend(reversed(node.children()))
            return found

        def mark(node: ir.Expr) -> ir.Expr:  # a bare array stands for all its elements
            if isinstance(node, ir.Name) and node.id in idents and idents[node.id].dims:
                dims = tuple(d.ident for d in idents[node.id].dims)
                return ir.Subscript(node, dims, dims)
            return node

        marked = marks(arg)
        for node in ir.walk(arg) if marked else ():
            # SUM(x[*] * y[region]) has the region of the left side beside all regions,
            # and moniac has one name for both
            own = self.by_name.get(id(node), (None, ()))[1]
            if not own and isinstance(node, ir.Subscript):
                own = tuple(s for s in node.subs if s not in node.reduce)
            if not set(own).isdisjoint(marked):
                raise ArrayError(name)
        if not marked:
            arg = map_references(arg, mark)
            marked = marks(arg)
        if not marked:
            if name in ("MIN", "MAX"):
                raise BadArguments(name, "1 arguments")
            raise ArrayError(name)
        if name in ("SUM", "PROD", "MIN", "MAX", "VMIN", "VMAX"):
            return ir.Call(ARRAY_FUNCTIONS[name], (arg,))
        count: ir.Expr = ir.Call("ELMCOUNT", (ir.Name(marked[0]),))
        for d in marked[1:]:
            count = ir.Binary("*", count, ir.Call("ELMCOUNT", (ir.Name(d),)))
        return count if name == "SIZE" else ir.Binary("/", ir.Call("SUM", (arg,)), count)

    def lookup(self, var: _Variable, args: tuple[ir.Expr, ...]) -> ir.Expr:
        """A call of a graphical function, or of a variable that has one of its own."""
        if len(args) != 1:
            raise BadArguments(var.ident, f"{len(args)} arguments")
        if var.tag == "gf":
            return ir.Call(var.ident, args)
        if var.points is None or var.gf_type != "continuous":
            raise BadArguments(var.ident, "not a graphical function")
        # the table of a variable is one lookup of the model, which every call names: the
        # points are written once, however many equations call the variable
        if var.table is None:
            var.table = var.scope.full(self.ident(f"{var.local}_table", var.scope.used))
            self.tables.append(var.table)
            self.report.changed("gf_called", var.where, var.node.get("name"), ident=var.table)
        return ir.Call(var.table, args)

    def compared_in_a_row(self) -> None:
        """The equation being read compares a comparison, ``a > b > c``."""
        # by the whole name too: a path keeps a long name shortened (:func:`kept`)
        if (self.where, self.owner) not in self.chains:
            self.chains.add((self.where, self.owner))
            self.report.changed("comparison_row", self.where, self.owner)

    def equation(self, var: _Variable, text: str | None) -> ir.Expr | None:
        """The IR of an equation of ``var``; None when the variable has to be skipped.
        An equation of nothing but comments, as Stella writes for an input of a module,
        is no equation."""
        if text is None or _COMMENTS.fullmatch(text):
            self.report.skipped("no_equation", var.where, var.node.get("name"))
            return None
        self.where = var.where
        self.owner = var.node.get("name")
        self.sizes.clear()
        self.by_name.clear()
        full, text = text, text if len(text) <= 120 else text[:117] + "..."
        try:
            expr = parse(full, self)
            check_depth(expr, var.where, shown_text(var.node.get("name", "")))
            return expr
        except _UnknownName as exc:
            raise ParseError(
                msg("xmile_unknown_name", where=var.where, name=shown_text(str(exc)), text=text)
            ) from None
        except _Shared as exc:
            self.report.skipped("subscript_shared", var.where, var.node.get("name"), text=str(exc))
        except _LeftOut as exc:
            self.report.skipped(exc.what, var.where, var.node.get("name"), **exc.params)
        except ArrayError:
            self.report.skipped("array", var.where, var.node.get("name"))
        except ModuleError as exc:
            self.report.skipped("module_reference", var.where, var.node.get("name"), ref=str(exc))
        except UnknownFunction as exc:
            raise ParseError(
                msg("xmile_function", where=var.where, name=exc.name, text=text)
            ) from None
        except XmileSyntaxError as exc:
            raise ParseError(
                msg("xmile_equation", where=var.where, text=text, error=shown_text(exc, 120))
            ) from None
        return None

    # ---- graphical functions -------------------------------------------
    def graphical(self, var: _Variable, gf: ET.Element) -> None:
        """Read the points and the type of ``gf`` into ``var``."""
        where = var.where if var.tag == "gf" else var.where + "/gf"
        ys = self.series(gf, "ypts", where)
        xs = self.series(gf, "xpts", where)
        if ys is None:
            raise ParseError(msg("xmile_gf", where=where, detail="no <ypts>"))
        if xs is None:
            scale = self.child(gf, "xscale")
            if scale is None or len(ys) < 2:
                raise ParseError(msg("xmile_gf", where=where, detail="no <xpts> or <xscale>"))
            ends = [scale.get("min", "").strip(), scale.get("max", "").strip()]
            if not all(_NUMBER.fullmatch(end) for end in ends):
                raise ParseError(msg("xmile_gf", where=where, detail="<xscale>"))
            lo, hi = float(ends[0]), float(ends[1])
            xs = [lo + (hi - lo) * i / (len(ys) - 1) for i in range(len(ys))]
        if len(xs) != len(ys) or not xs:
            raise ParseError(msg("xmile_gf", where=where, detail=f"{len(xs)} x, {len(ys)} y"))
        var.points = tuple(zip(xs, ys))
        var.gf_type = (gf.get("type") or "continuous").strip().lower()

    def series(self, gf: ET.Element, tag: str, where: str) -> list[float] | None:
        node = self.child(gf, tag)
        if node is None or node.text is None:
            return None
        sep = node.get("sep", ",")
        if not sep:  # nothing separates the numbers
            raise ParseError(msg("xmile_gf", where=where, detail=f'<{tag} sep="">'))
        cells = [c.strip() for c in node.text.split(sep) if c.strip()]
        if not all(_NUMBER.fullmatch(c) for c in cells):
            raise ParseError(msg("xmile_gf", where=where, detail=f"<{tag}>"))
        return [float(c) for c in cells]

    # ---- elements -------------------------------------------------------
    def read(self) -> ir.Model:
        self.model = self.root_model()
        if self.child(self.root, "data") is not None:  # values that another file holds
            self.report.skipped("data", "/xmile/data")
        self.sim = self.settings()
        dims = self.dimensions()
        self.file_macros()
        box = self.child(self.model, "variables")
        base = "/xmile/model/variables" if box is not None else "/xmile/model"
        root = self.scope = _Scope(self.model, "", base, self.used)
        self.collect(root)
        self.unused_models()
        self.connect()
        # before the equations of the models: a call asks whether its macro was left out
        self.name_macros()
        macros = self.read_macros()
        self.scope = root
        taken = self.order  # in the order of the file, a module's in the place of its <module>
        for var in taken:
            gf = var.node if var.tag == "gf" else self.child(var.node, "gf")
            if gf is not None:
                self.graphical(var, gf)
        names = {*self.by_ident(), *(d.ident for d in self.dims.values())}
        elements: dict[str, ir.Element] = {}
        added = 0  # the tables that the equations called so far are names as well
        for var in taken:
            self.scope = var.scope
            element = self.element(var)
            if element is not None:
                element = self.initial_calls(element, var)
            names.update(self.tables[added:])
            added = len(self.tables)
            path = _strange_path(element, names) if element is not None else None
            if path is not None:  # a dot is the path of a member of a module, never a name
                self.report.skipped("dotted_name", var.where, var.node.get("name"), text=path)
            elif element is not None:
                elements[var.ident] = element
        self.scope = root
        for var in taken:
            if var.table is not None and var.points is not None:
                elements[var.table] = ir.Element(var.table, "lookup", points=var.points)
        self.attach(taken, elements)
        modules = self.ports(elements)
        model = ir.Model(
            "xmile_model",
            self.sim,
            tuple(elements.values()),
            dims=dims,
            macros=macros,
            modules=modules,
        )
        check(model, self.macro_error)
        return model

    # ---- macros (XMILE 3.6.1, 4.8) ------------------------------------------
    def file_macros(self) -> None:
        """The ``<macro>``s of the file, counted before anything is read for them. A macro
        that moniac cannot hold is left out here with an entry: an option filter, one in
        a namespace of its own, one with simulation settings and a name with two or more
        definitions (XMILE lets a name have one for each number of parameters)."""
        nodes = self.children(self.root, "macro")
        if len(nodes) > MAX_MACROS:
            raise ParseError(msg("xmile_macro_count", where="/xmile", limit=MAX_MACROS))
        for node in nodes:
            name = node.get("name", "")
            where = f"/xmile/macro[@name='{kept(name)}']"
            parms = self.children(node, "parm")
            if len(parms) > MAX_MACRO_PARAMS:
                shown = shown_text(name)
                raise ParseError(
                    msg("xmile_macro_params", where=where, name=shown, limit=MAX_MACRO_PARAMS)
                )
            macro = _Macro(node, name, canonical(name), where, len(parms))
            for parm in reversed(parms):
                if parm.get("default") is None:
                    break
                macro.optional += 1
            if any(parm.get("default") is not None for parm in parms):
                self.report.ignored("macro_default_value", where, name)
            self.macro_list.append(macro)
            first = self.macros.setdefault(macro.key, macro)
            if first is not macro:
                for m in (first, macro):
                    self.leave_out(m, "macro_overload")
            elif node.get("filter") is not None:
                self.leave_out(macro, "macro_filter", filter=shown_text(node.get("filter", "")))
            elif node.get("namespace") is not None:
                space = shown_text(node.get("namespace", ""))
                self.leave_out(macro, "macro_namespace", namespace=space)
            elif self.child(node, "sim_specs") is not None:
                self.leave_out(macro, "macro_sim_specs")

    def leave_out(self, macro: _Macro, what: str, **params: str) -> None:
        """Leave ``macro`` out, with the entry ``what``; once for each macro."""
        if macro.skip is None:
            macro.skip = what
            self.report.skipped(what, macro.where, macro.name, **params)

    def name_macros(self) -> None:
        """Give every macro its name in moniac. No macro has the name of a function or
        of a variable of the root model, and no name in a macro is the name of a macro
        or of a dimension (:class:`Local`)."""
        for macro in self.macro_list:
            macro.ident = self.ident(macro.name, self.used, FUNCTION_NAMES, plain=True)
            if macro.ident != macro.name.strip():
                self.report.changed("name", macro.where, macro.name, ident=macro.ident)
            self.macro_idents[macro.ident] = macro
        self.shared = {ident.lower() for ident in self.macro_idents} | self.dim_keys

    def read_macros(self) -> tuple[ir.Macro, ...]:
        """The macros of the model: each macro of the file that moniac can hold, after
        those that it calls. A macro that calls itself, directly or through others, is
        left out, and so is every macro that calls a macro that was left out."""
        for macro in self.macro_list:
            if macro.skip is None:
                self.read_macro(macro)
        self.macro = None

        def too_deep(key: str) -> ParseError:
            macro = self.macros[key]
            name = shown_text(macro.name)
            return ParseError(
                msg("xmile_macro_depth", where=macro.where, name=name, limit=MAX_DEPTH)
            )

        def cycle(key: str) -> None:
            self.leave_out(self.macros[key], "macro_recursive")

        out: list[ir.Macro] = []
        calls = {key: macro.calls for key, macro in self.macros.items()}
        for key in call_order(calls, too_deep, cycle):
            macro = self.macros[key]
            called = next((self.macros[k] for k in macro.calls if self.macros[k].skip), None)
            if called is not None:
                self.leave_out(macro, "macro_call", text=shown_text(called.name))
            if macro.skip is None and macro.built is not None:
                out.append(macro.built)
        return tuple(out)

    def read_macro(self, macro: _Macro) -> None:
        """The parameters, variables and result of ``macro``, whose names are its own
        (XMILE 3.6.1). What a macro of moniac cannot hold leaves it out: a variable with
        dimensions, a graphical function, a module or any other element."""
        node = macro.node
        scope = _Scope(node, "", f"{macro.where}/variables", Local(self.shared))
        self.scope, self.macro = scope, macro
        params: list[str] = []
        for i, parm in enumerate(self.children(node, "parm"), start=1):
            text, where = (parm.text or "").strip(), f"{macro.where}/parm[{i}]"
            params.append(self.local_name(scope, parm, "parm", text, where).ident)
        box = self.child(node, "variables")
        for child in self.children(box) if box is not None else []:
            tag, name = _local(child.tag), child.get("name", "")
            where = f"{scope.base}/{tag}[@name='{kept(name)}']"
            cause: tuple[str, dict[str, str]] | None = None
            if tag not in ("stock", "flow", "aux"):
                cause = ("element", {"tag": tag})
            elif self.child(child, "dimensions") is not None:
                cause = ("macro_subscript", {})
            elif self.child(child, "gf") is not None:
                cause = ("macro_graphical", {})
            elif (
                self.child(child, "conveyor") is not None or self.child(child, "queue") is not None
            ):
                cause = ("conveyor", {})
            if cause is not None:
                self.report.skipped(cause[0], where, name, **cause[1])
                self.leave_out(macro, "macro_left_out", text=shown_text(name))
                return
            scope.taken.append(self.local_name(scope, child, tag, name, where))
        elements: dict[str, ir.Element] = {}
        for var in scope.taken:
            element = self.element(var)
            if element is not None:
                element = self.initial_calls(element, var)
            if element is None:
                self.leave_out(macro, "macro_left_out", text=shown_text(var.node.get("name", "")))
                return
            elements[var.ident] = element
        self.attach(scope.taken, elements)
        self.once(node, "eqn", macro.where, macro.name)
        result_of = _Variable(node, "macro", macro.key, macro.ident, macro.where, scope)
        result = self.equation(result_of, self.text(node, "eqn"))
        if result is None:  # the entry is there: no equation, or one that moniac cannot hold
            macro.skip = "result"
            return
        if self.child(node, "views") is not None:
            self.report.ignored("layout", f"{macro.where}/views")
        doc = self.common(result_of)["doc"]
        macro.built = ir.Macro(macro.ident, tuple(params), tuple(elements.values()), result, doc)

    def local_name(
        self, scope: _Scope, node: ET.Element, tag: str, name: str, where: str
    ) -> _Variable:
        """A parameter or a variable of a macro, with an identifier that is no function's
        name: a macro may call the function as well."""
        key = canonical(name)
        if key in scope.variables:
            raise ParseError(msg("xmile_duplicate", where=where, name=shown_text(name)))
        local = self.ident(name, scope.used, FUNCTION_NAMES, plain=True)
        if local != name.strip():
            self.report.changed("name", where, name, ident=local)
        var = _Variable(node, tag, key, local, where, scope, local)
        scope.variables[key] = var
        return var

    def macro_call(self, macro: _Macro, text: str, args: tuple[ir.Expr, ...]) -> ir.Expr:
        """A call of ``macro``, whose name the equation writes as ``text``."""
        var = self.variables.get(macro.key)
        if var is not None and (var.tag == "gf" or var.points is not None):
            # a call of a table of that name could mean either
            raise ParseError(msg("xmile_duplicate", where=self.where, name=shown_text(text)))
        if macro.skip is not None:
            raise _LeftOut("macro_call", text=shown_text(macro.name))
        if len(args) != macro.arity:
            if macro.arity - macro.optional <= len(args) < macro.arity:
                raise _LeftOut("macro_default", text=shown_text(macro.name))
            raise ParseError(
                msg(
                    "xmile_macro_arity",
                    where=self.where,
                    name=shown_text(macro.name),
                    expected=macro.arity,
                    got=len(args),
                )
            )
        if self.macro is not None:
            self.macro.calls[macro.key] = None
        return ir.Call(macro.ident, args)

    def initial_calls(self, element: ir.Element, var: _Variable) -> ir.Element | None:
        """``element`` without a call of a macro where moniac allows none (LANG-MACRO-2):
        a stock that calls one in its initial value is left out with an entry, and a
        constant that calls one is an auxiliary, which computes the same."""
        if not self.macro_idents or element.kind not in ("stock", "const"):
            return element
        trees = [element.equation, *(case.equation for case in element.cases)]
        if not any(c.func in self.macro_idents for t in trees if t for c in ir.calls(t)):
            return element
        if element.kind == "const":
            return replace(element, kind="aux")
        self.report.skipped("macro_initial", var.where, var.node.get("name"))
        return None

    def macro_error(self, name: str, text: str) -> ParseError:
        """The error of the check of the macros (:func:`moniac.io.macros.check`) at the
        macro or the variable ``name``."""
        macro, var = self.macro_idents.get(name), self.by_ident().get(name)
        where = macro.where if macro else var.where if var else "/xmile"
        return ParseError(msg("xmile_macro_check", where=where, error=text))

    def common(self, var: _Variable) -> dict:
        doc = self.text(var.node, "doc")
        return {"unit": self.text(var.node, "units"), "doc": doc}

    def element(self, var: _Variable) -> ir.Element | None:
        name = var.node.get("name")
        common = self.common(var)
        if var.connected is not None:  # an input that a <connect> gives its value
            source = var.connected
            if var.tag == "stock":
                text = shown_text(source.node.get("name", ""))
                self.report.changed("input_stock", var.where, name, source=text)
            kind = "flow" if var.tag == "flow" else "aux"
            if var.dims:
                common["dims"] = tuple(d.ident for d in var.dims)
            given: ir.Expr = ir.Name(source.ident)
            if kind == "flow" and self.flag(var, "flow"):
                # the connection gives the value of the flow, and the mark stays the
                # flow's: an option of XMILE takes the value that the flow computes (4.8.4)
                given = ir.Call("MAX", (given, ir.Number(0)))
                self.report.changed("non_negative_flow", var.where, name)
            return ir.Element(var.ident, kind, equation=given, **common)
        if var.tag == "flow" and (factor := self.child(var.node, "multiplier")) is not None:
            # the stock behind the flow gets this many times what the one in front of it
            # loses (XMILE 1.0, section 4.3); a flow of moniac is one number for both
            text = (factor.text or "").strip()
            if not _NUMBER.fullmatch(text) or float(text) != 1:
                self.report.skipped("multiplier", var.where, name, text=shown_text(text))
        if var.gf_type not in ("continuous", "extrapolate"):
            self.report.skipped("gf_type", var.where, name, type=var.gf_type)
            return None
        if var.tag == "gf":
            assert var.points is not None
            return ir.Element(
                var.ident,
                "lookup",
                points=var.points,
                extrapolate=var.gf_type == "extrapolate",
                **common,
            )
        if var.points is not None and var.gf_type == "extrapolate":
            self.report.skipped("gf_type", var.where, name, type=var.gf_type)
            return None
        if var.dims:
            return self.arrayed(var, common)
        self.once(var.node, "eqn", var.where, name)
        equation = self.equation(var, self.text(var.node, "eqn"))
        if equation is None:
            return None
        if var.tag == "stock":  # a non-negative one limits its outflows (limit_outflows)
            return ir.Element(var.ident, "stock", equation=equation, **common)
        if var.points is not None:
            equation = ir.Call("WITH_LOOKUP", (equation, ir.Points(var.points)))
        if var.tag == "flow":
            if self.flag(var, "flow"):
                equation = ir.Call("MAX", (equation, ir.Number(0)))
                self.report.changed("non_negative_flow", var.where, name)
            return ir.Element(var.ident, "flow", equation=equation, **common)
        value = ir.literal_number(equation)
        if value is None and _infinity(equation) is not None:
            value = _infinity(equation)
        if value is not None and var.points is None:
            return ir.Element(var.ident, "const", value=value, **common)
        # moniac marks a constant that an expression of constants computes; XMILE itself
        # has one kind of variable for constants and auxiliaries
        marked = var.node.get(f"{{{MONIAC_NAMESPACE}}}kind") == "const"
        kind = "const" if marked and var.points is None else "aux"
        return ir.Element(var.ident, kind, equation=equation, **common)

    def arrayed(self, var: _Variable, common: dict) -> ir.Element | None:
        """A variable with ``<dimensions>``: one equation for all its elements, or one
        ``<element subscript="a, b">`` for each."""
        name = var.node.get("name")
        common = {**common, "dims": tuple(d.ident for d in var.dims)}
        parts = self.children(var.node, "element")
        check_count(len(parts), MAX_LISTED, var.where, "parts")
        non_negative = var.tag == "flow" and self.flag(var, "flow")

        def wrap(equation: ir.Expr) -> ir.Expr:
            return ir.Call("MAX", (equation, ir.Number(0))) if non_negative else equation

        if non_negative:
            self.report.changed("non_negative_flow", var.where, name)
        kind = var.tag
        marked = var.node.get(f"{{{MONIAC_NAMESPACE}}}kind") == "const"
        if not parts:
            if len(self.children(var.node, "eqn")) > 1:  # no form of XMILE: do not guess
                self.report.skipped("array", var.where, name)
                return None
            listed = self.number_list(var)
            if listed is not None and kind in ("aux", "stock"):
                kind = "const" if kind == "aux" else kind
                return ir.Element(var.ident, kind, values=listed, **common)
            equation = self.equation(var, self.text(var.node, "eqn"))
            if equation is None:
                return None
            value = ir.literal_number(equation)
            if kind == "aux" and value is not None:
                return ir.Element(var.ident, "const", value=value, **common)
            kind = "const" if kind == "aux" and marked else kind
            return ir.Element(var.ident, kind, equation=wrap(equation), **common)
        cases: list[ir.Case] = []
        # the parts that moniac wrote for a whole dimension, and the elements they cover
        whole, covered = self.whole_parts(var, parts)
        for part in parts:
            if id(part) in whole:
                subs, equation = whole[id(part)]
                cases.append(ir.Case(subs, wrap(equation)))
                continue
            if id(part) in covered:
                continue  # an element of a part that is read already
            subs = self.part(var, part.get("subscript", ""))
            if self.child(part, "gf") is not None:
                self.report.skipped("array", var.where, name)
                return None
            self.once(part, "eqn", var.where, name)
            equation = self.equation(var, self.text(part, "eqn"))
            if equation is None:
                return None
            cases.append(ir.Case(subs, wrap(equation)))
        numbers = [ir.literal_number(c.equation) for c in cases]
        size = math.prod(len(d.elements) for d in var.dims)
        # the name of a dimension in an <element> stands for all of its elements: these and
        # the others have to be each element once
        sizes = {d.ident: len(d.elements) for d in var.dims}
        wide = [c for c in cases if not sizes.keys().isdisjoint(c.subs)]
        cells = sum(math.prod(sizes.get(s, 1) for s in c.subs) for c in cases)
        if len({c.subs for c in cases}) < len(cases) or (wide and cells != size and not whole):
            self.report.skipped("array", var.where, name)
            return None
        if kind in ("aux", "stock") and all(n is not None for n in numbers) and not whole:
            by_subs = dict(zip((c.subs for c in cases), numbers))
            # a subscript may be the name of a whole dimension; that is a part
            if len(by_subs) == size and not wide:
                every = itertools.product(*(d.elements for d in var.dims))
                values = tuple(float(by_subs[s] or 0.0) for s in every)
                kind = "const" if kind == "aux" else kind
                return ir.Element(var.ident, kind, values=values, **common)
        kind = "const" if kind == "aux" and marked else kind
        return ir.Element(var.ident, kind, cases=tuple(cases), **common)

    def whole_parts(
        self, var: _Variable, parts: list[ET.Element]
    ) -> tuple[dict[int, tuple[tuple[str, ...], ir.Expr]], set[int]]:
        """The parts of ``var`` that moniac wrote for a whole dimension.

        moniac writes such a part as the elements that every tool reads, each with its
        own equation, and marks the first of them with the part (``moniac:part``) and its
        equation (``moniac:eqn``). The attributes are used only where they say what the
        elements say: each element that a part covers is in the file once, belongs to
        that part alone, and its own ``<eqn>`` is the equation of the part for that
        element. Otherwise none of the attributes of the variable is used: its elements
        are read as every tool reads them, and the report says so.

        Returns the parts by the ``id`` of their first element, as subscripts and
        equation, and the ``id`` of every element that a part covers.
        """
        attribute = f"{{{MONIAC_NAMESPACE}}}part"
        heads = [p for p in parts if p.get(attribute) is not None]
        if not heads:
            return {}, set()
        whole: dict[int, tuple[tuple[str, ...], ir.Expr]] = {}
        covered: set[int] = set()
        try:
            if len(heads) > MAX_WHOLE_PARTS:
                raise XmileSyntaxError("too many parts")
            own: dict[tuple[str, ...], ET.Element] = {}
            for p in parts:
                subs = self.part(var, p.get("subscript", ""))
                if subs in own:
                    raise XmileSyntaxError("an element twice")
                own[subs] = p
            shape, idents = self.shapes, self.dim_idents
            self.where = var.where
            for head in heads:
                subs = self.part(var, head.get(attribute, ""))
                free = [d for s, d in zip(subs, var.dims) if s == d.ident]
                count = math.prod(len(d.elements) for d in free)
                if not free or count > len(parts) - len(covered):
                    raise XmileSyntaxError("a part without its elements")
                text = head.get(f"{{{MONIAC_NAMESPACE}}}eqn")
                equation = parse(text or "", self)
                check_depth(equation, var.where, shown_text(var.node.get("name", "")))
                for combo in itertools.product(*(d.elements for d in free)):
                    binding = dict(zip((d.ident for d in free), combo))
                    node = own.get(tuple(binding.get(s, s) for s in subs))
                    if node is None or id(node) in covered or self.child(node, "gf") is not None:
                        raise XmileSyntaxError("an element of two parts, or of none")
                    if node is not head and node.get(attribute) is not None:
                        raise XmileSyntaxError("a part inside a part")
                    bound = _bind(equation, binding, shape, idents)
                    if parse(self.text(node, "eqn") or "", self) != bound:
                        raise XmileSyntaxError("an element with another equation")
                    covered.add(id(node))
                if id(head) not in covered:
                    raise XmileSyntaxError("a part on an element of another part")
                whole[id(head)] = (subs, equation)
        except (XmileSyntaxError, UnknownFunction, BadArguments, ParseError):
            self.report.skipped("moniac_part", var.where, var.node.get("name"))
            return {}, set()
        return whole, covered

    def part(self, var: _Variable, text: str) -> tuple[str, ...]:
        """The subscripts of one ``<element>``: an element of each dimension, or in a
        part that moniac wrote (``moniac:part``) the name of the dimension for all."""
        written = [x.strip() for x in text.split(",")]
        subs: list[str] = []
        for item, dim in zip(written, var.dims):
            key = canonical(item)
            if key in dim.keys:
                subs.append(dim.keys[key])
            elif key == canonical(dim.name):
                subs.append(dim.ident)
        if len(subs) != len(var.dims) or len(written) != len(var.dims):
            detail = f"<element subscript={shown_text(text)!r}>"
            raise ParseError(msg("xmile_dim", where=var.where, detail=detail))
        return tuple(subs)

    def number_list(self, var: _Variable) -> tuple[float, ...] | None:
        """The numbers of an equation that lists one for each element (``1, 2, 3``, rows
        apart with ``;``), as some tools write a constant array; else None."""
        text = (self.text(var.node, "eqn") or "").strip().rstrip(";")
        marks = text.count(",") + text.count(";")
        size = math.prod(len(d.elements) for d in var.dims)
        if not marks or marks + 1 != size:
            return None
        # as many pieces as the variable has elements: counted before the list is made,
        # with the limit that the Vensim reader has for the numbers of one variable
        check_count(size, MAX_LISTED, var.where, "numbers")
        cells = [c.strip() for c in re.split(r"[,;]", text)]
        if not all(_NUMBER.fullmatch(c) for c in cells):
            return None
        return tuple(float(c) for c in cells)

    def as_flow(self, element: ir.Element) -> ir.Element:
        """An auxiliary or a constant as a flow: its numbers become equations."""
        if element.values:
            sizes = {d.ident: d.elements for d in self.dims.values()}
            every = itertools.product(*(sizes[d] for d in element.dims))
            cases = tuple(ir.Case(s, ir.Number(v)) for s, v in zip(every, element.values))
            return replace(element, kind="flow", cases=cases, values=())
        if element.cases:
            return replace(element, kind="flow")
        equation = element.equation
        if equation is None:
            equation = ir.Number(element.value if element.value is not None else 0.0)
        return replace(element, kind="flow", equation=equation, value=None)

    def negative_inflow(
        self, stock: _Variable, elements: dict[str, ir.Element], pulled: set[str]
    ) -> str | None:
        """The name of the first inflow of ``stock`` that can be negative, as the file
        writes it, or None: a flow in both directions or an auxiliary that the stock uses
        as a flow, unless its value is a number that is not negative and it is not one of
        ``pulled``, the outflows that a limit can take below zero."""
        for node in self.children(stock.node, "inflow"):
            flow = stock.scope.variables.get(canonical(node.text or ""))
            if flow is None or flow.ident not in elements:
                continue  # the entry flow_missing says so
            if flow.tag == "flow" and self.flag(flow, "flow"):
                continue
            if flow.ident not in pulled and _not_negative(elements[flow.ident]):
                continue
            return flow.node.get("name", "")
        return None

    def limit_outflows(self, taken: list[_Variable], elements: dict[str, ir.Element]) -> None:
        """Write the limit of every non-negative stock into the equations of its outflows.

        XMILE makes a stock non-negative through its outflows (sections 3.6.2, 4.8.4): in
        the order in which the stock lists them, which is their priority (4.2), each one
        takes at most what the stock holds for one time step, less what the outflows
        before it took, ``MIN(flow, stock / DT - earlier)``. A flow that goes one way only
        stays at zero or above, ``MAX(MIN(flow, ...), 0)``; a flow that drains two
        non-negative stocks is limited by both. Inflows are not counted, and an inflow
        that can be negative is limited by nothing: through it the stock can go below
        zero, which the report says. So does a stock that starts below zero, whose
        outflows in both directions the limit makes negative; another stock that one of
        them fills goes down. What the limits write is counted for the file before it
        is written, once for each element of a flow that has an equation of its own
        (:data:`moniac.io.arrays.MAX_WRITTEN`).
        """
        idents = {var.ident: var for var in taken}  # of the models, or of one macro
        limits: dict[str, list[tuple[_Variable, list[str], int]]] = {}
        stocks = [
            var
            for var in taken
            if elements.get(var.ident, _NONE).kind == "stock" and self.flag(var, "stock")
        ]
        # the outflows of a stock that can start below zero, as the file writes its
        # initial value: there the limit takes them below zero too
        pulled = {
            flow.ident
            for var in stocks
            if not _not_negative(elements[var.ident])
            for node in self.children(var.node, "outflow")
            if (flow := var.scope.variables.get(canonical(node.text or ""))) is not None
        }
        for var in stocks:
            name = var.node.get("name", "")
            outs: list[str] = []
            for node in self.children(var.node, "outflow"):
                flow = var.scope.variables.get(canonical(node.text or ""))
                if flow is not None and flow.ident in elements and flow.ident not in outs:
                    outs.append(flow.ident)
            negative = self.negative_inflow(var, elements, pulled)
            if negative is not None:
                self.report.skipped("non_negative_inflow", var.where, name, flow=negative)
            elif not outs:
                self.report.changed("non_negative_stock_free", var.where, name)
            dims = elements[var.ident].dims
            other = next((f for f in outs if elements[f].dims != dims), None)
            if other is not None:  # one flow for several elements, or the other way
                flow_name = idents[other].node.get("name", "")
                self.report.skipped("non_negative_dims", var.where, name, flow=flow_name)
                continue
            long = 0  # the characters of long names of the outflows before this one
            for i, flow in enumerate(outs):
                # the stock, DT, the outflows before this one and the operators between,
                # in every equation of the flow: one for each element that has its own
                parts = max(1, len(elements[flow].cases))
                self.budget.write((2 * i + 4) * parts, var.where)
                text = long + max(0, len(var.ident) - NAME_FREE)
                self.budget.write_text(text * parts, var.where)
                long += max(0, len(flow) - NAME_FREE)
                limits.setdefault(flow, []).append((var, outs, i))
        for flow, stocks in limits.items():
            var = idents[flow]
            element = elements[flow]
            uniflow = var.tag == "flow" and self.flag(var, "flow")
            shares = [(stock.ident, outs, i) for stock, outs, i in stocks]

            if element.cases:
                cases = tuple(
                    ir.Case(c.subs, _limited(c.equation, c.subs, shares, uniflow))
                    for c in element.cases
                )
                element = replace(element, cases=cases)
            else:
                assert element.equation is not None
                element = replace(
                    element, equation=_limited(element.equation, None, shares, uniflow)
                )
            shown = shown_text(var.node.get("name", ""))
            for tree in element.equations():
                check_depth(tree, var.where, shown)
            elements[flow] = element
            names = [s.node.get("name", "") for s, _, _ in stocks]
            listed = ", ".join(f"'{shown_text(n)}'" for n in names[:5])
            listed += f" (+{len(names) - 5})" if len(names) > 5 else ""
            self.report.changed(
                "non_negative_outflow", var.where, var.node.get("name"), stocks=listed
            )
        if limits and self.sim.method in ADAPTIVE and not self.method_told:
            # the limit holds DT, which a method with steps of its own cannot run
            self.method_told = True
            self.report.changed(
                "non_negative_method", self.method_where, None, method=self.sim.method
            )

    def flag(self, var: _Variable, kind: str) -> bool:
        own = self.mark(self.child(var.node, "non_negative"), var.where)
        return self.default_non_negative(kind, var.scope) if own is None else own

    def mark(self, node: ET.Element | None, where: str) -> bool | None:
        """The value of ``<non_negative>``: None when absent, False for ``false``, True
        for nothing or ``true``. Any other text counts as true, with an entry once for
        each such tag: the file may mean false (``0``, ``no``)."""
        value = _flag(node)
        if node is not None and id(node) not in self.marks:
            self.marks.add(id(node))
            text = (node.text or "").strip()
            if text.lower() not in ("", "true", "false"):
                place = f"{where}/non_negative"
                self.report.skipped("non_negative_text", place, None, text=shown_text(text))
        return value

    def attach(self, taken: list[_Variable], elements: dict[str, ir.Element]) -> None:
        """Connect the flows to the stocks that name them as ``<inflow>``/``<outflow>``."""
        ends: dict[str, dict[str, list[str]]] = {}  # flow -> {"in": stocks, "out": stocks}
        wheres = {var.ident: var.where for var in taken}
        for var in taken:
            if var.tag != "stock" or elements.get(var.ident, _NONE).kind != "stock":
                continue
            for tag, side in (("inflow", "in"), ("outflow", "out")):
                for node in self.children(var.node, tag):
                    key = canonical(node.text or "")
                    flow = var.scope.variables.get(key)
                    if flow is None or flow.ident not in elements:
                        self.report.skipped(
                            "flow_missing", f"{var.where}/{tag}", var.node.get("name"),
                            flow=(node.text or "").strip(),
                        )  # fmt: skip
                        continue
                    ends.setdefault(flow.ident, {"in": [], "out": []})[side].append(var.ident)
        for flow, sides in ends.items():
            element = elements[flow]
            if element.kind != "flow":  # an auxiliary or a constant used as a flow
                element = self.as_flow(element)
                self.report.changed("aux_as_flow", wheres[flow], flow)
            if len(sides["in"]) <= 1 and len(sides["out"]) <= 1:
                element = replace(
                    element,
                    target=sides["in"][0] if sides["in"] else None,
                    source=sides["out"][0] if sides["out"] else None,
                )
            else:  # one flow on several stocks: the stocks name it
                for side, attr in (("in", "inflows"), ("out", "outflows")):
                    for stock in sides[side]:
                        s = elements[stock]
                        elements[stock] = replace(s, **{attr: (*getattr(s, attr), flow)})
            elements[flow] = element
        self.limit_outflows(taken, elements)


def _bind(
    expr: ir.Expr, binding: dict[str, str], shape: dict[str, tuple[str, ...]], dims: set[str]
) -> ir.Expr:
    """``expr`` for one element, as :func:`moniac.to_xmile` writes it: the dimensions of
    ``binding`` become its elements. ``shape`` has the dimensions of each variable."""

    def one(node: ir.Expr) -> ir.Expr:
        if isinstance(node, ir.Name) and shape.get(node.id):
            node = ir.Subscript(node, shape[node.id], ())
        if not isinstance(node, ir.Subscript):
            return node
        subs = tuple(s if s in node.reduce else binding.get(s, s) for s in node.subs)
        if all(s in dims for s in subs) and not node.reduce:
            return node.value  # as before: every dimension by its name
        return ir.Subscript(node.value, subs, node.reduce)

    return map_references(expr, one)


# an element that is none, for a variable whose element was left out
_NONE = ir.Element("", "aux")


def _ordered(found: list[str], given: str | None) -> list[str]:
    """The ports ``found`` in the order that ``moniac:inputs`` or ``moniac:outputs``
    gives, which moniac writes; those it does not name after them, in the file's order."""
    if not given:
        return found
    place: dict[str, int] = {}
    for i, name in enumerate(given.split(",")):
        place.setdefault(name.strip(), i)
    return sorted(found, key=lambda name: place.get(name, len(place)))


def _strange_path(element: ir.Element, names: set[str]) -> str | None:
    """A name with a dot in the equations of ``element`` that is no variable and no table
    of the file (``names``), or None. In moniac a dot is the path of a member of a
    module: a qualified name of the file becomes the path of the variable that it names,
    and nothing else may have a dot."""
    trees = [element.equation, element.rate, *(case.equation for case in element.cases)]
    for tree in trees:
        for node in ir.walk(tree) if tree is not None else ():
            if isinstance(node, ir.Name) and "." in node.id and node.id not in names:
                return node.id
            if isinstance(node, ir.Call) and "." in node.func and node.func not in names:
                return node.func
    return None


def _limited(
    eq: ir.Expr,
    subs: tuple[str, ...] | None,
    shares: list[tuple[str, list[str], int]],
    uniflow: bool,
) -> ir.Expr:
    """The equation ``eq`` of an outflow with the limit of each non-negative stock that it
    drains: ``shares`` has the stock, its outflows and the place of this one among them.
    ``subs`` are the subscripts of a part of an arrayed flow, None for one equation for
    all its elements. A flow that goes one way only was read as ``MAX(flow, 0)``, which
    goes around the limits."""

    def ref(name: str) -> ir.Expr:
        return ir.Name(name) if subs is None else ir.Subscript(ir.Name(name), subs, ())

    if uniflow and isinstance(eq, ir.Call) and eq.func == "MAX":
        eq = eq.args[0]
    for stock, outs, i in shares:
        room: ir.Expr = ir.Binary("/", ref(stock), ir.Name("dt"))
        if i:
            room = ir.Binary("-", room, _sum([ref(f) for f in outs[:i]]))
        eq = ir.Call("MIN", (eq, room))
    return ir.Call("MAX", (eq, ir.Number(0))) if uniflow else eq


def _sum(terms: list[ir.Expr]) -> ir.Expr:
    """The sum of terms: in a row for a few, as a balanced tree for many, so that it
    is no deeper than a row of terms may be (:data:`moniac.io.arrays.MAX_ROW`)."""
    if len(terms) <= 16:
        return functools.reduce(lambda a, b: ir.Binary("+", a, b), terms)
    while len(terms) > 1:
        pairs = zip(terms[::2], terms[1::2])
        joined: list[ir.Expr] = [ir.Binary("+", a, b) for a, b in pairs]
        terms = joined + terms[len(joined) * 2 :]
    return terms[0]


def _not_negative(element: ir.Element) -> bool:
    """Whether every value of ``element``, or of the initial value of a stock, is a number
    that is not negative as the file writes it. An expression may be negative."""
    if element.cases:
        return False
    if element.values:
        return all(v >= 0 for v in element.values)
    if element.equation is None:
        return element.value is not None and element.value >= 0
    number = ir.literal_number(element.equation)
    return number is not None and number >= 0


def _infinity(expr: ir.Expr) -> float | None:
    """The value of ``INF`` or ``-INF``, else None."""
    if expr == ir.Name("INF"):
        return float("inf")
    if expr == ir.Unary("-", ir.Name("INF")):
        return float("-inf")
    return None


def _flag(node: ET.Element | None) -> bool | None:
    """The value of ``<non_negative>``: None when absent, False for ``false``."""
    if node is None:
        return None
    return (node.text or "").strip().lower() != "false"


def _markup(text: str) -> bool:
    """Whether ``text`` is a document and not the path of one: a document has a tag."""
    return "<" in text or "\n" in text or "\r" in text


def read_xmile(
    path_or_text: str | PathLike[str] | bytes = NOT_GIVEN,  # type: ignore[assignment]
    name: str | None = None,
    *,
    text: str | bytes | None = None,
    strict: bool = False,
) -> Model:
    """Read an XMILE model (``.xmile``, or Stella's ``.stmx``), from a path or from text.

    ``path_or_text`` is the path of a file. A string with a tag (``<``) or of several
    lines is read as the text of a model, and bytes as the contents of a file; any other
    string is always a path, whatever files exist. Pass text that comes from somewhere
    else (a form, a message, another program) as ``text=``: it is then never used as a
    path.

    The model is called ``name``, or else after the file (``teacup`` for
    ``teacup.xmile``); text gets ``xmile_model``. The name in the file's header becomes
    the model's title.

    What the reader skipped or changed is in ``model.meta["import"]``, a dictionary with
    ``format`` and ``entries``; each entry has ``action`` (``"skipped"``, ``"changed"``
    or ``"ignored"``), ``what``, ``where`` (an XML path), ``name`` and ``message``.
    Modules and macros become modules and macros of moniac; a module of another file,
    conveyors, queues and arrayed graphical functions are skipped. A non-negative stock
    limits its outflows: each takes at most what the stock holds for one time step, less
    what the outflows that the stock lists before it take, and the reader writes that
    limit into their equations. With ``strict=True`` a skipped part raises
    :class:`~moniac.ParseError` instead. A function that moniac lacks is always an error
    that names it.
    """
    raw, path = read_source(
        path_or_text, text, reader="read_xmile", is_text=_markup, no_file="xmile_no_file"
    )
    root = parse_xml(raw)
    if _local(root.tag) != "xmile":
        raise ParseError(msg("xmile_root", tag=_local(root.tag)))
    report = ImportReport("xmile", strict=strict)
    reader = _Reader(root, report)
    with not_too_deep(ParseError):
        model_ir = reader.read()
        report.check()
        header = reader.child(root, "header")
        title = reader.text(header, "name") if header is not None else None
        meta: dict = {"import": report.as_meta()}
        model_name = name or (path.stem.split(".")[0] if path is not None else "xmile_model")
        if title and title != model_name:
            meta = {"title": title, **meta}
        model = from_ir(replace(model_ir, name=model_name, meta=meta))
    if path is not None:
        model.path = path.resolve()
    return model
