"""The stock-and-flow diagram of a model."""

from __future__ import annotations

from ..modules import collapse, crossing_flows
from .graph import model_links, model_loops
from .layout import Layout
from .render import render
from .result import Sketch
from .store import given_positions, saved_positions


def sketch(
    model,
    *,
    run=None,
    baseline=None,
    positions=None,
    constants: bool = True,
    polarity: bool = True,
    loops: bool = True,
    lang: str | None = None,
    expand=None,
) -> Sketch:
    """Stock-and-flow diagram of ``model`` in system dynamics notation.

    ``run`` (a result DataFrame) draws a small graph of every variable inside the
    diagram; ``baseline`` adds a second run in grey for comparison. ``positions``
    maps variable names to ``(x, y)`` to fix them in place; by default the layout
    saved from the studio is used when there is one (pass ``{}`` to ignore it).
    A module is one box with its ports; ``expand`` names the modules to show the inside
    of (a path, several, or True for all).
    """
    positions = saved_positions(model) if positions is None else given_positions(positions)
    links = model_links(model, polarity=polarity)
    loop_rows = model_loops(model, links) if loops else []
    values = dict(run.attrs.get("params") or {}) if run is not None else {}
    title = model.title
    view = collapse(model, expand)
    boxes = None
    if view is not None:
        links = view.links(links, crossing_flows(model, view))
        loop_rows = view.loops(loop_rows)
        model, boxes = view.model, view.boxes
    lay = Layout(
        model,
        positions=positions,
        sparks=run is not None,
        constants=constants,
        links=links,
        loops=loop_rows,
        lang=lang,
        values=values,
        boxes=boxes,
    )
    return Sketch(render(lay, run=run, baseline=baseline, title=title), title, lay.positions())
