"""Functions along a dimension: VECTOR_SELECT, VECTOR_SORT_ORDER, VECTOR_RANK and
ALLOCATE_BY_PRIORITY, each against NumPy or a hand calculation, at two time steps and in
an ensemble."""

import math
import warnings

import numpy as np
import pytest
from fn_helpers import DTS, close, covers, grid, model, run

import moniac as mn

VECTORS = """
dim r: a, b
dim k: x, y, z
const scale = 1
const base[r, k] = 3, 1, 2; -4, 5, 0.5
aux v[r, k] = base * scale + time * base
aux pick[r, k] = v > 1
"""
BASE = np.array([[3.0, 1, 2], [-4, 5, 0.5]])


def _v(t, scale=1.0):
    return BASE[None] * (scale + t[:, None, None])


def _family(df, name, shape):
    return df.sd.get(name).to_numpy().reshape(len(df), *shape)


def _select(v, action, missing, axis):
    on = v > 1
    n = on.sum(axis=axis)
    out = {
        0: np.where(on, v, 0).sum(axis=axis),
        1: np.where(on, v, 1).prod(axis=axis),
        2: np.where(on, v, np.inf).min(axis=axis),
        3: np.where(on, v, -np.inf).max(axis=axis),
        4: np.where(on, v, 0).sum(axis=axis) / np.maximum(n, 1),
    }[action]
    return np.where(n == 0, missing, out)


SELECT = VECTORS + "".join(
    f"aux all{a} = VECTOR_SELECT(pick[r!, k!], v[r!, k!], -9, {a})\n"
    f"aux row{a}[r] = VECTOR SELECT(pick[r, k!], v[r, k!], -9, {a}, 0)\n"
    for a in range(5)
)


@covers("VECTOR_SELECT")
@pytest.mark.spec("FN-DIM-5")
@pytest.mark.parametrize("dt", DTS)
def test_vector_select_against_numpy(dt):
    df = model(SELECT, stop=2, dt=dt).run()
    v = _v(grid(0, 2, dt))
    for action in range(5):
        close(df[f"all{action}"], _select(v, action, -9, (1, 2)))
        close(_family(df, f"row{action}", (2,)), _select(v, action, -9, 2))
    assert (df["row0[b]"].iloc[:1] == 5).all()  # only 5 is above 1 in the second row


@covers("VECTOR_SELECT")
@pytest.mark.spec("FN-DIM-5", "SEM-DIM-6")
def test_vector_select_in_an_ensemble_and_with_nothing_selected():
    text = SELECT + (
        "aux none[r] = VECTOR_SELECT(v[r, k!] > 1e9, v[r, k!], scale, 3)\n"
        "aux other[k] = VECTOR_SELECT(base[r!, k], scale * base[r!, k] / base[r!, k], 0, 0)\n"
    )
    m = model(text, stop=2, dt=0.5)
    scales = [-2.0, 1.0, 3.0]
    ens = m.run({"scale": scales})
    t = grid(0, 2, 0.5)
    for i, scale in enumerate(scales):
        v = _v(t, scale)
        one = m.run({"scale": scale})
        for action in range(5):
            close(ens[f"all{action}"][i], _select(v, action, -9, (1, 2)))
            for column in (f"row{action}[a]", f"row{action}[b]"):
                close(ens[column][i], one[column].to_numpy())
        close(ens["none[a]"][i], np.full(len(t), scale))  # the missing value, by run
        close(ens["other[x]"][i], np.full(len(t), 2 * scale))  # a selection that is no truth value


@covers("VECTOR_SELECT")
@pytest.mark.spec("FN-DIM-5")
@pytest.mark.parametrize(
    "equation,message",
    [
        ("VECTOR_SELECT(pick, v, 0, 0)", "does not say which dimension"),
        ("VECTOR_SELECT(pick[r!, k!], v, 0, 5)", "fourth argument"),
        ("VECTOR_SELECT(pick[r!, k!], v, 0, scale)", "fourth argument"),
        ("VECTOR_SELECT(pick[r!, k!], v, v[a, x], 0, 1, 2)", "argument"),
    ],
)
def test_vector_select_errors(equation, message):
    with pytest.raises(mn.MoniacError, match=message):
        run(VECTORS + f"aux out = {equation}", stop=1)
    with pytest.raises(mn.DimensionError, match="has the dimension 'k'"):
        run(VECTORS + "aux out[r] = VECTOR_SELECT(pick[k!], v[k!], v, 0)", stop=1)
    with pytest.raises(mn.DimensionError, match="this model has none"):
        run("aux x = 1\naux out = VECTOR_SELECT(x, x, 0, 0)", stop=1)


