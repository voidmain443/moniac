"""Causal loop diagrams, drawn with the layout of the stock-and-flow diagram."""

from __future__ import annotations

import math

from .layout import Layout
from .render import render
from .result import Sketch
from .store import given_positions


class _CLDModel:
    """Just enough of a model for :class:`Layout`: every variable is an auxiliary."""

    def __init__(self, names, label=None):
        from ...core.elements import Element

        self._label = label
        self._els = [Element(n, "aux") for n in names]
        self.elements = {e.name: e for e in self._els}
        self.stocks, self.flows = [], []

    def __iter__(self):
        return iter(self._els)

    def label(self, name, lang=None):
        return name if self._label is None else self._label(name, lang)


def cld_sketch(cld, *, positions=None, lang: str | None = None) -> Sketch:
    """Causal loop diagram: variables on a circle, loops kept together, curved signed links.

    A diagram made from a model shows the labels of its variables in ``lang``.
    """
    names = cld.variables
    loops = cld.loops()
    found: dict[str, None] = {}
    for _, r in loops.sort_values("length", ascending=False).iterrows():
        found.update(dict.fromkeys(r["variables"]))
    order = list(dict.fromkeys([*found, *names]))
    n = len(order)
    radius = max(120.0, 34.0 * n)
    auto = {}
    for i, v in enumerate(order):
        a = -math.pi / 2 + 2 * math.pi * i / max(n, 1)
        auto[v] = (radius * math.cos(a), radius * math.sin(a))
    auto.update({k: v for k, v in given_positions(positions).items() if k in auto})
    links = [
        {
            "source": lk["source"],
            "target": lk["target"],
            "polarity": lk.get("polarity"),
            "delayed": bool(lk.get("delayed")),
            "kind": "info",
        }
        for lk in cld.links
    ]
    loop_rows = [
        {"id": idx, "length": int(r["length"]), "variables": list(r["variables"])}
        for idx, r in loops.iterrows()
    ]
    lay = Layout(
        _CLDModel(order, getattr(cld, "label", None)),
        positions=auto,
        links=links,
        loops=loop_rows,
        center=(0.0, 0.0),
        lang=lang,
    )
    return Sketch(render(lay, title=cld.title), cld.title, lay.positions(), kind="cld")
