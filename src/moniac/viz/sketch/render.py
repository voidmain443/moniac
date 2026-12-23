"""A layout as SVG text."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import numpy as np

from ..style import INK, PALETTE
from .geometry import direction as _dir
from .parts import (
    LINE,
    PORT_LINE,
    ROW_H,
    ROW_TRACK_W,
    SLIDER_W,
    SPARK_H,
    SPARK_W,
    STOCK_SPARK,
    Link,
    Node,
    Pipe,
    row_label_width,
    row_width,
)
from .text import esc as _esc
from .text import num as _f
from .text import text_width

if TYPE_CHECKING:
    from .layout import Layout

FONT = "'Apple SD Gothic Neo','Malgun Gothic','Noto Sans KR','Segoe UI',system-ui,sans-serif"
PIPE = "#4a5361"
LINK = "#7d8fb5"
LINK_INIT = "#b9c1cd"
MUTED = "#5d6673"
FAINT = "#9aa3ad"
LEVEL = "#e3eefc"
BASE = "#b8bfc8"
LOOP_COLORS = {"R": "#d9480f", "B": "#1c6dd0", "U": "#868e96"}
KIND_COLORS = {"data": "#0b7a53", "lookup": "#7048c6"}
FRAME_LINE = "#c5cfdc"
FRAME_FILL = "#2f6fd0"  # at a low opacity, so that a module inside a module is darker


def _poly(points) -> str:
    return "M" + " L".join(f"{_f(x)},{_f(y)}" for x, y in points)


def _cloud(cx: float, cy: float) -> str:
    return (
        f"M{_f(cx - 14)},{_f(cy + 7)} a6,6 0 0 1 1,-11 a7,7 0 0 1 12,-4 "
        f"a6.5,6.5 0 0 1 12,4.5 a5.5,5.5 0 0 1 3,10.5 Z"
    )


def _valve(x: float, y: float, orient: str) -> str:
    if orient == "h":
        return f"M{_f(x - 8)},{_f(y - 11)} L{_f(x + 8)},{_f(y - 11)} L{_f(x - 8)},{_f(y + 11)} L{_f(x + 8)},{_f(y + 11)} Z"
    return f"M{_f(x - 11)},{_f(y - 8)} L{_f(x - 11)},{_f(y + 8)} L{_f(x + 11)},{_f(y - 8)} L{_f(x + 11)},{_f(y + 8)} Z"


def _spark_path(values, w: float, h: float, lo: float, hi: float, n_max: int = 160) -> str:
    v = np.asarray(values, dtype=float)
    if v.size == 0:
        return ""
    if v.size > n_max:
        idx = np.unique(np.linspace(0, v.size - 1, n_max).round().astype(int))
        v = v[idx]
    xs = np.linspace(0.0, w, v.size)
    span = hi - lo if hi > lo else 1.0
    ys = h - (np.nan_to_num(v, nan=lo) - lo) / span * h
    return "M" + " L".join(f"{_f(x)},{_f(y)}" for x, y in zip(xs, ys))


def _loop_icon(x: float, y: float, clockwise: bool, color: str) -> str:
    r = 13.0
    a0, a1 = (
        (math.radians(-60), math.radians(230))
        if clockwise
        else (math.radians(240), math.radians(-50))
    )
    sx, sy = x + r * math.cos(a0), y + r * math.sin(a0)
    ex, ey = x + r * math.cos(a1), y + r * math.sin(a1)
    sweep = 1 if clockwise else 0
    # tangent at the end, in the direction of travel
    tx, ty = (-math.sin(a1), math.cos(a1)) if clockwise else (math.sin(a1), -math.cos(a1))
    hx, hy = ex + tx * 1.5, ey + ty * 1.5
    px, py = -ty, tx
    head = (
        f"M{_f(hx + tx * 5)},{_f(hy + ty * 5)} L{_f(hx + px * 4)},{_f(hy + py * 4)} "
        f"L{_f(hx - px * 4)},{_f(hy - py * 4)} Z"
    )
    return (
        f'<path d="M{_f(sx)},{_f(sy)} A{r},{r} 0 1 {sweep} {_f(ex)},{_f(ey)}" fill="none" '
        f'stroke="{color}" stroke-width="1.6"/><path d="{head}" fill="{color}"/>'
    )


def render(
    lay: Layout,
    *,
    run=None,
    baseline=None,
    interactive: bool = False,
    title: str | None = None,
) -> str:
    """SVG text for a layout. ``run`` adds a graph of each variable's behaviour."""
    x0, y0, x1, y1 = lay.bounds()
    W, H = x1 - x0, y1 - y0
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{_f(x0)} {_f(y0)} {_f(W)} {_f(H)}" '
        f'width="{_f(W)}" height="{_f(H)}" font-family="{FONT}" class="moniac-sketch" '
        f'role="img" aria-label="{_esc(title or "diagram")}">'
    ]
    if title:
        out.append(f"<title>{_esc(title)}</title>")
    if not interactive:
        out.append(
            f'<rect x="{_f(x0)}" y="{_f(y0)}" width="{_f(W)}" height="{_f(H)}" fill="#ffffff"/>'
        )
    if lay.frames:
        out.append('<g class="frames">')  # under everything else
        for frame in lay.frames:
            _frame(out, frame, interactive)
        out.append("</g>")
    out.append('<g class="links">')  # under everything else
    for k in lay.links:
        _link(out, k)
    out.append('</g><g class="pipes">')
    for f, p in lay.pipes.items():
        _pipe(out, f, p, interactive)
    out.append('</g><g class="nodes">')
    sparks = _Sparks(run, baseline, interactive)
    for name, n in lay.nodes.items():
        css = "module" if n.ports is not None else n.kind
        if n.rows is not None:
            css += " dims"
        out.append(f'<g class="node {css}" data-var="{_esc(name)}">')
        if n.ports is not None:
            _module(out, n)
            if interactive:
                bx0, by0, bx1, _ = n.block()
                _toggle(out, name, bx1 - 1, by0 + 1, opened=False)
        elif n.kind == "stock":
            _stock(out, lay, name, n, sparks)
        elif n.kind == "flow":
            _flow(out, lay, name, n, sparks)
        else:
            _variable(out, lay, name, n, sparks)
        out.append("</g>")
    out.append('</g><g class="loops">')
    for mk in lay.markers:
        _marker(out, mk)
    out.append("</g></svg>")
    return "".join(out)


