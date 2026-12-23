"""Modules in the studio's diagram: a frame around the variables of every open module, and
a first layout that keeps the variables of each module together.

:func:`frames` draws around what a layout shows of a module, at every depth. A layout of
its own does not know modules, so the variables of two modules may stand between each
other; :func:`grouped_positions` lays out the inside of every module first, from the
deepest, and places each as one block in the module around it. The studio starts from
these positions when the model has modules and no position was saved.
"""

from __future__ import annotations

import copy

from ...core.elements import Element
from ...core.model import Model
from .layout import Layout
from .text import display_label

#: Room between a frame and what it holds, and above it for the name of the module.
FRAME_PAD = 14.0
FRAME_HEAD = 22.0


def owner(name: str, paths) -> str:
    """The innermost module of ``paths`` that holds the variable ``name`` ("" for none)."""
    best = ""
    for p in paths:
        if name.startswith(p + ".") and len(p) > len(best):
            best = p
    return best


def open_paths(model, closed) -> list[str]:
    """The modules of ``model`` that are open when those of ``closed`` are closed: every
    module that is not one of them and in none of them."""
    shut = tuple(p + "." for p in closed)
    return [p for p in model.module_records if p not in closed and not p.startswith(shut)]


def frames(lay: Layout, model, paths, lang: str | None = None) -> list[dict]:
    """A frame for each of the open modules ``paths``, around the variables, pipes and
    boxes that ``lay`` shows inside it and the frames of the modules inside it, the
    outermost first."""
    order = {p: i for i, p in enumerate(paths)}
    rects: dict[str, tuple[float, float, float, float]] = {}
    for p in sorted(paths, key=lambda q: -q.count(".")):  # the innermost first
        inside = p + "."
        boxes = [n.bbox() for name, n in lay.nodes.items() if name.startswith(inside)]
        for f, pipe in lay.pipes.items():
            e = lay.model.elements.get(f)
            if not f.startswith(inside) or e is None:
                continue
            # a pipe to a stock outside the module crosses the frame and is left out
            if all(end is None or end.startswith(inside) for end in (e.source, e.target)):
                pts = [*pipe.points, *pipe.clouds]
                xs, ys = [x for x, _ in pts], [y for _, y in pts]
                boxes.append((min(xs) - 16, min(ys) - 14, max(xs) + 16, max(ys) + 12))
        boxes += [r for q, r in rects.items() if q.startswith(inside)]
        if not boxes:
            continue
        rects[p] = (
            min(b[0] for b in boxes) - FRAME_PAD,
            min(b[1] for b in boxes) - FRAME_PAD - FRAME_HEAD,
            max(b[2] for b in boxes) + FRAME_PAD,
            max(b[3] for b in boxes) + FRAME_PAD,
        )
    return [
        {
            "path": p,
            "label": display_label(model, p, lang),
            "depth": p.count("."),
            "rect": rects[p],
        }
        for p in sorted(rects, key=lambda q: (q.count("."), order[q]))
    ]


def grouped_positions(
    model,
    links,
    *,
    lang: str | None = None,
    sparks: bool = False,
    sliders=False,
    rows=None,
) -> dict[str, tuple[float, float]]:
    """Positions for every variable of ``model`` with all modules open, each module laid
    out as one block in the module around it: empty for a model without modules.

    The inside of a module is laid out as a model of its own, with the modules inside it
    as boxes of the size of their blocks, and its links are those of ``links`` (and of
    the flows) that join two of its parts.
    """
    records = model.module_records
    if not records:
        return {}
    paths = list(records)
    held = {name: owner(name, paths) for name in model.elements}
    children: dict[str, list[str]] = {"": [], **{p: [] for p in paths}}
    for p in paths:
        children[p.rpartition(".")[0]].append(p)
    blocks: dict[str, tuple[float, float, dict[str, tuple[float, float]]]] = {}
    for p in [*sorted(paths, key=lambda q: -q.count(".")), ""]:
        sub = _block_model(model, held, p, children[p])
        lay = Layout(
            sub,
            sparks=sparks,
            sliders=sliders,
            links=_block_links(model, links, held, p, children[p]),
            lang=lang,
            boxes={c: (records[c].inputs, records[c].outputs) for c in children[p]},
            sizes={c: blocks[c][:2] for c in children[p]},
            rows={k: v for k, v in (rows or {}).items() if k in sub.elements},
        )
        if p == "":
            placed = _placed(lay, blocks, 0.0, 0.0)
            return {name: (round(x, 1), round(y, 1)) for name, (x, y) in placed.items()}
        x0, y0, x1, y1 = lay.bounds(pad=0.0)
        cx, cy = (x0 + x1) / 2, (y0 + y1 - FRAME_HEAD) / 2  # the middle of the frame
        w = x1 - x0 + 2 * FRAME_PAD
        h = y1 - y0 + 2 * FRAME_PAD + FRAME_HEAD
        blocks[p] = (max(w, 140.0), max(h, 60.0), _placed(lay, blocks, cx, cy))
    return {}  # not reached: the last block is the model itself


