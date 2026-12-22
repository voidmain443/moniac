"""The stock-and-flow diagram of a model."""

from __future__ import annotations

from .graph import model_links, model_loops
from .layout import Layout
from .render import render
from .result import Sketch
from .store import saved_positions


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
) -> Sketch:
    """Stock-and-flow diagram of ``model`` in system dynamics notation.

    ``run`` (a result DataFrame) draws a small graph of every variable inside the
    diagram; ``baseline`` adds a second run in grey for comparison. ``positions``
    maps variable names to ``(x, y)`` to fix them in place; by default the layout
    saved from the studio is used when there is one (pass ``{}`` to ignore it).
    """
    if positions is None:
        positions = saved_positions(model)
    links = model_links(model, polarity=polarity)
    loop_rows = model_loops(model, links) if loops else []
    values = dict(run.attrs.get("params") or {}) if run is not None else {}
    lay = Layout(
        model,
        positions=positions,
        sparks=run is not None,
        constants=constants,
        links=links,
        loops=loop_rows,
        lang=lang,
        values=values,
    )
    title = model.title
    return Sketch(render(lay, run=run, baseline=baseline, title=title), title, lay.positions())
