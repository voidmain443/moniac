"""Small graph helpers: elementary cycles of a directed graph."""

from __future__ import annotations


def simple_cycles(
    adjacency: dict[str, list[str]], max_cycles: int = 5000, max_length: int | None = None
) -> list[list[str]]:
    """All elementary cycles, each listed once, starting from its first node in ``adjacency`` order.

    The search is a depth-first search rooted at each node in turn, visiting only nodes
    that come later in the order and from which the root can be reached. A node from which
    the search came back without a cycle stays closed until a node behind it leaves the
    path (D. B. Johnson, 1975, doi:10.1137/0204007), so the time grows with the number of
    cycles found and not with the number of paths; ``max_cycles`` caps the cycles.
    """
    order = list(adjacency)
    for targets in adjacency.values():
        for t in targets:
            if t not in adjacency:
                order.append(t)
    rank = {n: i for i, n in enumerate(dict.fromkeys(order))}
    before: dict[str, list[str]] = {n: [] for n in rank}
    for source, targets in adjacency.items():
        for t in targets:
            before[t].append(source)
    cycles: list[list[str]] = []
    for start in rank:
        r0 = rank[start]
        # the nodes later in the order from which this one can be reached
        useful, todo = {start}, [start]
        while todo:
            for source in before[todo.pop()]:
                if rank[source] > r0 and source not in useful:
                    useful.add(source)
                    todo.append(source)
        if len(useful) == 1 and start not in adjacency.get(start, ()):
            continue
        closed: set[str] = set()  # nodes that lead back to the root only through the path
        behind: dict[str, set[str]] = {}  # node: the closed nodes that open with it
        led = [False]  # for every node of the path: whether a cycle was found through it
        stack = [(start, iter(adjacency.get(start, ())))]
        path = [start]
        on_path = {start}
        while stack:
            node, it = stack[-1]
            advanced = False
            for nxt in it:
                if nxt == start:
                    cycles.append(list(path))
                    led[-1] = True
                    if len(cycles) >= max_cycles:
                        return cycles
                    continue
                if nxt in on_path or nxt not in useful or nxt in closed:
                    continue
                if max_length is not None and len(path) >= max_length:
                    continue
                stack.append((nxt, iter(adjacency.get(nxt, ()))))
                path.append(nxt)
                on_path.add(nxt)
                led.append(False)
                advanced = True
                break
            if not advanced:
                stack.pop()
                on_path.discard(path.pop())
                found = led.pop()
                if found and led:
                    led[-1] = True
                if max_length is not None:
                    continue  # a node may be too far along one path and not along another
                if found:
                    _open(node, closed, behind)
                else:
                    closed.add(node)
                    for nxt in adjacency.get(node, ()):
                        if nxt in useful:
                            behind.setdefault(nxt, set()).add(node)
    return cycles


def _open(node: str, closed: set[str], behind: dict[str, set[str]]) -> None:
    """Open ``node`` again, and every node that was closed because of it."""
    todo = [node]
    while todo:
        n = todo.pop()
        closed.discard(n)
        todo.extend(behind.pop(n, ()))


def loop_polarity(signs: list[str]) -> str:
    """'+' (reinforcing), '-' (balancing) or '?' from link signs."""
    if any(s not in ("+", "-") for s in signs):
        return "?"
    return "-" if signs.count("-") % 2 else "+"
