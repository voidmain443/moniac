"""``m.explain()``: what the compiler makes of a model, as text and HTML.

Like ``LazyFrame.explain()`` in polars, it shows the plan instead of running it: the
order in which the values are computed, the hidden stocks that stateful functions add,
the unit of every variable and the integration method. ``stage="ir"`` shows the IR as
the front end built it and ``stage="expanded"`` the IR after stateful functions were
expanded, which is what the code generator reads. ``m.source()`` shows the generated
code itself.
"""

from __future__ import annotations

import html
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from .. import ir
from ..i18n import label, msg
from ..ir.model import subscript_text
from .passes import node_kind
from .units import infer_units

if TYPE_CHECKING:
    from .model import Model

STAGES = ("plan", "ir", "expanded")


@dataclass
class Section:
    """A heading and a table of rows (all text)."""

    heading: str
    columns: list[str] = field(default_factory=list)
    rows: list[list[str]] = field(default_factory=list)
    note: str = ""


@dataclass
class Explanation:
    """The result of :meth:`Model.explain`: printable text with an HTML form for notebooks.

    Attributes
    ----------
    stage:
        ``"plan"``, ``"ir"`` or ``"expanded"``.
    title:
        The first line.
    sections:
        The parts of the text, each a heading with a table.
    ir:
        The IR shown (for ``"ir"`` and ``"expanded"``) or planned (``"plan"``, the
        expanded IR).
    """

    stage: str
    title: str
    sections: list[Section]
    ir: ir.Model

    def __str__(self) -> str:
        lines = [self.title]
        for s in self.sections:
            lines += ["", s.heading]
            if s.note:
                lines.append("  " + s.note)
            if s.rows:
                table = [s.columns, *s.rows] if s.columns else s.rows
                widths = [max(len(r[i]) for r in table) for i in range(len(table[0]))]
                for r in table:
                    cells = [c.ljust(w) for c, w in zip(r[:-1], widths)] + [r[-1]]
                    lines.append(("  " + "  ".join(cells)).rstrip())
        return "\n".join(lines) + "\n"

    def __repr__(self) -> str:
        return str(self)

    def _repr_html_(self) -> str:
        parts = [f"<div><p><b>{html.escape(self.title.splitlines()[0])}</b>"]
        for extra in self.title.splitlines()[1:]:
            parts.append(f"<br><small>{html.escape(extra)}</small>")
        parts.append("</p>")
        for s in self.sections:
            parts.append(f"<p><b>{html.escape(s.heading)}</b>")
            if s.note:
                parts.append(f"<br>{html.escape(s.note)}")
            parts.append("</p>")
            if s.rows:
                parts.append("<table>")
                if s.columns:
                    head = "".join(
                        f"<th style='text-align:left'>{html.escape(c)}</th>" for c in s.columns
                    )
                    parts.append(f"<thead><tr>{head}</tr></thead>")
                parts.append("<tbody>")
                for r in s.rows:
                    cells = "".join(
                        f"<td style='text-align:left'><code>{html.escape(c)}</code></td>" for c in r
                    )
                    parts.append(f"<tr>{cells}</tr>")
                parts.append("</tbody></table>")
        parts.append("</div>")
        return "".join(parts)


def _settings(model_ir: ir.Model) -> str:
    s = model_ir.settings
    unit = f" {s.time_unit}" if s.time_unit else ""
    saveper = s.saveper if s.saveper is not None else s.dt
    return msg(
        "explain_time",
        start=f"{s.start:g}",
        stop=f"{s.stop:g}",
        unit=unit,
        dt=f"{s.dt:g}",
        saveper=f"{saveper:g}",
        method=s.method,
    )


def _written(e: ir.Element) -> str:
    """The equation of ``e``, the equations of its parts, or its first values."""
    if e.cases:
        return "; ".join(f"{subscript_text(c.subs)} = {c.equation}" for c in e.cases)
    if e.values:
        shown = ", ".join(f"{v:g}" for v in e.values[:6])
        return shown + (", ..." if len(e.values) > 6 else "")
    return str(e.equation) if e.equation is not None else "0"


def _definition(e: ir.Element) -> str:
    if e.kind in ("aux", "flow") or (e.kind == "const" and e.value is None):
        return _written(e)
    if e.kind == "stock":
        init = _written(e)
        return f"INTEG({e.rate}, {init})" if e.rate is not None else init
    text = e.describe()
    return text.split(" = ", 1)[1] if " = " in text else ""


