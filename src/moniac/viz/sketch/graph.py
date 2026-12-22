"""The links and feedback loops of a model, as the records a layout takes."""

from __future__ import annotations


def model_links(model, *, polarity: bool = True) -> list[dict]:
    """Information links of a model, with polarity where it can be computed."""
    from ...core.expr import names_and_calls, parse_expr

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

    from ...analysis.loops import loops_from_links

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
