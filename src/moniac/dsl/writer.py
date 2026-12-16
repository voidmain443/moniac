"""Write a :class:`~moniac.core.model.Model` back to the moniac language.

The text reads back to the same model: definitions keep their order (a blank line
separates kinds) and numbers keep every digit, so ``mn.parse(m.to_markdown())`` has the
same IR as ``m``. Python functions, stock-side ``inflows``/``outflows`` lists, lookup
extrapolation, data series and element labels have no SD-Markdown form yet.
"""

from __future__ import annotations

import math

import yaml

from ..i18n import pick


def _num(v: float) -> str:
    """``v`` with up to 12 significant digits, or all the digits it needs to read back.

    Infinity is ``1e309``, a number too large for a double, which reads back as infinity
    where only a number may stand: in lookup points and data values (LANG-LEX-7).
    """
    if math.isinf(v):
        return "1e309" if v > 0 else "-1e309"
    short = f"{v:.12g}"
    return short if float(short) == v else repr(float(v))


def _const(v: float) -> str:
    """A constant's value: a number, or ``INF`` (``-INF``) for infinity (LANG-LEX-7)."""
    if math.isinf(v):
        return "INF" if v > 0 else "-INF"
    return _num(v)


def _setting_text(text: str) -> str:
    """A text value of ``@sim``, in quotes when it has a blank or a quote (LANG-SET-1)."""
    if text and not any(c.isspace() or c in "\"'" for c in text):
        return text
    return f"'{text}'" if '"' in text else f'"{text}"'


def definition_line(e) -> str:
    if e.kind == "stock":
        head = f"stock {e.name}"
        body = f"INTEG({e.net}, {e.equation})" if e.net is not None else (e.equation or "0")
        line = f"{head} = {body}"
    elif e.kind == "flow":
        ends = f"{e.source or ''} -> {e.target or ''}".strip()
        line = f"flow {e.name}: {ends} = {e.equation}"
    elif e.kind == "const":
        line = f"const {e.name} = {_const(e.value) if e.value is not None else e.equation}"
    elif e.kind == "lookup":
        pts = ", ".join(f"({_num(x)}, {_num(y)})" for x, y in e.points or ())
        line = f"lookup {e.name} = {pts}"
    elif e.kind == "data":
        value = e.series if isinstance(e.series, (int, float)) else None
        line = f"data {e.name}" if value is None else f"data {e.name} = {_num(value)}"
    else:
        line = f"aux {e.name} = {e.equation}"
    if e.unit:
        line += f" [{e.unit}]"
    doc = pick(e.doc)
    if doc:
        line += f"  # {doc}"
    return line


def to_text(model, settings: bool = True) -> str:
    """Equations of ``model`` as moniac text, in the order they were defined.

    A blank line separates definitions of different kinds, so a model defined kind by
    kind (stocks, flows, auxiliaries, constants) reads in groups.
    """
    out = []
    if settings:
        parts = [f"start={_num(model.start)}", f"stop={_num(model.stop)}", f"dt={_num(model.dt)}"]
        if model.saveper:
            parts.append(f"saveper={_num(model.saveper)}")
        parts.append(f"method={model.method}")
        if model.time_unit:
            parts.append(f"time_unit={_setting_text(model.time_unit)}")
        out.append("@sim " + " ".join(parts))
    previous = None
    for e in model.elements.values():
        if out and e.kind != previous:
            out.append("")
        out.append(definition_line(e))
        previous = e.kind
    return "\n".join(out) + "\n"


def to_markdown(model) -> str:
    """A literate Markdown model document (front matter + ``sd`` block)."""
    front = {
        k: v
        for k, v in model.meta.items()
        if k not in ("time", "method", "start", "stop", "dt", "saveper", "time_unit")
    }
    front["id"] = model.name
    time = {"start": model.start, "stop": model.stop, "dt": model.dt}
    if model.saveper:
        time["saveper"] = model.saveper
    if model.time_unit:
        time["unit"] = model.time_unit
    front["time"] = time
    front["method"] = model.method
    fm = yaml.safe_dump(front, allow_unicode=True, sort_keys=False).strip()
    title = model.title
    desc = model.description
    body = [f"---\n{fm}\n---", "", f"# {title}", ""]
    if desc:
        body += [desc, ""]
    body += ["```sd", to_text(model, settings=False).rstrip(), "```", ""]
    return "\n".join(body)