ORDER = VECTORS + (
    "aux up[r, k] = VECTOR_SORT_ORDER(v[r, k!], 1)\naux down[r, k] = VECTOR SORT ORDER(v[r, k!], -1)\n"
    "aux rank[r, k] = VECTOR_RANK(v[r, k!], 1)\naux rank_down[r, k] = VECTOR RANK(v[r, k!], 0)\n"
    "aux over_r[r, k] = VECTOR_RANK(v[r!, k], 1)\n"
)


@covers("VECTOR_SORT_ORDER", "VECTOR_RANK")
@pytest.mark.spec("FN-DIM-6")
@pytest.mark.parametrize("dt", DTS)
def test_sort_order_and_rank_against_numpy(dt):
    df = model(ORDER, stop=2, dt=dt).run()
    v = _v(grid(0, 2, dt))
    up = np.argsort(v, axis=2, kind="stable")
    down = np.argsort(-v, axis=2, kind="stable")
    close(_family(df, "up", (2, 3)), up)
    close(_family(df, "down", (2, 3)), down)
    close(_family(df, "rank", (2, 3)), np.argsort(up, axis=2) + 1)
    close(_family(df, "rank_down", (2, 3)), np.argsort(down, axis=2) + 1)
    close(_family(df, "over_r", (2, 3)), np.argsort(np.argsort(v, axis=1), axis=1) + 1)
    # by hand at the start: 3, 1, 2 has its smallest at position 1, then 2, then 0
    assert df.loc[0, ["up[a,x]", "up[a,y]", "up[a,z]"]].tolist() == [1, 2, 0]
    assert df.loc[0, ["rank[a,x]", "rank[a,y]", "rank[a,z]"]].tolist() == [3, 1, 2]


@covers("VECTOR_SORT_ORDER", "VECTOR_RANK")
@pytest.mark.spec("FN-DIM-6", "SEM-DIM-6")
def test_sort_order_and_rank_in_an_ensemble_with_ties_and_nan():
    text = (
        "dim k: x, y, z, w\nconst way = 1\nconst zero = 0\nconst base[k] = 2, 1, 2, 1\n"
        "aux tied[k] = VECTOR_SORT_ORDER(base, way)\naux tied_rank[k] = VECTOR_RANK(base, way)\n"
        "aux holes[k] = base / (base - 1) * zero + base\n"  # NaN where base is 1
        "aux nan_order[k] = VECTOR_SORT_ORDER(holes, way)\naux nan_way[k] = VECTOR_RANK(base, zero / zero)\n"
        "aux inf_order[k] = VECTOR_SORT_ORDER(base * INF * (base - 1.5), 1)\n"
    )
    m = model(text, stop=1)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", mn.SimulationWarning)
        ens = m.run({"way": [1.0, -1.0, 0.0]})

    def family(name, run_):
        return [ens[f"{name}[{e}]"][run_].iloc[0] for e in "xyzw"]

    # equal values keep the order of the elements, whichever way the sort goes
    assert family("tied", 0) == [1, 3, 0, 2] and family("tied", 1) == [0, 2, 1, 3]
    assert family("tied", 2) == family("tied", 1)  # a direction of 0 is descending
    assert family("tied_rank", 0) == [3, 1, 4, 2] and family("tied_rank", 1) == [1, 3, 2, 4]
    # NaN comes last, whichever way the sort goes
    assert family("nan_order", 0) == [0, 2, 1, 3] and family("nan_order", 1) == [0, 2, 1, 3]
    assert all(math.isnan(x) for x in family("nan_way", 0))
    assert family("inf_order", 0) == [1, 3, 0, 2]  # -INF, -INF, INF, INF


@covers("VECTOR_SORT_ORDER", "VECTOR_RANK", "ALLOCATE_BY_PRIORITY")
@pytest.mark.spec("FN-DIM-6")
@pytest.mark.parametrize(
    "equation,message",
    [
        ("VECTOR_SORT_ORDER(v, 1)", "which dimension it works along"),
        ("VECTOR_RANK(v[r!, k!], 1)", "which dimension it works along"),
        ("ALLOCATE_BY_PRIORITY(v, v, 1, 5)", "which dimension it works along"),
        ("SUM(VECTOR_RANK(v[r, k!], 1))", "does not say which dimension"),
    ],
)
def test_functions_along_a_dimension_need_one(equation, message):
    with pytest.raises(mn.DimensionError, match=message):
        run(VECTORS + f"aux out[r, k] = {equation}", stop=1)
    with pytest.raises(mn.DimensionError, match="this model has none"):
        run("aux x = 1\naux out = VECTOR_RANK(x, 1)", stop=1)


