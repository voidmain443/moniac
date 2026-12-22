"""Causal links and feedback loops of a model.

Link polarity is measured numerically: each equation is evaluated at several
points of a baseline run with one input nudged up and down. Stateful
functions (``SMOOTH``, ``DELAY3`` ...) are replaced by their input for this
purpose and the link is marked as *delayed*.
"""

from __future__ import annotations

import ast
import copy
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, cast

import numpy as np
import pandas as pd

from ..core import functions as F
from ..core.expr import call_name, names_and_calls, reserved_kind
from ..core.frames import output
from ..core.model import prepare_inputs
from ..i18n import label
from .graph import loop_polarity, simple_cycles

if TYPE_CHECKING:
    from ..core.model import Model

_PASS_THROUGH = {
    "SMOOTH": 0,
    "SMOOTHI": 0,
    "SMOOTH3": 0,
    "SMOOTH3I": 0,
    "SMOOTHN": 0,
    "DELAY1": 0,
    "DELAY1I": 0,
    "DELAY3": 0,
    "DELAY3I": 0,
    "DELAYN": 0,
    "DELAY_FIXED": 0,
    "TREND": 0,
    "FORECAST": 0,
    "INITIAL": 0,
    "NPV": 0,
    "PINK_NOISE": 0,
    "SAMPLE_IF_TRUE": 1,
}


class _Static(ast.NodeTransformer):
    """Replace stateful calls by their input, remembering which names were inside them."""

    def __init__(self, lookups):
        self.lookups = lookups
        self.delayed: set[str] = set()

    def visit_Call(self, node):
        fname = call_name(node)
        if fname not in self.lookups:
            up = F.canonical(fname)
            if up in _PASS_THROUGH:
                for arg in node.args:
                    names, _ = names_and_calls(arg)
                    self.delayed.update(names)
                return self.visit(node.args[_PASS_THROUGH[up]])
            if up == "WITH_LOOKUP":
                return node
        self.generic_visit(node)
        return node


class _Evaluator:
    def __init__(self, model):
        self.model = model
        self.comp = model.compiled
        self.ns_base = self.comp.namespace()
        for name, table in self.comp.lookups.items():
            self.ns_base["_lk_" + name] = table

    def compile(self, tree, dims=()):
        return self.comp.compile_expr(tree, "<moniac link>", dims)

    def values_at(self, df, i: int, constants: Mapping) -> dict:
        """The variables at row ``i`` of a run and the constants, as the generated code
        names them. A variable with dimensions is an array over them."""
        row = df.iloc[i]
        env = {"v_" + k: v for k, v in constants.items()}
        if not self.comp.space:
            env.update({"v_" + c: float(row[c]) for c in df.columns})
            return env
        flat = row.to_numpy(dtype=float)
        position = {c: j for j, c in enumerate(df.columns)}
        for name in self.comp.record_names:
            dims = self.comp.nodes[name].dims
            columns = self.comp.space.columns(name)
            if not all(c in position for c in columns):
                continue
            block = flat[[position[c] for c in columns]]
            env["v_" + name] = block.reshape(self.comp.space.shape(dims)) if dims else block[0]
        return env


def _static_tree(model, tree):
    tr = _Static(set(model.compiled.lookups))
    return tr.visit(copy.deepcopy(tree)), tr.delayed


def _direct_names(tree) -> list[str]:
    names, _ = names_and_calls(tree)
    return [n for n in names if not reserved_kind(n)]


def _signs(up: np.ndarray, down: np.ndarray) -> list[int]:
    """The signs of the change of a value, one for a single value and the distinct ones
    of the elements of a value with dimensions."""
    diff = up - down
    scale = 1e-10 * (np.abs(up) + np.abs(down) + 1e-12)
    sign = np.where(~np.isfinite(diff) | (np.abs(diff) <= scale), 0, np.sign(diff)).astype(int)
    if sign.ndim == 0:
        return [int(sign)]
    return sorted({int(x) for x in sign.reshape(-1)})


