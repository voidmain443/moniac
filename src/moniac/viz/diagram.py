"""Stock-and-flow and causal loop diagrams as Mermaid text.

:func:`draw_model` and :func:`draw_cld` are what ``Model.diagram()`` and
``CLD.diagram()`` call: they pick the SVG sketch (:mod:`moniac.viz.sketch`) or the
Mermaid text of this module.

Mermaid renders natively in GitHub Markdown, JupyterLab 4.1+ and VS Code
1.121+. In other front ends (Google Colab, classic Notebook) use
``diagram.html()`` / ``diagram.show("html")``, which loads mermaid.js from a
CDN, or save the Markdown and view it on GitHub.
"""

from __future__ import annotations

import html
import itertools
import re

from ..core.frames import to_pandas
from ..i18n import pick

_CLASSES = [
    "classDef stock fill:#eaf2fd,stroke:#257de0,stroke-width:2px,color:#191919",
    "classDef flow fill:#fff4ee,stroke:#f47230,stroke-width:1.5px,color:#191919",
    "classDef aux fill:#ffffff,stroke:#c2c2c2,color:#191919",
    "classDef const fill:#f9f9f9,stroke:#e7e7e7,color:#666666",
    "classDef data fill:#f9f9f9,stroke:#00b894,color:#191919",
    "classDef cloud fill:#ffffff,stroke:#c2c2c2,stroke-dasharray:3 3,color:#c2c2c2",
    "classDef module fill:#ffffff,stroke:#191919,stroke-width:2px,color:#191919",
]
_counter = itertools.count(1)

# The page loads this script in the browser. The address names one exact release, which the
# CDN never changes, so that a later release of mermaid cannot put other code into a page.
_MERMAID_JS = "https://cdn.jsdelivr.net/npm/mermaid@11.17.2/dist/mermaid.esm.min.mjs"


# Mermaid reads "#name;" and "#number;" inside a label as one character
_ENTITIES = {
    "#": "#35;",
    "&": "#38;",
    '"': "#quot;",
    "`": "#96;",
    "<": "#lt;",
    ">": "#gt;",
    "%": "#37;",
}


def _q(text: str) -> str:
    """``text`` as a quoted Mermaid label on one line.

    A label is model text, which people share. Line breaks are folded, and the characters
    that could end the label, close the code block around the diagram, start a tag or
    start a Mermaid directive are written as entity codes, so that a label stays a label
    wherever the diagram is shown.
    """
    flat = " ".join(str(text).split())
    return '"' + "".join(_ENTITIES.get(ch, ch) for ch in flat) + '"'