def _shown(held: dict[str, str], p: str, name: str | None) -> str | None:
    """What stands for ``name`` in the block of ``p``: itself, the module inside ``p``
    that holds it, or None when it is outside ``p``. ``held`` names the module that holds
    each variable."""
    if name is None or name not in held:
        return None
    o = held[name]
    if o == p:
        return name
    inside = p + "." if p else ""
    if o.startswith(inside):
        return inside + o[len(inside) :].split(".")[0]
    return None


def _block_model(model, held, p: str, inner: list[str]) -> Model:
    """The variables of the block of ``p`` as a model of their own, with a stock for each
    module ``inner`` to it. A flow to a stock of another block comes from a cloud or goes
    to one."""
    sub = Model(model.name)
    sub.meta = model.meta
    for name, e in model.elements.items():
        if held[name] == p:
            new = copy.copy(e)
            for end in ("source", "target"):
                there = getattr(e, end)
                setattr(new, end, there if there and _shown(held, p, there) == there else None)
            sub.add(new)
    for c in inner:
        sub.add(Element(name=c, kind="stock", equation="0"))
    return sub


def _block_links(model, links, held, p: str, inner: list[str]) -> list[dict]:
    """The links of the block of ``p``, once each: those of ``links``, and those of a flow
    to what it leaves and enters where no pipe of the block joins them. A link to the box
    of a module ``inner`` to the block has no polarity and no delay."""
    pairs = [(r["source"], r["target"], r) for r in links]
    for name, e in model.elements.items():
        if e.kind != "flow" or _shown(held, p, name) is None:
            continue
        for a, b, other in ((e.source, name, e.source), (name, e.target, e.target)):
            if other is None or (_shown(held, p, name) == name and _shown(held, p, other) == other):
                continue  # no end, or the pipe of the block joins them
            pairs.append((a, b, {"kind": "info"}))
    joined: dict[tuple[str, str], dict] = {}
    for a, b, row in pairs:
        s, t = _shown(held, p, a), _shown(held, p, b)
        if s is None or t is None or s == t or (s, t) in joined:
            continue
        boxed = s in inner or t in inner
        joined[(s, t)] = {
            "source": s,
            "target": t,
            "polarity": None if boxed else row.get("polarity"),
            "delayed": False if boxed else bool(row.get("delayed")),
            "kind": row.get("kind", "info"),
        }
    return list(joined.values())


def _placed(lay: Layout, blocks, cx: float, cy: float) -> dict[str, tuple[float, float]]:
    """The places of the variables that a laid-out block shows, from ``(cx, cy)``: a
    module inside it puts its own variables around the place of its box."""
    out: dict[str, tuple[float, float]] = {}
    for name, n in lay.nodes.items():
        if name in blocks:
            for m, (dx, dy) in blocks[name][2].items():
                out[m] = (n.x - cx + dx, n.y - cy + dy)
        else:
            out[name] = (n.x - cx, n.y - cy)
    return out


def box_positions(positions, paths) -> dict[str, tuple[float, float]]:
    """Where each closed module of ``paths`` stands: in the middle of the places of its
    variables."""
    out = {}
    for p in paths:
        inside = [xy for name, xy in positions.items() if name.startswith(p + ".")]
        if inside:
            xs, ys = [x for x, _ in inside], [y for _, y in inside]
            out[p] = (round((min(xs) + max(xs)) / 2, 1), round((min(ys) + max(ys)) / 2, 1))
    return out