def _link(out: list[str], k: Link) -> None:
    """An information link: its curve, arrowhead, delay mark and polarity sign."""
    color = LINK_INIT if k.kind == "init" else LINK
    dash = ' stroke-dasharray="4 3"' if k.kind == "init" else ""
    out.append(
        f'<g class="link" data-src="{_esc(k.source)}" data-dst="{_esc(k.target)}">'
        f'<path d="{k.d}" fill="none" stroke="{color}" stroke-width="1.25"{dash}/>'
        f'<path class="head" d="{k.head}" fill="{color}"/>'
    )
    if k.delayed and k.mid:
        mx, my, tx, ty = k.mid
        px, py = -ty, tx
        for off in (-2.2, 2.2):
            ax, ay = mx + tx * off + px * 6, my + ty * off + py * 6
            bx, by = mx + tx * off - px * 6, my + ty * off - py * 6
            out.append(
                f'<path d="M{_f(ax)},{_f(ay)} L{_f(bx)},{_f(by)}" stroke="{INK}" stroke-width="1.4"/>'
            )
    if k.polarity in ("+", "-", "±") and k.sign_at:
        sym = {"+": "+", "-": "−", "±": "±"}[k.polarity]
        out.append(
            f'<text class="pol" x="{_f(k.sign_at[0])}" y="{_f(k.sign_at[1] + 4.5)}" '
            f'font-size="13" font-weight="700" text-anchor="middle" fill="{INK}">{sym}</text>'
        )
    out.append("</g>")


