"""Write a :class:`~moniac.core.model.Model` back to the moniac language."""

from __future__ import annotations

import yaml

from ..i18n import pick

_ORDER = ("stock", "flow", "aux", "const", "lookup", "data")


def _num(v: float) -> str:
    return f"{v:.12g}"


def definition_line(e) -> str:
    if e.kind == "stock":
        head = f"stock {e.name}"
        body = f"INTEG({e.net}, {e.equation})" if e.net is not None else (e.equation or "0")
        line = f"{head} = {body}"
    elif e.kind == "flow":
        ends = f"{e.source or ''} -> {e.target or ''}".strip()
        line = f"flow {e.name}: {ends} = {e.equation}"
    elif e.kind == "const":
        line = f"const {e.name} = {_num(e.value) if e.value is not None else e.equation}"
    elif e.kind == "lookup":
        pts = ", ".join(f"({_num(x)}, {_num(y)})" for x, y in e.points or ())
        line = f"lookup {e.name} = {pts}"
    elif e.kind == "data":
        line = f"data {e.name}"
    else:
        line = f"aux {e.name} = {e.equation}"
    if e.unit:
        line += f" [{e.unit}]"
    doc = pick(e.doc)
    if doc:
        line += f"  # {doc}"
    return line


def to_text(model, settings: bool = True) -> str:
    """Equations of ``model`` as moniac text, grouped by kind."""
    out = []
    if settings:
        parts = [f"start={_num(model.start)}", f"stop={_num(model.stop)}", f"dt={_num(model.dt)}"]
        if model.saveper:
            parts.append(f"saveper={_num(model.saveper)}")
        parts.append(f"method={model.method}")
        if model.time_unit:
            parts.append(f"time_unit={model.time_unit}")
        out.append("@sim " + " ".join(parts))
    for kind in _ORDER:
        group = [e for e in model.elements.values() if e.kind == kind]
        if not group:
            continue
        if out:
            out.append("")
        out.extend(definition_line(e) for e in group)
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