# ---- allocation -----------------------------------------------------------

ALLOCATE = """
dim r: a, b, c
const width = 3
const request[r] = 10, 6, 3
const priority[r] = 2, 4, 3
aux supply = 4 * time
aux got[r] = ALLOCATE_BY_PRIORITY(request, priority, width, supply)
aux vensim[r] = ALLOCATE BY PRIORITY(request[r!], priority[r!], ELMCOUNT(r), width, supply)
aux total = SUM(got[r!])
"""


def _allocate(request, priority, width, supply):
    """The allocation by bisection on the level, from the definition (FN-ALLOC-1)."""
    request, priority = np.asarray(request, float), np.asarray(priority, float)
    supply = min(max(supply, 0.0), request.sum())

    def asked(level):
        return request * np.clip((priority + width / 2 - level) / width, 0, 1)

    lo, hi = priority.min() - width, priority.max() + width
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if asked(mid).sum() > supply else (lo, mid)
    return asked((lo + hi) / 2)


@covers("ALLOCATE_BY_PRIORITY")
@pytest.mark.spec("FN-ALLOC-1")
@pytest.mark.parametrize("dt", DTS)
def test_allocation_against_the_definition(dt):
    df = model(ALLOCATE, stop=6, dt=dt).run()
    got = _family(df, "got", (3,))
    for row, supply in zip(got, 4 * grid(0, 6, dt)):
        close(row, _allocate([10, 6, 3], [2, 4, 3], 3, supply), atol=1e-9)
    close(_family(df, "vensim", (3,)), got)  # the size of Vensim's form changes nothing
    close(df["total"], np.minimum(4 * grid(0, 6, dt), 19))
    assert df.loc[5.0, ["got[a]", "got[b]", "got[c]"]].tolist() == [10, 6, 3]


@covers("ALLOCATE_BY_PRIORITY")
@pytest.mark.spec("FN-ALLOC-1")
def test_allocation_by_hand():
    # up to 2 everything goes to b, the highest priority; then c joins and takes a third
    # of what is added, as its request is half of b's
    df = model(ALLOCATE, stop=1, dt=0.125).run()
    close(df.loc[0.5, ["got[a]", "got[b]", "got[c]"]], [0, 2, 0])
    close(df.loc[0.75, ["got[a]", "got[b]", "got[c]"]], [0, 2 + 2 / 3, 1 / 3])


@covers("ALLOCATE_BY_PRIORITY")
@pytest.mark.spec("FN-ALLOC-1", "SEM-DIM-6")
def test_allocation_in_an_ensemble_and_along_one_of_two_dimensions():
    m = model(ALLOCATE, stop=6, dt=0.5)
    widths = [0.5, 3.0, 10.0]
    ens = m.run({"width": widths})
    for i, width in enumerate(widths):
        one = m.run({"width": width})
        for column in ("got[a]", "got[b]", "got[c]", "total"):
            close(ens[column][i], one[column].to_numpy())
        row = [ens[f"got[{e}]"][i].loc[2.0] for e in "abc"]
        close(row, _allocate([10, 6, 3], [2, 4, 3], width, 8), atol=1e-9)
    text = (
        "dim r: a, b, c\ndim g: east, west\nconst request[g, r] = 10, 6, 3; 1, 2, 3\n"
        "const priority[r] = 2, 4, 3\nconst supply[g] = 8, 4\n"
        "aux got[g, r] = ALLOCATE_BY_PRIORITY(request[g, r!], priority, 3, supply)\n"
    )
    got = _family(run(text, stop=1), "got", (2, 3))[0]
    close(got[0], _allocate([10, 6, 3], [2, 4, 3], 3, 8), atol=1e-9)
    close(got[1], _allocate([1, 2, 3], [2, 4, 3], 3, 4), atol=1e-9)


