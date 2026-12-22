"""Write a model as XMILE 1.0.

The document holds the simulation settings and one variable per element: stocks with
their flows, auxiliaries, constants (auxiliaries with a number for an equation) and
graphical functions, with units and descriptions. Reading it back with
:func:`moniac.read_xmile` gives a model with the same results.

What XMILE has no place for:

- The front matter of a model file other than its title: labels, references and thought
  experiments are not written, and of a description in several languages only one is.
- A stock defined by a net rate (``INTEG(rate, initial)``) gets a flow of its own, named
  after the stock with ``_net_flow`` at the end, because an XMILE stock changes only
  through flows.
- A table inside an equation (``WITH_LOOKUP`` that is not the whole equation) becomes a
  graphical function of its own, named after the element with ``_table`` at the end.
- XMILE has one kind of variable for constants and auxiliaries. A constant is written
  as an auxiliary; one that an expression computes carries the attribute
  ``moniac:kind="const"``, which keeps it a constant when moniac reads the document.
- A data variable with values becomes an auxiliary: a number, or a graphical function of
  time. One whose values come at run time cannot be written.
- Functions of moniac that XMILE lacks are written in the namespace ``moniac``
  (:mod:`moniac.io.xmile_functions`); other tools will not know them.
- No diagram is written: the tool that opens the file lays the model out.

A model with dimensions is written with ``<dimensions>`` and arrayed variables. A
variable with dimensions is always written with its subscripts (``population[region]``),
and a subscript marked for ``SUM``, ``PROD``, ``VMIN`` or ``VMAX`` as ``*``; ``VMIN`` and
``VMAX`` are the ``MIN`` and ``MAX`` of XMILE with one argument. Values and equations for
parts become one ``<element>`` for each element of the variable. A part that an equation
defines for a whole dimension is written out for every element, and the first of them
carries the part as moniac holds it (``moniac:part``, ``moniac:eqn``), so that moniac
reads the same model back and other tools read the elements.

Names in XMILE do not distinguish case, so a model with two names that differ only in
case cannot be written. The same holds for the dimensions and for the elements of one
dimension, where a blank and an underscore are the same character too.
"""

from __future__ import annotations

import itertools
import re
from collections.abc import Callable
from os import PathLike
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

from .. import ir
from .._version import __version__
from ..core.dims import check_dims, not_too_deep, shown_names, shown_text
from ..core.expr import reserved_kind
from ..core.integrator import ADAPTIVE
from ..core.model import Model
from ..errors import ModelError
from ..i18n import msg
from .naming import canonical
from .xmile_expr import RESERVED_WORDS, Writer, map_references, number_text
from .xmile_functions import MONIAC_NAMESPACE, NAMESPACE, STANDARD_NAMES, write_call

_METHOD_NAMES = {"euler": "Euler", "rk2": "RK2", "rk4": "RK4"}
_RESERVED_TEXT = {
    "time": "TIME",
    "dt": "DT",
    "t0": "STARTTIME",
    "t1": "STOPTIME",
    "saveper": "moniac.saveper",
    "pi": "PI",
    "inf": "INF",
}


def _doc(text: ir.Text | None) -> str | None:
    """One text of a description: the English one when it has several languages."""
    if text is None or isinstance(text, str):
        return text
    return text.get("en") or next(iter(text.values()), None)


def _unique(base: str, taken: set[str]) -> str:
    name, i = base, 2
    while name.lower() in taken:
        name, i = f"{base}_{i}", i + 1
    taken.add(name.lower())
    return name


_PLAIN_LABEL = re.compile(r"[A-Za-z_][A-Za-z_0-9]*|[0-9]+")


