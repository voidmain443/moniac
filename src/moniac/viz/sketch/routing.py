"""Information links of a layout: their curves, the polarity signs and the loop markers."""

from __future__ import annotations

import math

import numpy as np

from .geometry import crossings as _crossings
from .geometry import direction as _dir
from .geometry import exit_point as _exit
from .geometry import overlaps as _overlaps
from .parts import Link, Node
from .text import num as _f


class Routing:
    """The part of :class:`~moniac.viz.sketch.layout.Layout` that draws links and markers.

    It reads ``nodes``, ``pipes``, ``link_table``, ``loop_table`` and ``center`` and fills
    ``links``, ``sign_boxes`` and ``markers``.
    """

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
            others = np.array(
                [b for k, b in full.items() if k not in (s, t)] + pipe_rects or np.zeros((0, 4))
            )
            drawn = np.array(drawn_segs) if drawn_segs else np.zeros((0, 4))
            best = self._best_curve(s, t, boxes[s], boxes[t], (t, s) in pairs, others, drawn)
            if best is None:
                continue
            _, p0, c, p2, sign, xs, ys = best
            drawn_segs.extend(zip(xs[:-1], ys[:-1], xs[1:], ys[1:]))
            self._n_segs.append(len(xs) - 1)
            self._set_curve(link, p0, c, p2)
            self.links.append(link)
        self._place_signs(drawn_segs, full, pipe_rects)

    def _best_curve(self, s, t, A, B, reciprocal, others, drawn):
        """The curve from ``s`` to ``t`` that cuts through the fewest boxes and drawn links:
        ``(score, start, control, end, sign, xs, ys)``, or None when the two coincide."""
        ac = ((A[0] + A[2]) / 2, (A[1] + A[3]) / 2)
        bc = ((B[0] + B[2]) / 2, (B[1] + B[3]) / 2)
        dx, dy = bc[0] - ac[0], bc[1] - ac[1]
        L = math.hypot(dx, dy)
        if L < 1:
            return None
        nx, ny = -dy / L, dx / L
        best = None
        fracs = (0.14, 0.22, 0.4, 0.62, 0.85)
        options = [(sg, f) for f in fracs for sg in ((1.0,) if reciprocal else (1.0, -1.0))]
        n_samples = max(13, int(L / 8))
        tt = np.linspace(0.08, 0.92, n_samples)
        for sign, frac in options:
            p0, c, p2 = self._bend(s, t, A, B, ac, bc, (nx, ny), L, sign, frac)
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
                0.15 * (frac > 0.2) + 0.45 * (frac > 0.3) + 0.6 * (frac > 0.5) + 0.8 * (frac > 0.7)
            )
            if self.center is not None:
                mid = ((ac[0] + bc[0]) / 2, (ac[1] + bc[1]) / 2)
                inward = math.dist(c, self.center) < math.dist(mid, self.center)
                score = hits * 10 + (1 if inward else 0)
            else:
                score = hits * 10 + (0 if sign > 0 else 1)
            if best is None or score < best[0]:
                best = (score, p0, c, p2, sign, xs, ys)
        return best

    def _bend(self, s, t, A, B, ac, bc, normal, L, sign, frac):
        """Start, control point and end of the curve bent to one side by ``frac``."""
        nx, ny = normal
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
        return p0, c, p2

    def _set_curve(self, link: Link, p0, c, p2) -> None:
        """Store a chosen curve in ``link``: its path, its arrowhead and its middle."""
        link.d = f"M{_f(p0[0])},{_f(p0[1])} Q{_f(c[0])},{_f(c[1])} {_f(p2[0])},{_f(p2[1])}"
        link.curve = (p0, c, p2)
        ux, uy = _dir(c, p2)
        px, py = -uy, ux
        tip = p2
        b1 = (tip[0] - ux * 8 + px * 3.6, tip[1] - uy * 8 + py * 3.6)
        b2 = (tip[0] - ux * 8 - px * 3.6, tip[1] - uy * 8 - py * 3.6)
        link.head = (
            f"M{_f(tip[0])},{_f(tip[1])} L{_f(b1[0])},{_f(b1[1])} L{_f(b2[0])},{_f(b2[1])} Z"
        )
        mx = 0.25 * p0[0] + 0.5 * c[0] + 0.25 * p2[0]
        my = 0.25 * p0[1] + 0.5 * c[1] + 0.25 * p2[1]
        tx, ty = _dir(p0, p2)
        link.mid = (mx, my, tx, ty)

    def _place_signs(self, drawn_segs, full, pipe_rects) -> None:
        """Put each sign beside its line near the arrowhead, clear of boxes, pipes, other
        signs and, where it can, other links."""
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
            # fsum, here and in the layout: the built-in sum of floats gives other last
            # digits from Python 3.12 on, and one such digit can move a marker
            cx = math.fsum(p[0] for p in pts) / len(pts)
            cy = math.fsum(p[1] for p in pts) / len(pts)
            area = math.fsum(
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
