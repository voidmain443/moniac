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

A module is written as a ``<model>`` of its own, with a name that no other model of the
document has, and a ``<module>`` of that name in the model that holds it (XMILE 4.7). Its
inputs and outputs carry ``access="input"`` and ``access="output"``; an input whose
equation names one variable of another model gets a ``<connect>``. Where an equation
reads a variable of another model, the name is qualified: ``.x`` for the root and
``m.x`` for the model ``m``. When the name of the model differs from the name of the
module in moniac, ``moniac:name`` keeps the module's. A flow between a stock of one
module and another module, which XMILE has no place for, cannot be written.

A macro is written as a ``<macro>`` with its parameters, its result as ``<eqn>`` and its
stocks, flows and auxiliaries in ``<variables>`` (XMILE 4.8). A macro with a table of its
own, or that calls a parameter as a lookup, cannot be written: a macro of XMILE holds no
graphical function that moniac reads back. Nor can a macro with the name of a function or
of a word of XMILE (``MIN_``, ``THEN``): a reader would call the macro there.

A model with dimensions is written with ``<dimensions>`` and arrayed variables. A
variable with dimensions is always written with its subscripts (``population[region]``),
and a subscript marked for ``SUM``, ``PROD``, ``VMIN`` or ``VMAX`` as ``*``; ``VMIN`` and
``VMAX`` are the ``MIN`` and ``MAX`` of XMILE with one argument. Values and equations for
parts become one ``<element>`` for each element of the variable. A part that an equation
defines for a whole dimension is written out for every element, and the first of them
carries the part as moniac holds it (``moniac:part``, ``moniac:eqn``), so that moniac
reads the same model back and other tools read the elements.