def _word(e: ir.Element) -> str:
    """The kind of an element in words; a ``DELAY_FIXED`` history is a pipeline."""
    return msg("explain_pipeline") if node_kind(e) == "dfixed" else label(e.kind)


def _kind(e: ir.Element) -> str:
    text = _word(e)
    return msg("explain_hidden", kind=text) if e.owner is not None else text


def _elements_section(heading: str, elements, units: dict[str, str]) -> Section:
    rows = []
    for e in elements:
        flow = f"{e.source or '☁'} → {e.target or '☁'}" if e.kind == "flow" else ""
        rows.append(
            [e.name, _kind(e), units.get(e.name, e.unit or ""), e.owner or flow, _definition(e)]
        )
    columns = [
        label("name"),
        label("kind"),
        label("unit"),
        msg("explain_from"),
        msg("explain_definition"),
    ]
    return Section(heading, columns, rows)


def _units(model: Model) -> dict[str, str]:
    """The unit of every variable: as declared, else as inferred in parentheses, else ``?``."""
    comp = model.compiled
    report = infer_units(comp.ir, comp.inflows, comp.outflows)
    out = {}
    for e in comp.ir.elements:
        if e.unit:
            out[e.name] = e.unit
        else:
            got = report.inferred.get(e.name)
            out[e.name] = f"({got})" if got is not None else "?"
    return out


def _stateful_section(comp, by_name: dict[str, ir.Element]) -> Section:
    calls = Section(
        msg("explain_stateful"),
        [msg("explain_from"), msg("explain_call"), msg("explain_adds"), msg("explain_result")],
    )
    for c in comp.expanded.calls:
        hidden = ", ".join(f"{n} ({_word(by_name[n])})" for n in c.created)
        calls.rows.append([c.owner, str(c.call), hidden, str(c.result)])
    if not calls.rows:
        calls.note = msg("explain_none")
    return calls


def _plan(model: Model) -> list[Section]:
    comp = model.compiled
    by_name = {e.name: e for e in comp.expanded.model.elements}
    units = _units(model)

    def show(name: str) -> str:
        owner = by_name[name].owner
        shown = name + subscript_text(by_name[name].dims)
        return f"{shown} ({owner})" if owner else shown

    def unit(name: str) -> str:
        return units.get(name, "")

    stocks = Section(
        msg("explain_stocks"),
        [label("name"), label("unit"), msg("explain_rate")],
        [[show(s), unit(s), str(by_name[s].rate)] for s in comp.stock_names],
    )
    if not stocks.rows:
        stocks.note = msg("explain_none")
    sections = [stocks, _stateful_section(comp, by_name)]
    if comp.const_order:
        constants = [[show(n), unit(n), _written(by_name[n])] for n in comp.const_order]
        columns = [label("name"), label("unit"), label("equation")]
        sections.append(Section(msg("explain_constants"), columns, constants))
    initial = [
        [str(i), show(n), unit(n), _initial(by_name[n])] for i, n in enumerate(comp.init_order, 1)
    ]
    columns = ["#", label("name"), label("unit"), label("equation")]
    sections.append(Section(msg("explain_initial"), columns, initial))
    step = [
        [str(i), show(n), _kind(by_name[n]), unit(n), _definition(by_name[n])]
        for i, n in enumerate(comp.eval_order, 1)
    ]
    columns = ["#", label("name"), label("kind"), label("unit"), label("equation")]
    sections.append(Section(msg("explain_step"), columns, step))
    return sections


def _initial(e: ir.Element) -> str:
    if node_kind(e) in ("stock", "hstock"):
        return _written(e)
    return _definition(e)


def explain(model: Model, stage: str = "plan") -> Explanation:
    """The plan (or the IR at a ``stage``) of a model; see :meth:`Model.explain`."""
    if stage not in STAGES:
        raise ValueError(f"unknown stage {stage!r}; use one of {', '.join(STAGES)}")
    comp = model.compiled
    head = f"{msg('explain_' + stage, name=model.name)} · moniac IR {ir.IR_VERSION}"
    title = head + "\n" + _settings(comp.ir)
    if stage == "ir":
        model_ir = model.to_ir()
        units = {e.name: e.unit or "" for e in model_ir.elements}
        section = _elements_section(msg("explain_elements"), model_ir.elements, units)
        return Explanation(stage, title, [section], model_ir)
    expanded = comp.expanded.model
    if stage == "expanded":
        units = {e.name: e.unit or "" for e in expanded.elements}
        section = _elements_section(msg("explain_elements"), expanded.elements, units)
        return Explanation(stage, title, [section], expanded)
    return Explanation(stage, title, _plan(model), expanded)