def _pipe(out: list[str], f: str, p: Pipe, interactive: bool) -> None:
    """The pipe of the flow ``f`` with its arrowhead and clouds."""
    pts = p.points
    if len(pts) < 2:
        return
    ux, uy = _dir(pts[-2], pts[-1])
    tip = pts[-1]
    body = pts[:-1] + [(tip[0] - ux * 9, tip[1] - uy * 9)]
    d = _poly(body)
    px, py = -uy, ux
    b1 = (tip[0] - ux * 10 + px * 7.5, tip[1] - uy * 10 + py * 7.5)
    b2 = (tip[0] - ux * 10 - px * 7.5, tip[1] - uy * 10 - py * 7.5)
    head = _poly([tip, b1, b2]) + " Z"
    out.append(
        f'<g class="pipe" data-var="{_esc(f)}">'
        f'<path d="{d}" fill="none" stroke="{PIPE}" stroke-width="7" stroke-linejoin="miter"/>'
        f'<path d="{d}" fill="none" stroke="#ffffff" stroke-width="3.6" stroke-linejoin="miter"/>'
    )
    if interactive:
        out.append(f'<path class="flowline" d="{d}" fill="none"/>')
    out.append(f'<path d="{head}" fill="#ffffff" stroke="{PIPE}" stroke-width="1.5"/>')
    for cx, cy in p.clouds:
        out.append(
            f'<path class="cloud" d="{_cloud(cx, cy)}" fill="#ffffff" stroke="{FAINT}" stroke-width="1.3"/>'
        )
    out.append("</g>")


class _Sparks:
    """The small graphs of a run inside the diagram, against ``baseline`` in grey."""

    def __init__(self, run, baseline, interactive: bool):
        self.run, self.baseline, self.interactive = run, baseline, interactive
        self.cols = set(run.columns) if run is not None else set()
        self.base_cols = set(baseline.columns) if baseline is not None else set()

    def draw(self, name, sx, sy, w, h) -> str:
        """The graph of ``name``, ``w`` by ``h`` at ``(sx, sy)``; empty without its series."""
        if not self.interactive and name not in self.cols:
            return ""
        parts = [
            f'<g class="spark" data-var="{_esc(name)}" data-w="{_f(w)}" data-h="{_f(h)}" transform="translate({_f(sx)},{_f(sy)})">'
        ]
        parts.append(
            f'<line x1="0" y1="{_f(h)}" x2="{_f(w)}" y2="{_f(h)}" stroke="#e5e8ec" stroke-width="1"/>'
        )
        base_d = cur_d = ""
        if name in self.cols:
            series = [self.run[name].to_numpy(dtype=float)]
            if name in self.base_cols:
                series.append(self.baseline[name].to_numpy(dtype=float))
            allv = np.concatenate([s[np.isfinite(s)] for s in series]) if series else np.array([])
            lo, hi = (float(allv.min()), float(allv.max())) if allv.size else (0.0, 1.0)
            if hi - lo < 1e-12 * max(1.0, abs(hi)):
                lo, hi = lo - 1.0, hi + 1.0
            cur_d = _spark_path(series[0], w, h, lo, hi)
            if name in self.base_cols:
                base_d = _spark_path(series[1], w, h, lo, hi)
        parts.append(
            f'<path class="sp-base" d="{base_d}" fill="none" stroke="{BASE}" stroke-width="1.2"/>'
        )
        parts.append(
            f'<path class="sp-cur" d="{cur_d}" fill="none" stroke="{PALETTE[0]}" stroke-width="1.6" stroke-linejoin="round"/>'
        )
        if self.interactive:
            parts.append('<circle class="sp-dot" r="2.6" cx="-99" cy="-99"/>')
        parts.append("</g>")
        return "".join(parts)