Names in XMILE do not distinguish case, and a blank and an underscore, one or several,
are the same, so a model with two names that differ only in these cannot be written. The
same holds for the dimensions and for the elements of one dimension. A variable with the
name of a setting of the run (``time__step``) cannot be written, and one with a name that
XMILE has itself (``pi``, ``starttime``) only where no equation of its own model or macro
uses that name of XMILE.
"""

from __future__ import annotations

import itertools
import re
from collections.abc import Callable
from dataclasses import replace
from os import PathLike
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

from .. import ir
from .._version import __version__
from ..core import functions as F
from ..core.dims import REDUCERS, check_dims, not_too_deep, shown_names, shown_text
from ..core.expr import reserved_kind
from ..core.integrator import ADAPTIVE
from ..core.model import Model
from ..errors import ModelError, ParseError
from ..i18n import msg
from .arrays import MAX_NESTED, MAX_ROW, measure, own_subscripts, rebuild
from .naming import canonical
from .xmile_expr import RESERVED_WORDS, Writer, map_references, number_text
from .xmile_functions import (
    MONIAC_NAMESPACE,
    NAMESPACE,
    OTHER_NAMES,
    READ_NAMES,
    STANDARD_NAMES,
    write_call,
)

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


#: The names of XMILE for the time, its settings, pi and infinity. An equation that has one
#: and a variable of the same name cannot be told apart.
_BUILT_IN = ("TIME", "DT", "STARTTIME", "STOPTIME", "PI", "INF")
#: The settings of a run as Vensim's converter writes them into a file, as variables. A
#: reader of XMILE takes a variable of such a name for the setting.
_SETTINGS = ("TIME STEP", "INITIAL TIME", "FINAL TIME", "SAVEPER")
_WORD = re.compile(r"[A-Za-z_][\w.]*|\"[^\"]*\"")
#: The names that the reader takes for a function where a name in front of a parenthesis
#: stands without quotes.
_FUNCTIONS = frozenset(n.lower() for n in (*F.BUILTINS, *READ_NAMES, *OTHER_NAMES))
#: The functions and the words of an equation of XMILE, by the form in which a reader
#: compares names: a call of a macro of the document with one of these names would
#: mean the macro wherever the document means the function or the word.
_CALLED = {canonical(n): n.upper() for n in (*_FUNCTIONS, *RESERVED_WORDS)}


_PLAIN_LABEL = re.compile(r"[A-Za-z_][A-Za-z_0-9]*|[0-9]+")


class _Document:
    """Builds the text of one XMILE document from a model's IR.

    ``mark`` is how a subscript over which a function runs is written: ``*`` in XMILE,
    and the name of the dimension with ``!`` for PySD, whose reader knows no ``*``.
    ``key`` gives the form in which two names are the same name for the tool that reads
    the document: in XMILE without case, with a blank for each run of blanks, no-break
    spaces, line breaks and underscores (section 3.2.2.2).
    """

    def __init__(
        self,
        model: Model,
        mark: str = "*",
        reserved: dict[str, str] | None = None,
        key: Callable[[str], str] = canonical,
    ):
        self.key = key
        self.reserved = {**_RESERVED_TEXT, **(reserved or {})}
        self.model = model
        self.mark = mark
        self.ir = model.to_ir()
        if self.ir.dims:  # the parts of a variable are written out for single elements
            check_dims(self.ir)
        self.names = {e.name for e in self.ir}
        self.taken = {key(n) for n in self.names}
        self.tried: dict[str, int] = {}  # the next number that unique() tries for a name
        if len(self.taken) != len(self.names):
            seen: dict[str, str] = {}
            for n in sorted(self.names):
                if key(n) in seen:
                    raise ModelError(msg("xmile_case", first=seen[key(n)], second=n))
                seen[key(n)] = n
        self.lookups = {e.name for e in self.ir if e.kind == "lookup"}
        self.fixed_step = self.ir.settings.method not in ADAPTIVE
        self.dims = {d.name: d.elements for d in self.ir.dims}
        self.shape = {e.name: e.dims for e in self.ir if e.dims}
        if self.dims:
            self.ir = replace(self.ir, elements=tuple(map(self.marked, self.ir.elements)))
        self.check_dims()
        self.writer = Writer(self.name, self.call, self.subscript)
        self.tables: list[str] = []  # graphical functions made from tables in equations
        self.written: list[str] = []  # the text of every equation
        self.owner = ""
        self.modules = {module.name: module for module in self.ir.modules}
        self.macros = {macro.name: macro for macro in self.ir.macros}
        # the module whose model is being written: "" for the root, None in a macro
        self.current: str | None = ""
        self.model_names = self.name_models()
        self.inflows: dict[str, list[str]] = {}
        self.outflows: dict[str, list[str]] = {}

    def check_dims(self) -> None:
        """Names of XMILE do not distinguish case, nor a blank from an underscore."""
        seen = {self.key(n): n for n in self.names}
        for dim, elements in self.dims.items():
            if self.key(dim) in seen:
                raise ModelError(msg("xmile_case", first=seen[self.key(dim)], second=dim))
            seen[self.key(dim)] = dim
            labels = {canonical(dim): dim}
            for label in elements:
                key = canonical(label)
                if key in labels:
                    raise ModelError(msg("xmile_case", first=labels[key], second=label))
                labels[key] = label
        self.taken |= {self.key(d) for d in self.dims}

    def name_models(self) -> dict[str, str]:
        """The name of the ``<model>`` of each module: the module's own, unless another
        module of the document has it already. Names of models are unique in a document
        (XMILE 3.7.4), and none is a namespace of functions."""
        used = {self.key(n) for n in ("std", "moniac", "isee")}
        names: dict[str, str] = {}
        for path in self.modules:
            local = path.rpartition(".")[2]
            if self.key(path) in self.taken:
                own = sorted((*self.names, *self.dims))
                same = next(n for n in own if self.key(n) == self.key(path))
                raise ModelError(msg("xmile_case", first=same, second=path))
            name, i = local, 2
            while self.key(name) in used:
                name, i = f"{local}_{i}", i + 1
            used.add(self.key(name))
            names[path] = name
        self.taken |= {self.key(path) for path in self.modules}
        lookups = {self.key(n.rpartition(".")[2]): n for n in self.lookups}
        macros: dict[str, str] = {}
        for macro in self.macros:  # a call could mean the macro or the table
            if self.key(macro) in lookups:
                raise ModelError(msg("xmile_case", first=lookups[self.key(macro)], second=macro))
            # nor can a reader tell two macros apart that differ in case only (``f``, ``F``)
            if self.key(macro) in macros:
                raise ModelError(msg("xmile_case", first=macros[self.key(macro)], second=macro))
            macros[self.key(macro)] = macro
            # a reader calls the macro of the document before a function of its name
            # (``MIN_`` and ``MIN`` are one name), and reads a word such as THEN as a word
            if canonical(macro) in _CALLED:
                raise ModelError(
                    msg("xmile_macro_name", name=macro, word=_CALLED[canonical(macro)])
                )
        return names

    def unique(self, base: str) -> str:
        """A name for a variable that the document has and the model does not."""
        name, i = base, self.tried.get(base, 2)
        while self.key(name) in self.taken:
            name, i = f"{base}_{i}", i + 1
        self.tried[base] = i
        self.taken.add(self.key(name))
        return name

    def check_built_in(self, names: dict[str, str], equations: list[str], macro: str = "") -> None:
        """Refuse a document in which a variable and a name that XMILE has itself are one
        name: a reader looks among the variables of the model first (section 3.2.2.3), so
        the equations that mean the time or pi would get the variable. ``names`` maps the
        names as one ``<model>`` or one ``<macro>`` writes them to the names of moniac,
        and ``equations`` are the equations written there."""
        own = {self.key(written): name for written, name in names.items()}

        def refuse(built_in: str) -> ModelError:
            name = own[self.key(built_in)]
            if macro:
                return ModelError(
                    msg("xmile_built_in_macro", name=name, macro=macro, built_in=built_in)
                )
            return ModelError(msg("xmile_built_in", name=name, built_in=built_in))

        for text in _SETTINGS:
            if self.key(text) in own:
                raise refuse(text)
        if not own.keys() & set(map(self.key, _BUILT_IN)):
            return
        used = {word for text in equations for word in _WORD.findall(text)}
        for text in _BUILT_IN:
            if self.key(text) in own and text in used:  # a variable TIME stands in quotes
                raise refuse(text)

    # ---- equations ------------------------------------------------------
    def marked(self, e: ir.Element) -> ir.Element:
        """``e`` with a mark on every subscript that a function over a dimension removes.

        ``SUM(x[r!] * y[r])`` removes both ``r`` in moniac (SEM-DIM-5). In XMILE the second
        one is the element of the variable that the equation defines, so it is written as
        ``*`` too. Inside another such function the mark would be the inner one's, and
        nothing in XMILE names the outer one's: the equation is refused.
        """
        none: frozenset[str] = frozenset()

        def mark(node: ir.Expr, own: frozenset[str], outer: frozenset[str]) -> ir.Expr:
            if isinstance(node, (ir.Name, ir.Subscript)):
                name = node if isinstance(node, ir.Name) else node.value
                subs = self.shape.get(name.id, ()) if isinstance(node, ir.Name) else node.subs
                reduce = () if isinstance(node, ir.Name) else node.reduce
                free = {s for s in subs if s in self.dims and s not in reduce}
                if free & outer:
                    dim = min(free & outer)
                    raise ModelError(msg("xmile_inner", name=e.name, dim=dim))
                if not free & own:
                    return node
                return ir.Subscript(name, subs, tuple(s for s in subs if s in reduce or s in own))
            if isinstance(node, ir.Call) and node.func in (*REDUCERS, "VECTOR_SELECT"):
                marks = frozenset(
                    s for arg in node.args for sub in own_subscripts(arg) for s in sub.reduce
                )
                own, outer = marks, (own | outer) - marks
            return rebuild(node, lambda child: mark(child, own, outer))

        return replace(
            e,
            equation=None if e.equation is None else mark(e.equation, none, none),
            rate=None if e.rate is None else mark(e.rate, none, none),
            cases=tuple(ir.Case(c.subs, mark(c.equation, none, none)) for c in e.cases),
        )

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
        """A name as the model being written reads it: a variable of another model with
        the name of that model in front, and of the root with a dot (XMILE 3.7.4)."""
        path, _, local = name.rpartition(".")
        outside = self.current is not None and path != self.current
        if outside and (path or name in self.names):
            return f"{self.model_names[path]}.{local}" if path else f".{local}"
        if name not in self.names:
            kind = reserved_kind(name)
            if kind is not None:
                return self.reserved[kind]
        reserved = local.lower() in RESERVED_WORDS or local.lower() in STANDARD_NAMES
        return f'"{local}"' if reserved else local

    def call(self, call: ir.Call, write: Callable[[ir.Expr], str]) -> str:
        if call.func.upper() == "WITH_LOOKUP" and len(call.args) == 2:
            table = call.args[1]
            if isinstance(table, ir.Points):
                if self.current is None:  # in a macro
                    raise ModelError(msg("xmile_macro_table", name=shown_text(self.owner)))
                name = self.unique(f"{self.owner}_table")
                self.tables.append(self.gf(name.rpartition(".")[2], table.points))
                return f"{self.plain(name)}({write(call.args[0])})"
        args = [write(a) for a in call.args]
        if call.func in self.macros:
            return f"{call.func}({', '.join(args)})"
        if call.func in self.lookups:
            name = self.plain(call.func)
            if call.func.lower() in _FUNCTIONS and name[0] not in '".':
                name = f'"{name}"'  # in quotes it is the name of a variable
            return f"{name}({', '.join(args)})"
        if self.current is None and call.func in self.names:  # a parameter for a lookup
            raise ModelError(msg("xmile_macro_table", name=shown_text(self.owner)))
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
        text = self.writer.text(expr)
        self.written.append(text)
        return text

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
        path, _, local = e.name.rpartition(".")
        module = self.modules.get(path) if self.current is not None else None
        if module is not None and local in module.inputs:
            mark += ' access="input"'
        elif module is not None and local in module.outputs:
            mark += ' access="output"'
        lines = [f"      <{tag} name={quoteattr(local)}{mark}>"]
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
            if self.current is None:  # in a macro, which holds no graphical function
                raise ModelError(msg("xmile_macro_table", name=shown_text(owner)))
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

    def ends(self, elements: tuple[ir.Element, ...]) -> None:
        """The inflows and outflows of every stock of ``elements``. A flow between models
        has no place in XMILE, whose stocks name flows of their own model."""
        inflows: dict[str, list[str]] = {e.name: list(e.inflows) for e in elements}
        outflows: dict[str, list[str]] = {e.name: list(e.outflows) for e in elements}
        for e in elements:
            if e.kind == "flow":
                if e.target and e.name not in inflows[e.target]:
                    inflows[e.target].append(e.name)
                if e.source and e.name not in outflows[e.source]:
                    outflows[e.source].append(e.name)
        for stock in inflows:
            for flow in (*inflows[stock], *outflows[stock]):
                if flow.rpartition(".")[0] != stock.rpartition(".")[0]:
                    raise ModelError(msg("xmile_module_flow", flow=flow, stock=stock))
        self.inflows, self.outflows = inflows, outflows

    def variables(self, elements: list[ir.Element]) -> list[str]:
        """The variables of one model, or of one macro, with the graphical functions that
        their equations make."""
        inflows, outflows = self.inflows, self.outflows
        self.tables = []
        out: list[str] = []
        for e in elements:
            if e.kind == "stock":
                initial = e.equation
                if initial is None and not e.values and not e.cases:
                    initial = ir.Number(0)
                body = self.body(e, initial)
                extra = None
                if e.rate is not None:
                    net = self.unique(f"{e.name}_net_flow")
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
                # a definition carries the bare local name: only an equation quotes a
                # name that XMILE has itself
                out.append(self.gf(e.name.rpartition(".")[2], e.points, e.extrapolate))
            elif e.kind == "data":
                out.append(self.data(e))
            elif e.value is not None:
                out.append(self.variable("aux", e, [f"        <eqn>{number_text(e.value)}</eqn>"]))
            else:
                out.append(self.variable("aux", e, self.body(e, e.equation)))
        return out + self.tables

    def models(self) -> list[str]:
        """The root model and the model of each module. The ``<module>`` of a module
        stands in the model that holds it, where the first element of the module stands
        among the elements, so that a reader that reads a module in the place of its
        ``<module>`` reads the elements in the order of the model."""
        self.ends(self.ir.elements)
        self.placed: set[str] = set()  # the modules whose <module> stands in its model
        self.by_name = {e.name: e for e in self.ir}
        parts: dict[str, list[ir.Element | str]] = {"": []}
        for path in self.modules:
            parts[path] = []
        for e in self.ir:
            path = e.name.rpartition(".")[0]
            self.place(path, parts)
            parts[path].append(e)
        for path in self.modules:
            self.place(path, parts)
        lines: list[str] = []
        for path, items in parts.items():
            self.current = path
            name = f" name={quoteattr(self.model_names[path])}" if path else ""
            lines += [f"  <model{name}>", "    <variables>"]
            elements = [item for item in items if isinstance(item, ir.Element)]
            first = len(self.written)
            written = iter(self.variables(elements))
            if path:  # the names of a module's model, in the equations written there
                own = {e.name.rpartition(".")[2]: e.name for e in elements}
                self.check_built_in(own, self.written[first:])
            for item in items:
                if isinstance(item, str):
                    lines.append(self.module(item))
                else:  # a stock defined by a net rate writes its flow after it
                    lines.append(next(written))
                    if item.kind == "stock" and item.rate is not None:
                        lines.append(next(written))
            lines += list(written)  # the graphical functions made from tables
            lines += ["    </variables>", "  </model>"]
        self.current = ""
        # the root and the dimensions, which every model of the document sees, against
        # every equation of the document
        root = {n: n for n in (*self.names, *self.dims) if "." not in n}
        self.check_built_in(root, self.written)
        return lines

    def place(self, path: str, parts: dict[str, list[ir.Element | str]]) -> None:
        """Put the ``<module>`` of ``path``, and of the modules around it, in the models
        that hold them, unless they stand there already."""
        placed: list[str] = []
        while path and path not in self.placed:
            placed.append(path)
            self.placed.add(path)
            path = path.rpartition(".")[0]
        for inner in reversed(placed):
            parts[inner.rpartition(".")[0]].append(inner)

    def module(self, path: str) -> str:
        """The ``<module>`` of ``path`` in the model that holds it, with a ``<connect>``
        for each input that takes the value of one variable of another model."""
        module, name = self.modules[path], self.model_names[path]
        local = path.rpartition(".")[2]
        attrs = f"name={quoteattr(name)}"
        if local != name:
            attrs += f" moniac:name={quoteattr(local)}"
        for kind, ports in (("inputs", module.inputs), ("outputs", module.outputs)):
            if len(ports) > 1:  # the order of the module, which its elements need not have
                attrs += f" moniac:{kind}={quoteattr(', '.join(ports))}"
        lines = [f"      <module {attrs}>"]
        doc = _doc(module.doc)
        if doc:
            lines.append(f"        <doc>{escape(doc)}</doc>")
        parent, self.current = self.current, path.rpartition(".")[0]
        for port in module.inputs:
            e = self.by_name.get(f"{path}.{port}")
            source = e.equation if e is not None else None
            if not isinstance(source, ir.Name) or source.id.rpartition(".")[0] == path:
                continue
            if source.id not in self.by_name:  # the time or pi: no variable to connect
                continue
            if self.shape.get(source.id, ()) != e.dims or source.id in self.lookups:
                continue
            text = self.plain(source.id)
            lines.append(f"        <connect to={quoteattr(port)} from={quoteattr(text)}/>")
        self.current = parent
        lines.append("      </module>")
        return "\n".join(lines)

    def macro(self, macro: ir.Macro) -> list[str]:
        """One ``<macro>``: its names are its own, and nothing of the model is read."""
        saved = self.names, self.shape, self.lookups, self.current
        self.names = {*macro.params, *(e.name for e in macro.elements)}
        self.shape, self.lookups, self.current = {}, set(), None
        try:
            keys: dict[str, str] = {}
            for name in self.names:
                if self.key(name) in keys:
                    raise ModelError(msg("xmile_case", first=keys[self.key(name)], second=name))
                keys[self.key(name)] = name
            first = len(self.written)
            lines = [f"  <macro name={quoteattr(macro.name)}>"]
            lines += [f"    <parm>{escape(p)}</parm>" for p in macro.params]
            assert macro.result is not None
            lines.append(f"    <eqn>{escape(self.equation(macro.name, macro.result))}</eqn>")
            doc = _doc(macro.doc)
            if doc:
                lines.append(f"    <doc>{escape(doc)}</doc>")
            if macro.elements:
                self.ends(macro.elements)
                lines += ["    <variables>", *self.variables(list(macro.elements))]
                lines.append("    </variables>")
            lines.append("  </macro>")
            own = {name: name for name in self.names}
            self.check_built_in(own, self.written[first:], macro.name)
            return lines
        finally:
            self.names, self.shape, self.lookups, self.current = saved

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
        macros = [line for macro in self.ir.macros for line in self.macro(macro)]
        models = self.models()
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
            *macros,
            *models,
            "</xmile>",
        ]
        return "\n".join(lines) + "\n"


def document(
    model: Model,
    mark: str = "*",
    reserved: dict[str, str] | None = None,
    key: Callable[[str], str] = canonical,
    parts: bool = True,
) -> str:
    """The text of the XMILE document of ``model``. ``mark`` is how a subscript that a
    function runs over is written: ``*`` in XMILE; ``{dim}!``, the name of the dimension
    with ``!``, is the form that PySD reads. ``key`` compares names as the tool does that
    reads the document. Without ``parts``, a model with modules or macros is refused:
    PySD's reader puts the models of a document into one and reads no macro."""
    if model.functions:
        raise ModelError(msg("function_save", names=shown_names(sorted(model.functions))))
    if not parts and (model.module_records or model.macro_records):
        names = shown_names([*model.module_records, *model.macro_records])
        raise ModelError(msg("xmile_modules", names=names))
    return _Document(model, mark, reserved, key).text()