@covers("ALLOCATE_BY_PRIORITY")
@pytest.mark.spec("FN-ALLOC-2")
def test_allocation_at_its_edges():
    text = (
        "dim r: a, b, c\nconst zero = 0\nconst request[r] = 10, 6, 3\nconst priority[r] = 2, 4, 4\n"
        "aux strict[r] = ALLOCATE_BY_PRIORITY(request, priority, 0, 7.5)\n"  # width 0
        "aux none[r] = ALLOCATE_BY_PRIORITY(request, priority, 3, -5)\n"
        "aux plenty[r] = ALLOCATE_BY_PRIORITY(request, priority, 3, INF)\n"
        "aux same[r] = ALLOCATE_BY_PRIORITY(request, 0 * priority, 3, 9.5)\n"
        "aux narrow[r] = ALLOCATE_BY_PRIORITY(request, priority, -1, 5)\n"
        "aux wide[r] = ALLOCATE_BY_PRIORITY(request, priority, INF, 5)\n"
        "aux less[r] = ALLOCATE_BY_PRIORITY(request - 7, priority, 3, 5)\n"  # a request below 0
        "aux nan_supply[r] = ALLOCATE_BY_PRIORITY(request, priority, 3, zero / zero)\n"
        "aux nan_width[r] = ALLOCATE_BY_PRIORITY(request, priority, zero / zero, 5)\n"
        "aux inf_request[r] = ALLOCATE_BY_PRIORITY(request / zero, priority, 3, 5)\n"
        "aux nothing[r] = ALLOCATE_BY_PRIORITY(0 * request, priority, 3, 5)\n"
    )
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", mn.SimulationWarning)
        df = run(text, stop=1)

    def family(name):
        return [df[f"{name}[{e}]"].iloc[0] for e in "abc"]

    # strictly by priority: b and c, of one priority, share 7.5 as 6 : 3, and a gets nothing
    close(family("strict"), [0, 5, 2.5])
    assert family("none") == [0, 0, 0] and family("plenty") == [10, 6, 3]
    close(family("same"), [5, 3, 1.5])  # one priority: in proportion to the requests
    assert family("nothing") == [0, 0, 0]
    for name in ("narrow", "wide", "less", "nan_supply", "nan_width", "inf_request"):
        assert all(math.isnan(x) for x in family(name)), name


@covers("ALLOCATE_BY_PRIORITY")
@pytest.mark.spec("FN-ALLOC-2")
def test_the_width_and_the_supply_are_the_same_for_all_requesters():
    text = "dim r: a, b\nconst request[r] = 1, 2\naux got[r] = ALLOCATE_BY_PRIORITY(request, request, {}, {})"
    for width, supply in (("request", "1"), ("1", "request")):
        with pytest.raises(mn.DimensionError, match="dimension 'r' of the requesters"):
            run(text.format(width, supply), stop=1)


@covers("VECTOR_SELECT", "VECTOR_SORT_ORDER", "VECTOR_RANK", "ALLOCATE_BY_PRIORITY")
def test_python_functions_build_the_same_equations():
    m = mn.Model("m", stop=2, dt=0.5)
    r, k = m.dim("r", ["a", "b"]), m.dim("k", ["x", "y", "z"])
    base = m.const("base", BASE, dims=(r, k))
    v = m.aux("v", base * (1 + mn.time))
    m.aux("all4", mn.vector_select(v > 1, v, missing=-9, action="mean"))
    m.aux("row3", mn.vector_select(v > 1, v, "k", missing=-9, action="max"))
    m.aux("up", mn.vector_sort_order(v, k))
    m.aux("rank_down", mn.vector_rank(v, "k", ascending=False))
    m.aux("got", mn.allocate_by_priority(mn.abs(v), base, 3, 4 * mn.time, "k"))
    assert m["row3"].equation == "VECTOR_SELECT(v[k!] > 1, v[k!], -9, 3)"
    assert m["up"].equation == "VECTOR_SORT_ORDER(v[k!], 1)"
    assert m["up"].dims == ("r", "k") and m["row3"].dims == ("r",)
    df = m.run()
    values = _v(grid(0, 2, 0.5))
    close(df["all4"], _select(values, 4, -9, (1, 2)))
    close(_family(df, "row3", (2,)), _select(values, 3, -9, 2))
    close(_family(df, "up", (2, 3)), np.argsort(values, axis=2, kind="stable"))
    again = mn.parse(m.to_markdown())
    close(again.run().to_numpy(), df.to_numpy())
    one = m.const("one", [3, 1, 2], dims=k)
    assert str(mn.vector_rank(one)) == "VECTOR_RANK(one, 1)"  # its only dimension
    with pytest.raises(mn.DimensionError):
        mn.vector_rank(v)
    with pytest.raises(ValueError, match="no action 'median'"):
        mn.vector_select(v > 1, v, action="median")