def _frame(out: list[str], frame: dict, interactive: bool) -> None:
    """The frame of an open module around its variables, with the module's name in its
    head; in the studio a button in the head closes it."""
    x0, y0, x1, y1 = frame["rect"]
    path = _esc(frame["path"])
    out.append(
        f'<g class="frame" data-module="{path}" data-depth="{frame["depth"]}">'
        f'<rect class="fbox" x="{_f(x0)}" y="{_f(y0)}" width="{_f(x1 - x0)}" '
        f'height="{_f(y1 - y0)}" rx="12" fill="{FRAME_FILL}" fill-opacity="0.035" '
        f'stroke="{FRAME_LINE}" stroke-width="1.1"/>'
        f'<g class="ftab" data-module="{path}">'
        f'<rect class="fhit" x="{_f(x0)}" y="{_f(y0)}" width="{_f(x1 - x0)}" height="22" '
        f'fill="transparent"/>'
        f'<text class="fname" x="{_f(x0 + 12)}" y="{_f(y0 + 15)}" font-size="11.5" '
        f'font-weight="700" fill="{MUTED}">{_esc(frame["label"])}</text></g>'
    )
    if interactive:
        _toggle(out, frame["path"], x1 - 13, y0 + 11, opened=True)
    out.append("</g>")


def _toggle(out: list[str], path: str, x: float, y: float, opened: bool) -> None:
    """The round button that closes an open module (−) or opens a closed one (+). The page
    gives it its words."""
    mark = f"M{_f(x - 4)},{_f(y)} L{_f(x + 4)},{_f(y)}"
    if not opened:
        mark += f" M{_f(x)},{_f(y - 4)} L{_f(x)},{_f(y + 4)}"
    out.append(
        f'<g class="mtoggle" data-toggle="{_esc(path)}" data-open="{int(opened)}" '
        f'role="button" tabindex="0">'
        f'<circle cx="{_f(x)}" cy="{_f(y)}" r="8.5" fill="#ffffff" stroke="{FRAME_LINE}" '
        f'stroke-width="1.2"/><path d="{mark}" stroke="{MUTED}" stroke-width="1.6" '
        f'stroke-linecap="round"/></g>'
    )


def _short(text: str, width: float, size: float) -> str:
    """``text`` cut with an ellipsis to fit ``width``."""
    if text_width(text, size) <= width:
        return text
    while text and text_width(text + "…", size) > width:
        text = text[:-1]
    return text + "…"


def _rows(out: list[str], name: str, n: Node, below: float) -> None:
    """The slider rows of a constant with dimensions: for each element its colour, its
    name, the track and the value. The studio says which element each row stands for."""
    rows = n.rows or []
    if n.caption:
        out.append(
            f'<text class="at" x="{_f(n.x)}" y="{_f(below + 9)}" font-size="10" '
            f'text-anchor="middle" fill="{FAINT}">{_esc(n.caption)}</text>'
        )
        below += 13
    label_w = row_label_width(rows)
    row_w = row_width(rows)
    left = n.x - row_w / 2
    tx0 = left + 12 + label_w + 4
    tx1 = tx0 + ROW_TRACK_W
    lab = _esc(name)
    for k, element in enumerate(rows):
        cy = below + ROW_H * k + ROW_H / 2 + 2
        out.append(
            f'<circle class="dot" data-row="{k}" cx="{_f(left + 3.5)}" cy="{_f(cy)}" r="3.2" '
            f'fill="{PALETTE[k % len(PALETTE)]}"/>'
            f'<text class="el" data-row="{k}" x="{_f(left + 10)}" y="{_f(cy + 3.6)}" '
            f'font-size="10.5" fill="{INK}" data-w="{_f(label_w)}">'
            f"{_esc(_short(element, label_w, 10.5))}<title>{_esc(element)}</title></text>"
            f'<g class="slider" data-var="{lab}" data-row="{k}" data-x0="{_f(tx0)}" '
            f'data-x1="{_f(tx1)}">'
            f'<rect class="hit" x="{_f(tx0 - 6)}" y="{_f(cy - 8)}" width="{_f(ROW_TRACK_W + 12)}" '
            f'height="16" fill="transparent"/>'
            f'<line class="track" x1="{_f(tx0)}" y1="{_f(cy)}" x2="{_f(tx1)}" y2="{_f(cy)}"/>'
            f'<line class="fill" x1="{_f(tx0)}" y1="{_f(cy)}" x2="{_f(tx0)}" y2="{_f(cy)}"/>'
            f'<circle class="knob" cx="{_f(tx0)}" cy="{_f(cy)}" r="5.5" tabindex="0" '
            f'role="slider" aria-label="{_esc(" ".join(n.lines))} {_esc(element)}"/></g>'
            f'<text class="val" data-row="{k}" x="{_f(left + row_w)}" y="{_f(cy + 3.6)}" '
            f'font-size="10.5" text-anchor="end" fill="{MUTED}"></text>'
        )


