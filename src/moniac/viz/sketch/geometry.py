"""Rectangles, polylines and directions: the geometry the layout and the routing share."""

from __future__ import annotations

import math

import numpy as np


def overlaps(rects: np.ndarray, r) -> bool:
    """Whether the rectangle ``r`` overlaps any row (x0, y0, x1, y1) of ``rects``."""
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


def crossings(xs: np.ndarray, ys: np.ndarray, segs: np.ndarray) -> int:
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


def exit_point(rect, toward, pad: float = 3.0) -> tuple[float, float]:
    """Point where a ray from the centre of ``rect`` toward ``toward`` leaves the rectangle."""
    x0, y0, x1, y1 = rect
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    dx, dy = toward[0] - cx, toward[1] - cy
    hw, hh = (x1 - x0) / 2 + pad, (y1 - y0) / 2 + pad
    if abs(dx) < 1e-9 and abs(dy) < 1e-9:
        return cx, cy
    t = min(hw / abs(dx) if dx else math.inf, hh / abs(dy) if dy else math.inf)
    return cx + dx * t, cy + dy * t


def simplify(points):
    """A polyline without repeated points and without points on a straight run."""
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


def nearest_on(points, p):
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


def direction(p, q):
    """Unit vector from ``p`` to ``q``; ``(0, 0)`` when they coincide."""
    dx, dy = q[0] - p[0], q[1] - p[1]
    L = math.hypot(dx, dy) or 1.0
    return dx / L, dy / L