def fenced(text: str, info: str = "") -> str:
    """``text`` as a Markdown code block that nothing inside it can end.

    The fence is one backtick longer than the longest run of backticks in the text.
    """
    longest = max((len(run) for run in re.findall("`+", text)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}{info}\n{text}{'' if text.endswith(chr(10)) else chr(10)}{fence}"


class Diagram:
    """Mermaid diagram source with notebook display support."""

    def __init__(self, source: str, title: str | None = None):
        self.source = source
        self.title = title

    def to_markdown(self) -> str:
        return fenced(self.source, "mermaid")

    def _repr_markdown_(self) -> str:
        return self.to_markdown()

    def _repr_mimebundle_(self, include=None, exclude=None):
        return {
            "text/markdown": self.to_markdown(),
            "text/vnd.mermaid": self.source,
            "text/plain": self.source,
        }

    def html(self) -> str:
        """HTML that renders the diagram with mermaid.js from a CDN."""
        uid = f"moniac-mermaid-{next(_counter)}"
        return (
            f'<pre class="mermaid" id="{uid}">{html.escape(self.source)}</pre>\n'
            '<script type="module">\n'
            f"import mermaid from '{_MERMAID_JS}';\n"
            "mermaid.initialize({ startOnLoad: false });\n"
            f"await mermaid.run({{ nodes: [document.getElementById('{uid}')] }});\n"
            "</script>"
        )

    def show(self, renderer: str = "html"):
        """Display in a notebook. ``renderer="html"`` works in Colab and classic Notebook."""
        from IPython.display import HTML, Markdown, display

        display(HTML(self.html()) if renderer == "html" else Markdown(self.to_markdown()))

    def save(self, path) -> None:
        """Save as ``.md`` (fenced), ``.mmd`` (source) or ``.html`` (standalone page)."""
        from pathlib import Path

        p = Path(path)
        suffix = p.suffix.lower()
        if suffix == ".mmd":
            text = self.source
        elif suffix in (".html", ".htm"):
            title = html.escape(self.title or "moniac diagram")
            text = f"<!DOCTYPE html>\n<html><head><meta charset='utf-8'><title>{title}</title></head><body>\n{self.html()}\n</body></html>\n"
        else:
            text = self.to_markdown() + "\n"
        p.write_text(text, encoding="utf-8")

    def __repr__(self) -> str:
        return self.source


def model_diagram(
    model,
    kind: str = "sfd",
    *,
    direction: str = "LR",
    constants: bool = True,
    polarity: bool = False,
    expand=None,
) -> Diagram:
    """Stock-and-flow diagram (``kind="sfd"``) or causal loop diagram (``kind="cld"``).

    A module is one node with its ports in the label; ``expand`` names the modules to
    show the inside of.
    """
    if kind == "cld":
        from ..dsl.cld import CLD

        return cld_diagram(CLD.from_model(model), direction=direction)
    from .modules import collapse

    title = pick(model.meta.get("title")) or model.name
    view = collapse(model, expand)
    if view is not None:
        return _module_diagram(model, view, direction, constants, polarity, title)
    comp = model.compiled
    ids: dict[str, str] = {}
    lines = [f"flowchart {direction}"]
    lines += ["  " + c for c in _CLASSES]

    def node_id(name: str) -> str:
        if name not in ids:
            ids[name] = f"n{len(ids)}"
        return ids[name]

    lines += _nodes_and_pipes(model, ids, node_id, constants, {})
    sign = {}
    if polarity:
        table = model.links()
        sign = {(r.source, r.target): r.polarity for r in table.itertuples(index=False)}
    for target, tree in comp.user_trees.items():
        from ..core.expr import names_and_calls

        names, calls = names_and_calls(tree)
        sources = list(
            dict.fromkeys(names + [c.func.id for c in calls if c.func.id in model.elements])
        )
        for src in sources:
            if src not in ids or src == target or target not in ids:
                continue
            if model.elements[target].kind == "stock" and model.elements[target].net is None:
                continue
            lab = sign.get((src, target))
            arrow = f"-.->|{_q(lab)}|" if lab else "-.->"
            lines.append(f"  {ids[src]} {arrow} {ids[target]}")
    return Diagram("\n".join(lines) + "\n", title=title)


def _nodes_and_pipes(model, ids: dict, node_id, constants: bool, boxes: dict) -> list[str]:
    """The lines of the nodes and of the pipes of the flows; ``boxes`` are the modules
    drawn as one node, with their ports."""
    lines = []
    for e in model.elements.values():
        if e.kind == "const" and not constants:
            continue
        nid = node_id(e.name)
        text = _q(model.label(e.name))
        if e.name in boxes:
            inputs, outputs = boxes[e.name]
            ports = [f"→ {p}" for p in inputs] + [f"{p} →" for p in outputs]
            text = _q(" · ".join([model.label(e.name), *ports]))
            lines.append(f"  {nid}[[{text}]]:::module")
        elif e.kind == "stock":
            lines.append(f"  {nid}[{text}]:::stock")
        elif e.kind == "flow":
            lines.append(f"  {nid}{{{{{text}}}}}:::flow")
        elif e.kind == "const":
            lines.append(f"  {nid}([{text}]):::const")
        elif e.kind == "data":
            lines.append(f"  {nid}[/{text}/]:::data")
        elif e.kind == "lookup":
            lines.append(f"  {nid}([{text}]):::const")
        else:
            lines.append(f"  {nid}({text}):::aux")
    clouds = itertools.count()
    for f in model.flows:
        e = model.elements[f]
        fid = ids[f]
        if e.source:
            lines.append(f"  {ids[e.source]} === {fid}")
        else:
            cid = f"c{next(clouds)}"
            lines.append(f'  {cid}((" ")):::cloud === {fid}')
        if e.target:
            lines.append(f"  {fid} ==> {ids[e.target]}")
        else:
            cid = f"c{next(clouds)}"
            lines.append(f'  {fid} ==> {cid}((" ")):::cloud')
    return lines


def _module_diagram(model, view, direction, constants, polarity, title) -> Diagram:
    """The Mermaid diagram of a model some of whose modules are boxes."""
    from .modules import crossing_flows
    from .sketch.graph import model_links

    ids: dict[str, str] = {}

    def node_id(name: str) -> str:
        if name not in ids:
            ids[name] = f"n{len(ids)}"
        return ids[name]

    lines = [f"flowchart {direction}"]
    lines += ["  " + c for c in _CLASSES]
    lines += _nodes_and_pipes(view.model, ids, node_id, constants, view.boxes)
    rows = model_links(model, polarity=polarity)
    for row in view.links(rows, crossing_flows(model, view)):
        src, target = row["source"], row["target"]
        if src not in ids or target not in ids or row.get("kind") == "init":
            continue
        lab = row.get("polarity") if polarity else None
        arrow = f"-.->|{_q(lab)}|" if lab else "-.->"
        lines.append(f"  {ids[src]} {arrow} {ids[target]}")
    return Diagram("\n".join(lines) + "\n", title=title)


def cld_diagram(cld, *, direction: str = "LR", lang: str | None = None) -> Diagram:
    """Causal loop diagram with link polarity (and ‖ for delays).

    A diagram made from a model shows the labels of its variables in ``lang``.
    """
    ids: dict[str, str] = {}
    lines = [f"flowchart {direction}"]
    for v in cld.variables:
        ids[v] = f"n{len(ids)}"
        lines.append(f"  {ids[v]}({_q(cld.label(v, lang))})")
    for link in cld.links:
        lab = link["polarity"] + (" ‖" if link.get("delayed") else "")
        lines.append(f"  {ids[link['source']]} -->|{_q(lab)}| {ids[link['target']]}")
    return Diagram("\n".join(lines) + "\n", title=cld.title)


_CELL = {"&": "&amp;", "<": "&lt;", ">": "&gt;", "\\": "\\\\", "|": "\\|", "[": "\\["}


def _cell(value) -> str:
    """A value as the text of one table cell: one line, and no tag, link or column of its own."""
    flat = " ".join(str(value).split())
    return "".join(_CELL.get(ch, ch) for ch in flat)


def markdown_table(frame) -> str:
    """Minimal Markdown table without extra dependencies."""
    cols = [_cell(frame.index.name or "")] + [_cell(c) for c in frame.columns]
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for idx, row in frame.iterrows():
        cells = [_cell(idx)] + [_cell(v) for v in row.tolist()]
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out)


