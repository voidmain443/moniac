"""Stock-and-flow and causal loop diagrams in system dynamics notation, drawn as SVG.

Stocks are boxes, flows are pipes with a valve and a cloud where they cross the
model boundary, and information links are curved arrows marked with their
polarity, as in Vensim and Stella. Feedback loops get an R or B marker whose
arrow turns the way the loop runs. The layout is automatic; ``positions`` fixes
any variable (the studio saves them after a drag). With ``run=`` every variable
carries a small graph of its behaviour over the run.

The package, by module: ``text`` (label widths and SVG text), ``parts`` (the drawn
variables, pipes and links), ``geometry``, ``graph`` (the links and loops of a model),
``skeleton`` (stocks, flows and pipes), ``layout`` (sizes and free places), ``routing``
(links, signs and loop markers), ``render`` (SVG), ``store`` (saved layouts), ``sfd`` and
``cld`` (the two kinds of diagram) and ``result`` (the object a call returns).
"""

from .cld import cld_sketch
from .graph import model_links, model_loops
from .layout import Layout
from .parts import Link, Node, Pipe
from .render import render
from .result import Sketch
from .sfd import sketch
from .store import (
    MAX_POSITION,
    bad_position,
    given_positions,
    layout_file,
    position,
    saved_positions,
)
from .text import display_label, text_width, wrap

__all__ = [
    "MAX_POSITION",
    "Layout",
    "Link",
    "Node",
    "Pipe",
    "Sketch",
    "bad_position",
    "cld_sketch",
    "display_label",
    "given_positions",
    "layout_file",
    "model_links",
    "model_loops",
    "position",
    "render",
    "saved_positions",
    "sketch",
    "text_width",
    "wrap",
]
