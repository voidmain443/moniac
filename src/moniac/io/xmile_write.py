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

Names in XMILE do not distinguish case, so a model with two names that differ only in
case cannot be written.
"""

from __future__ import annotations

from collections.abc import Callable
from os import PathLike
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

from .. import ir
from .._version import __version__
from ..core.expr import reserved_kind
from ..core.integrator import ADAPTIVE
from ..core.model import Model
from ..errors import ModelError
from ..i18n import msg
from .xmile_expr import RESERVED_WORDS, Writer, number_text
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


class _Document:
    """Builds the text of one XMILE document from a model's IR."""

    def __init__(self, model: Model):
        self.model = model
        self.ir = model.to_ir()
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
        self.writer = Writer(self.name, self.call)
        self.tables: list[str] = []  # graphical functions made from tables in equations
        self.owner = ""

    # ---- equations ------------------------------------------------------
    def name(self, name: str) -> str:
        if name not in self.names:
            kind = reserved_kind(name)
            if kind is not None:
                return _RESERVED_TEXT[kind]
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
            return f"{self.name(call.func)}({', '.join(args)})"
        return write_call(call, args, fixed_step=self.fixed_step)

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
        mark = ' moniac:kind="const"' if e.kind == "const" and e.value is None else ""
        lines = [f"      <{tag} name={quoteattr(e.name)}{mark}>"]
        doc = _doc(e.doc)
        if doc:
            lines.append(f"        <doc>{escape(doc)}</doc>")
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
                body = self.eqn(e.name, e.equation if e.equation is not None else ir.Number(0))
                extra = None
                if e.rate is not None:
                    net = _unique(f"{e.name}_net_flow", self.taken)
                    inflows[e.name].append(net)
                    flow = ir.Element(net, "flow", unit=None)
                    extra = self.variable("flow", flow, self.eqn(net, e.rate))
                body += [
                    f"        <inflow>{escape(self.name(f))}</inflow>" for f in inflows[e.name]
                ]
                body += [
                    f"        <outflow>{escape(self.name(f))}</outflow>" for f in outflows[e.name]
                ]
                out.append(self.variable("stock", e, body))
                if extra:
                    out.append(extra)
            elif e.kind == "flow":
                assert e.equation is not None
                out.append(self.variable("flow", e, self.eqn(e.name, e.equation)))
            elif e.kind == "lookup":
                out.append(self.gf(e.name, e.points, e.extrapolate))
            elif e.kind == "data":
                out.append(self.data(e))
            elif e.value is not None:
                out.append(self.variable("aux", e, [f"        <eqn>{number_text(e.value)}</eqn>"]))
            else:
                assert e.equation is not None
                out.append(self.variable("aux", e, self.eqn(e.name, e.equation)))
        return out + self.tables

    def data(self, e: ir.Element) -> str:
        if e.data is None:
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
            "  <model>",
            "    <variables>",
            *variables,
            "    </variables>",
            "  </model>",
            "</xmile>",
        ]
        return "\n".join(lines) + "\n"


def to_xmile(model: Model, path: str | PathLike[str] | None = None) -> str:
    """``model`` as an XMILE 1.0 document; written to ``path`` when one is given.

    Returns the text of the document. The same model always gives the same text. See
    the module's description for what XMILE has no place for; a model that calls Python
    functions, has dimensions, modules or macros, has a data variable without values or has two names that
    differ only in case raises :class:`~moniac.ModelError`.
    """
    if model.functions:
        raise ModelError(msg("function_save", names=", ".join(sorted(model.functions))))
    if model.dims:  # arrays of XMILE are not written yet: say so before any equation is
        raise ModelError(msg("xmile_dims", dims=", ".join(model.dims)))
    if model.module_records or model.macro_records:  # nor are its modules and macros
        names = ", ".join([*model.module_records, *model.macro_records])
        raise ModelError(msg("xmile_modules", names=names))
    text = _Document(model).text()
    if path is not None:
        Path(path).write_text(text, encoding="utf-8")
    return text
