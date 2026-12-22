"""Stock-and-flow and causal loop diagrams in system dynamics notation, drawn as SVG.

Stocks are boxes, flows are pipes with a valve and a cloud where they cross the
model boundary, and information links are curved arrows marked with their
polarity, as in Vensim and Stella. Feedback loops get an R or B marker whose
arrow turns the way the loop runs. The layout is automatic; ``positions`` fixes
any variable (the studio saves them after a drag). With ``run=`` every variable
carries a small graph of its behaviour over the run.
"""

from __future__ import annotations

import html
import math
from dataclasses import dataclass, field

import numpy as np

from .style import INK, PALETTE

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

LINE = 15.0  # label line height
SPARK_W, SPARK_H = 68.0, 20.0
STOCK_SPARK = 30.0
SLIDER_W = 96.0
STUB = 16.0
VALVE_OFF = 88.0  # distance from a stock edge to the valve of a flow to or from a cloud
CLOUD_OFF = 58.0  # distance from a valve to its cloud
MAX_ROW = 1150.0  # width at which stock chains wrap to a new shelf
SIDES = {"l": (-1, 0), "r": (1, 0), "t": (0, -1), "b": (0, 1)}


def text_width(text, size: float = 12.0) -> float:
    """Approximate width of ``text`` in pixels; Hangul and CJK are about one em wide."""
    w = 0.0
    for ch in str(text):
        o = ord(ch)
        if 0x1100 <= o <= 0x11FF or 0x3130 <= o <= 0x318F or 0xAC00 <= o <= 0xD7A3:
            w += 0.94
        elif 0x2E80 <= o <= 0x9FFF:
            w += 1.0
        elif ch in " .,:;'|!il()[]":
            w += 0.32
        elif ch.isupper() or ch in "mwMW@%&":
            w += 0.72
        else:
            w += 0.56
    return w * size


def wrap(text, width: float = 118.0, size: float = 12.0) -> list[str]:
    """Split a label into at most three lines no wider than ``width``."""
    words = str(text).split()
    if not words:
        return [str(text)]
    lines: list[str] = []
    cur = ""
    for word in words:
        trial = f"{cur} {word}".strip()
        if cur and text_width(trial, size) > width:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    lines.append(cur)
    if len(lines) > 3:
        lines = lines[:2] + [" ".join(lines[2:])]
    return lines


def display_label(model, name: str, lang: str | None = None) -> str:
    """The label shown in a diagram: the model's label, or the name with spaces."""
    text = model.label(name, lang) if model is not None else name
    return text.replace("_", " ") if text == name else text


def _esc(text) -> str:
    return html.escape(str(text), quote=True)


def _f(v: float) -> str:
    return f"{v:.1f}".rstrip("0").rstrip(".") if abs(v) < 1e6 else f"{v:.0f}"


def _poly(points) -> str:
    return "M" + " L".join(f"{_f(x)},{_f(y)}" for x, y in points)


@dataclass
class Node:
    """One drawn variable. ``x, y`` is the anchor: the box centre, or the valve of a flow."""

    name: str
    kind: str
    lines: list[str]
    x: float = 0.0
    y: float = 0.0
    w: float = 0.0  # stock box, or the label block of every other kind
    h: float = 0.0
    orient: str = "h"  # flows: direction of the pipe at the valve
    placed: bool = False
    value: str | None = None  # constants: the value shown in a static diagram
    changed: bool = False  # constants: the value differs from the model's own

    @property
    def size(self) -> float:
        return 13.0 if self.kind == "stock" else 12.0

    def block(self) -> tuple[float, float, float, float]:
        """Rectangle of the label block (the whole box for a stock)."""
        if self.kind == "flow":
            if self.orient == "h":
                x0 = self.x - self.w / 2
                y0 = self.y + 14
            else:
                x0 = self.x + 15
                y0 = self.y - self.h / 2
            return x0, y0, x0 + self.w, y0 + self.h
        return self.x - self.w / 2, self.y - self.h / 2, self.x + self.w / 2, self.y + self.h / 2

    def bbox(self) -> tuple[float, float, float, float]:
        x0, y0, x1, y1 = self.block()
        if self.kind == "flow":
            return (
                min(x0, self.x - 12),
                min(y0, self.y - 12),
                max(x1, self.x + 12),
                max(y1, self.y + 12),
            )
        return x0, y0, x1, y1

    def target(self) -> tuple[float, float, float, float]:
        """Where links start and end: the valve of a flow, the box of a stock, else the label."""
        if self.kind == "flow":
            return self.x - 12, self.y - 12, self.x + 12, self.y + 12
        return self.block()


@dataclass
class Pipe:
    flow: str
    points: list[tuple[float, float]]
    clouds: list[tuple[float, float]] = field(default_factory=list)


@dataclass
class Link:
    source: str
    target: str
    polarity: str | None
    delayed: bool
    kind: str  # "info" or "init" (initial value of a stock)
    d: str = ""
    head: str = ""
    sign_at: tuple[float, float] | None = None
    mid: tuple[float, float, float, float] | None = None  # point and tangent for a delay mark
    curve: tuple | None = None  # (start, control, end) of the quadratic curve


def _overlaps(rects: np.ndarray, r) -> bool:
    if not len(rects):
        return False
    return bool(
        np.any(
            (rects[:, 0] < r[2])
            & (rects[:, 2] > r[0])
            & (rects[:, 1] < r[3])
            & (rects[:, 3] > r[1])
        )
    )


def _crossings(xs: np.ndarray, ys: np.ndarray, segs: np.ndarray) -> int:
    """How many of the segments ``segs`` (rows x0, y0, x1, y1) the polyline ``xs, ys`` crosses."""
    if not len(segs) or len(xs) < 2:
        return 0
    ax, ay, bx, by = xs[:-1, None], ys[:-1, None], xs[1:, None], ys[1:, None]
    cx, cy, dx, dy = segs[None, :, 0], segs[None, :, 1], segs[None, :, 2], segs[None, :, 3]

    def orient(px, py, qx, qy, rx, ry):
        return (qx - px) * (ry - py) - (qy - py) * (rx - px)

    o1 = orient(ax, ay, bx, by, cx, cy)
    o2 = orient(ax, ay, bx, by, dx, dy)
    o3 = orient(cx, cy, dx, dy, ax, ay)
    o4 = orient(cx, cy, dx, dy, bx, by)
    hit = (o1 * o2 < 0) & (o3 * o4 < 0)
    return int(hit.any(axis=0).sum())


def _exit(rect, toward, pad: float = 3.0) -> tuple[float, float]:
    """Point where a ray from the centre of ``rect`` toward ``toward`` leaves the rectangle."""
    x0, y0, x1, y1 = rect
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    dx, dy = toward[0] - cx, toward[1] - cy
    hw, hh = (x1 - x0) / 2 + pad, (y1 - y0) / 2 + pad
    if abs(dx) < 1e-9 and abs(dy) < 1e-9:
        return cx, cy
    t = min(hw / abs(dx) if dx else math.inf, hh / abs(dy) if dy else math.inf)
    return cx + dx * t, cy + dy * t


def _simplify(points):
    out = []
    for p in points:
        if out and abs(p[0] - out[-1][0]) < 0.5 and abs(p[1] - out[-1][1]) < 0.5:
            continue
        out.append(p)
    i = 1
    while i < len(out) - 1:
        (ax, ay), (bx, by), (cx, cy) = out[i - 1], out[i], out[i + 1]
        if abs((bx - ax) * (cy - ay) - (by - ay) * (cx - ax)) < 0.5:
            out.pop(i)
        else:
            i += 1
    return out


