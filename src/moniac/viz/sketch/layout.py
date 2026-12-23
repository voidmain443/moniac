"""The layout of a diagram: the size of every variable and the search for free places."""

from __future__ import annotations

import heapq
import math

import numpy as np

from .geometry import direction as _dir
from .geometry import touching as _touching
from .parts import (
    LINE,
    MAX_ROW,
    PORT_LINE,
    ROW_H,
    SLIDER_W,
    SPARK_H,
    SPARK_W,
    STOCK_SPARK,
    Link,
    Node,
    Pipe,
    row_width,
)
from .routing import Routing
from .skeleton import Skeleton
from .text import display_label, text_width, wrap

#: The most variables and links together for which a diagram searches for free places and
#: for curves that cross little. The time of the search grows with the square of their
#: number. A larger diagram has its variables in rows, in the order of the model, and
#: every link takes the plain curve (documented in ``docs/*/python.md``).
SEARCH_SIZE = 1_000


class Layout(Skeleton, Routing):
    """Positions for every variable, pipe, cloud, link and loop marker of a diagram.

    ``sliders`` puts a slider under the constants: True for all that have a value, or the
    names of those that get one. ``rows`` gives a constant with dimensions a slider row for
    each element it names, with the caption under its label: ``{name: (rows, caption)}``.
    ``sizes`` gives the boxes of modules another size (the studio's room for a module
    whose variables it shows). ``frames``, which the studio fills after the layout, are
    the frames around the variables of open modules; :meth:`bounds` takes them in.
    """

    def __init__(
        self,
        model,
        *,
        positions=None,
        sparks: bool = False,
        sliders=False,
        constants: bool = True,
        links=None,
        loops=None,
        lang: str | None = None,
        values=None,
        center=None,
        boxes=None,
        rows=None,
        sizes=None,
    ):
        self.model = model
        self.sparks = sparks
        self.lang = lang
        self.nodes: dict[str, Node] = {}
        self.pipes: dict[str, Pipe] = {}
        self.links: list[Link] = []
        self.markers: list[dict] = []
        self.frames: list[dict] = []
        self.hints: dict[str, tuple[str, str]] = {}
        self.center = center
        values = values or {}
        for e in model.elements.values():
            if e.kind == "const" and not constants:
                continue
            label = display_label(model, e.name, lang)
            size = 13.0 if e.kind == "stock" else 12.0
            node = Node(e.name, e.kind, wrap(label, 118.0, size))
            if boxes and e.name in boxes:  # a module: one box with its ports
                node.ports = boxes[e.name]
            if e.kind == "const":
                v = values.get(e.name, e.value)
                if v is not None and np.ndim(v) > 0:  # a constant with dimensions: its range
                    lo, hi = float(np.min(v)), float(np.max(v))
                    node.value = f"{lo:.4g}" if lo == hi else f"{lo:.4g} … {hi:.4g}"
                else:
                    node.value = None if v is None else f"{float(v):.4g}"
                    node.changed = (
                        v is not None and np.ndim(e.value) == 0 and e.value is not None
                    ) and float(v) != float(e.value)
                node.slider = node.value is not None and (
                    sliders if isinstance(sliders, bool) else e.name in sliders
                )
                if rows and e.name in rows:
                    node.rows, node.caption = list(rows[e.name][0]), rows[e.name][1]
                    node.slider = False
            self._size(node)
            if sizes and e.name in sizes:
                node.w, node.h = sizes[e.name]
            self.nodes[e.name] = node
        self.link_table = list(links or [])
        self.loop_table = list(loops or [])
        self.search = len(self.nodes) + len(self.link_table) <= SEARCH_SIZE
        positions = {k: v for k, v in (positions or {}).items() if k in self.nodes}
        self.fixed = set(positions)
        self._skeleton()
        for name, (x, y) in positions.items():
            n = self.nodes[name]
            n.x, n.y, n.placed = float(x), float(y), True
        self._route_all()
        if self.search:
            self._place_rest()
            self._refine()
        else:
            self._place_rows()
        self._draw_links()
        self._place_markers()

    # -- sizes ----------------------------------------------------------------------
    def _size(self, n: Node) -> None:
        label_w = max(text_width(s, n.size) for s in n.lines)
        lines_h = LINE * len(n.lines)
        if n.ports is not None:
            inputs, outputs = n.ports
            left = max((text_width(p, 11) for p in inputs), default=0.0)
            right = max((text_width(p, 11) for p in outputs), default=0.0)
            n.w = max(140.0, label_w + 28, left + right + 44)
            n.h = 16 + lines_h + PORT_LINE * max(len(inputs), len(outputs)) + 10
        elif n.kind == "stock":
            n.w = max(120.0, label_w + 28)
            n.h = 12 + lines_h + (STOCK_SPARK + 22 if self.sparks else 12)
        elif n.kind == "flow":
            n.w = max(label_w, SPARK_W if self.sparks else 0) + 6
            n.h = lines_h + (SPARK_H + 18 if self.sparks else 2)
        elif n.kind == "const":
            if n.rows is not None:
                n.w = max(label_w, row_width(n.rows)) + 6
                n.h = lines_h + (13 if n.caption else 0) + ROW_H * len(n.rows) + 6
            elif n.slider:
                n.w = max(label_w, SLIDER_W) + 6
                n.h = lines_h + 30
            else:
                n.w = max(label_w, text_width(f"= {n.value}", 11)) + 6
                n.h = lines_h + (14 if n.value is not None else 2)
        else:
            n.w = max(label_w, SPARK_W if self.sparks else 0) + 6
            n.h = lines_h + (SPARK_H + 6 if self.sparks else 2)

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
                ux, uy = _dir((bx, by), (ax, ay))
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
        nodes = list(self.nodes.values())
        todo = [i for i, n in enumerate(nodes) if not n.placed]
        near = self._neighbours()
        order = {name: i for i, name in enumerate(self.nodes)}
        self._index_links(order)
        if not todo:
            return
        found, owned = self._obstacles()
        used = len(found)
        rects_ = np.zeros((used + len(todo), 4))
        owners_ = np.full(used + len(todo), -1)
        if used:
            rects_[:used] = found
            owners_[:used] = [-1 if o is None else order[o] for o in owned]
        # the variable with the most placed neighbours comes next, the first one of equals
        count = {i: sum(self.nodes[k].placed for k in near[nodes[i].name]) for i in todo}
        queue = [(-count[i], i) for i in todo]
        heapq.heapify(queue)
        while queue:
            c, i = heapq.heappop(queue)
            n = nodes[i]
            if n.placed or -c != count[i]:
                continue  # placed already, or in the queue again with more neighbours
            rects, owners = rects_[:used], owners_[:used]
            placed = [self.nodes[k] for k in near[n.name] if self.nodes[k].placed]
            r0 = 0.0
            if placed:
                ax = math.fsum(p.x for p in placed) / len(placed)
                ay = math.fsum(p.y for p in placed) / len(placed)
                if len(placed) == 1:
                    r0 = 64.0  # leave room for the arrow to the one variable it is linked to
                if n.kind == "const" and len(placed) == 1:
                    ay -= 30.0  # constants sit a little above what they feed
            elif used:
                ax = float(rects[:, 0].min()) + 60
                ay = float(rects[:, 3].max()) + 60
            else:
                ax = ay = 0.0
            x, y, _ = self._best_spot(n, ax, ay, rects, owners, placed, rmin=r0)
            self._put(n, i, x, y)
            x0, y0, x1, y1 = n.bbox()
            rects_[used] = (x0 - 16, y0 - 12, x1 + 16, y1 + 12)
            owners_[used] = i
            used += 1
            for k in near[n.name]:
                j = order[k]
                if j in count and not nodes[j].placed:
                    count[j] += 1
                    heapq.heappush(queue, (-count[j], j))

    def _index_links(self, order: dict[str, int]) -> None:
        """The places of the variables and the two ends of every link as arrays, which
        :meth:`_spot_cost` reads for every place it tries."""
        nodes = self.nodes
        rows = [(r["source"], r["target"]) for r in self.link_table]
        rows = [(order[a], order[b]) for a, b in rows if a in nodes and b in nodes and a != b]
        self._order = order
        self._ends = np.array(rows, dtype=int).reshape(-1, 2)
        self._xy = np.array([(n.x, n.y) for n in nodes.values()], dtype=float).reshape(-1, 2)
        self._set = np.array([n.placed for n in nodes.values()], dtype=bool)

    def _put(self, n: Node, i: int, x: float, y: float) -> None:
        """Place the variable ``n``, the ``i``-th of the diagram, at ``(x, y)``."""
        n.x, n.y, n.placed = x, y, True
        self._xy[i] = (x, y)
        self._set[i] = True

    def _place_rows(self) -> None:
        """The variables of a large diagram that have no place yet, in rows below the rest
        and in the order of the model: no two overlap, and the time grows with their number."""
        todo = [n for n in self.nodes.values() if not n.placed]
        rects, _ = self._obstacles()
        left = min((r[0] for r in rects), default=0.0)
        y = max((r[3] for r in rects), default=0.0) + 60
        area = math.fsum((n.w + 40) * (n.h + 36) for n in todo)
        width = max(MAX_ROW, math.sqrt(1.6 * area))
        x, row = left, []
        for n in [*todo, None]:
            if row and (n is None or x + n.w > left + width):
                height = max(k.h for k in row)
                for k in row:
                    k.y, k.placed = y + height / 2, True
                x, y, row = left, y + height + 36, []
            if n is not None:
                n.x = x + n.w / 2
                x += n.w + 40
                row.append(n)

    @staticmethod
    def _lattice(n: Node, ax: float, ay: float, k: int, step: float, rects) -> tuple:
        """The places ``(ax + i * step, ay + j * step)`` with ``i`` and ``j`` from ``-k`` to
        ``k``: their coordinates, and which of them (row ``j``, column ``i``) leave the box
        of ``n`` clear of ``rects``."""
        i = np.arange(-k, k + 1) * step
        xs, ys = ax + i, ay + i
        free = np.ones((i.size, i.size), dtype=bool)
        if len(rects):
            hw, hh = n.w / 2, n.h / 2
            # the columns and the rows where the box overlaps each rectangle
            x0 = np.searchsorted(xs + hw, rects[:, 0], "right")
            x1 = np.searchsorted(xs - hw, rects[:, 2], "left")
            y0 = np.searchsorted(ys + hh, rects[:, 1], "right")
            y1 = np.searchsorted(ys - hh, rects[:, 3], "left")
            some = (x0 < x1) & (y0 < y1)
            for a, b, c, d in np.stack([x0, x1, y0, y1], 1)[some].tolist():
                free[c:d, a:b] = False
        return xs, ys, free

    @staticmethod
    def _first_ring(free: np.ndarray, start: int) -> int:
        """The first ring from ``start`` on with a free place, or the one after the last."""
        m = free.shape[0] // 2
        d = np.abs(np.arange(-m, m + 1))
        rings = np.maximum(d[:, None], d[None, :])
        rings = rings[free & (rings >= start)]
        return int(rings.min()) if rings.size else m + 1

    @staticmethod
    def _ring(xs, ys, free, k: int) -> np.ndarray:
        """The free places on the square ring ``k`` steps from the middle of a lattice: its
        upper and its lower row, then the columns between them."""
        m = xs.size // 2
        lo, hi = m - k, m + k
        rows = [(ys[j], np.flatnonzero(free[j, lo : hi + 1]) + lo) for j in dict.fromkeys((lo, hi))]
        cols = [(xs[i], np.flatnonzero(free[lo + 1 : hi, i]) + lo + 1) for i in (lo, hi) if k]
        return np.concatenate(
            [np.stack([xs[at], np.full(at.size, y)], 1) for y, at in rows]
            + [np.stack([np.full(at.size, x), ys[at]], 1) for x, at in cols]
        )

    def _best_spot(self, n: Node, ax, ay, rects, owners, neighbours, rmin=0.0, step=12.0):
        """A free spot near ``(ax, ay)`` from which the links to ``neighbours`` cross few boxes."""
        nb = np.array([q.bbox() for q in neighbours], dtype=float).reshape(-1, 4)
        # leave room for an arrow between a variable and what it is linked to
        taken = np.concatenate([rects, nb + (-26.0, -26.0, 26.0, 26.0)])
        start, last = math.floor(rmin / step), math.floor(1400.0 / step)
        found: list[np.ndarray] = []
        for size in (min(40, last), last):  # nearby first: most places are found there
            xs, ys, free = self._lattice(n, ax, ay, size, step, taken)
            found, first = [], None
            k = self._first_ring(free, start)
            while k <= size:
                c = self._ring(xs, ys, free, k)
                if len(c):
                    found.append(c)
                    first = k if first is None else first
                if first is not None and (
                    (k - first) * step >= 72.0 or sum(len(f) for f in found) >= 160
                ):
                    break
                k += 1
            if k <= size:
                break
        if not found:
            return ax, ay, math.inf
        cands = np.concatenate(found)
        cost = self._spot_cost(n, cands, (ax, ay), neighbours, rects, owners)
        k = int(np.argmin(cost))
        return float(cands[k, 0]), float(cands[k, 1]), float(cost[k])

    def _spot_cost(self, n: Node, cands, anchor, neighbours, arr, owners) -> np.ndarray:
        """Distance from ``anchor`` plus a penalty for every box a link would cut through,
        both the links of ``n`` and other links that would run through ``n``'s box."""
        ax, ay = anchor
        cost = np.hypot(cands[:, 0] - ax, 1.25 * (cands[:, 1] - ay))
        ts = np.linspace(0.12, 0.88, 9)
        me = self._order[n.name]
        own = np.zeros(len(self._xy) + 1, dtype=bool)  # the last one stands for the pipes (-1)
        own[[self._order[nb.name] for nb in neighbours] + [me, -1]] = True
        every = arr[~own[owners]] if len(arr) else arr
        x0, y0 = cands.min(0)
        x1, y1 = cands.max(0)
        if len(every):
            for nb in neighbours:
                # the boxes between the places and this neighbour, a little wider
                area = (min(x0, nb.x) - 1, min(y0, nb.y) - 1, max(x1, nb.x) + 1, max(y1, nb.y) + 1)
                boxes = every[_touching(every, area)]
                if not len(boxes):
                    continue
                px = cands[:, None, 0] + (nb.x - cands[:, None, 0]) * ts[None, :]
                py = cands[:, None, 1] + (nb.y - cands[:, None, 1]) * ts[None, :]
                inside = (
                    (px[..., None] > boxes[None, None, :, 0] + 6)
                    & (px[..., None] < boxes[None, None, :, 2] - 6)
                    & (py[..., None] > boxes[None, None, :, 1] + 6)
                    & (py[..., None] < boxes[None, None, :, 3] - 6)
                )
                cost = cost + 70.0 * inside.any(1).sum(1)
        a, b = self._ends[:, 0], self._ends[:, 1]
        there = self._set[a] & self._set[b] & (a != me) & (b != me)
        sg = np.concatenate([self._xy[a[there]], self._xy[b[there]]], 1)
        spans = np.concatenate(
            [np.minimum(sg[:, :2], sg[:, 2:]), np.maximum(sg[:, :2], sg[:, 2:])], 1
        )
        w, h = n.w / 2 + 5, n.h / 2 + 5
        sg = sg[_touching(spans, (x0 - w, y0 - h, x1 + w, y1 + h))]
        if len(sg):
            sx = sg[:, 0, None] + (sg[:, 2] - sg[:, 0])[:, None] * ts[None, :]
            sy = sg[:, 1, None] + (sg[:, 3] - sg[:, 1])[:, None] * ts[None, :]
            hw, hh = n.w / 2 + 4, n.h / 2 + 4
            for i in range(0, len(cands), 64):  # a few at a time: the arrays stay small
                c = cands[i : i + 64]
                inside = (np.abs(sx[None] - c[:, 0, None, None]) < hw) & (
                    np.abs(sy[None] - c[:, 1, None, None]) < hh
                )
                cost[i : i + 64] += 70.0 * inside.any(2).sum(1)
        return cost

    def _refine(self, passes: int = 2) -> None:
        """Move auxiliaries and constants to spots where their links cut through fewer boxes."""
        near = self._neighbours()
        movable = [
            n
            for n in self.nodes.values()
            if n.kind not in ("stock", "flow") and n.name not in self.fixed
        ]
        if not movable:
            return
        # every variable has a place now: the first rows are the variables, then the pipes
        found, owned = self._obstacles()
        every = np.array(found, dtype=float)
        owner = np.array([-1 if o is None else self._order[o] for o in owned])
        for _ in range(passes):
            moved = False
            for n in movable:
                nbs = [self.nodes[k] for k in near[n.name] if self.nodes[k].placed and k != n.name]
                if not nbs:
                    continue
                me = self._order[n.name]
                keep = owner != me
                arr, owners = every[keep], owner[keep]
                ax = math.fsum(p.x for p in nbs) / len(nbs)
                ay = math.fsum(p.y for p in nbs) / len(nbs) - (
                    30.0 if n.kind == "const" and len(nbs) == 1 else 0.0
                )
                now = float(
                    self._spot_cost(n, np.array([[n.x, n.y]]), (ax, ay), nbs, arr, owners)[0]
                )
                x, y, cost = self._best_spot(
                    n, ax, ay, arr, owners, nbs, rmin=64.0 if len(nbs) == 1 else 0.0
                )
                if cost < now - 12.0:
                    self._put(n, me, x, y)
                    x0, y0, x1, y1 = n.bbox()
                    every[me] = (x0 - 14, y0 - 14, x1 + 14, y1 + 14)  # as _obstacles pads it
                    moved = True
            if not moved:
                break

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
        for frame in self.frames:
            x0, y0, x1, y1 = frame["rect"]
            xs += [x0, x1]
            ys += [y0, y1]
        if not xs:
            return 0.0, 0.0, 200.0, 100.0
        return min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad

    def positions(self) -> dict[str, tuple[float, float]]:
        return {k: (round(n.x, 1), round(n.y, 1)) for k, n in self.nodes.items()}