def draw_model(
    model,
    kind: str = "sfd",
    *,
    style: str = "sketch",
    run=None,
    baseline=None,
    positions=None,
    lang: str | None = None,
    **kwargs,
):
    """The diagram :meth:`moniac.Model.diagram` returns (see there for the options)."""
    if style == "mermaid":
        if kind == "cld":
            from ..dsl.cld import CLD

            direction = kwargs.get("direction", "LR")
            return cld_diagram(CLD.from_model(model), direction=direction, lang=lang)
        return model_diagram(model, kind=kind, **kwargs)
    if style != "sketch":
        raise ValueError(f"style must be 'sketch' or 'mermaid', not {style!r}")
    from .sketch import cld_sketch, sketch

    if kind == "cld":
        from ..dsl.cld import CLD

        return cld_sketch(CLD.from_model(model), positions=positions, lang=lang)
    if kind != "sfd":
        raise ValueError(f"kind must be 'sfd' or 'cld', not {kind!r}")
    if run is True:
        run = model.run()
    if baseline is True:
        baseline = model.run()
    run, baseline = to_pandas(run), to_pandas(baseline)
    return sketch(model, run=run, baseline=baseline, positions=positions, lang=lang, **kwargs)


def draw_cld(cld, *, style: str = "sketch", positions=None, lang: str | None = None, **kwargs):
    """The diagram :meth:`moniac.CLD.diagram` returns: SVG sketch or Mermaid text."""
    if style == "mermaid":
        return cld_diagram(cld, lang=lang, **kwargs)
    if style != "sketch":
        raise ValueError(f"style must be 'sketch' or 'mermaid', not {style!r}")
    from .sketch import cld_sketch

    return cld_sketch(cld, positions=positions, lang=lang)


def cld_markdown(cld) -> str:
    """A causal loop diagram as Markdown: the Mermaid block and the table of loops."""
    text = cld_diagram(cld).to_markdown()
    loops = cld.loops()
    if len(loops):
        text += "\n\n" + markdown_table(loops.drop(columns=["variables"]))
    return text


def cld_html(cld) -> str:
    """A causal loop diagram as HTML: the SVG sketch and the table of loops."""
    from .sketch import cld_sketch

    loops = cld.loops()
    table = loops.drop(columns=["variables"]).to_html() if len(loops) else ""
    return f"<div>{cld_sketch(cld).svg}</div>{table}"
