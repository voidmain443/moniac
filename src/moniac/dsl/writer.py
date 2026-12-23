"""Write a :class:`~moniac.core.model.Model` back to the moniac language.

The text reads back to the same model: definitions keep their order (a blank line
separates kinds) and numbers keep every digit, so ``mn.parse(m.to_markdown())`` has the
same IR as ``m``. Python functions, data series and element labels have no SD-Markdown
form yet, and what would change the model is refused (LANG-LIMIT-1): a lookup that
extrapolates, a unit or a dimension that does not read back as the same one. A model with
named dimensions starts with its ``dim`` lines, and every variable is written with its
dimensions: ``stock population[region, age] = ...``.

A model is text that people share, and its units, notes and title can come from anywhere
(a JSON file, a program). What the language writes on one line is written on one line
here: a line break inside a unit or a note would otherwise start a new line of the
model, and the text would read back with definitions that the model never had.
"""

from __future__ import annotations

import copy
import functools
import math
import re

import yaml

from ..core.dims import not_too_deep, shown_names, shown_text
from ..core.modules import rename_element, resolve, scopes, shorten
from ..core.units import same_unit
from ..errors import DimensionError, ModelError
from ..i18n import msg, pick
from ..ir.model import subscript_text
from ..ir.nodes import is_label, is_path, is_plain_label

# the start of a code block in Markdown, as the reader of model documents finds it
_FENCE = re.compile(r"^(\s{0,3})(`{3,}|~{3,})")


def _one_line(text) -> str:
    """``text`` on one line: each line break or run of blanks becomes one blank."""
    return " ".join(str(text).split())


def _unit(text) -> str:
    """A unit as the language can hold it: on one line, and without the brackets and the
    ``#`` that would end it early (a unit from a JSON file can hold any text)."""
    return _one_line(re.sub(r"[\[\]#]", " ", str(text)))


@functools.lru_cache(maxsize=1024)
def _unit_reads_back(unit: str) -> bool:
    """Whether ``unit``, written as a line of the language writes it, reads back as the
    same unit (UNIT-4). The parser itself decides, so a character that nobody listed is
    found as well: a bracket or a ``#`` ends the unit early, and a parenthesis that does
    not close takes the next line into the definition (LANG-LEX-2)."""
    from ..errors import MoniacError
    from .parser import parse

    written = _unit(unit)
    if not written:
        return False
    try:
        back = parse(f"const unit_holder = 1 [{written}]\nconst unit_after = 2\n")
    except (MoniacError, RecursionError):
        return False
    if list(back.elements) != ["unit_holder", "unit_after"]:
        return False
    holder, after = back.elements["unit_holder"], back.elements["unit_after"]
    return after.unit is None and same_unit(holder.unit, unit)


def check_unit(name: str, unit) -> None:
    """Refuse a unit that SD-Markdown cannot hold (LANG-LIMIT-1). What writes a whole
    model asks this; a single line (:func:`definition_line`) is written without the
    characters that would end the unit, because a ``repr`` never raises."""
    if unit is None or not str(unit).strip():
        return
    if not _unit_reads_back(str(unit)):
        raise ModelError(msg("write_unit", name=name, unit=shown_text(str(unit))))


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
        source, target = (_one_name(end) if end else "" for end in (e.source, e.target))
        ends = ": " + f"{source} -> {target}".strip()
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


# An element of these characters reads back whatever stands beside it
_SAFE_LABEL = re.compile(r"[\w .+-]++")


def _elements_read_back(elements) -> bool:
    """Whether each of ``elements``, on the line of a dimension of its own, reads back as
    the same element. The parser itself decides, as for a unit (:func:`check_unit`). Each
    has its own line, because an equation can name each of them alone: two parentheses
    that close each other over two names do not help there."""
    from ..core.dims import Dim
    from ..errors import MoniacError
    from .parser import parse

    lines = [dimension_line(Dim(f"d{i}", [x])) for i, x in enumerate(elements)]
    try:
        back = parse("\n".join([*lines, "const dim_after = 1", ""]))
    except (MoniacError, RecursionError):
        return False
    return list(back.elements) == ["dim_after"] and [d.elements for d in back.dims.values()] == [
        (x,) for x in elements
    ]


