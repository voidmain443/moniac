"""Causal links and feedback loops of a model.

Link polarity is measured numerically: each equation is evaluated at several
points of a baseline run with one input nudged up and down. Stateful
functions (``SMOOTH``, ``DELAY3`` ...) are replaced by their input for this
purpose and the link is marked as *delayed*. A random function is replaced by the
centre of its distribution, so that a draw does not decide the sign of a link.
"""

from __future__ import annotations

import ast
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, cast

import numpy as np
import pandas as pd

from ..core import functions as F
from ..core.dims import not_too_deep
from ..core.expr import call_name, names_and_calls, reserved_kind
from ..core.frames import output
from ..core.model import prepare_inputs
from ..errors import EquationError
from ..i18n import label
from ..ir.nodes import code_name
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
    "DELAY_CONVEYOR": 0,
    "GET_DATA_AT_TIME": 0,  # the data variable, at another time
}


def _call(name: str, *args: ast.expr) -> ast.Call:
    return ast.Call(func=ast.Name(id=name, ctx=ast.Load()), args=list(args), keywords=[])


def _centre(up: str, args: list[ast.expr]) -> ast.expr | None:
    """The centre of a random function's distribution as an expression of its arguments."""
    if up == "RANDOM_UNIFORM":  # (lo, hi[, seed]): halfway between the limits
        return ast.BinOp(
            left=ast.BinOp(left=args[0], op=ast.Add(), right=args[1]),
            op=ast.Div(),
            right=ast.Constant(2),
        )
    if up == "RANDOM_NORMAL":  # (lo, hi, mean, sd[, seed]): the mean, held inside the limits
        return _call("MIN", _call("MAX", args[2], args[0]), args[1])
    # the other distributions: (lo, hi, parameters..., shift, stretch[, seed]), and the
    # centre is shift + stretch * the centre of the distribution, held inside the limits
    if up == "RANDOM_TRIANGULAR":  # (lo, hi, start, peak, end[, seed])
        centre = _op(_op(_op(args[2], "+", args[3]), "+", args[4]), "/", 3)
        return _call("MIN", _call("MAX", centre, args[0]), args[1])
    if up not in _DISTRIBUTION_CENTRES:
        return None
    of, count = _DISTRIBUTION_CENTRES[up]
    shift, stretch = args[2 + count], args[3 + count]
    centre = _op(shift, "+", _op(stretch, "*", of(*args[2 : 2 + count])))
    return _call("MIN", _call("MAX", centre, args[0]), args[1])


_OPS = {"+": ast.Add, "*": ast.Mult, "/": ast.Div}


def _op(left: ast.expr | float, op: str, right: ast.expr | float) -> ast.expr:
    a, b = (x if isinstance(x, ast.AST) else ast.Constant(x) for x in (left, right))
    return ast.BinOp(left=a, op=_OPS[op](), right=b)


#: The centre of the distribution before shift and stretch, as a function of its
#: parameters, and the number of parameters: the mean, or for Weibull the median.
_DISTRIBUTION_CENTRES: dict = {
    "RANDOM_EXPONENTIAL": (lambda: ast.Constant(1.0), 0),
    "RANDOM_POISSON": (lambda mean: mean, 1),
    "RANDOM_GAMMA": (lambda order: order, 1),
    "RANDOM_BETA": (lambda a, b: _op(a, "/", _op(a, "+", b)), 2),
    "RANDOM_BINOMIAL": (lambda p, n: _op(p, "*", n), 2),
    "RANDOM_WEIBULL": (
        lambda shape: _call("POWER", _call("LN", ast.Constant(2.0)), _op(1.0, "/", shape)),
        1,
    ),
}


class _Static(ast.NodeTransformer):
    """Replace stateful calls by their input, remembering which names were inside them.

    The result is another tree, and the one that is visited stays as it is. The tree that comes out holds only what one equation can compute at one moment: a
    random function gives way to the centre of its distribution, and a table written
    inside ``WITH_LOOKUP`` to the hidden lookup that the compiler made of it.
    """

    def __init__(self, lookups: Mapping[str, F.LookupTable], macros: Mapping[str, Any] = {}):
        self.lookups = lookups
        self.macros = macros
        self.delayed: set[str] = set()

    def _hidden_lookup(self, table: ast.expr) -> str | None:
        """The name of the compiler's lookup with the points of ``table``."""
        try:
            points = tuple(sorted((float(x), float(y)) for x, y in ast.literal_eval(table)))
        except (TypeError, ValueError, SyntaxError):
            return None
        for name, made in self.lookups.items():
            if name.startswith("__wl") and made.points == points and not made.extrapolate:
                return name
        return None

    def visit_Call(self, node):
        fname = call_name(node)
        if fname not in self.lookups:
            up = F.canonical(fname)
            if up is None and fname in self.macros:
                # a macro has stocks of its own: its arguments act through them, as
                # the input of SMOOTH does
                for arg in node.args:
                    names, _ = names_and_calls(arg)
                    self.delayed.update(names)
                return self.visit(node.args[0]) if node.args else ast.Constant(0)
            if up in _PASS_THROUGH:
                for arg in node.args:
                    names, _ = names_and_calls(arg)
                    self.delayed.update(names)
                return self.visit(node.args[_PASS_THROUGH[up]])
            if up == "ACTIVE_INITIAL":  # at a step it is its first argument
                return self.visit(node.args[0])
            if up == "QUEUE_FIFO":  # what passes: the input, or the rate when more waits
                return _call("MIN", self.visit(node.args[1]), self.visit(node.args[0]))
            if up == "WITH_LOOKUP":
                hidden = self._hidden_lookup(node.args[1])
                if hidden is None:
                    return node
                return _call(hidden, self.visit(node.args[0]))
            if up is not None and F.BUILTINS[up].kind == "random":
                centre = _centre(up, [self.visit(arg) for arg in node.args])
                if centre is not None:
                    return centre
        return self.generic_visit(node)

    def visit_BinOp(self, node: ast.BinOp) -> ast.expr:
        # a sum is as many levels deep as it has terms: a loop goes down its left sides,
        # so that the loops of a model are found wherever the model runs
        spine: list[ast.BinOp] = []
        left: ast.expr = node
        while isinstance(left, ast.BinOp):
            spine.append(left)
            left = left.left
        out = self.visit(left)
        for level in reversed(spine):
            out = ast.BinOp(left=out, op=level.op, right=self.visit(level.right))
        return out

    def generic_visit(self, node: ast.AST) -> ast.AST:
        fields = {}
        for name, value in ast.iter_fields(node):
            if isinstance(value, list):
                value = [self.visit(v) if isinstance(v, ast.AST) else v for v in value]
            elif isinstance(value, ast.AST):
                value = self.visit(value)
            fields[name] = value
        return type(node)(**fields)


