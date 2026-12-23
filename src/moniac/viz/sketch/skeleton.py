"""The stock-and-flow skeleton of a layout: stocks in chains on shelves, valves, pipes, clouds."""

from __future__ import annotations

import math

from .geometry import direction as _dir
from .geometry import nearest_on as _nearest_on
from .geometry import simplify as _simplify
from .parts import CLOUD_OFF, MAX_ROW, SIDES, STUB, VALVE_OFF, Node, Pipe


class Skeleton:
    """The part of :class:`~moniac.viz.sketch.layout.Layout` that places stocks and flows.

    It reads ``model`` and ``nodes`` and fills ``hints`` and ``pipes``.
    """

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

        # Each chain gets its own flows, sorted once and in the order of the model: looking
        # through every flow for every chain takes the product of the two.
        root = {s: find(s) for s in stocks}
        mine: dict[str, list[str]] = {g: [] for g in groups}
        for f in flows:
            e = m.elements[f]
            g = root.get(e.source, root.get(e.target))
            if g is not None:
                mine[g].append(f)
        joining = set(s2s)
        chains = []
        for g, group in groups.items():
            chains.append(self._chain(group, mine[g], [f for f in mine[g] if f in joining]))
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
        seq = self._chain_order(group, s2s)
        sides = self._chain_flows(seq, flows)
        return self._chain_positions(seq, *sides)

    def _chain_order(self, group, s2s) -> list[str]:
        """The stocks of ``group`` from left to right, each after the stocks that feed it."""
        m = self.model
        succ = {s: [] for s in group}
        indeg = {s: 0 for s in group}
        for f in s2s:
            a, b = m.elements[f].source, m.elements[f].target
            if a in succ and b not in succ[a]:
                succ[a].append(b)
                indeg[b] += 1
        seq: list[str] = []
        done: set[str] = set()
        queue = [s for s in group if indeg[s] == 0] or group[:1]
        while len(seq) < len(group):
            if not queue:
                queue = [next(s for s in group if s not in done)]
            s = queue.pop(0)
            if s in done:
                continue
            seq.append(s)
            done.add(s)
            queue.extend(t for t in succ[s] if t not in done)
        return seq

    def _chain_flows(self, seq, flows) -> tuple:
        """Where each flow of the chain goes: between two neighbours (``chain``), below the
        line (``routed``), or to a cloud at the left, right, top or bottom of its stock.
        A stock grows wide enough for the flows above and below it."""
        m = self.model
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
                math.fsum(self.nodes[f].w + 44 for f in top[s]) + 20,
                math.fsum(self.nodes[f].w + 44 for f in bottom[s]) + 20,
            )
            n = self.nodes[s]
            n.w = max(n.w, need)
        return chain, routed, left, right, top, bottom

    def _chain_positions(self, seq, chain, routed, left, right, top, bottom) -> dict:
        """Positions of the stocks and valves of one chain, and the room the chain takes."""
        m = self.model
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
        for i, s in enumerate(seq):
            n = self.nodes[s]
            cx = pos[s][0]
            lo, hi = cx - n.w / 2, cx + n.w / 2
            if s in left:
                pos[left[s]] = (lo - VALVE_OFF, 0.0, "h")
            if s in right:
                pos[right[s]] = (hi + VALVE_OFF, 0.0, "h")
                x_end = max(x_end, hi + VALVE_OFF + CLOUD_OFF + 20)
            if i in chain:
                prev = seq[i - 1]
                pr = pos[prev][0] + self.nodes[prev].w / 2
                pos[chain[i]] = ((pr + lo) / 2, 0.0, "h")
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
                d = _dir(pts[-2], pts[-1]) if len(pts) > 1 else SIDES[sa]
                v.orient = "h" if abs(d[0]) >= abs(d[1]) else "v"
                c = (v.x + d[0] * CLOUD_OFF, v.y + d[1] * CLOUD_OFF)
                clouds.append(c)
                pts = pts + [(c[0] - d[0] * 16, c[1] - d[1] * 16)]
            elif b:
                pts = list(reversed(self._toward(attach[(b, f)], sb, V)))
                d = _dir(pts[0], pts[1]) if len(pts) > 1 else (-SIDES[sb][0], -SIDES[sb][1])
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
