"""Write a :class:`~moniac.core.model.Model` back to the moniac language.

The text reads back to the same model: definitions keep their order (a blank line
separates kinds) and numbers keep every digit, so ``mn.parse(m.to_markdown())`` has the
same IR as ``m``. Python functions, stock-side ``inflows``/``outflows`` lists, lookup
extrapolation, data series and element labels have no SD-Markdown form yet. A model with
named dimensions starts with its ``dim`` lines, and every variable is written with its
dimensions: ``stock population[region, age] = ...``.

A model is text that people share, and its units, notes and title can come from anywhere
(a JSON file, a program). What the language writes on one line is written on one line
here: a line break inside a unit or a note would otherwise start a new line of the
model, and the text would read back with definitions that the model never had.
"""

from __future__ import annotations

import math
import re

import yaml

from ..core.dims import shown_text
from ..errors import DimensionError
from ..i18n import msg, pick
from ..ir.model import subscript_text
from ..ir.nodes import is_label, is_plain_label

# the start of a code block in Markdown, as the reader of model documents finds it
_FENCE = re.compile(r"^(\s{0,3})(`{3,}|~{3,})")


def _one_line(text) -> str:
    """``text`` on one line: each line break or run of blanks becomes one blank."""
    return " ".join(str(text).split())


def _unit(text) -> str:
    """A unit as the language can hold it: on one line, and without the brackets and the
    ``#`` that would end it early (a unit from a JSON file can hold any text)."""
    return _one_line(re.sub(r"[\[\]#]", " ", str(text)))


def _equation(text) -> str:
    """An equation on one line, without a comment of its own (which would take the unit
    and the note that follow it on the line)."""
    return _one_line(" ".join(line.split("#", 1)[0] for line in str(text).splitlines()))


def _prose(text) -> str:
    """The description as prose that opens no code block: a block marked ``sd`` in it
    would be read as a part of the model."""
    lines = str(text).splitlines(keepends=True)  # the lines as the reader splits them
    return "".join(_FENCE.sub(lambda m: m.group(1) + "\\" + m.group(2), ln) for ln in lines)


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


def _values(e) -> str:
    """The values of an array, the last dimension fastest; a ``;`` ends each of its runs."""
    array = e.value
    if array.ndim < 2:
        return ", ".join(_num(float(v)) for v in array.reshape(-1))
    rows = array.reshape(-1, array.shape[-1])
    return "; ".join(", ".join(_num(float(v)) for v in row) for row in rows)


def _tail(e) -> str:
    """The unit and the note that end a definition, both on its line."""
    unit = _unit(e.unit or "")
    out = f" [{unit}]" if unit else ""
    doc = _one_line(pick(e.doc) or "")
    return out + (f"  # {doc}" if doc else "")


def _subscripts(subs, dims, owner: str) -> str:
    """The subscripts ``subs`` of ``owner``, each the name of its dimension in ``dims``
    or one of that dimension's elements.

    A model built by a program can hold any text here. The name of a dimension is
    written without quotes and an element between them, so text that is neither
    would leave its brackets, or its line: it is refused (LANG-DIM-1).
    """
    for i, sub in enumerate(subs):
        dim = dims[i] if i < len(dims) else "?"
        if not is_plain_label(dim):
            error = msg("dim_unknown", owner=owner, dim=shown_text(dim), hint="")
            raise DimensionError(error, name=owner)
        if sub != dim and not is_label(sub):
            error = msg("dim_bad_label", label=shown_text(sub), dim=dim)
            raise DimensionError(error, name=owner)
    return subscript_text(subs)


def definition_lines(e, dims=None) -> list[str]:
    """The lines that define ``e``: one, or one for each part of an element defined part
    by part. ``dims`` are its dimensions when the element does not name them."""
    dims = tuple(e.dims if e.dims is not None else (dims or ()))
    sub = _subscripts(dims, dims, e.name)
    array = getattr(e, "is_array", False)
    word = {"stock": "stock", "flow": "flow", "const": "const"}.get(e.kind, "aux")
    ends = ""
    if e.kind == "flow":
        ends = ": " + f"{_one_line(e.source or '')} -> {_one_line(e.target or '')}".strip()
    if e.cases:
        lines = [
            f"{word} {e.name}{_subscripts(subs, dims, e.name)}{ends} = {_equation(text)}"
            for subs, text in e.cases.items()
        ]
        lines[0] += _tail(e)
        return lines
    if e.kind == "stock":
        head = f"stock {e.name}{sub}"
        initial = _values(e) if array else _equation(e.equation or "0")
        body = f"INTEG({_equation(e.net)}, {initial})" if e.net is not None else initial
        line = f"{head} = {body}"
    elif e.kind == "flow":
        line = f"flow {e.name}{sub}{ends} = {_equation(e.equation)}"
    elif e.kind == "const":
        if array:
            value = _values(e)
        else:
            value = _const(e.value) if e.value is not None else _equation(e.equation)
        line = f"const {e.name}{sub} = {value}"
    elif e.kind == "lookup":
        pts = ", ".join(f"({_num(x)}, {_num(y)})" for x, y in e.points or ())
        line = f"lookup {e.name} = {pts}"
    elif e.kind == "data":
        value = e.series if isinstance(e.series, (int, float)) else None
        line = f"data {e.name}" if value is None else f"data {e.name} = {_num(value)}"
    else:
        line = f"aux {e.name}{sub} = {_equation(e.equation)}"
    return [line + _tail(e)]


def definition_line(e, dims=None) -> str:
    """The definition of ``e`` as one line; the parts of an element defined part by part
    are joined with ``; ``."""
    return "; ".join(definition_lines(e, dims))


def dimension_line(dim) -> str:
    """The line that defines a dimension: ``dim region: seoul, busan``."""
    elements = _subscripts(dim.elements, [dim.name] * len(dim.elements), dim.name)
    return f"dim {dim.name}: " + elements[1:-1]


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
            parts.append(f"time_unit={_setting_text(_one_line(model.time_unit))}")
        out.append("@sim " + " ".join(parts))
    registry = model.dims
    if registry:
        if out:
            out.append("")
        out.extend(dimension_line(d) for d in registry.values())
    previous = None
    for e in model.elements.values():
        if out and e.kind != previous:
            out.append("")
        if registry:
            out.extend(definition_lines(e, model.dims_of(e.name)))
        else:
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
    body = [f"---\n{fm}\n---", "", f"# {_one_line(title)}", ""]
    if desc:
        body += [_prose(desc), ""]
    body += ["```sd", to_text(model, settings=False).rstrip(), "```", ""]
    return "\n".join(body)