class _Document:
    """Builds the text of one XMILE document from a model's IR.

    ``mark`` is how a subscript over which a function runs is written: ``*`` in XMILE,
    and the name of the dimension with ``!`` for PySD, whose reader knows no ``*``.
    """

    def __init__(self, model: Model, mark: str = "*", reserved: dict[str, str] | None = None):
        self.reserved = {**_RESERVED_TEXT, **(reserved or {})}
        self.model = model
        self.mark = mark
        self.ir = model.to_ir()
        if self.ir.dims:  # the parts of a variable are written out for single elements
            check_dims(self.ir)
        self.names = {e.name for e in self.ir}
        self.taken = {n.lower() for n in self.names}
        if len(self.taken) != len(self.names):
            seen: dict[str, str] = {}
            for n in sorted(self.names):
                if n.lower() in seen:
                    raise ModelError(msg("xmile_case", first=seen[n.lower()], second=n))
                seen[n.lower()] = n
        self.lookups = {e.name for e in self.ir if e.kind == "lookup"}
        self.fixed_step = self.ir.settings.method not in ADAPTIVE
        self.dims = {d.name: d.elements for d in self.ir.dims}
        self.shape = {e.name: e.dims for e in self.ir if e.dims}
        self.check_dims()
        self.writer = Writer(self.name, self.call, self.subscript)
        self.tables: list[str] = []  # graphical functions made from tables in equations
        self.owner = ""

    def check_dims(self) -> None:
        """Names of XMILE do not distinguish case, nor a blank from an underscore."""
        seen = {n.lower(): n for n in self.names}
        for dim, elements in self.dims.items():
            if dim.lower() in seen:
                raise ModelError(msg("xmile_case", first=seen[dim.lower()], second=dim))
            seen[dim.lower()] = dim
            labels = {canonical(dim): dim}
            for label in elements:
                key = canonical(label)
                if key in labels:
                    raise ModelError(msg("xmile_case", first=labels[key], second=label))
                labels[key] = label
        self.taken |= {d.lower() for d in self.dims}

    # ---- equations ------------------------------------------------------
    def name(self, name: str) -> str:
        """A name in an equation; a variable with dimensions comes with its subscripts."""
        if name in self.shape:
            return f"{self.plain(name)}[{', '.join(self.plain(d) for d in self.shape[name])}]"
        return self.plain(name)

    def label(self, label: str) -> str:
        """An element of a dimension as a subscript in an equation."""
        plain = _PLAIN_LABEL.fullmatch(label) and label.lower() not in RESERVED_WORDS
        return label if plain else f'"{label}"'

    def subscript(self, node: ir.Subscript) -> str:
        """``x[a, region]``: the subscripts in the order of the dimensions of ``x``."""
        name = node.value.id
        items = []
        for dim in self.shape.get(name, ()):
            picked = next((s for s in node.subs if s != dim and s in self.dims[dim]), None)
            if picked is not None:
                items.append(self.label(picked))
            elif dim in node.reduce:
                items.append(self.mark.replace("{dim}", self.plain(dim)))
            else:
                items.append(self.plain(dim))
        return f"{self.plain(name)}[{', '.join(items)}]"

    def bind(self, expr: ir.Expr, binding: dict[str, str]) -> ir.Expr:
        """``expr`` for one element: the dimensions of ``binding`` become its elements."""

        def one(node: ir.Expr) -> ir.Expr:
            if isinstance(node, ir.Name) and node.id in self.shape:
                node = ir.Subscript(node, self.shape[node.id], ())
            if not isinstance(node, ir.Subscript):
                return node
            subs = tuple(s if s in node.reduce else binding.get(s, s) for s in node.subs)
            if all(s in self.dims for s in subs) and not node.reduce:
                return node.value  # as before: every dimension by its name
            return ir.Subscript(node.value, subs, node.reduce)

        return map_references(expr, one)

    def plain(self, name: str) -> str:
        if "." in name:  # the path of a member of a module: XMILE gets no such name
            raise ModelError(msg("xmile_modules", names=name))
        if name not in self.names:
            kind = reserved_kind(name)
            if kind is not None:
                return self.reserved[kind]
        reserved = name.lower() in RESERVED_WORDS or name.lower() in STANDARD_NAMES
        return f'"{name}"' if reserved else name

    def call(self, call: ir.Call, write: Callable[[ir.Expr], str]) -> str:
        if call.func.upper() == "WITH_LOOKUP" and len(call.args) == 2:
            table = call.args[1]
            if isinstance(table, ir.Points):
                name = _unique(f"{self.owner}_table", self.taken)
                self.tables.append(self.gf(name, table.points))
                return f"{name}({write(call.args[0])})"
        args = [write(a) for a in call.args]
        if call.func in self.lookups:
            return f"{self.plain(call.func)}({', '.join(args)})"
        if call.func in ("SUM", "PROD", "VMIN", "VMAX") and len(args) == 1:
            # the array functions of XMILE (3.7.1): MIN and MAX of one array are VMIN, VMAX
            return f"{call.func.removeprefix('V')}({args[0]})"
        return write_call(
            call,
            args,
            fixed_step=self.fixed_step,
            dt=self.reserved["dt"],
            repeat=self.writer.repeat,
        )

    def equation(self, owner: str, expr: ir.Expr) -> str:
        self.owner = owner
        return self.writer.text(expr)

    # ---- elements -------------------------------------------------------
    def gf(
        self,
        name: str | None,
        points: tuple[tuple[float, float], ...],
        extrapolate: bool = False,
        indent: str = "      ",
    ) -> str:
        attrs = "" if name is None else f" name={quoteattr(name)}"
        if extrapolate:
            attrs += ' type="extrapolate"'
        xs = ",".join(number_text(float(x)) for x, _ in points)
        ys = ",".join(number_text(float(y)) for _, y in points)
        return (
            f"{indent}<gf{attrs}>\n{indent}  <xpts>{xs}</xpts>\n"
            f"{indent}  <ypts>{ys}</ypts>\n{indent}</gf>"
        )

    def variable(self, tag: str, e: ir.Element, body: list[str]) -> str:
        # XMILE has no constants; the mark keeps a computed constant one when moniac
        # reads the document back, and other tools ignore it
        computed = e.kind == "const" and e.value is None and not e.values
        mark = ' moniac:kind="const"' if computed else ""
        lines = [f"      <{tag} name={quoteattr(e.name)}{mark}>"]
        doc = _doc(e.doc)
        if doc:
            lines.append(f"        <doc>{escape(doc)}</doc>")
        if e.dims:
            lines.append("        <dimensions>")
            lines += [f"          <dim name={quoteattr(d)}/>" for d in e.dims]
            lines.append("        </dimensions>")
        lines += body
        if e.unit:
            lines.append(f"        <units>{escape(e.unit)}</units>")
        lines.append(f"      </{tag}>")
        return "\n".join(lines)

    def eqn(self, owner: str, expr: ir.Expr) -> list[str]:
        """``<eqn>``, and ``<gf>`` when the whole equation looks its value up in a table."""
        if (
            isinstance(expr, ir.Call)
            and expr.func.upper() == "WITH_LOOKUP"
            and len(expr.args) == 2
            and isinstance(expr.args[1], ir.Points)
        ):
            text = escape(self.equation(owner, expr.args[0]))
            return [
                f"        <eqn>{text}</eqn>",
                self.gf(None, expr.args[1].points, False, " " * 8),
            ]
        return [f"        <eqn>{escape(self.equation(owner, expr))}</eqn>"]

    def body(self, e: ir.Element, expr: ir.Expr | None) -> list[str]:
        """The equation of ``e``: ``<eqn>``, or one ``<element>`` for each element of a
        variable that has values or parts."""
        if not e.dims:
            assert expr is not None
            return self.eqn(e.name, expr)
        if not e.values and not e.cases:
            assert expr is not None
            return [f"        <eqn>{escape(self.equation(e.name, expr))}</eqn>"]
        lists = [self.dims[d] for d in e.dims]
        lines: list[str] = []

        def element(subs: tuple[str, ...], text: str, hint: str = "") -> None:
            # PySD splits the attribute at each comma and keeps a blank after it
            written = (", " if self.mark == "*" else ",").join(subs)
            lines.append(f"        <element subscript={quoteattr(written)}{hint}>")
            lines.append(f"          <eqn>{escape(text)}</eqn>")
            lines.append("        </element>")

        for subs, value in zip(itertools.product(*lists), e.values):
            element(subs, number_text(value))
        for case in e.cases:
            free = [d for d, s in zip(e.dims, case.subs) if s == d]
            if not free:
                element(case.subs, self.equation(e.name, case.equation))
                continue
            whole = self.equation(e.name, case.equation)
            hint = f" moniac:part={quoteattr(', '.join(case.subs))} moniac:eqn={quoteattr(whole)}"
            for combo in itertools.product(*(self.dims[d] for d in free)):
                binding = dict(zip(free, combo))
                subs = tuple(binding.get(s, s) for s in case.subs)
                element(subs, self.equation(e.name, self.bind(case.equation, binding)), hint)
                hint = ""
        return lines

    def variables(self) -> list[str]:
        inflows: dict[str, list[str]] = {e.name: list(e.inflows) for e in self.ir}
        outflows: dict[str, list[str]] = {e.name: list(e.outflows) for e in self.ir}
        for e in self.ir:
            if e.kind == "flow":
                if e.target and e.name not in inflows[e.target]:
                    inflows[e.target].append(e.name)
                if e.source and e.name not in outflows[e.source]:
                    outflows[e.source].append(e.name)
        out: list[str] = []
        for e in self.ir:
            if e.kind == "stock":
                initial = e.equation
                if initial is None and not e.values and not e.cases:
                    initial = ir.Number(0)
                body = self.body(e, initial)
                extra = None
                if e.rate is not None:
                    net = _unique(f"{e.name}_net_flow", self.taken)
                    inflows[e.name].append(net)
                    flow = ir.Element(net, "flow", unit=None, dims=e.dims)
                    extra = self.variable("flow", flow, self.body(flow, e.rate))
                body += [
                    f"        <inflow>{escape(self.plain(f))}</inflow>" for f in inflows[e.name]
                ]
                body += [
                    f"        <outflow>{escape(self.plain(f))}</outflow>" for f in outflows[e.name]
                ]
                out.append(self.variable("stock", e, body))
                if extra:
                    out.append(extra)
            elif e.kind == "flow":
                out.append(self.variable("flow", e, self.body(e, e.equation)))
            elif e.kind == "lookup":
                out.append(self.gf(e.name, e.points, e.extrapolate))
            elif e.kind == "data":
                out.append(self.data(e))
            elif e.value is not None:
                out.append(self.variable("aux", e, [f"        <eqn>{number_text(e.value)}</eqn>"]))
            else:
                out.append(self.variable("aux", e, self.body(e, e.equation)))
        return out + self.tables

    def data(self, e: ir.Element) -> str:
        if e.data is None or e.dims:
            raise ModelError(msg("xmile_data", name=e.name))
        if e.data.value is not None:
            return self.variable("aux", e, [f"        <eqn>{number_text(e.data.value)}</eqn>"])
        return self.variable(
            "aux", e, ["        <eqn>TIME</eqn>", self.gf(None, e.data.points, False, " " * 8)]
        )

    # ---- the document ---------------------------------------------------
    def text(self) -> str:
        s = self.ir.settings
        method = _METHOD_NAMES.get(s.method, s.method.upper())
        specs = f"method={quoteattr(method)}"
        if s.time_unit:
            specs += f" time_units={quoteattr(s.time_unit)}"
        if s.saveper is not None:
            specs += f" moniac:saveper={quoteattr(number_text(s.saveper))}"
        variables = self.variables()
        dims: list[str] = []
        if self.dims:
            dims.append("  <dimensions>")
            for dim, elements in self.dims.items():
                dims.append(f"    <dim name={quoteattr(dim)}>")
                dims += [f"      <elem name={quoteattr(x)}/>" for x in elements]
                dims.append("    </dim>")
            dims.append("  </dimensions>")
        lines = [
            '<?xml version="1.0" encoding="utf-8"?>',
            f'<xmile version="1.0" xmlns="{NAMESPACE}" xmlns:moniac="{MONIAC_NAMESPACE}">',
            "  <header>",
            '    <options namespace="std, moniac"/>',
            f"    <name>{escape(self.model.title)}</name>",
            "    <vendor>moniac</vendor>",
            f'    <product version="{__version__}" lang="en">moniac</product>',
            "  </header>",
            f"  <sim_specs {specs}>",
            f"    <start>{number_text(s.start)}</start>",
            f"    <stop>{number_text(s.stop)}</stop>",
            f"    <dt>{number_text(s.dt)}</dt>",
            "  </sim_specs>",
            *dims,
            "  <model>",
            "    <variables>",
            *variables,
            "    </variables>",
            "  </model>",
            "</xmile>",
        ]
        return "\n".join(lines) + "\n"