def _check_depth(model: Model, text: str) -> None:
    """Refuse a document that moniac itself could not read: a function that XMILE lacks is
    written with functions inside functions, and a reader takes 80 levels."""
    for e in model.to_ir():
        for expr in e.equations():
            _, _, nested, longest, _ = measure(expr)
            # what is written has at most 4 levels where the equation has one
            if nested > MAX_NESTED // 4 or longest > MAX_ROW // 4:
                from .xmile import read_xmile

                try:
                    read_xmile(text=text)
                except ParseError as exc:
                    raise ModelError(msg("xmile_deep", error=str(exc))) from None
                return


# The characters that XML 1.0 has no way to write: a document with one of them is not
# well-formed, and no tool reads it
_NOT_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def to_xmile(model: Model, path: str | PathLike[str] | None = None) -> str:
    """``model`` as an XMILE 1.0 document; written to ``path`` when one is given.

    Returns the text of the document. The same model always gives the same text. See
    the module's description for what XMILE has no place for; a model that calls Python
    functions, has a data variable without values, a flow between modules, a macro with a
    table or with the name of a function, or two names that differ only in case raises
    :class:`~moniac.ModelError`.
    Modules and macros are written as models and macros of XMILE.
    """
    # what is written is a model that compiles: the names, the wiring and the number of
    # arguments of every call are checked here, with the errors of the compiler
    with not_too_deep(ModelError):
        model.compiled  # noqa: B018
        text = document(model)
        _check_depth(model, text)
    found = _NOT_XML.search(text)
    if found:  # a description or a unit with a character that no XML document may hold
        around = text[max(0, found.start() - 30) : found.start()]
        code = f"U+{ord(found.group()):04X}"
        raise ModelError(msg("xmile_character", code=code, text=shown_text(around)))
    if path is not None:
        Path(path).write_text(text, encoding="utf-8")
    return text