def _module(out: list[str], n: Node) -> None:
    """A module: a box with a second frame, its label, the input ports on the left edge
    and the output ports on the right edge."""
    bx0, by0, bx1, _ = n.block()
    out.append(
        f'<rect x="{_f(bx0)}" y="{_f(by0)}" width="{_f(n.w)}" height="{_f(n.h)}" rx="7" '
        f'fill="#ffffff" stroke="{INK}" stroke-width="1.6"/>'
        f'<rect x="{_f(bx0 + 3.5)}" y="{_f(by0 + 3.5)}" width="{_f(n.w - 7)}" '
        f'height="{_f(n.h - 7)}" rx="4.5" fill="none" stroke="{FAINT}" stroke-width="0.9"/>'
    )
    for i, line in enumerate(n.lines):
        out.append(
            f'<text x="{_f(n.x)}" y="{_f(by0 + 20 + LINE * i)}" font-size="13" font-weight="600" '
            f'text-anchor="middle" fill="{INK}">{_esc(line)}</text>'
        )
    top = by0 + 16 + LINE * len(n.lines) + 10
    inputs, outputs = n.ports or ((), ())
    for ports, x, anchor, side in ((inputs, bx0, "start", 1), (outputs, bx1, "end", -1)):
        for i, port in enumerate(ports):
            y = top + PORT_LINE * i
            out.append(
                f'<g class="port" data-port="{_esc(port)}">'
                f'<rect x="{_f(x - 3.5)}" y="{_f(y - 7.5)}" width="7" height="7" fill="#ffffff" '
                f'stroke="{INK}" stroke-width="1.2"/>'
                f'<text x="{_f(x + 9 * side)}" y="{_f(y)}" font-size="11" text-anchor="{anchor}" '
                f'fill="{MUTED}">{_esc(port)}</text></g>'
            )


def _stock(out: list[str], lay: Layout, name: str, n: Node, sparks: _Sparks) -> None:
    """A stock: its box, the level the studio fills, the label and the graph."""
    interactive = sparks.interactive
    bx0, by0, bx1, by1 = n.block()
    out.append(
        f'<rect x="{_f(bx0)}" y="{_f(by0)}" width="{_f(n.w)}" height="{_f(n.h)}" rx="2.5" '
        f'fill="#ffffff" stroke="{INK}" stroke-width="1.6"/>'
    )
    if interactive:
        out.append(
            f'<rect class="level" x="{_f(bx0 + 1)}" y="{_f(by1 - 1)}" width="{_f(n.w - 2)}" '
            f'height="0" data-top="{_f(by0 + 1)}" data-bottom="{_f(by1 - 1)}"/>'
        )
    for i, line in enumerate(n.lines):
        out.append(
            f'<text x="{_f(n.x)}" y="{_f(by0 + 18 + LINE * i)}" font-size="13" font-weight="600" '
            f'text-anchor="middle" fill="{INK}">{_esc(line)}</text>'
        )
    if lay.sparks:
        sy = by0 + 10 + LINE * len(n.lines) + 4
        out.append(sparks.draw(name, bx0 + 10, sy, n.w - 20, STOCK_SPARK))
        if interactive:
            out.append(
                f'<text class="val" x="{_f(bx1 - 8)}" y="{_f(by1 - 6)}" font-size="10.5" '
                f'text-anchor="end" fill="{MUTED}"></text>'
            )