def document(model: Model, mark: str = "*", reserved: dict[str, str] | None = None) -> str:
    """The text of the XMILE document of ``model``. ``mark`` is how a subscript that a
    function runs over is written: ``*`` in XMILE; ``{dim}!``, the name of the dimension
    with ``!``, is the form that PySD reads."""
    if model.functions:
        raise ModelError(msg("function_save", names=shown_names(sorted(model.functions))))
    if model.module_records or model.macro_records:  # modules and macros are not written yet
        names = shown_names([*model.module_records, *model.macro_records])
        raise ModelError(msg("xmile_modules", names=names))
    return _Document(model, mark, reserved).text()


# The characters that XML 1.0 has no way to write: a document with one of them is not
# well-formed, and no tool reads it
_NOT_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def to_xmile(model: Model, path: str | PathLike[str] | None = None) -> str:
    """``model`` as an XMILE 1.0 document; written to ``path`` when one is given.

    Returns the text of the document. The same model always gives the same text. See
    the module's description for what XMILE has no place for; a model that calls Python
    functions, has modules or macros, has a data variable without values or has two names
    that differ only in case raises :class:`~moniac.ModelError`.
    """
    # what is written is a model that compiles: the names, the wiring and the number of
    # arguments of every call are checked here, with the errors of the compiler
    with not_too_deep(ModelError):
        model.compiled  # noqa: B018
        text = document(model)
    found = _NOT_XML.search(text)
    if found:  # a description or a unit with a character that no XML document may hold
        around = text[max(0, found.start() - 30) : found.start()]
        code = f"U+{ord(found.group()):04X}"
        raise ModelError(msg("xmile_character", code=code, text=shown_text(around)))
    if path is not None:
        Path(path).write_text(text, encoding="utf-8")
    return text