def _nearest_on(points, p):
    """Closest point to ``p`` on a polyline and the direction of that segment."""
    best = (math.inf, points[0], "h")
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy
        t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L2))
        q = (ax + t * dx, ay + t * dy)
        d = (q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2
        if d < best[0]:
            best = (d, q, "h" if abs(dx) >= abs(dy) else "v")
    return best[1], best[2]


def _cloud(cx: float, cy: float) -> str:
    return (
        f"M{_f(cx - 14)},{_f(cy + 7)} a6,6 0 0 1 1,-11 a7,7 0 0 1 12,-4 "
        f"a6.5,6.5 0 0 1 12,4.5 a5.5,5.5 0 0 1 3,10.5 Z"
    )


def _valve(x: float, y: float, orient: str) -> str:
    if orient == "h":
        return f"M{_f(x - 8)},{_f(y - 11)} L{_f(x + 8)},{_f(y - 11)} L{_f(x - 8)},{_f(y + 11)} L{_f(x + 8)},{_f(y + 11)} Z"
    return f"M{_f(x - 11)},{_f(y - 8)} L{_f(x - 11)},{_f(y + 8)} L{_f(x + 11)},{_f(y - 8)} L{_f(x + 11)},{_f(y + 8)} Z"


class Layout:
    """Positions for every variable, pipe, cloud, link and loop marker of a diagram."""

    def __init__(
        self,
        model,
        *,
        positions=None,
        sparks: bool = False,
        sliders: bool = False,
        constants: bool = True,
        links=None,
        loops=None,
        lang: str | None = None,
        values=None,
        center=None,
    ):
        self.model = model
        self.sparks = sparks
        self.sliders = sliders
        self.lang = lang
        self.nodes: dict[str, Node] = {}
        self.pipes: dict[str, Pipe] = {}
        self.links: list[Link] = []
        self.markers: list[dict] = []
        self.hints: dict[str, tuple[str, str]] = {}
        self.center = center
        values = values or {}
        for e in model.elements.values():
            if e.kind == "const" and not constants:
                continue
            label = display_label(model, e.name, lang)
            size = 13.0 if e.kind == "stock" else 12.0
            node = Node(e.name, e.kind, wrap(label, 118.0, size))
            if e.kind == "const":
                v = values.get(e.name, e.value)
                node.value = None if v is None else f"{float(v):.4g}"
                node.changed = v is not None and e.value is not None and float(v) != float(e.value)
            self._size(node)
            self.nodes[e.name] = node
        self.link_table = list(links or [])
        self.loop_table = list(loops or [])
        positions = {k: v for k, v in (positions or {}).items() if k in self.nodes}
        self.fixed = set(positions)
        self._skeleton()
        for name, (x, y) in positions.items():
            n = self.nodes[name]
            n.x, n.y, n.placed = float(x), float(y), True
        self._route_all()
        self._place_rest()
        self._refine()
        self._draw_links()
        self._place_markers()

    # -- sizes ----------------------------------------------------------------------
    def _size(self, n: Node) -> None:
        label_w = max(text_width(s, n.size) for s in n.lines)
        lines_h = LINE * len(n.lines)
        if n.kind == "stock":
            n.w = max(120.0, label_w + 28)
            n.h = 12 + lines_h + (STOCK_SPARK + 22 if self.sparks else 12)
        elif n.kind == "flow":
            n.w = max(label_w, SPARK_W if self.sparks else 0) + 6
            n.h = lines_h + (SPARK_H + 18 if self.sparks else 2)
        elif n.kind == "const":
            if self.sliders and n.value is not None:
                n.w = max(label_w, SLIDER_W) + 6
                n.h = lines_h + 30
            else:
                n.w = max(label_w, text_width(f"= {n.value}", 11)) + 6
                n.h = lines_h + (14 if n.value is not None else 2)
        else:
            n.w = max(label_w, SPARK_W if self.sparks else 0) + 6
            n.h = lines_h + (SPARK_H + 6 if self.sparks else 2)

    # -- stocks and flows -----------------------------------------------------------------
    def _skeleton(self) -> None:
        m = self.model
        stocks = [s for s in m.stocks if s in self.nodes]
        flows = [f for f in m.flows if f in self.nodes]
        if not stocks:
            for i, f in enumerate(flows):
                n = self.nodes[f]
                n.x, n.y, n.placed = 160.0 + 260.0 * i, 0.0, True
            return
        s2s = [
            f
            for f in flows
            if m.elements[f].source in self.nodes and m.elements[f].target in self.nodes
        ]
        parent = {s: s for s in stocks}

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        for f in s2s:
            a, b = find(m.elements[f].source), find(m.elements[f].target)
            if a != b:
                parent[b] = a
        groups: dict[str, list[str]] = {}
        for s in stocks:
            groups.setdefault(find(s), []).append(s)

        chains = []
        for group in groups.values():
            chains.append(self._chain(group, flows, s2s))
        # pack chains on shelves, left to right
        cursor_x, shelf_y, shelf_h = 0.0, 0.0, 0.0
        for geom in chains:
            width = geom["x1"] - geom["x0"]
            if cursor_x > 0 and cursor_x + width > MAX_ROW:
                shelf_y += shelf_h + 190.0
                cursor_x, shelf_h = 0.0, 0.0
            dy = shelf_y + geom["top"]
            dx = cursor_x - geom["x0"]
            for name, (x, y, orient) in geom["pos"].items():
                n = self.nodes[name]
                n.x, n.y, n.orient, n.placed = x + dx, y + dy, orient, True
            shelf_h = max(shelf_h, geom["top"] + geom["bottom"])
            cursor_x += width + 210.0
        loose = [f for f in flows if not self.nodes[f].placed]
        for i, f in enumerate(loose):
            n = self.nodes[f]
            n.x, n.y, n.placed = 160.0 + 300.0 * i, shelf_y + shelf_h + 160.0, True

    def _chain(self, group, flows, s2s) -> dict:
        """Lay out one set of stocks joined by flows along a horizontal line at y = 0."""
        m = self.model
        succ = {s: [] for s in group}
        indeg = {s: 0 for s in group}
        for f in s2s:
            a, b = m.elements[f].source, m.elements[f].target
            if a in succ and b not in succ[a]:
                succ[a].append(b)
                indeg[b] += 1
        seq: list[str] = []
        queue = [s for s in group if indeg[s] == 0] or group[:1]
        while len(seq) < len(group):
            if not queue:
                queue = [next(s for s in group if s not in seq)]
            s = queue.pop(0)
            if s in seq:
                continue
            seq.append(s)
            queue.extend(t for t in succ[s] if t not in seq)
        at = {s: i for i, s in enumerate(seq)}
        chain: dict[int, str] = {}
        routed: list[str] = []
        cloud_in = {s: [] for s in seq}
        cloud_out = {s: [] for s in seq}
        for f in flows:
            a, b = m.elements[f].source, m.elements[f].target
            a_in, b_in = a in at, b in at
            if a_in and b_in:
                if at[b] == at[a] + 1 and at[b] not in chain:
                    chain[at[b]] = f
                else:
                    routed.append(f)
                    self.hints[f] = ("b", "b")
            elif b_in and a not in self.nodes:
                cloud_in[b].append(f)
            elif a_in and b not in self.nodes:
                cloud_out[a].append(f)
        left, right, top, bottom = {}, {}, {}, {}
        for s in seq:
            i = at[s]
            ins, outs = list(cloud_in[s]), list(cloud_out[s])
            if ins and i not in chain:
                left[s] = ins.pop(0)
            if outs and (i + 1) not in chain:
                right[s] = outs.pop(0)
            top[s], bottom[s] = ins, outs
            need = max(
                sum(self.nodes[f].w + 44 for f in top[s]) + 20,
                sum(self.nodes[f].w + 44 for f in bottom[s]) + 20,
            )
            n = self.nodes[s]
            n.w = max(n.w, need)
        pos: dict[str, tuple[float, float, str]] = {}
        x = 0.0
        for i, s in enumerate(seq):
            n = self.nodes[s]
            if i == 0:
                x = VALVE_OFF + CLOUD_OFF + 20 if s in left else 0.0
            elif i in chain:
                x += max(190.0, self.nodes[chain[i]].w + 90)
            else:
                gap = 80.0
                if seq[i - 1] in right:
                    gap += VALVE_OFF + CLOUD_OFF + 24
                if s in left:
                    gap += VALVE_OFF + CLOUD_OFF + 24
                x += gap
            pos[s] = (x + n.w / 2, 0.0, "h")
            x += n.w
        x_end = x
        top_ext = max(self.nodes[s].h / 2 for s in seq)
        bottom_ext = top_ext
        for s in seq:
            n = self.nodes[s]
            cx = pos[s][0]
            lo, hi = cx - n.w / 2, cx + n.w / 2
            if s in left:
                pos[left[s]] = (lo - VALVE_OFF, 0.0, "h")
            if s in right:
                pos[right[s]] = (hi + VALVE_OFF, 0.0, "h")
                x_end = max(x_end, hi + VALVE_OFF + CLOUD_OFF + 20)
            if seq.index(s) in chain:
                prev = seq[seq.index(s) - 1]
                pr = pos[prev][0] + self.nodes[prev].w / 2
                pos[chain[seq.index(s)]] = ((pr + lo) / 2, 0.0, "h")
            for group_, sign in ((top[s], -1), (bottom[s], 1)):
                k = len(group_)
                for j, f in enumerate(group_):
                    fx = lo + n.w * (j + 1) / (k + 1)
                    fy = sign * (n.h / 2 + 66)
                    pos[f] = (fx, fy, "v")
                if k:
                    ext = n.h / 2 + 66 + CLOUD_OFF + 18
                    if sign < 0:
                        top_ext = max(top_ext, ext)
                    else:
                        bottom_ext = max(bottom_ext, ext + 10)
        for k, f in enumerate(routed):
            a, b = m.elements[f].source, m.elements[f].target
            fy = bottom_ext + 40 + 44 * k
            pos[f] = ((pos[a][0] + pos[b][0]) / 2, fy, "h")
        if routed:
            bottom_ext += 40 + 44 * len(routed) + 30
        x0 = min(p[0] for p in pos.values()) - (CLOUD_OFF + 24 if left else 10)
        return {"pos": pos, "x0": min(x0, 0.0), "x1": x_end, "top": top_ext, "bottom": bottom_ext}

    # -- pipes ------------------------------------------------------------------------
    def _side(self, stock: Node, p) -> str:
        dx, dy = p[0] - stock.x, p[1] - stock.y
        if abs(dx) / max(stock.w / 2, 1) >= abs(dy) / max(stock.h / 2, 1):
            return "r" if dx > 0 else "l"
        return "b" if dy > 0 else "t"

    def _route_all(self) -> None:
        m = self.model
        flows = [f for f in m.flows if f in self.nodes]
        ends: dict[str, list] = {}
        sides: dict[tuple[str, str], list[tuple[float, str]]] = {}
        for f in flows:
            v = self.nodes[f]
            a = m.elements[f].source if m.elements[f].source in self.nodes else None
            b = m.elements[f].target if m.elements[f].target in self.nodes else None
            sa = sb = None
            if a and b:
                A, B = self.nodes[a], self.nodes[b]
                if f in self.hints:
                    sa, sb = self.hints[f]
                else:
                    sa = self._side(A, (B.x, B.y))
                    sb = {"l": "r", "r": "l", "t": "b", "b": "t"}[sa]
            elif a:
                sa = self._side(self.nodes[a], (v.x, v.y))
            elif b:
                sb = self._side(self.nodes[b], (v.x, v.y))
            ends[f] = [a, sa, b, sb]
            for stock, side in ((a, sa), (b, sb)):
                if stock:
                    key = v.x if side in ("t", "b") else v.y
                    sides.setdefault((stock, side), []).append((key, f))
        attach: dict[tuple[str, str], tuple[float, float]] = {}
        for (stock, side), items in sides.items():
            S = self.nodes[stock]
            items.sort()
            k = len(items)
            for j, (_, f) in enumerate(items):
                frac = (j + 1) / (k + 1)
                if side in ("l", "r"):
                    px = S.x + (S.w / 2 if side == "r" else -S.w / 2)
                    py = S.y - S.h / 2 + S.h * frac
                else:
                    px = S.x - S.w / 2 + S.w * frac
                    py = S.y + (S.h / 2 if side == "b" else -S.h / 2)
                attach[(stock, f)] = (px, py)
        for f in flows:
            a, sa, b, sb = ends[f]
            v = self.nodes[f]
            V = (v.x, v.y)
            clouds = []
            if a and b:
                pts = self._connect(attach[(a, f)], sa, attach[(b, f)], sb, V)
                q, orient = _nearest_on(pts, V)
                v.x, v.y, v.orient = q[0], q[1], orient
            elif a:
                pts = self._toward(attach[(a, f)], sa, V)
                d = self._dir(pts[-2], pts[-1]) if len(pts) > 1 else SIDES[sa]
                v.orient = "h" if abs(d[0]) >= abs(d[1]) else "v"
                c = (v.x + d[0] * CLOUD_OFF, v.y + d[1] * CLOUD_OFF)
                clouds.append(c)
                pts = pts + [(c[0] - d[0] * 16, c[1] - d[1] * 16)]
            elif b:
                pts = list(reversed(self._toward(attach[(b, f)], sb, V)))
                d = self._dir(pts[0], pts[1]) if len(pts) > 1 else (-SIDES[sb][0], -SIDES[sb][1])
                v.orient = "h" if abs(d[0]) >= abs(d[1]) else "v"
                c = (v.x - d[0] * CLOUD_OFF, v.y - d[1] * CLOUD_OFF)
                clouds.append(c)
                pts = [(c[0] + d[0] * 16, c[1] + d[1] * 16)] + pts
            else:
                c0, c1 = (v.x - CLOUD_OFF, v.y), (v.x + CLOUD_OFF, v.y)
                clouds += [c0, c1]
                pts = [(c0[0] + 16, v.y), (c1[0] - 16, v.y)]
                v.orient = "h"
            self.pipes[f] = Pipe(f, _simplify(pts), clouds)

    @staticmethod
    def _dir(p, q):
        dx, dy = q[0] - p[0], q[1] - p[1]
        L = math.hypot(dx, dy) or 1.0
        return dx / L, dy / L

    @staticmethod
    def _toward(p, side, V):
        """Orthogonal path leaving ``p`` through ``side`` and ending at ``V``."""
        nx, ny = SIDES[side]
        if nx:
            if abs(V[1] - p[1]) < 0.5:
                return [p, V]
            mx = (p[0] + V[0]) / 2
            mx = max(mx, p[0] + STUB) if nx > 0 else min(mx, p[0] - STUB)
            return [p, (mx, p[1]), (mx, V[1]), V]
        if abs(V[0] - p[0]) < 0.5:
            return [p, V]
        my = (p[1] + V[1]) / 2
        my = max(my, p[1] + STUB) if ny > 0 else min(my, p[1] - STUB)
        return [p, (p[0], my), (V[0], my), V]

    @staticmethod
    def _connect(pa, sa, pb, sb, via):
        ha, hb = sa in ("l", "r"), sb in ("l", "r")
        a2 = (pa[0] + SIDES[sa][0] * STUB, pa[1] + SIDES[sa][1] * STUB)
        b2 = (pb[0] + SIDES[sb][0] * STUB, pb[1] + SIDES[sb][1] * STUB)
        if ha and hb:
            lo, hi = sorted((a2[0], b2[0]))
            mx = min(max(via[0], lo), hi) if hi > lo else (a2[0] + b2[0]) / 2
            return _simplify([pa, (mx, pa[1]), (mx, pb[1]), pb])
        if not ha and not hb:
            if sa == sb == "b":
                ym = max(a2[1], b2[1], via[1])
            elif sa == sb == "t":
                ym = min(a2[1], b2[1], via[1])
            else:
                ym = (a2[1] + b2[1]) / 2
            return _simplify([pa, (pa[0], ym), (pb[0], ym), pb])
        if ha:
            return _simplify([pa, (pb[0], pa[1]), pb])
        return _simplify([pa, (pa[0], pb[1]), pb])

    # -- everything else -------------------------------------------------------------------
    def _obstacles(self) -> tuple[list, list]:
        """Padded rectangles to keep free, and the variable each belongs to (None for pipes)."""
        rects, owners = [], []
        for n in self.nodes.values():
            if not n.placed:
                continue
            x0, y0, x1, y1 = n.bbox()
            pad = 18.0 if n.kind == "stock" else 14.0
            rects.append((x0 - pad, y0 - pad, x1 + pad, y1 + pad))
            owners.append(n.name)
        for p in self.pipes.values():
            for (ax, ay), (bx, by) in zip(p.points, p.points[1:]):
                rects.append(
                    (min(ax, bx) - 12, min(ay, by) - 12, max(ax, bx) + 12, max(ay, by) + 12)
                )
                owners.append(None)
            for cx, cy in p.clouds:
                rects.append((cx - 24, cy - 18, cx + 24, cy + 18))
                owners.append(None)
                # keep the space beyond a cloud open: a variable there reads as part of the pipe
                (ax, ay), (bx, by) = (
                    (p.points[0], p.points[1])
                    if math.dist((cx, cy), p.points[0]) < math.dist((cx, cy), p.points[-1])
                    else (p.points[-1], p.points[-2])
                )
                ux, uy = self._dir((bx, by), (ax, ay))
                ex, ey = cx + ux * 44, cy + uy * 44
                rects.append(
                    (min(cx, ex) - 22, min(cy, ey) - 16, max(cx, ex) + 22, max(cy, ey) + 16)
                )
                owners.append(None)
        return rects, owners

    def _neighbours(self) -> dict[str, list[str]]:
        out: dict[str, list[str]] = {n: [] for n in self.nodes}
        for row in self.link_table:
            s, t = row["source"], row["target"]
            if s in out and t in out and s != t:
                out[s].append(t)
                out[t].append(s)
        return out

    def _place_rest(self) -> None:
        todo = [n for n in self.nodes.values() if not n.placed]
        if not todo:
            return
        near = self._neighbours()
        order = {name: i for i, name in enumerate(self.nodes)}
        rects, owners = self._obstacles()
        while todo:
            scored = []
            for n in todo:
                placed = [self.nodes[k] for k in near[n.name] if self.nodes[k].placed]
                scored.append((-len(placed), order[n.name], n, placed))
            scored.sort(key=lambda t: (t[0], t[1]))
            _, _, n, placed = scored[0]
            todo.remove(n)
            r0 = 0.0
            if placed:
                ax = sum(p.x for p in placed) / len(placed)
                ay = sum(p.y for p in placed) / len(placed)
                if len(placed) == 1:
                    r0 = 64.0  # leave room for the arrow to the one variable it is linked to
                if n.kind == "const" and len(placed) == 1:
                    ay -= 30.0  # constants sit a little above what they feed
            elif rects:
                ax = min(r[0] for r in rects) + 60
                ay = max(r[3] for r in rects) + 60
            else:
                ax = ay = 0.0
            x, y, _ = self._best_spot(n, ax, ay, rects, owners, placed, rmin=r0)
            n.x, n.y, n.placed = x, y, True
            x0, y0, x1, y1 = n.bbox()
            rects.append((x0 - 16, y0 - 12, x1 + 16, y1 + 12))
            owners.append(n.name)

    @staticmethod
    def _ring(ax: float, ay: float, r: float, step: float) -> np.ndarray:
        if r <= 0:
            return np.array([[ax, ay]])
        k = int(round(r / step))
        i = np.arange(-k, k + 1) * step
        j = np.arange(-k + 1, k) * step
        return np.concatenate(
            [
                np.stack([ax + i, np.full(i.size, ay - r)], 1),
                np.stack([ax + i, np.full(i.size, ay + r)], 1),
                np.stack([np.full(j.size, ax - r), ay + j], 1),
                np.stack([np.full(j.size, ax + r), ay + j], 1),
            ]
        )

    def _best_spot(self, n: Node, ax, ay, rects, owners, neighbours, rmin=0.0, step=12.0):
        """A free spot near ``(ax, ay)`` from which the links to ``neighbours`` cross few boxes."""
        arr = np.array(rects, dtype=float) if rects else np.zeros((0, 4))
        hw, hh = n.w / 2, n.h / 2
        found = []
        r = step * math.floor(rmin / step)
        first = None
        while r <= 1400.0:
            c = self._ring(ax, ay, r, step)
            if len(arr):
                hit = (
                    (c[:, None, 0] - hw < arr[None, :, 2])
                    & (c[:, None, 0] + hw > arr[None, :, 0])
                    & (c[:, None, 1] - hh < arr[None, :, 3])
                    & (c[:, None, 1] + hh > arr[None, :, 1])
                ).any(1)
                c = c[~hit]
            if len(c) and neighbours:
                # leave room for an arrow between a variable and what it is linked to
                nb = np.array([q.bbox() for q in neighbours], dtype=float)
                g = 26.0
                close = (
                    (c[:, None, 0] - hw < nb[None, :, 2] + g)
                    & (c[:, None, 0] + hw > nb[None, :, 0] - g)
                    & (c[:, None, 1] - hh < nb[None, :, 3] + g)
                    & (c[:, None, 1] + hh > nb[None, :, 1] - g)
                ).any(1)
                c = c[~close]
            if len(c):
                found.append(c)
                first = r if first is None else first
            if first is not None and (r - first >= 72.0 or sum(len(f) for f in found) >= 160):
                break
            r += step
        if not found:
            return ax, ay, math.inf
        cands = np.concatenate(found)
        cost = self._spot_cost(n, cands, (ax, ay), neighbours, arr, owners)
        k = int(np.argmin(cost))
        return float(cands[k, 0]), float(cands[k, 1]), float(cost[k])

    def _spot_cost(self, n: Node, cands, anchor, neighbours, arr, owners) -> np.ndarray:
        """Distance from ``anchor`` plus a penalty for every box a link would cut through,
        both the links of ``n`` and other links that would run through ``n``'s box."""
        ax, ay = anchor
        cost = np.hypot(cands[:, 0] - ax, 1.25 * (cands[:, 1] - ay))
        ts = np.linspace(0.12, 0.88, 9)
        names = {nb.name for nb in neighbours} | {n.name}
        keep = [i for i, o in enumerate(owners) if o is not None and o not in names]
        boxes = arr[keep] if keep else np.zeros((0, 4))
        if len(boxes):
            for nb in neighbours:
                px = cands[:, None, 0] + (nb.x - cands[:, None, 0]) * ts[None, :]
                py = cands[:, None, 1] + (nb.y - cands[:, None, 1]) * ts[None, :]
                inside = (
                    (px[..., None] > boxes[None, None, :, 0] + 6)
                    & (px[..., None] < boxes[None, None, :, 2] - 6)
                    & (py[..., None] > boxes[None, None, :, 1] + 6)
                    & (py[..., None] < boxes[None, None, :, 3] - 6)
                )
                cost = cost + 70.0 * inside.any(1).sum(1)
        segs = []
        for row in self.link_table:
            a, b = row["source"], row["target"]
            if n.name in (a, b) or a not in self.nodes or b not in self.nodes or a == b:
                continue
            A, B = self.nodes[a], self.nodes[b]
            if A.placed and B.placed:
                segs.append((A.x, A.y, B.x, B.y))
        if segs:
            sg = np.array(segs, dtype=float)
            sx = sg[:, 0, None] + (sg[:, 2] - sg[:, 0])[:, None] * ts[None, :]
            sy = sg[:, 1, None] + (sg[:, 3] - sg[:, 1])[:, None] * ts[None, :]
            hw, hh = n.w / 2 + 4, n.h / 2 + 4
            inside = (np.abs(sx[None] - cands[:, 0, None, None]) < hw) & (
                np.abs(sy[None] - cands[:, 1, None, None]) < hh
            )
            cost = cost + 70.0 * inside.any(2).sum(1)
        return cost

    def _refine(self, passes: int = 2) -> None:
        """Move auxiliaries and constants to spots where their links cut through fewer boxes."""
        near = self._neighbours()
        movable = [
            n
            for n in self.nodes.values()
            if n.kind not in ("stock", "flow") and n.name not in self.fixed
        ]
        for _ in range(passes):
            moved = False
            for n in movable:
                nbs = [self.nodes[k] for k in near[n.name] if self.nodes[k].placed and k != n.name]
                if not nbs:
                    continue
                rects, owners = self._obstacles()
                keep = [i for i, o in enumerate(owners) if o != n.name]
                rects = [rects[i] for i in keep]
                owners = [owners[i] for i in keep]
                ax = sum(p.x for p in nbs) / len(nbs)
                ay = sum(p.y for p in nbs) / len(nbs) - (
                    30.0 if n.kind == "const" and len(nbs) == 1 else 0.0
                )
                arr = np.array(rects, dtype=float) if rects else np.zeros((0, 4))
                now = float(
                    self._spot_cost(n, np.array([[n.x, n.y]]), (ax, ay), nbs, arr, owners)[0]
                )
                x, y, cost = self._best_spot(
                    n, ax, ay, rects, owners, nbs, rmin=64.0 if len(nbs) == 1 else 0.0
                )
                if cost < now - 12.0:
                    n.x, n.y = x, y
                    moved = True
            if not moved:
                break

    @staticmethod
    def _free_spot(
        n: Node,
        ax: float,
        ay: float,
        rects,
        step: float = 12.0,
        rmax: float = 1400.0,
        rmin: float = 0.0,
    ):
        arr = np.array(rects, dtype=float) if rects else np.zeros((0, 4))
        hw, hh = n.w / 2, n.h / 2
        r = step * math.floor(rmin / step)
        while r <= rmax:
            if r == 0:
                cands = [(ax, ay)]
            else:
                k = int(r / step)
                ring = []
                for i in range(-k, k + 1):
                    ring += [(ax + i * step, ay - r), (ax + i * step, ay + r)]
                for j in range(-k + 1, k):
                    ring += [(ax - r, ay + j * step), (ax + r, ay + j * step)]
                cands = sorted(ring, key=lambda c: (c[0] - ax) ** 2 + 1.6 * (c[1] - ay) ** 2)
            for cx, cy in cands:
                if not _overlaps(arr, (cx - hw, cy - hh, cx + hw, cy + hh)):
                    return cx, cy
            r += step
        return ax, ay

    # -- links ------------------------------------------------------------------------
    def _draw_links(self) -> None:
        boxes = {name: n.target() for name, n in self.nodes.items()}
        full = {name: n.bbox() for name, n in self.nodes.items()}
        pairs = {(r["source"], r["target"]) for r in self.link_table}
        self.sign_boxes: list[tuple[float, float, float, float]] = []
        pipe_rects = []
        for p in self.pipes.values():
            for (ax, ay), (bx, by) in zip(p.points, p.points[1:]):
                pipe_rects.append(
                    (min(ax, bx) - 5, min(ay, by) - 5, max(ax, bx) + 5, max(ay, by) + 5)
                )
        drawn_segs: list[tuple[float, float, float, float]] = []
        self._n_segs: list[int] = []
        for row in self.link_table:
            s, t = row["source"], row["target"]
            if s not in self.nodes or t not in self.nodes or s == t:
                continue
            link = Link(
                s, t, row.get("polarity"), bool(row.get("delayed")), row.get("kind", "info")
            )
            A, B = boxes[s], boxes[t]
            ac = ((A[0] + A[2]) / 2, (A[1] + A[3]) / 2)
            bc = ((B[0] + B[2]) / 2, (B[1] + B[3]) / 2)
            dx, dy = bc[0] - ac[0], bc[1] - ac[1]
            L = math.hypot(dx, dy)
            if L < 1:
                continue
            nx, ny = -dy / L, dx / L
            others = np.array(
                [b for k, b in full.items() if k not in (s, t)] + pipe_rects or np.zeros((0, 4))
            )
            best = None
            reciprocal = (t, s) in pairs
            fracs = (0.14, 0.22, 0.4, 0.62, 0.85)
            options = [(sg, f) for f in fracs for sg in ((1.0,) if reciprocal else (1.0, -1.0))]
            n_samples = max(13, int(L / 8))
            tt = np.linspace(0.08, 0.92, n_samples)
            drawn = np.array(drawn_segs) if drawn_segs else np.zeros((0, 4))
            for sign, frac in options:
                bend = sign * min(frac * L, 40.0 + 100.0 * frac)
                c = ((ac[0] + bc[0]) / 2 + nx * bend, (ac[1] + bc[1]) / 2 + ny * bend)
                p0, p2 = (
                    _exit(self._end_rect(s, c, A), c),
                    _exit(self._end_rect(t, c, B), c, pad=4.0),
                )
                # bend against the line that is drawn, not the one between the centres:
                # a short link between nearby boxes would otherwise turn into a hook
                vx, vy = p2[0] - p0[0], p2[1] - p0[1]
                vl = math.hypot(vx, vy)
                if 1.0 < vl < 0.8 * L:
                    vnx, vny = -vy / vl, vx / vl
                    if vnx * nx + vny * ny < 0:
                        vnx, vny = -vnx, -vny
                    vb = sign * min(frac * vl, 40.0 + 100.0 * frac)
                    c = ((p0[0] + p2[0]) / 2 + vnx * vb, (p0[1] + p2[1]) / 2 + vny * vb)
                    p0 = _exit(self._end_rect(s, c, A), c)
                    p2 = _exit(self._end_rect(t, c, B), c, pad=4.0)
                xs = (1 - tt) ** 2 * p0[0] + 2 * (1 - tt) * tt * c[0] + tt**2 * p2[0]
                ys = (1 - tt) ** 2 * p0[1] + 2 * (1 - tt) * tt * c[1] + tt**2 * p2[1]
                if len(others):
                    inside = (
                        (others[:, 0][None, :] < xs[:, None] + 2)
                        & (others[:, 2][None, :] > xs[:, None] - 2)
                        & (others[:, 1][None, :] < ys[:, None] + 2)
                        & (others[:, 3][None, :] > ys[:, None] - 2)
                    )
                    hits = float(inside.any(axis=1).sum()) * 13.0 / n_samples
                else:
                    hits = 0.0
                crossings = _crossings(xs, ys, drawn)
                hits += 0.35 * crossings
                hits += (
                    0.15 * (frac > 0.2)
                    + 0.45 * (frac > 0.3)
                    + 0.6 * (frac > 0.5)
                    + 0.8 * (frac > 0.7)
                )
                if self.center is not None:
                    mid = ((ac[0] + bc[0]) / 2, (ac[1] + bc[1]) / 2)
                    inward = math.dist(c, self.center) < math.dist(mid, self.center)
                    score = hits * 10 + (1 if inward else 0)
                else:
                    score = hits * 10 + (0 if sign > 0 else 1)
                if best is None or score < best[0]:
                    best = (score, p0, c, p2, sign, xs, ys)
            _, p0, c, p2, sign, xs, ys = best
            drawn_segs.extend(zip(xs[:-1], ys[:-1], xs[1:], ys[1:]))
            self._n_segs.append(len(xs) - 1)
            link.d = f"M{_f(p0[0])},{_f(p0[1])} Q{_f(c[0])},{_f(c[1])} {_f(p2[0])},{_f(p2[1])}"
            link.curve = (p0, c, p2)
            ux, uy = self._dir(c, p2)
            px, py = -uy, ux
            tip = p2
            b1 = (tip[0] - ux * 8 + px * 3.6, tip[1] - uy * 8 + py * 3.6)
            b2 = (tip[0] - ux * 8 - px * 3.6, tip[1] - uy * 8 - py * 3.6)
            link.head = (
                f"M{_f(tip[0])},{_f(tip[1])} L{_f(b1[0])},{_f(b1[1])} L{_f(b2[0])},{_f(b2[1])} Z"
            )
            mx = 0.25 * p0[0] + 0.5 * c[0] + 0.25 * p2[0]
            my = 0.25 * p0[1] + 0.5 * c[1] + 0.25 * p2[1]
            tx, ty = self._dir(p0, p2)
            link.mid = (mx, my, tx, ty)
            self.links.append(link)
        # each sign sits beside its line near the arrowhead, clear of boxes, pipes, other
        # signs and, where it can, other links
        segs = np.array(drawn_segs) if drawn_segs else np.zeros((0, 4))
        line_boxes = (
            np.stack(
                [
                    np.minimum(segs[:, 0], segs[:, 2]) - 1.5,
                    np.minimum(segs[:, 1], segs[:, 3]) - 1.5,
                    np.maximum(segs[:, 0], segs[:, 2]) + 1.5,
                    np.maximum(segs[:, 1], segs[:, 3]) + 1.5,
                ],
                1,
            )
            if len(segs)
            else np.zeros((0, 4))
        )
        ends = np.cumsum([0, *self._n_segs])
        for i, link in enumerate(self.links):
            a, b = ends[i], ends[i + 1]
            other_lines = (
                np.concatenate([line_boxes[:a], line_boxes[b:]]) if len(line_boxes) else line_boxes
            )
            link.sign_at = self._sign_spot(*link.curve, full, pipe_rects, other_lines)

    def _end_rect(self, name: str, toward, default):
        """The rectangle a link to or from ``name`` attaches to. A flow's link attaches to
        the valve, unless it comes from the side of the label: then to valve and label, so
        the line does not run across the label."""
        n = self.nodes[name]
        if n.kind != "flow":
            return default
        if n.orient == "h" and toward[1] > n.y + 12:
            return n.bbox()
        if n.orient != "h" and toward[0] > n.x + 12:
            return n.bbox()
        return default

    def _sign_spot(self, p0, c, p2, full, pipe_rects, lines=None):
        blockers = list(full.values()) + pipe_rects + self.sign_boxes
        arr = np.array(blockers, dtype=float) if blockers else np.zeros((0, 4))
        soft = np.concatenate([arr, lines]) if lines is not None and len(lines) else arr
        spots = []
        for tt in (0.8, 0.72, 0.87, 0.64, 0.56, 0.48, 0.4):
            bx = (1 - tt) ** 2 * p0[0] + 2 * (1 - tt) * tt * c[0] + tt**2 * p2[0]
            by = (1 - tt) ** 2 * p0[1] + 2 * (1 - tt) * tt * c[1] + tt**2 * p2[1]
            dx = 2 * (1 - tt) * (c[0] - p0[0]) + 2 * tt * (p2[0] - c[0])
            dy = 2 * (1 - tt) * (c[1] - p0[1]) + 2 * tt * (p2[1] - c[1])
            L = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / L, dx / L
            inner = -1.0 if (c[0] - bx) * nx + (c[1] - by) * ny > 0 else 1.0
            for side in (inner, -inner):
                spots.append((bx + nx * 8 * side, by + ny * 8 * side))
        # clear of everything with a margin, then clear of boxes and signs, then anywhere
        for blockers_, pad in ((soft, 2.0), (arr, 2.0), (arr, 0.0)):
            for sx, sy in spots:
                if not _overlaps(
                    blockers_, (sx - 5 - pad, sy - 6 - pad, sx + 5 + pad, sy + 6 + pad)
                ):
                    self.sign_boxes.append((sx - 5, sy - 6, sx + 5, sy + 6))
                    return sx, sy
        sx, sy = spots[0]
        self.sign_boxes.append((sx - 5, sy - 6, sx + 5, sy + 6))
        return sx, sy

    def _place_markers(self) -> None:
        rects = [n.bbox() for n in self.nodes.values()] + list(getattr(self, "sign_boxes", []))
        for p in self.pipes.values():
            for (ax, ay), (bx, by) in zip(p.points, p.points[1:]):
                rects.append((min(ax, bx) - 6, min(ay, by) - 6, max(ax, bx) + 6, max(ay, by) + 6))
        shown = [lp for lp in self.loop_table if lp["id"][0] in "RB"]
        shown.sort(key=lambda lp: (lp["length"], lp["id"]))
        curves = {(k.source, k.target): k.curve for k in self.links if k.curve}
        # the links themselves: a marker should not sit on a curve or a delay mark
        soft = []
        for p0, c, p2 in curves.values():
            length = math.dist(p0, c) + math.dist(c, p2)
            for t in np.linspace(0.0, 1.0, max(8, int(length / 10)) + 1):
                x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * c[0] + t * t * p2[0]
                y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * c[1] + t * t * p2[1]
                soft.append((x - 2, y - 2, x + 2, y + 2))
        for k in self.links:
            if k.delayed and k.mid:
                soft.append((k.mid[0] - 9, k.mid[1] - 9, k.mid[0] + 9, k.mid[1] + 9))
        for lp in shown[:8]:
            names = [v for v in lp["variables"] if v in self.nodes]
            if len(names) < 2:
                continue
            # the loop as drawn: points along each link curve, or straight along a pipe
            pts = []
            for i, v in enumerate(names):
                w = names[(i + 1) % len(names)]
                cv = curves.get((v, w))
                if cv:
                    p0, c, p2 = cv
                    for t in (0.0, 0.25, 0.5, 0.75):
                        pts.append(
                            (
                                (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * c[0] + t * t * p2[0],
                                (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * c[1] + t * t * p2[1],
                            )
                        )
                else:
                    a, b = self.nodes[v], self.nodes[w]
                    pts += [(a.x, a.y), ((a.x + b.x) / 2, (a.y + b.y) / 2)]
            cx = sum(p[0] for p in pts) / len(pts)
            cy = sum(p[1] for p in pts) / len(pts)
            area = sum(
                pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
                for i in range(len(pts))
            )
            probe = Node("_", "aux", [""], w=32.0, h=32.0)
            x, y = self._free_spot(probe, cx, cy, rects + soft, step=6.0, rmax=96.0)
            if (x - cx) ** 2 + (y - cy) ** 2 > 96.0**2 or _overlaps(
                np.array(rects + soft), (x - 16, y - 16, x + 16, y + 16)
            ):
                probe = Node("_", "aux", [""], w=34.0, h=34.0)
                x, y = self._free_spot(probe, cx, cy, rects, step=8.0, rmax=140.0)
                if (x - cx) ** 2 + (y - cy) ** 2 > 140.0**2:
                    continue
            rects.append((x - 20, y - 20, x + 20, y + 20))
            self.markers.append(
                {"id": lp["id"], "x": x, "y": y, "clockwise": area >= 0, "variables": names}
            )

    # -- output -----------------------------------------------------------------------
    def bounds(self, pad: float = 24.0) -> tuple[float, float, float, float]:
        xs, ys = [], []
        for n in self.nodes.values():
            x0, y0, x1, y1 = n.bbox()
            xs += [x0, x1]
            ys += [y0, y1]
        for p in self.pipes.values():
            xs += (
                [q[0] for q in p.points]
                + [c[0] - 16 for c in p.clouds]
                + [c[0] + 16 for c in p.clouds]
            )
            ys += (
                [q[1] for q in p.points]
                + [c[1] - 14 for c in p.clouds]
                + [c[1] + 10 for c in p.clouds]
            )
        for link in self.links:
            if link.sign_at:
                xs.append(link.sign_at[0])
                ys.append(link.sign_at[1])
        for mk in self.markers:
            xs += [mk["x"] - 18, mk["x"] + 18]
            ys += [mk["y"] - 18, mk["y"] + 18]
        if not xs:
            return 0.0, 0.0, 200.0, 100.0
        return min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad

    def positions(self) -> dict[str, tuple[float, float]]:
        return {k: (round(n.x, 1), round(n.y, 1)) for k, n in self.nodes.items()}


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

    # links under everything else
    out.append('<g class="links">')
    for k in lay.links:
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
    out.append("</g>")

    # pipes and clouds
    out.append('<g class="pipes">')
    for f, p in lay.pipes.items():
        pts = p.points
        if len(pts) < 2:
            continue
        ux, uy = lay._dir(pts[-2], pts[-1])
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
    out.append("</g>")

    # values for sparklines
    cols = set(run.columns) if run is not None else set()
    base_cols = set(baseline.columns) if baseline is not None else set()

    def spark(name, sx, sy, w, h):
        if not interactive and name not in cols:
            return ""
        parts = [
            f'<g class="spark" data-var="{_esc(name)}" data-w="{_f(w)}" data-h="{_f(h)}" transform="translate({_f(sx)},{_f(sy)})">'
        ]
        parts.append(
            f'<line x1="0" y1="{_f(h)}" x2="{_f(w)}" y2="{_f(h)}" stroke="#e5e8ec" stroke-width="1"/>'
        )
        base_d = cur_d = ""
        if name in cols:
            series = [run[name].to_numpy(dtype=float)]
            if name in base_cols:
                series.append(baseline[name].to_numpy(dtype=float))
            allv = np.concatenate([s[np.isfinite(s)] for s in series]) if series else np.array([])
            lo, hi = (float(allv.min()), float(allv.max())) if allv.size else (0.0, 1.0)
            if hi - lo < 1e-12 * max(1.0, abs(hi)):
                lo, hi = lo - 1.0, hi + 1.0
            cur_d = _spark_path(series[0], w, h, lo, hi)
            if name in base_cols:
                base_d = _spark_path(series[1], w, h, lo, hi)
        parts.append(
            f'<path class="sp-base" d="{base_d}" fill="none" stroke="{BASE}" stroke-width="1.2"/>'
        )
        parts.append(
            f'<path class="sp-cur" d="{cur_d}" fill="none" stroke="{PALETTE[0]}" stroke-width="1.6" stroke-linejoin="round"/>'
        )
        if interactive:
            parts.append('<circle class="sp-dot" r="2.6" cx="-99" cy="-99"/>')
        parts.append("</g>")
        return "".join(parts)

    out.append('<g class="nodes">')
    for name, n in lay.nodes.items():
        bx0, by0, bx1, by1 = n.block()
        lab = _esc(name)
        out.append(f'<g class="node {n.kind}" data-var="{lab}">')
        if n.kind == "stock":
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
                out.append(spark(name, bx0 + 10, sy, n.w - 20, STOCK_SPARK))
                if interactive:
                    out.append(
                        f'<text class="val" x="{_f(bx1 - 8)}" y="{_f(by1 - 6)}" font-size="10.5" '
                        f'text-anchor="end" fill="{MUTED}"></text>'
                    )
        elif n.kind == "flow":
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
                out.append(spark(name, sx, sy, SPARK_W, SPARK_H))
                if interactive:
                    vx = n.x if n.orient == "h" else bx0
                    out.append(
                        f'<text class="val" x="{_f(vx)}" y="{_f(sy + SPARK_H + 12)}" font-size="10.5" '
                        f'text-anchor="{anchor}" fill="{MUTED}"></text>'
                    )
        else:
            color = KIND_COLORS.get(n.kind, INK if n.kind != "const" else MUTED)
            for i, line in enumerate(n.lines):
                out.append(
                    f'<text x="{_f(n.x)}" y="{_f(by0 + 11 + LINE * i)}" font-size="12" '
                    f'text-anchor="middle" fill="{color}">{_esc(line)}</text>'
                )
            below = by0 + LINE * len(n.lines)
            if n.kind == "const":
                if lay.sliders and n.value is not None:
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
                    style = (
                        f'fill="{PALETTE[0]}" font-weight="700"' if n.changed else f'fill="{FAINT}"'
                    )
                    out.append(
                        f'<text x="{_f(n.x)}" y="{_f(below + 10)}" font-size="11" text-anchor="middle" '
                        f"{style}>= {_esc(n.value)}</text>"
                    )
            elif lay.sparks:
                out.append(spark(name, n.x - SPARK_W / 2, below + 3, SPARK_W, SPARK_H))
        out.append("</g>")
    out.append("</g>")

    out.append('<g class="loops">')
    for mk in lay.markers:
        color = LOOP_COLORS.get(mk["id"][0], FAINT)
        out.append(
            f'<g class="loopmark" data-loop="{_esc(mk["id"])}">'
            + _loop_icon(mk["x"], mk["y"], mk["clockwise"], color)
            + f'<text x="{_f(mk["x"])}" y="{_f(mk["y"] + 4)}" font-size="11" font-weight="700" '
            f'text-anchor="middle" fill="{INK}">{_esc(mk["id"])}</text></g>'
        )
    out.append("</g></svg>")
    return "".join(out)


class Sketch:
    """A diagram in system dynamics notation. Displays in Jupyter; saves as SVG or HTML."""

    def __init__(self, svg: str, title: str | None = None, positions=None, kind: str = "sfd"):
        self.svg = svg
        self.title = title
        self.positions = dict(positions or {})
        self.kind = kind

    def _repr_svg_(self) -> str:
        return self.svg

    def save(self, path) -> None:
        """Save as ``.svg`` or as a standalone ``.html`` page."""
        from pathlib import Path

        p = Path(path)
        if p.suffix.lower() in (".html", ".htm"):
            title = _esc(self.title or "moniac")
            text = (
                f"<!DOCTYPE html>\n<html><head><meta charset='utf-8'><title>{title}</title></head>"
                f"<body style='margin:24px'>\n{self.svg}\n</body></html>\n"
            )
        else:
            text = '<?xml version="1.0" encoding="UTF-8"?>\n' + self.svg + "\n"
        p.write_text(text, encoding="utf-8")

    def __repr__(self) -> str:
        return f"<Sketch {self.kind}: {self.title or ''} ({len(self.positions)} variables)>"


# ----------------------------------------------------------------------------------------
def model_links(model, *, polarity: bool = True) -> list[dict]:
    """Information links of a model, with polarity where it can be computed."""
    from ..core.expr import names_and_calls, parse_expr

    comp = model.compiled
    sign: dict[tuple[str, str], tuple[str, bool]] = {}
    if polarity:
        try:
            table = model.links()
            for r in table.itertuples(index=False):
                sign[(r.source, r.target)] = (r.polarity, bool(r.delayed))
        except Exception:  # noqa: BLE001 - a model that cannot run still has a structure
            sign = {}
    rows = []
    trees = [(t, tree, "info") for t, tree in comp.user_trees.items() if t in model.elements]
    for e in model.elements.values():
        if (e.kind == "stock" or (e.kind == "const" and e.value is None)) and e.equation:
            try:
                tree = parse_expr(e.equation, e.name)
            except Exception:  # noqa: BLE001
                continue
            trees.append((e.name, tree, "init" if e.kind == "stock" else "info"))
    for target, tree, kind in trees:
        names, calls = names_and_calls(tree)
        sources = dict.fromkeys(names + [c.func.id for c in calls if c.func.id in model.elements])
        for src in sources:
            if src not in model.elements or src == target:
                continue
            pol, delayed = sign.get((src, target), (None, False))
            rows.append(
                {
                    "source": src,
                    "target": target,
                    "polarity": None if kind == "init" else pol,
                    "delayed": delayed,
                    "kind": kind,
                }
            )
    return rows


def model_loops(model, links: list[dict] | None = None) -> list[dict]:
    """Feedback loops as plain records (id, polarity, length, variables)."""
    import pandas as pd

    from ..analysis.loops import loops_from_links

    rows = [r for r in (links if links is not None else model_links(model)) if r["kind"] == "info"]
    rows += [
        {"source": f, "target": s, "polarity": pol, "delayed": False, "kind": "flow"}
        for s in model.stocks
        for f, pol in [(f, "+") for f in model.compiled.inflows.get(s, [])]
        + [(f, "-") for f in model.compiled.outflows.get(s, [])]
    ]
    table = pd.DataFrame(rows, columns=["source", "target", "polarity", "delayed", "kind"])
    table = table[table["polarity"].isin(["+", "-", "±"])]
    try:
        frame = loops_from_links(table, model=model)
    except Exception:  # noqa: BLE001
        return []
    return [
        {
            "id": idx,
            "polarity": r.polarity,
            "length": int(r.length),
            "variables": list(r.variables),
            "path": r.path,
            "delayed": bool(r.delayed),
        }
        for idx, r in frame.iterrows()
    ]


_LAYOUT_BYTES = 5_000_000  # a layout of ten thousand variables takes a tenth of this


def layout_file(model):
    """Where the studio saves a model's layout: ``<model>.layout.json`` next to the model
    file, or in the working folder for a model from the built-in library.

    The place comes from :attr:`Model.path`, which only the file reader sets, never from
    the model's front matter; a model name is reduced to a plain file name first.
    """
    import re
    from pathlib import Path

    package = Path(__file__).resolve().parents[1]
    path = getattr(model, "path", None)
    if path is not None:
        p = Path(path).resolve()
        if package not in p.parents:
            return p.with_name(p.stem + ".layout.json")
    stem = re.sub(r"[^\w.-]+", "_", str(model.name)).strip("._") or "model"
    return Path.cwd() / f"{stem}.layout.json"


def saved_positions(model, path=None) -> dict[str, tuple[float, float]]:
    """Positions from the model's front matter (``layout:``) and from its saved layout
    file (``path``, by default :func:`layout_file`)."""
    import json
    from pathlib import Path

    out: dict[str, tuple[float, float]] = {}
    written = model.meta.get("layout")
    raw = dict(written) if isinstance(written, dict) else {}  # anything else is no layout
    file = Path(path or layout_file(model))
    try:
        # An ordinary file of a layout's size: a folder from someone else may hold a link
        # under this name, to a file that is not a layout or that never ends
        if file.is_file() and not file.is_symlink() and file.stat().st_size <= _LAYOUT_BYTES:
            data = json.loads(file.read_text(encoding="utf-8"))
            saved = data.get("positions") if isinstance(data, dict) else None
            if isinstance(saved, dict):
                raw.update(saved)
    except (OSError, ValueError):
        pass
    for name, xy in raw.items():
        try:
            x, y = float(xy[0]), float(xy[1])
        except (TypeError, ValueError, IndexError):
            continue
        if name in model.elements and math.isfinite(x) and math.isfinite(y):
            out[name] = (x, y)
    return out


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


# -- causal loop diagrams ------------------------------------------------------------------
class _CLDModel:
    """Just enough of a model for :class:`Layout`: every variable is an auxiliary."""

    def __init__(self, names):
        from ..core.elements import Element

        self._els = [Element(n, "aux") for n in names]
        self.elements = {e.name: e for e in self._els}
        self.stocks, self.flows = [], []

    def __iter__(self):
        return iter(self._els)

    def label(self, name, lang=None):
        return name


def cld_sketch(cld, *, positions=None) -> Sketch:
    """Causal loop diagram: variables on a circle, loops kept together, curved signed links."""
    names = cld.variables
    loops = cld.loops()
    order: list[str] = []
    for _, r in loops.sort_values("length", ascending=False).iterrows():
        for v in r["variables"]:
            if v not in order:
                order.append(v)
    order += [v for v in names if v not in order]
    n = len(order)
    radius = max(120.0, 34.0 * n)
    auto = {}
    for i, v in enumerate(order):
        a = -math.pi / 2 + 2 * math.pi * i / max(n, 1)
        auto[v] = (radius * math.cos(a), radius * math.sin(a))
    auto.update({k: v for k, v in (positions or {}).items() if k in auto})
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
    lay = Layout(_CLDModel(order), positions=auto, links=links, loops=loop_rows, center=(0.0, 0.0))
    return Sketch(render(lay, title=cld.title), cld.title, lay.positions(), kind="cld")