class _Evaluator:
    def __init__(self, model):
        self.model = model
        self.comp = model.compiled
        self.ns_base = self.comp.namespace()
        for name, table in self.comp.lookups.items():
            self.ns_base["_lk_" + code_name(name)] = table
        # the series of the data variables, which GET_DATA_AT_TIME reads at other times
        for name, series in prepare_inputs(model, None, None, need_data=False)[1].items():
            self.ns_base["_dy_" + code_name(name)] = series

    def compile(self, tree, dims=()):
        return self.comp.compile_expr(tree, "<moniac link>", dims)

    def values_at(self, df, i: int, constants: Mapping) -> dict:
        """The variables at row ``i`` of a run and the constants, as the generated code
        names them. A variable with dimensions is an array over them."""
        row = df.iloc[i]
        # doubles, as in a run (SEM-VAL-1): a value with dimensions is an array of them
        env = {
            "v_" + code_name(k): np.float64(v) if np.ndim(v) == 0 else np.asarray(v, dtype=float)
            for k, v in constants.items()
        }
        if not self.comp.space:
            env.update({"v_" + code_name(c): np.float64(row[c]) for c in df.columns})
            return env
        flat = row.to_numpy(dtype=float)
        position = {c: j for j, c in enumerate(df.columns)}
        for name in self.comp.record_names:
            dims = self.comp.nodes[name].dims
            columns = self.comp.space.columns(name)
            if not all(c in position for c in columns):
                continue
            block = flat[[position[c] for c in columns]]
            env["v_" + code_name(name)] = (
                block.reshape(self.comp.space.shape(dims)) if dims else block[0]
            )
        return env


def _names_read(code) -> set[str]:
    """The names that compiled code reads, those of the code inside it too."""
    names = set(code.co_names)
    for const in code.co_consts:
        if hasattr(const, "co_names"):
            names |= _names_read(const)
    return names


def _distinct(states: list[dict], parts: list) -> list[dict]:
    """The states in which the code of ``parts`` reads different values. At two moments
    with the same values it gives the same signs, so one of them is enough."""
    names = sorted(set().union(*(_names_read(code) for code in parts)))
    out = {}
    for env in states:
        values = [env[n] for n in names if isinstance(env.get(n), (np.floating, np.ndarray))]
        out.setdefault(tuple(v.tobytes() for v in values), env)
    return list(out.values())


def _static_tree(model, tree):
    tr = _Static(model.compiled.lookups, model.macro_records)
    with not_too_deep(EquationError, "model_deep"):
        return tr.visit(tree), tr.delayed


def _direct_names(tree) -> list[str]:
    names, _ = names_and_calls(tree)
    return [n for n in names if not reserved_kind(n)]


def _signs(up: np.ndarray, down: np.ndarray) -> list[int]:
    """The signs of the change of a value, one for a single value and the distinct ones
    of the elements of a value with dimensions."""
    with np.errstate(all="ignore"):  # an infinity on both sides has no sign of change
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
    # what the equations read at each of the moments, once for all links
    states = []
    for i in picks:
        # doubles, as in a run: an equation that divides by zero at this
        # point gives an infinity and no error (SEM-VAL-1)
        reserved = {
            "t": df.index[i],
            "_DT": dtv,
            "_T0": model.start,
            "_T1": model.stop,
            "_PI": np.pi,
            "_INF": np.inf,
            "_SAVEPER": dtv,
        }
        states.append(
            {
                **ev.ns_base,
                **ev.values_at(df, i, values),
                **{k: np.float64(v) for k, v in reserved.items()},
                "_ctx": ctx,
            }
        )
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
        moments = _distinct(states, parts) if inputs else []
        for src in inputs:
            signs: list[int] = []
            for env in moments:
                x0 = env.get("v_" + code_name(src))
                if x0 is None:
                    continue
                h = 1e-6 * max(float(np.max(np.abs(x0))), 1.0)
                for code in parts:
                    with np.errstate(all="ignore"):
                        env["v_" + code_name(src)] = x0 + h
                        up = np.asarray(eval(code, env), dtype=float)  # noqa: S307 - generated from a checked AST
                        env["v_" + code_name(src)] = x0 - h
                        down = np.asarray(eval(code, env), dtype=float)  # noqa: S307
                    env["v_" + code_name(src)] = x0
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
