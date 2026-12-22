"""The layout of a diagram: the size of every variable and the search for free places."""

from __future__ import annotations

import math

import numpy as np

from .geometry import direction as _dir
from .parts import LINE, PORT_LINE, SLIDER_W, SPARK_H, SPARK_W, STOCK_SPARK, Link, Node, Pipe
from .routing import Routing
from .skeleton import Skeleton
from .text import display_label, text_width, wrap


class Layout(Skeleton, Routing):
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
        boxes=None,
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
            if self.sliders and n.value is not None:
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
                ax = math.fsum(p.x for p in placed) / len(placed)
                ay = math.fsum(p.y for p in placed) / len(placed)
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
                ax = math.fsum(p.x for p in nbs) / len(nbs)
                ay = math.fsum(p.y for p in nbs) / len(nbs) - (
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