def check_dimension(dim) -> None:
    """Refuse a dimension whose line does not read back as the same dimension
    (LANG-LIMIT-1): a parenthesis that does not close in the name of an element takes the
    next line into this one (LANG-LEX-2)."""
    dimension_line(dim)  # an element that is no label is an error of its own
    asked = [x for x in dim.elements if not _SAFE_LABEL.fullmatch(x)]
    if not asked or _elements_read_back(asked):
        return
    while len(asked) > 1:  # the half that does not read back holds the element to name
        half = asked[: len(asked) // 2]
        asked = asked[len(half) :] if _elements_read_back(half) else half
    raise ModelError(msg("write_dimension", dim=shown_text(dim.name), element=shown_text(asked[0])))


def flow_ends(elements) -> dict[str, tuple[str | None, str | None]]:
    """``(source, target)`` of every flow of ``elements``, whichever side named the link:
    the flow (``source``, ``target``) or the stock (``outflows``, ``inflows``).

    SD-Markdown writes a link as an end of the flow, and a flow has one stock at each
    end. A flow that two stocks name on the same side has no form and is refused,
    because the model that read back would compute other numbers.
    """
    elements = list(elements)
    ends = {e.name: [e.source or None, e.target or None] for e in elements if e.kind == "flow"}
    for e in elements:
        if e.kind != "stock":
            continue
        for place, listed in ((1, e.inflows), (0, e.outflows)):
            for flow in listed:
                if flow not in ends:
                    continue  # the compiler names a listed flow that is no flow
                if ends[flow][place] not in (None, e.name):
                    side = "inflows" if place else "outflows"
                    stocks = (ends[flow][place], e.name)
                    raise ModelError(
                        msg(
                            "write_flow_stocks",
                            flow=flow,
                            first=stocks[0],
                            second=stocks[1],
                            side=side,
                        )
                    )
                ends[flow][place] = e.name
    return {name: (source, target) for name, (source, target) in ends.items()}


def _one_name(text) -> str:
    """A name as it stands in the head of a block or at an end of a flow. Text that is
    no name would be read as something else, so it is refused."""
    if not is_path(text):
        raise ModelError(msg("write_bad_name", name=shown_text(str(text))[:60]))
    return text


def macro_lines(macro) -> list[str]:
    """The block that defines a macro (LANG-MACRO-1): its head, a line for each of its
    elements, the ``return`` line and ``end``."""
    from ..core.lowering import element_from_ir

    doc = _one_line(pick(macro.doc) or "")
    params = ", ".join(_one_name(p) for p in macro.params)
    out = [f"macro {_one_name(macro.name)}({params}):" + (f"  # {doc}" if doc else "")]
    for e in macro.elements:
        if e.kind == "lookup" and e.extrapolate:
            raise ModelError(msg("write_extrapolate", name=f"{macro.name}.{e.name}"))
        check_unit(shown_text(f"{macro.name}.{e.name}"), e.unit)
    out += ["  " + definition_line(element_from_ir(e)) for e in macro.elements]
    out += [f"  return {_equation(macro.result)}", "end"]
    return out


class _Blocks:
    """Writes the elements of a model in order, those of a module inside its block.

    A block is opened where the first element of a module stands and again wherever
    the module goes on after other elements, so the elements keep their order
    (LANG-MOD-7). Inside it names are written as short as they read back (LANG-MOD-3).
    """

    def __init__(self, model):
        self.model = model
        self.records = model.module_records
        self.known = {*model.elements, *self.records}
        self.out: list[str] = []
        self.open: list[str] = []  # the paths of the blocks that are open
        self.written: set[str] = set()  # the modules whose head and ports are written
        self.previous: str | None = None
        self.ends = flow_ends(model.elements.values())
        # the elements that more than one dimension holds: no head can name one
        seen: dict[str, str] = {}
        self.shared: dict[str, list[str]] = {}
        for dim in model.dims.values():
            for label in dim.elements:
                if label in seen:
                    self.shared.setdefault(label, [seen[label]]).append(dim.name)
                seen.setdefault(label, dim.name)

    def pad(self) -> str:
        return "  " * len(self.open)

    def emit(self, lines: list[str], group: str) -> None:
        """Add ``lines``, after a blank line when their group differs from the last
        one; the first line of a block follows its head (``previous`` is None there)."""
        if self.out and self.out[-1] != "" and self.previous is not None and group != self.previous:
            self.out.append("")
        self.out.extend(self.pad() + line for line in lines)
        self.previous = group

    def goto(self, module: str) -> None:
        """Close and open blocks until the open block is ``module``."""
        target = scopes(module)[-2::-1] if module else []
        keep = 0
        while keep < min(len(self.open), len(target)) and self.open[keep] == target[keep]:
            keep += 1
        while len(self.open) > keep:
            self.close()
        for path in target[keep:]:
            record = self.records[path]
            doc = _one_line(pick(record.doc) or "") if path not in self.written else ""
            name = _one_name(path.rpartition(".")[2])
            self.emit([f"module {name}:" + (f"  # {doc}" if doc else "")], "module")
            self.open.append(path)
            self.previous = None

    def close(self) -> None:
        path = self.open[-1]
        if path not in self.written:
            self.written.add(path)
            outputs = self.records[path].outputs
            if outputs:
                self.out.append(f"{self.pad()}output {', '.join(map(_one_name, outputs))}")
        self.open.pop()
        self.out.append(f"{self.pad()}end")
        self.previous = "end"

    def short(self, name: str, scope: str, owner: str) -> str:
        got = shorten(name, scope, self.known)
        if got is None:
            module = scope or "?"
            local = resolve(name.split(".")[-1], scope, self.known)
            raise ModelError(
                msg("module_shadow", owner=owner, module=module, name=name, local=local)
            )
        return got

    def element(self, e, dims) -> None:
        module, local = e.name.rpartition(".")[::2]
        if module not in self.records:
            module, local = "", e.name  # the compiler reports a module that is missing
        self.goto(module)
        is_input = bool(module) and e.kind == "aux" and local in self.records[module].inputs
        kind = "input" if is_input else e.kind
        if module:
            # an input is written in terms of what is outside its module (LANG-MOD-2)
            scope = module.rpartition(".")[0] if is_input else module
            written = rename_element(e, local, lambda n: self.short(n, scope, e.name))
            if not is_input:
                for end in ("source", "target"):
                    if getattr(e, end):
                        setattr(written, end, self.short(getattr(e, end), module, e.name))
        else:
            written = e
        self.check(e, dims)
        if e.kind == "flow" and self.ends[e.name] != (e.source or None, e.target or None):
            # a stock names this flow from its side: written as the ends of the flow
            written = copy.copy(written)
            for end, stock in zip(("source", "target"), self.ends[e.name]):
                if stock is not None and not getattr(e, end):
                    setattr(written, end, self.short(stock, module, e.name) if module else stock)
        lines = definition_lines(written, dims)
        if is_input:
            lines = ["input" + line[len("aux") :] for line in lines]
        self.emit(lines, kind)

    def check(self, e, dims) -> None:
        """Refuse what the language has no form for and what changes the numbers of the
        model when it is left out (LANG-LIMIT-1)."""
        if e.kind == "lookup" and e.extrapolate:
            raise ModelError(msg("write_extrapolate", name=e.name))
        check_unit(e.name, e.unit)
        own = tuple(e.dims if e.dims is not None else (dims or ()))
        for subs in e.cases or ():
            for i, label in enumerate(subs):
                if label in self.shared and (i >= len(own) or label != own[i]):
                    held = shown_names(list(self.shared[label]))
                    raise ModelError(
                        msg("write_shared_element", name=e.name, element=label, dims=held)
                    )

    def finish(self) -> None:
        self.goto("")
        for path in self.records:  # a module without elements
            if path not in self.written:
                self.goto(path)
        self.goto("")


def _check_settings(model, key: str, written: str) -> None:
    """Refuse a method or a time unit that ``written`` does not give back (LANG-LIMIT-1):
    the text of a setting must not end its value and start another setting."""
    from ..errors import MoniacError
    from .parser import parse

    value = getattr(model, key)
    try:
        # the line after the settings shows that they end where they should
        model_back = parse(f"{written}const after = 2\n")
        back = getattr(model_back, key)
    except MoniacError:
        same = False
    else:
        if key == "method":
            same = back == str(value).lower()
        else:
            blank = not _one_line(value or "")  # no unit
            same = back == value or (not back if blank else bool(back) and same_unit(back, value))
    if not same or list(model_back.elements) != ["after"]:
        raise ModelError(msg("write_setting", setting=key, text=shown_text(str(value))))


@not_too_deep(ModelError)
def to_text(model, settings: bool = True) -> str:
    """Equations of ``model`` as moniac text, in the order they were defined.

    A blank line separates definitions of different kinds, so a model defined kind by
    kind (stocks, flows, auxiliaries, constants) reads in groups. The macros come
    first, and the elements of a module stand in its block.
    """
    out = []
    if settings:
        for key in ("start", "stop", "dt", "saveper"):
            value = getattr(model, key)
            if value is not None and math.isnan(value):  # @sim has no form for it
                raise ModelError(msg("bad_setting", setting=key, value=value))
        parts = [f"start={_num(model.start)}", f"stop={_num(model.stop)}", f"dt={_num(model.dt)}"]
        if model.saveper:
            parts.append(f"saveper={_num(model.saveper)}")
        texts = [f"method={model.method}"]
        if _one_line(model.time_unit or ""):
            texts.append(f"time_unit={_setting_text(_one_line(model.time_unit))}")
        for text in texts:
            _check_settings(model, text.split("=", 1)[0], f"@sim {text}\n")
        parts += texts
        out.append("@sim " + " ".join(parts))
    registry = model.dims
    if registry:
        if out:
            out.append("")
        for dim in registry.values():
            check_dimension(dim)
            out.append(dimension_line(dim))
    for macro in model.macro_records.values():
        if out:
            out.append("")
        out.extend(macro_lines(macro))
    blocks = _Blocks(model)
    blocks.out = out
    blocks.previous = "settings"
    for e in model.elements.values():
        blocks.element(e, model.dims_of(e.name) if registry else None)
    blocks.finish()
    while out and out[-1] == "":
        out.pop()
    return "\n".join(out) + "\n"


class _FrontMatter(yaml.SafeDumper):
    """YAML in which every value stays on the line of its key, and is written where it
    stands: no anchor and no alias, which the reader refuses (LANG-DOC-2)."""

    def ignore_aliases(self, data):
        return True


# The characters at which a reader of YAML or of the document starts a new line
_BREAKS = re.compile("[\n\r\x0b\x0c\x1c\x1d\x1e\x85\u2028\u2029]")


def _one_line_text(dumper: yaml.SafeDumper, text: str) -> yaml.ScalarNode:
    # a text with a line break is written in double quotes, where a break is an escape
    style = '"' if _BREAKS.search(text) else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", text, style=style)


_FrontMatter.add_representer(str, _one_line_text)


def front_matter(values: dict) -> str:
    """``values`` as the YAML of a front matter, without the lines of ``---`` around it.

    No value is folded or broken over lines, whatever its length and its text: the front
    matter ends at the first line that is ``---`` or ``...`` (LANG-DOC-2), and a text that
    a file gave must never write such a line, or a line that the rest of the document
    reads as its own.
    """
    text = yaml.dump(
        values, Dumper=_FrontMatter, allow_unicode=True, sort_keys=False, width=float("inf")
    )
    return text.strip()


def to_markdown(model) -> str:
    """A literate Markdown model document (front matter + ``sd`` block)."""
    with not_too_deep(ModelError):
        return _to_markdown(model)


def _to_markdown(model) -> str:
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
    head = front_matter({"time": time, "method": model.method})
    for key in ("method", "time_unit"):
        _check_settings(model, key, f"---\n{head}\n---\n")
    fm = front_matter(front)
    title = model.title
    desc = model.description
    body = [f"---\n{fm}\n---", "", f"# {_one_line(title)}", ""]
    if desc:
        body += [_prose(desc), ""]
    body += ["```sd", to_text(model, settings=False).rstrip(), "```", ""]
    return "\n".join(body)
