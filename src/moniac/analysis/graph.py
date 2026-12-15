"""Small graph helpers: elementary cycles of a directed graph."""

from __future__ import annotations


def simple_cycles(
    adjacency: dict[str, list[str]], max_cycles: int = 5000, max_length: int | None = None
) -> list[list[str]]:
    """All elementary cycles, each listed once, starting from its first node in ``adjacency`` order.

    The search is a plain depth-first search rooted at each node in turn,
    visiting only nodes that come later in the order. That is fast for the
    tens or hundreds of variables of typical SD models; ``max_cycles`` caps
    pathological graphs.
    """
    order = list(adjacency)
    for targets in adjacency.values():
        for t in targets:
            if t not in adjacency:
                order.append(t)
    rank = {n: i for i, n in enumerate(dict.fromkeys(order))}
    cycles: list[list[str]] = []
    for start in rank:
        r0 = rank[start]
        stack = [(start, iter(adjacency.get(start, ())))]
        path = [start]
        on_path = {start}
        while stack:
            node, it = stack[-1]
            advanced = False
            for nxt in it:
                if nxt == start:
                    cycles.append(list(path))
                    if len(cycles) >= max_cycles:
                        return cycles
                    continue
                if nxt in on_path or rank.get(nxt, -1) <= r0:
                    continue
                if max_length is not None and len(path) >= max_length:
                    continue
                stack.append((nxt, iter(adjacency.get(nxt, ()))))
                path.append(nxt)
                on_path.add(nxt)
                advanced = True
                break
            if not advanced:
                stack.pop()
                on_path.discard(path.pop())
    return cycles


def loop_polarity(signs: list[str]) -> str:
    """'+' (reinforcing), '-' (balancing) or '?' from link signs."""
    if any(s not in ("+", "-") for s in signs):
        return "?"
    return "-" if signs.count("-") % 2 else "+"
