"""Read XMILE models (``.xmile``, and ``.stmx`` and ``.itmx`` as Stella writes them).

XMILE 1.0 is the OASIS standard for exchanging system dynamics models. The reader takes
stocks, flows (in one direction or both), auxiliaries, graphical functions, units,
documentation and the simulation settings, and maps the standard functions that moniac
has onto moniac's names (:mod:`moniac.io.xmile_functions`).

Not read: arrays, modules and macros, conveyors and queues, non-negative stocks, discrete
graphical functions and the diagram. Each of these becomes an entry of the import report
in ``model.meta["import"]`` (:mod:`moniac.io.report`), and ``strict=True`` raises an error
instead of leaving a part of the model out. A function that moniac lacks is always an
error, which names the function.

The file is read as data: its XML is parsed without entities or a document type, and its
equations by a parser of their own (:mod:`moniac.io.xmile_expr`); nothing in the file is
evaluated.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, replace
from os import PathLike

from .. import ir
from ..core.integrator import METHODS as MONIAC_METHODS
from ..core.lowering import from_ir
from ..core.model import Model
from ..errors import ParseError
from ..i18n import msg
from .naming import canonical, identifier
from .report import ImportReport
from .source import NOT_GIVEN, read_source
from .xmile_expr import ArrayError, ModuleError, XmileSyntaxError, parse
from .xmile_functions import MONIAC_NAMESPACE, BadArguments, UnknownFunction, read_call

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
_PREFIX = re.compile(rb"[<\s]([A-Za-z_][\w.-]*):[A-Za-z_]")
_NUMBER = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _namespace(tag: str) -> str:
    return tag[1:].split("}", 1)[0] if tag.startswith("{") else ""


_ENCODING = re.compile(rb"^(\s*<\?xml[^>]*?)\s+encoding=([\"'])[^\"']*\2")


def _one_byte_markup(data: bytes) -> bytes:
    """``data`` in an encoding that writes every character of markup as its ASCII byte.

    The XML parser reads UTF-16 as well, with or without a byte-order mark, and in
    UTF-16 a search of the bytes for a document type finds nothing. A document in
    UTF-16 is therefore decoded here and goes on as UTF-8, without the encoding that its
    first line names. No other document holds a zero byte among its first four.
    """
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        encoding = "utf-16"
    elif b"\x00" in data[:4]:
        encoding = "utf-16-be" if data[:1] == b"\x00" else "utf-16-le"
    else:
        return data
    try:
        text = data.decode(encoding)
    except UnicodeDecodeError as exc:
        raise ParseError(msg("xmile_xml", error=str(exc))) from None
    return _ENCODING.sub(rb"\1", text.encode("utf-8"))


def parse_xml(data: bytes) -> ET.Element:
    """The root element of an XMILE document.

    A document type or an entity declaration is refused: a model file needs neither, and
    both can make a parser read other files or use unbounded memory. Stella and Vensim's
    converter write the prefix ``isee:`` without declaring it; such prefixes are declared
    here so the document parses.
    """
    data = _one_byte_markup(data)
    if re.search(rb"<!(DOCTYPE|ENTITY)", data, re.IGNORECASE):
        raise ParseError(msg("xmile_doctype"))
    try:
        return ET.fromstring(data)  # noqa: S314 - no DTD or entities, checked above
    except ET.ParseError as first:
        prefixes = {m.group(1) for m in _PREFIX.finditer(data)} - {b"xml", b"xmlns"}
        declared = set(re.findall(rb"xmlns:([\w.-]+)\s*=", data))
        missing = sorted(prefixes - declared)
        root = re.search(rb"<xmile\b", data)
        if not missing or root is None:
            raise ParseError(msg("xmile_xml", error=str(first))) from None
        extra = b"".join(b' xmlns:%s="urn:moniac:undeclared:%s"' % (p, p) for p in missing)
        patched = data[: root.end()] + extra + data[root.end() :]
        try:
            return ET.fromstring(patched)  # noqa: S314 - as above
        except ET.ParseError as second:
            raise ParseError(msg("xmile_xml", error=str(second))) from None


@dataclass
class _Variable:
    """One child of ``<variables>`` that the reader takes."""

    node: ET.Element
    tag: str
    key: str  # canonical name
    ident: str
    where: str
    points: tuple[tuple[float, float], ...] | None = None
    gf_type: str = "continuous"


class _Reader:
    def __init__(self, root: ET.Element, report: ImportReport):
        self.root = root
        self.ns = _namespace(root.tag)
        self.report = report
        self.variables: dict[str, _Variable] = {}
        self.macros: set[str] = set()
        self.current = ""  # the element being read, for error messages
        self.where = ""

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

    def number(self, node: ET.Element, tag: str, where: str) -> float | None:
        text = self.text(node, tag)
        if text is None:
            return None
        if not _NUMBER.fullmatch(text):
            raise ParseError(msg("xmile_number", where=f"{where}/{tag}", text=text))
        return float(text)

    # ---- settings -------------------------------------------------------
    def settings(self) -> ir.Settings:
        specs = self.child(self.root, "sim_specs")
        where = "/xmile/sim_specs"
        if specs is None:  # the standard also allows it inside the root model
            specs = self.child(self.model, "sim_specs")
            where = "/xmile/model/sim_specs"
        if specs is None:
            return ir.Settings()
        start = self.number(specs, "start", where)
        stop = self.number(specs, "stop", where)
        dt = self.number(specs, "dt", where)
        dt_node = self.child(specs, "dt")
        if dt and dt_node is not None and dt_node.get("reciprocal", "").lower() == "true":
            dt = 1.0 / dt
        # "gear, rk4" names a method and the one to fall back on
        written = [m.strip().lower() for m in specs.get("method", "euler").split(",")]
        method = next((METHODS[m] for m in written if m in METHODS), None)
        if method is None:
            method = "euler"
            self.report.changed("method", where, None, method=specs.get("method", ""))
        saveper = None
        for key, value in specs.attrib.items():
            if _local(key) in ("saveper", "save_interval") and _NUMBER.fullmatch(value.strip()):
                saveper = float(value)
        return ir.Settings(
            start=0.0 if start is None else start,
            stop=100.0 if stop is None else stop,
            dt=1.0 if dt is None else dt,
            saveper=saveper if saveper and saveper != dt else None,
            method=method,
            time_unit=specs.get("time_units") or None,
        )

    def default_non_negative(self, kind: str) -> bool:
        """Whether ``<behavior>`` makes every stock or every flow non-negative."""
        for parent in (self.model, self.root):  # the model's own setting comes first
            behavior = self.child(parent, "behavior")
            if behavior is None:
                continue
            section = self.child(behavior, kind)
            own = None if section is None else _flag(self.child(section, "non_negative"))
            result = _flag(self.child(behavior, "non_negative")) if own is None else own
            if result is not None:
                return result
        return False

    # ---- the model ------------------------------------------------------
    def root_model(self) -> ET.Element:
        models = self.children(self.root, "model")
        if not models:
            raise ParseError(msg("xmile_no_model"))
        main = next((m for m in models if not m.get("name")), models[0])
        for i, other in enumerate(models, start=1):
            if other is not main:
                name = other.get("name")
                self.report.skipped("module", f"/xmile/model[{i}]", name)
        for macro in self.children(self.root, "macro"):
            name = macro.get("name", "")
            self.macros.add(canonical(name))
            self.report.skipped("macro", f"/xmile/macro[@name='{name}']", name)
        return main

    def collect(self, model: ET.Element) -> list[_Variable]:
        """The variables the reader takes, in file order; the rest go to the report."""
        box = self.child(model, "variables")
        base = "/xmile/model/variables"
        legacy = box is None  # drafts of XMILE put the variables directly into <model>
        if box is None:
            box, base = model, "/xmile/model"
        if self.child(model, "views") is not None:
            self.report.ignored("layout", "/xmile/model/views")
        used: set[str] = set()
        taken: list[_Variable] = []
        for node in self.children(box):
            tag = _local(node.tag)
            name = node.get("name", "")
            where = f"{base}/{tag}[@name='{name}']"
            if tag == "group" or (legacy and tag not in ("stock", "flow", "aux", "gf", "module")):
                continue
            if tag == "module":
                self.report.skipped("module", where, name)
            elif tag not in ("stock", "flow", "aux", "gf"):
                self.report.skipped("element", where, name, tag=tag)
            elif self.child(node, "dimensions") is not None:
                self.report.skipped("array", where, name)
            elif self.child(node, "conveyor") is not None or self.child(node, "queue") is not None:
                self.report.skipped("conveyor", where, name)
            elif canonical(name) in _CONTROL and tag == "aux":
                self.control(node, canonical(name), where, name)
            elif canonical(name) in self.variables:
                raise ParseError(msg("xmile_duplicate", where=where, name=name))
            else:
                key = canonical(name)
                ident = identifier(name, used)
                var = _Variable(node, tag, key, ident, where)
                if ident != name.strip():
                    self.report.changed("name", where, name, ident=ident)
                self.variables[key] = var
                taken.append(var)
        return taken

    def control(self, node: ET.Element, key: str, where: str, name: str) -> None:
        """A variable that repeats a setting of the run (``TIME STEP`` and the like).

        Vensim's converter keeps these as auxiliaries; in moniac they are reserved names
        whose values come from the settings, so the variable is dropped.
        """
        text = self.text(node, "eqn") or ""
        number = float(text) if _NUMBER.fullmatch(text) else None
        s = self.sim
        setting = {
            "time step": s.dt,
            "initial time": s.start,
            "final time": s.stop,
            "saveper": s.saveper if s.saveper is not None else s.dt,
        }[key]
        same = number == setting if number is not None else canonical(text) in _CONTROL
        if same:
            self.report.changed("control", where, name, setting=_CONTROL[key])
        else:
            self.report.skipped("control_value", where, name, setting=_CONTROL[key], text=text)

    # ---- equations ------------------------------------------------------
    def name(self, text: str, quoted: bool) -> ir.Expr:
        key = canonical(text)
        if key in self.variables:
            return ir.Name(self.variables[key].ident)
        if not quoted:
            if text.lower() in _BUILTIN_NAMES:
                return ir.Name(_BUILTIN_NAMES[text.lower()])
            if text.lower() == "moniac.saveper":
                return ir.Name("saveper")
            if "." in text:
                raise ModuleError(text)
        if key in _CONTROL:
            return ir.Name(_CONTROL[key])
        return ir.Name(identifier(text, set()))  # undefined: the compiler reports it

    def call(self, text: str, args: tuple[ir.Expr, ...]) -> ir.Expr:
        key = canonical(text)
        if text.upper() == "LOOKUP" and len(args) == 2 and key not in self.variables:
            table = args[0]
            target = next((v for v in self.variables.values() if ir.Name(v.ident) == table), None)
            if target is None:
                raise BadArguments("LOOKUP", "the first argument names no graphical function")
            return self.lookup(target, args[1:])
        var = self.variables.get(key)
        if var is not None and (var.tag == "gf" or var.points is not None):
            return self.lookup(var, args)  # a variable that is no table leaves the function
        if key in self.macros:
            raise ParseError(msg("xmile_macro_call", where=self.where, name=text))
        if "." in text and not text.lower().startswith(("std.", "moniac.")):
            raise ModuleError(text)
        return read_call(text, args)

    def lookup(self, var: _Variable, args: tuple[ir.Expr, ...]) -> ir.Expr:
        """A call of a graphical function, or of a variable that has one of its own."""
        if len(args) != 1:
            raise BadArguments(var.ident, f"{len(args)} arguments")
        if var.tag == "gf":
            return ir.Call(var.ident, args)
        if var.points is None or var.gf_type != "continuous":
            raise BadArguments(var.ident, "not a graphical function")
        return ir.Call("WITH_LOOKUP", (args[0], ir.Points(var.points)))

    def equation(self, var: _Variable, text: str | None) -> ir.Expr | None:
        """The IR of an equation of ``var``; None when the variable has to be skipped."""
        if text is None:
            self.report.skipped("no_equation", var.where, var.node.get("name"))
            return None
        self.where = var.where
        try:
            return parse(text, self)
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
                msg("xmile_equation", where=var.where, text=text, error=str(exc))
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
            try:
                lo, hi = float(scale.get("min", "")), float(scale.get("max", ""))
            except ValueError:
                raise ParseError(msg("xmile_gf", where=where, detail="<xscale>")) from None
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
        cells = [c.strip() for c in node.text.split(sep) if c.strip()]
        if not all(_NUMBER.fullmatch(c) for c in cells):
            raise ParseError(msg("xmile_gf", where=where, detail=f"<{tag}>"))
        return [float(c) for c in cells]

    # ---- elements -------------------------------------------------------
    def read(self) -> ir.Model:
        self.model = self.root_model()
        self.sim = self.settings()
        taken = self.collect(self.model)
        for var in taken:
            gf = var.node if var.tag == "gf" else self.child(var.node, "gf")
            if gf is not None:
                self.graphical(var, gf)
        elements: dict[str, ir.Element] = {}
        for var in taken:
            element = self.element(var)
            if element is not None:
                elements[var.ident] = element
        self.attach(taken, elements)
        return ir.Model("xmile_model", self.sim, tuple(elements.values()))

    def common(self, var: _Variable) -> dict:
        doc = self.text(var.node, "doc")
        return {"unit": self.text(var.node, "units"), "doc": doc}

    def element(self, var: _Variable) -> ir.Element | None:
        name = var.node.get("name")
        common = self.common(var)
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
        equation = self.equation(var, self.text(var.node, "eqn"))
        if equation is None:
            return None
        if var.tag == "stock":
            if self.flag(var, "stock"):
                if self.can_fall(var):
                    self.report.skipped("non_negative_stock", var.where, name)
                else:
                    self.report.changed("non_negative_stock_free", var.where, name)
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

    def can_fall(self, stock: _Variable) -> bool:
        """Whether a flow can lower ``stock``: it has an outflow, or an inflow that may
        be negative. A non-negative stock that nothing can lower needs no limit."""
        if self.children(stock.node, "outflow"):
            return True
        for node in self.children(stock.node, "inflow"):
            flow = self.variables.get(canonical(node.text or ""))
            if flow is None or flow.tag != "flow" or not self.flag(flow, "flow"):
                return True
        return False

    def flag(self, var: _Variable, kind: str) -> bool:
        own = _flag(self.child(var.node, "non_negative"))
        return self.default_non_negative(kind) if own is None else own

    def attach(self, taken: list[_Variable], elements: dict[str, ir.Element]) -> None:
        """Connect the flows to the stocks that name them as ``<inflow>``/``<outflow>``."""
        ends: dict[str, dict[str, list[str]]] = {}  # flow -> {"in": stocks, "out": stocks}
        for var in taken:
            if var.tag != "stock" or var.ident not in elements:
                continue
            for tag, side in (("inflow", "in"), ("outflow", "out")):
                for node in self.children(var.node, tag):
                    key = canonical(node.text or "")
                    flow = self.variables.get(key)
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
                equation = element.equation
                if equation is None:
                    equation = ir.Number(element.value if element.value is not None else 0.0)
                element = replace(element, kind="flow", equation=equation, value=None)
                where = next(v.where for v in taken if v.ident == flow)
                self.report.changed("aux_as_flow", where, flow)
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
    Arrays, modules, macros, conveyors and non-negative stocks are skipped. With
    ``strict=True`` a skipped part raises :class:`~moniac.ParseError` instead. A function
    that moniac lacks is always an error that names it.
    """
    raw, path = read_source(
        path_or_text, text, reader="read_xmile", is_text=_markup, no_file="xmile_no_file"
    )
    # text is Unicode already, whatever encoding its first line names
    data = _ENCODING.sub(rb"\1", raw.encode("utf-8")) if isinstance(raw, str) else raw
    root = parse_xml(data)
    if _local(root.tag) != "xmile":
        raise ParseError(msg("xmile_root", tag=_local(root.tag)))
    report = ImportReport("xmile", strict=strict)
    reader = _Reader(root, report)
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