def links(
    model: Model,
    params: Mapping | None = None,
    samples: int = 7,
    run_kwargs: dict | None = None,
) -> pd.DataFrame:
    """Every causal link ``source → target`` with its polarity.

    Columns: ``source, target, polarity, delayed, kind`` where kind is
    ``"flow"`` (flow → stock) or ``"info"`` (information link).
    """
    comp = model.compiled
    elements = model.elements
    df = cast(pd.DataFrame, model.run(params, **(run_kwargs or {})))
    if comp.space:
        values = model.constant_values(prepare_inputs(model, params, None, need_data=False)[0])
    else:
        values = model.params
        values.update(
            {k: v for k, v in (params or {}).items() if np.ndim(v) == 0 and not callable(v)}
        )
    n = len(df.index)
    picks = sorted(set(np.linspace(0, n - 1, num=min(samples, n)).astype(int)))
    ev = _Evaluator(model)
    dtv = df.attrs.get("dt", model.dt)
    ctx = F.RunContext(model.start, model.stop, dtv)
    rows = []
    for target, tree in comp.user_trees.items():
        parts = []
        delayed: set[str] = set()
        for part, dims in comp.user_parts(target):
            static, inside = _static_tree(model, part)
            parts.append(ev.compile(static, dims))
            delayed |= inside
        inputs = [
            x
            for x in dict.fromkeys(_direct_names(tree) + list(delayed))
            if x in elements and elements[x].kind != "lookup"
        ]
        kind = "rate" if elements[target].kind == "stock" else "info"
        for src in inputs:
            signs: list[int] = []
            for i in picks:
                env = dict(ev.ns_base)
                env.update(ev.values_at(df, i, values))
                t = float(df.index[i])
                env.update(
                    {
                        "t": t,
                        "_ctx": ctx,
                        "_DT": dtv,
                        "_T0": model.start,
                        "_T1": model.stop,
                        "_PI": np.pi,
                        "_INF": np.inf,
                        "_SAVEPER": dtv,
                    }
                )
                x0 = env.get("v_" + src)
                if x0 is None:
                    continue
                h = 1e-6 * max(float(np.max(np.abs(x0))), 1.0)
                for code in parts:
                    with np.errstate(all="ignore"):
                        env["v_" + src] = x0 + h
                        up = np.asarray(eval(code, env), dtype=float)  # noqa: S307 - generated from a checked AST
                        env["v_" + src] = x0 - h
                        down = np.asarray(eval(code, env), dtype=float)  # noqa: S307
                    env["v_" + src] = x0
                    signs.extend(_signs(up, down))
            nonzero = {s for s in signs if s != 0}
            if not nonzero:
                pol = "0"
            elif len(nonzero) == 2:
                pol = "±"
            else:
                pol = "+" if nonzero.pop() > 0 else "-"
            rows.append(
                {
                    "source": src,
                    "target": target,
                    "polarity": pol,
                    "delayed": src in delayed,
                    "kind": kind,
                }
            )
    for stock in model.stocks:
        for f in comp.inflows.get(stock, []):
            rows.append(
                {"source": f, "target": stock, "polarity": "+", "delayed": False, "kind": "flow"}
            )
        for f in comp.outflows.get(stock, []):
            rows.append(
                {"source": f, "target": stock, "polarity": "-", "delayed": False, "kind": "flow"}
            )
    return output(pd.DataFrame(rows, columns=["source", "target", "polarity", "delayed", "kind"]))


def loops(
    model: Model,
    params: Mapping | None = None,
    samples: int = 7,
    max_loops: int = 5000,
    run_kwargs: dict | None = None,
) -> pd.DataFrame:
    """Feedback loops: id (R1, B1 ...), polarity, length, variables and path."""
    table = links(model, params=params, samples=samples, run_kwargs=run_kwargs)
    return output(loops_from_links(table, model=model, max_loops=max_loops))


def _start_at_stock(cycle: list[str], stocks: set, order: dict) -> list[str]:
    """Rotate a cycle so that it starts at its first stock (in model order)."""
    in_loop = [v for v in cycle if v in stocks]
    if not in_loop:
        return cycle
    first = min(in_loop, key=lambda v: order.get(v, 0))
    i = cycle.index(first)
    return cycle[i:] + cycle[:i]


def loops_from_links(
    table: pd.DataFrame, model: Model | None = None, max_loops: int = 5000
) -> pd.DataFrame:
    """Find loops in a links table (also used for qualitative causal loop diagrams)."""
    allowed = None
    if model is not None:
        allowed = {n for n, e in model.elements.items() if e.kind in ("stock", "flow", "aux")}
    adjacency: dict[str, list[str]] = {}
    sign = {}
    delayed = {}
    r: Any  # a row with the columns of the table
    for r in table.itertuples(index=False):
        if allowed is not None and (r.source not in allowed or r.target not in allowed):
            continue
        adjacency.setdefault(r.source, [])
        adjacency.setdefault(r.target, [])
        if r.target not in adjacency[r.source]:
            adjacency[r.source].append(r.target)
        sign[(r.source, r.target)] = r.polarity
        delayed[(r.source, r.target)] = bool(r.delayed)
    cycles = simple_cycles(adjacency, max_cycles=max_loops)
    order = {name: i for i, name in enumerate(model.elements)} if model is not None else {}
    stocks = set(model.stocks) if model is not None else set()
    rows = []
    for cyc in cycles:
        cyc = _start_at_stock(cyc, stocks, order)
        pairs = list(zip(cyc, cyc[1:] + cyc[:1]))
        pol = loop_polarity([sign[p] for p in pairs])
        rows.append(
            {
                "polarity": pol,
                "length": len(cyc),
                "variables": cyc,
                "path": " → ".join(cyc + cyc[:1]),
                "delayed": any(delayed[p] for p in pairs),
                "stocks": sum(
                    1 for v in cyc if model is not None and model.elements[v].kind == "stock"
                ),
            }
        )
    rows.sort(key=lambda r: ({"+": 0, "-": 1, "?": 2}[r["polarity"]], r["length"], r["path"]))
    counters = {"+": 0, "-": 0, "?": 0}
    prefix = {"+": "R", "-": "B", "?": "U"}
    kinds = {"+": "reinforcing", "-": "balancing", "?": "undetermined"}
    for r in rows:
        counters[r["polarity"]] += 1
        r["loop"] = f"{prefix[r['polarity']]}{counters[r['polarity']]}"
        r["type"] = label(kinds[r["polarity"]])
    columns = ["loop", "type", "polarity", "length", "stocks", "delayed", "path", "variables"]
    return (
        pd.DataFrame(rows, columns=columns).set_index("loop")
        if rows
        else pd.DataFrame(columns=columns).set_index("loop")
    )
