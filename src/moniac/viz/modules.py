"""Modules in diagrams: a module drawn as one box with its ports.

:func:`collapse` gives the model a diagram shows: every module that is not expanded
is one element of it, and the variables inside the module are left out. Links to and
from those variables become links to and from the box. ``m.diagram(expand="retailer")``
shows the inside of the module ``retailer``, with the modules inside it as boxes.
"""

from __future__ import annotations

import copy
import difflib
from collections.abc import Iterable
from dataclasses import dataclass, field

from ..core.elements import Element
from ..core.model import Model
from ..core.modules import Module, rename_element
from ..errors import ModelError
from ..i18n import msg


@dataclass
class View:
    """A model with its collapsed modules as boxes.

    Attributes
    ----------
    model:
        The model to lay out: the visible elements, and one element for every box.
    boxes:
        For every box (the path of its module) its input and its output ports.
    owner:
        For every variable that is not shown, the box it is in.
    """

    model: Model
    boxes: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = field(default_factory=dict)
    owner: dict[str, str] = field(default_factory=dict)

    def shown(self, name: str) -> str:
        """The element of the view that stands for ``name``."""
        return self.owner.get(name, name)

    def links(self, links: Iterable[dict], flows: Iterable[tuple[str, str]] = ()) -> list[dict]:
        """``links`` between the elements of the view: one link for all that join the
        same two, none inside a box, and one for every flow that crosses into a box
        (``flows``, as pairs of source and target). A link to or from a box has no
        polarity: several variables may stand behind it."""
        out: dict[tuple[str, str], dict] = {}
        rows = [*links, *({"source": s, "target": t, "kind": "info"} for s, t in flows)]
        for row in rows:
            source, target = self.shown(row["source"]), self.shown(row["target"])
            if source == target:
                continue
            if source not in self.boxes and target not in self.boxes:
                out.setdefault((source, target, row.get("kind", "info")), dict(row))  # type: ignore[arg-type]
                continue
            key = (source, target)
            kind = row.get("kind", "info")
            if key in out:  # a link of initial values only stays one
                kind = "init" if kind == out[key]["kind"] == "init" else "info"
            out[key] = {
                "source": source,
                "target": target,
                "polarity": None,
                "delayed": False,
                "kind": kind,
            }
        return list(out.values())

    def loops(self, loops: Iterable[dict]) -> list[dict]:
        """The loops all of whose variables the view shows."""
        return [row for row in loops if not any(v in self.owner for v in row["variables"])]


def expanded(model: Model, expand) -> set[str]:
    """The modules that ``expand`` opens: a path, several, or True for all of them."""
    records = model.module_records
    if expand is True:
        return set(records)
    if not expand:
        return set()
    if isinstance(expand, (str, Module)):
        wanted = [expand]
    elif isinstance(expand, (list, tuple, set, frozenset)):
        wanted = list(expand)
    else:
        raise ValueError(msg("expand_type", value=repr(expand)[:60]))
    out: set[str] = set()
    for path in wanted:
        path = getattr(path, "path", path)  # a Module
        if not isinstance(path, str):
            raise ValueError(msg("expand_type", value=repr(path)[:60]))
        if path not in records:
            options = difflib.get_close_matches(str(path), list(records), n=3, cutoff=0.5)
            hint = msg("did_you_mean", options=", ".join(map(repr, options)))
            raise ModelError(
                msg("module_unknown_expand", name=str(path)[:60], hint=hint if options else "")
            )
        parts = path.split(".")
        out.update(".".join(parts[: i + 1]) for i in range(len(parts)))  # and those around it
    return out


def collapse(model: Model, expand=None) -> View | None:
    """The view of ``model`` with every module that ``expand`` does not open as a box,
    or None when nothing is collapsed."""
    records = model.module_records
    opened = expanded(model, expand)
    boxes = [p for p in records if p not in opened and (p.rpartition(".")[0] in opened | {""})]
    if not boxes:
        return None
    owner = {name: box for name in model.elements for box in boxes if name.startswith(box + ".")}
    view = Model(model.name)
    view.meta = model.meta
    for dim in model.dims.values():
        view.dim(dim)
    out = View(view, owner=owner)
    for name, e in model.elements.items():
        box = owner.get(name)
        if box is None:
            view.add(_visible(e, out))
        elif box not in out.boxes:
            record = records[box]
            out.boxes[box] = (record.inputs, record.outputs)
            view.add(Element(name=box, kind="stock", equation="0"))
    for box in boxes:  # a module without variables
        if box not in out.boxes:
            out.boxes[box] = (records[box].inputs, records[box].outputs)
            view.add(Element(name=box, kind="stock", equation="0"))
    return out


def _visible(e: Element, view: View) -> Element:
    """A copy of ``e`` for the view: a flow whose stock is in a box ends in a cloud."""
    try:
        new = rename_element(e, e.name, view.shown)
    except Exception:  # noqa: BLE001 - an equation that cannot be read is still drawn
        new = copy.deepcopy(e)
    for end in ("source", "target"):
        if getattr(e, end) in view.owner:
            setattr(new, end, None)
    return new


def crossing_flows(model: Model, view: View) -> list[tuple[str, str]]:
    """The flows between a box and the rest, as links: from what the material leaves
    to what it enters."""
    out = []
    for name, e in model.elements.items():
        if e.kind != "flow":
            continue
        if e.source and view.shown(e.source) != view.shown(name):
            out.append((e.source, name))
        if e.target and view.shown(e.target) != view.shown(name):
            out.append((name, e.target))
    hidden = [(s, t) for s, t in out if s in view.owner or t in view.owner]
    return hidden