def _flow(out: list[str], lay: Layout, name: str, n: Node, sparks: _Sparks) -> None:
    """A flow: its valve, the label and the graph."""
    interactive = sparks.interactive
    bx0, by0, bx1, by1 = n.block()
    out.append(
        f'<path class="valve" d="{_valve(n.x, n.y, n.orient)}" fill="#ffffff" stroke="{PIPE}" stroke-width="1.5" stroke-linejoin="round"/>'
    )
    anchor = "middle" if n.orient == "h" else "start"
    tx = n.x if n.orient == "h" else bx0
    for i, line in enumerate(n.lines):
        out.append(
            f'<text x="{_f(tx)}" y="{_f(by0 + 11 + LINE * i)}" font-size="12" '
            f'text-anchor="{anchor}" fill="{INK}">{_esc(line)}</text>'
        )
    if lay.sparks:
        sx = n.x - SPARK_W / 2 if n.orient == "h" else bx0
        sy = by0 + LINE * len(n.lines) + 1
        out.append(sparks.draw(name, sx, sy, SPARK_W, SPARK_H))
        if interactive:
            vx = n.x if n.orient == "h" else bx0
            out.append(
                f'<text class="val" x="{_f(vx)}" y="{_f(sy + SPARK_H + 12)}" font-size="10.5" '
                f'text-anchor="{anchor}" fill="{MUTED}"></text>'
            )


def _variable(out: list[str], lay: Layout, name: str, n: Node, sparks: _Sparks) -> None:
    """An auxiliary, a constant, a data series or a lookup: the label, then the slider or
    the value of a constant, or the graph."""
    bx0, by0, bx1, by1 = n.block()
    lab = _esc(name)
    color = KIND_COLORS.get(n.kind, INK if n.kind != "const" else MUTED)
    for i, line in enumerate(n.lines):
        out.append(
            f'<text x="{_f(n.x)}" y="{_f(by0 + 11 + LINE * i)}" font-size="12" '
            f'text-anchor="middle" fill="{color}">{_esc(line)}</text>'
        )
    below = by0 + LINE * len(n.lines)
    if n.kind == "const":
        if n.rows is not None:
            _rows(out, name, n, below)
        elif n.slider:
            tx0, tx1 = n.x - SLIDER_W / 2, n.x + SLIDER_W / 2
            ty = below + 8
            out.append(
                f'<g class="slider" data-var="{lab}" data-x0="{_f(tx0)}" data-x1="{_f(tx1)}">'
                f'<rect class="hit" x="{_f(tx0 - 6)}" y="{_f(ty - 9)}" width="{_f(SLIDER_W + 12)}" height="18" fill="transparent"/>'
                f'<line class="track" x1="{_f(tx0)}" y1="{_f(ty)}" x2="{_f(tx1)}" y2="{_f(ty)}"/>'
                f'<line class="fill" x1="{_f(tx0)}" y1="{_f(ty)}" x2="{_f(tx0)}" y2="{_f(ty)}"/>'
                f'<circle class="knob" cx="{_f(tx0)}" cy="{_f(ty)}" r="6" tabindex="0" role="slider" '
                f'aria-label="{_esc(" ".join(n.lines))}"/></g>'
                f'<text class="val" x="{_f(n.x)}" y="{_f(ty + 19)}" font-size="10.5" '
                f'text-anchor="middle" fill="{MUTED}"></text>'
            )
        elif n.value is not None:
            style = f'fill="{PALETTE[0]}" font-weight="700"' if n.changed else f'fill="{FAINT}"'
            out.append(
                f'<text x="{_f(n.x)}" y="{_f(below + 10)}" font-size="11" text-anchor="middle" '
                f"{style}>= {_esc(n.value)}</text>"
            )
    elif lay.sparks:
        out.append(sparks.draw(name, n.x - SPARK_W / 2, below + 3, SPARK_W, SPARK_H))


def _marker(out: list[str], mk: dict) -> None:
    """A loop marker: an arrow that turns the way the loop runs, around its R or B."""
    color = LOOP_COLORS.get(mk["id"][0], FAINT)
    out.append(
        f'<g class="loopmark" data-loop="{_esc(mk["id"])}">'
        + _loop_icon(mk["x"], mk["y"], mk["clockwise"], color)
        + f'<text x="{_f(mk["x"])}" y="{_f(mk["y"] + 4)}" font-size="11" font-weight="700" '
        f'text-anchor="middle" fill="{INK}">{_esc(mk["id"])}</text></g>'
    )
