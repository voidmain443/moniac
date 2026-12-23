"""The numbers of a run: what the review of phase 2 found in the engine (A01, A02, A11 to
A19, A21, B11, B15 and its notes). The record is
``docs/blueprint/reviews/2026-12-23-phase-2-fixes-engine-numbers.md``."""

from __future__ import annotations

import itertools
import json
import math
import warnings

import numpy as np
import pandas as pd
import pytest

import moniac as mn

nan, inf = math.nan, math.inf


def last(text: str, **kw) -> dict[str, float]:
    """The last row of a run of the SD-Markdown ``text``."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", mn.SimulationWarning)
        return mn.parse(text).run(**kw).iloc[-1].to_dict()


def equal(got, expected) -> None:
    """Two tables or arrays hold the same numbers bit for bit, NaN where NaN is: a zero
    and a minus zero are two numbers, since 1 divided by them is."""
    got, expected = np.asarray(got, float), np.asarray(expected, float)
    np.testing.assert_array_equal(got, expected)
    signs = [np.where(np.isnan(x), False, np.signbit(x)) for x in (got, expected)]
    np.testing.assert_array_equal(*signs, "the sign of a zero")


# ---- A01: the order that a run gives -----------------------------------------------------

ORDER = (
    "const n = {n}\nconst k = 4\naux x = 1 + STEP(1, 1)\n"
    "aux y = SMOOTHN(x, k, 0, n) + n\naux z = DELAYN(x, k, 0, n)\n"
    "stock s = 1\nflow f: -> s = z - s / 3\n@sim stop=8 dt=0.5\n"
)


def written(n, text: str = ORDER, **kw) -> pd.DataFrame:
    """A run of the model written with the order ``n``."""
    return mn.parse(text.format(n=n)).run(**kw)


@pytest.mark.spec("FN-SMOOTH-2", "SEM-RUN-2")
@pytest.mark.parametrize("method", ["euler", "rk4", "rk45"])
def test_the_value_that_a_run_gives_an_order_is_the_order(method):
    m = mn.parse(ORDER.format(n=1))
    before, expected = m.run(method=method), written(3, method=method)
    assert before["z"].iloc[-1] != expected["z"].iloc[-1]
    equal(m.run(n=3, method=method), expected)
    equal(m.run({"n": 3}, method=method), expected)
    equal(m.with_params(n=3).run(method=method), expected)
    equal(m.run(n=1, method=method), before)
    equal(m.run(method=method), before)  # the model itself is unchanged
    assert m.params["n"] == 1


@pytest.mark.spec("FN-SMOOTH-2")
def test_setting_an_order_after_a_run_changes_the_next_run():
    """The compiled model was kept, with the order it had."""
    m = mn.parse(ORDER.format(n=1))
    m.run()
    m.set(n=3)
    equal(m.run(), written(3))
    m.set(n=1)
    equal(m.run(), written(1))


@pytest.mark.spec("FN-SMOOTH-2", "SEM-MOD-1", "SEM-MACRO-1")
def test_an_order_in_a_module_in_a_macro_and_with_dimensions():
    module = f"module a:\n{ORDER.split('@sim')[0]}end\n@sim stop=8 dt=0.5\n"
    equal(mn.parse(module.format(n=1)).run({"a.n": 3}), written(3, module))
    macro = (
        "macro LAG(v, o):\n  return DELAYN(v, 4, 0, o)\nend\nconst n = {n}\n"
        "aux y = LAG(TIME, n)\n@sim stop=8 dt=0.5\n"
    )
    equal(mn.parse(macro.format(n=1)).run(n=3), written(3, macro))
    dims = (
        "dim r: a, b\nconst n = {n}\nconst w[r] = 1, 2\naux y[r] = SMOOTHN(w * TIME, 2, 0, n)\n"
        "@sim stop=8 dt=0.5\n"
    )
    equal(mn.parse(dims.format(n=1)).run(n=3), written(3, dims))
    equal(mn.parse(dims.format(n=1)).run(n=[3, 2]).run(0), written(3, dims))


@pytest.mark.spec("FN-SMOOTH-2")
def test_an_order_with_dimensions_has_one_value():
    text = "dim r: a, b\nconst n[r] = {n}\naux y = SMOOTHN(TIME, 2, 0, n[a])\n"
    with pytest.raises(mn.MoniacError):  # one element of a constant is no name
        mn.parse(text.format(n=1)).run()
    text = "dim r: a, b\nconst n[r] = {n}\naux y[r] = SMOOTHN(TIME, 2, 0, n)\n@sim stop=5\n"
    m = mn.parse(text.format(n=1))
    equal(m.run(n=3), written(3, text))
    equal(m.run(n={"a": 3, "b": 3}), written(3, text))
    ensemble = m.run(n=np.array([[1.0, 1.0], [3.0, 3.0]]))
    equal(ensemble.run(0), written(1, text))
    equal(ensemble.run(1), written(3, text))
    with pytest.raises(mn.EquationError, match="'n' is the order of SMOOTHN.*not 1, 3"):
        m.run(n={"b": 3})


@pytest.mark.spec("FN-SMOOTH-2", "SEM-RUN-3")
@pytest.mark.parametrize("method", ["euler", "rk2", "rk4"])
def test_the_members_of_an_ensemble_have_their_own_orders(method):
    m = mn.parse(ORDER.format(n=2))
    ensemble = m.run(n=[1, 3, 3, 6], k=[4, 4, 2, 5], method=method)
    for i, (n, k) in enumerate(zip((1, 3, 3, 6), (4, 4, 2, 5))):
        equal(ensemble.run(i), written(n, method=method, k=k))
    equal(m.run(n=[3, 3], method=method).run(1), written(3, method=method))


@pytest.mark.spec("SEM-RUN-3", "SEM-INT-5")
def test_an_ensemble_of_orders_under_an_adaptive_method():
    ensemble = mn.parse(ORDER.format(n=2)).run(n=[1, 3], method="rk45")
    for i, n in enumerate((1, 3)):
        single = written(n, method="rk45")
        np.testing.assert_allclose(ensemble.run(i), single, rtol=1e-4, atol=1e-6)


@pytest.mark.spec("FN-RAND-4", "SEM-RUN-3")
def test_an_ensemble_of_orders_draws_as_one_ensemble():
    """A member draws the same numbers whatever the orders of the others are."""
    text = (
        "const n = 1\naux u = RANDOM_NORMAL(-9, 9, 0, 1)\naux y = SMOOTHN(u, 2, 0, n)\n@sim stop=6"
    )
    m = mn.parse(text)
    mixed, ones = m.run(n=[1, 3, 1], rng=5), m.run(replicates=3, rng=5)
    equal(mixed["u"], ones["u"])
    equal(mixed["y"].iloc[:, [0, 2]], ones["y"].iloc[:, [0, 2]])
    assert mixed["y"].iloc[-1, 1] != ones["y"].iloc[-1, 1]


@pytest.mark.spec("FN-SMOOTH-2")
def test_everything_that_runs_a_model_gives_the_order():
    m = mn.parse(ORDER.format(n=1))
    m1, m3 = written(1), written(3)
    equal(m.sweep(n=[1, 3]).run(1), m3)
    equal(m.simulator(params={"n": 3}).run_to_end()[["y", "z", "s"]], m3[["y", "z", "s"]])
    scenarios = mn.Experiment(m).add("third", n=3).run()
    equal(scenarios["third"], m3)
    # an analysis that searches between bounds that hold one order finds its numbers
    found = m.optimize("final:z", {"n": (3, 3), "k": (4, 4)}, maxiter=1, popsize=2)
    assert found.value == m3["z"].iloc[-1]
    fit = m.calibrate(m3[["z"]], {"k": (3, 5, 3.5)}, run_kwargs={"n": 3})
    assert fit.params["k"] == pytest.approx(4, abs=1e-3) or fit.cost < 1e-6
    explorer = m.explore()
    explorer.set(n=3)
    equal(explorer.result["z"], m3["z"])
    equal(m.run()["z"], m1["z"])


@pytest.mark.spec("FN-SMOOTH-2", "LANG-FM-3")
def test_a_thought_experiment_gives_the_order():
    front = (
        "---\nmoniac: 1\nexperiments:\n  - id: third\n    question: {en: q}\n    params: {n: 3}\n"
        "  - id: base\n    question: {en: q}\n    baseline: {n: 3}\n    params: {k: 5}\n---\n\n"
    )
    m = mn.parse(front + "```sd\n" + ORDER.format(n=1) + "```\n")
    equal(m.experiment("third")["third"], written(3))
    result = m.experiment("base")
    equal(result["baseline"], written(3))
    equal(result["base"], written(1, k=5))  # its own params, on the model


@pytest.mark.spec("FN-SMOOTH-2")
def test_an_equilibrium_has_the_stocks_of_the_order():
    text = "const n = {n}\naux y = DELAYN(6, 3, 0, n)\nstock s = 1\nflow f: -> s = y - s\n"
    got = mn.parse(text.format(n=1)).equilibrium(params={"n": 3})
    expected = mn.parse(text.format(n=3)).equilibrium()
    assert len(got.eigenvalues) == len(expected.eigenvalues) == 4


@pytest.mark.spec("FN-SMOOTH-2", "FN-STATE-2")
@pytest.mark.parametrize("function", ["SMOOTHN", "DELAYN"])
def test_an_order_that_a_run_may_not_give(function):
    from moniac.core.stateful import MAX_HIDDEN

    m = mn.parse(f"const n = 2\naux y = {function}(TIME, 2, 0, n)\n")
    named = f"'n' is the order of {function} in 'y'"
    for bad, shown in (
        (2.5, "2.5"),
        (0, "0"),
        (-1, "-1"),
        (inf, "inf"),
        (2.99999999, "2.99999999"),
    ):
        for run in (
            lambda bad=bad: m.run(n=bad),
            lambda bad=bad: m.run(n=[1, bad]),
            lambda bad=bad: m.simulator(params={"n": bad}),
        ):
            with pytest.raises(mn.EquationError, match=named) as caught:
                run()
            assert str(caught.value).endswith(f"not {shown}")
    for many in (MAX_HIDDEN + 1, 1e15, 1e300):
        with pytest.raises(mn.ModelError, match=f"{function}.*'n'.*{MAX_HIDDEN}"):
            m.run(n=many)
        with pytest.raises(mn.ModelError, match=f"{function}.*'n'.*{MAX_HIDDEN}"):
            m.run(n=[1, many])
    for series in (lambda t: 2, pd.Series([1.0, 2.0], index=[0, 5])):
        with pytest.raises(mn.ModelError, match=f"'n' is the order of {function}.*time"):
            m.run(n=series)
    assert len(m.run()) == 101  # the model still runs


@pytest.mark.spec("FN-SMOOTH-2")
def test_an_order_cannot_change_while_a_simulation_is_under_way():
    sim = mn.parse(ORDER.format(n=1)).simulator()
    for before in (0, 2):
        for _ in range(before):
            sim.step()
        with pytest.raises(mn.ModelError, match=r"'n'.*under way.*params="):
            sim.set(n=3)
    sim.set(n=1, k=5)  # the order it has already
    try:
        mn.set_lang("ko")
        with pytest.raises(mn.ModelError, match=r"'n'.*시뮬레이션 도중.*params="):
            sim.set({"n": 3})
    finally:
        mn.set_lang("en")


@pytest.mark.spec("FN-SMOOTH-2")
def test_the_slider_of_an_order_between_two_whole_numbers(capsys):
    """No traceback: the message stands above the last chart, and the page of the studio
    shows it and keeps the run it has."""
    pytest.importorskip("ipywidgets")
    explorer = mn.parse(ORDER.format(n=2)).explore(["n", "k"])
    explorer.widget  # noqa: B018
    before = explorer.result["z"].copy()
    explorer._sliders["n"].value = 2.5
    said = capsys.readouterr().out + str(explorer._out.outputs)
    assert "'n' is the order of SMOOTHN" in said and "2.5" in said
    equal(explorer.result["z"], before)
    explorer._sliders["n"].value = 3
    equal(explorer.result["z"], written(3)["z"])


def test_the_studio_answers_the_slider_of_an_order(tmp_path):
    from urllib.error import HTTPError
    from urllib.request import Request, urlopen

    from moniac.viz.studio import Studio

    st = Studio(mn.parse(ORDER.format(n=2)), lang="en", layout_file=tmp_path / "l.json")
    st.start(port=0, open_browser=False)
    try:

        def ask(n):
            head = {"Content-Type": "application/json", "X-Moniac-Token": st.token}
            body = json.dumps({"params": {"n": n}}).encode()
            with urlopen(Request(st.url + "api/run", data=body, headers=head), timeout=10) as r:
                return json.loads(r.read())

        with pytest.raises(HTTPError) as caught:
            ask(2.5)
        assert caught.value.code == 400
        assert "'n' is the order of SMOOTHN" in json.loads(caught.value.read())["error"]
        assert ask(3)["v"]["z"][-1] == pytest.approx(written(3)["z"].iloc[-1], rel=1e-5)
    finally:
        st.stop()


def test_the_forms_of_a_model_that_are_kept_are_few():
    m = mn.parse("const n = 1\naux y = SMOOTHN(TIME, 9, 0, n)\n@sim stop=1")
    for n in range(2, 30):
        m.run(n=n)
    m.run(n=1500)
    kept = m.compiled._forms
    assert len(kept) <= 8 and all(form.expanded.hidden <= 1000 for form in kept.values())


# ---- A02: NaN in MIN, MAX, RAMP and the other functions with two paths ------------------


def three_forms(call: str, values: dict[str, float]) -> list[float]:
    """The value of ``call`` in a single run, with a dimension and in an ensemble."""
    names = "".join(f"const {n} = 1\n" for n in values)
    single = mn.parse(f"{names}aux y = {call}\n@sim start=2 stop=3")
    dims = mn.parse(
        "dim r: p, q\n"
        + "".join(f"const {n}[r] = 1\n" for n in values)
        + f"aux y[r] = {call}\n@sim start=2 stop=3"
    )
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", mn.SimulationWarning)
        data = {n: [v, v] for n, v in values.items()}
        return [
            single.run(values)["y"].iloc[0],
            dims.run({n: np.array(v) for n, v in values.items()})["y[q]"].iloc[0],
            single.run(data)["y"].iloc[0, 1],
        ]


def _special(call: str, values: tuple[float, ...]) -> list[float]:
    """:func:`three_forms` with NaN made in the model: a run takes no NaN."""
    text = call
    given = {}
    for name, v in zip("abc", values):
        if math.isnan(v):
            text = text.replace(name, "(zero / zero)")
            given["zero"] = 0
        else:
            given[name] = v
    return three_forms(text, given or {"zero": 0})


@pytest.mark.spec("FN-MATH-6", "FN-MATH-1")
@pytest.mark.parametrize("name,pick", [("MIN", min), ("MAX", max)])
def test_the_smallest_and_the_largest_of_values_with_a_nan(name, pick):
    for values in itertools.product((nan, inf, -inf, 0.0, 2.5), repeat=2):
        expected = nan if any(map(math.isnan, values)) else pick(values)
        equal(_special(f"{name}(a, b)", values), [expected] * 3)
    for values in itertools.product((nan, -inf, 1.0), repeat=3):
        expected = nan if any(map(math.isnan, values)) else pick(values)
        equal(_special(f"{name}(a, b, c)", values), [expected] * 3)


@pytest.mark.spec("FN-MATH-6", "FN-DIM-1")
def test_a_guard_shows_a_nan_and_vmin_and_vmax_do_too():
    row = last(
        "dim r: p, q, w\nconst z = 0\naux x = z / z\naux v[r] = IF_THEN_ELSE(r_is, 1, x)\n"
        "const r_is[r] = 1, 0, 1\naux low = VMIN(v[r!])\naux high = VMAX(v[r!])\n"
        "aux guard = MAX(0, x)\naux turned = MAX(x, 0)\n@sim stop=1"
    )
    assert all(math.isnan(row[n]) for n in ("low", "high", "guard", "turned"))
    m = mn.Model("python", stop=1)
    z = m.const("z", 0)
    m.aux("low", mn.minimum(1, z / z))
    m.aux("high", mn.maximum(1, z / z, 2))
    with pytest.warns(mn.SimulationWarning):
        assert np.isnan(m.run().to_numpy()).all()


@pytest.mark.spec("FN-TIME-5")
@pytest.mark.parametrize(
    "values,expected",
    [((1, 1, nan), nan), ((nan, 1, 5), nan), ((1, nan, 5), 0), ((nan, 7, 9), 0), ((3, 1, 5), 3)],
)
def test_a_ramp_with_a_nan(values, expected):
    equal(_special("RAMP(a, b, c)", values), [expected] * 3)


@pytest.mark.spec("SEM-VAL-3")
@pytest.mark.parametrize("name", ["AND", "OR"])
def test_and_and_or_of_one_argument_are_1_or_0(name):
    """An ensemble gave the argument itself: 2.5 where the single run gave 1."""
    for value in (nan, inf, -1.0, 2.5):
        equal(_special(f"{name}(a)", (value,)), [1, 1, 1])
    equal(three_forms(f"{name}(a)", {"a": 0}), [0, 0, 0])


def test_the_two_paths_of_every_pure_and_time_function_agree():
    """Single values take a path of their own; a grid with NaN, the infinities and the
    zeros of both signs, whose sign counts."""
    from moniac.core import functions as F

    ctx = F.RunContext(0.0, 10.0, 0.25)
    special = (nan, inf, -inf, 0.0, -0.0, 1.0, -1.0, 2.5)
    with np.errstate(all="ignore"):
        for b in F.BUILTINS.values():
            if b.kind not in ("pure", "time"):
                continue
            head = () if b.kind == "pure" else (np.float64(2.5), ctx)
            for n in range(b.min_args, min(b.max_args or 3, 3) + 1):
                grid = np.array(list(itertools.product(special, repeat=n)))
                one = [float(F._as_float(b.fn(*head, *row))) for row in grid]
                many = F._as_float(b.fn(*head, *grid.T.copy()))
                try:
                    equal(np.broadcast_to(many, len(grid)), one)
                except AssertionError as exc:
                    raise AssertionError(f"{b.name} of {n} arguments: {exc}") from None


@pytest.mark.spec("FN-MATH-6")
@pytest.mark.parametrize("name,zero", [("MIN", -0.0), ("MAX", 0.0)])
def test_of_a_zero_and_a_minus_zero(name, zero):
    """What NumPy gives for the two depends on the processor, and Python gives the first."""
    from moniac.core import functions as F

    fn = F.BUILTINS[name].fn
    beyond = 3.0 if name == "MIN" else -3.0  # a value that is not the result
    for values in ((0.0, -0.0), (0.0, 0.0, -0.0), (0.0, beyond, -0.0), (beyond, -0.0, 0.0, 0.0)):
        for order in itertools.permutations(values):
            equal(fn(*map(np.float64, order)), zero)
            for length in (1, 2, 3, 8, 17):  # the parts that a processor computes at once
                equal(fn(*[np.full(length, x) for x in order]), [zero] * length)
            equal(fn(np.full(3, order[0]), *map(np.float64, order[1:])), [zero] * 3)
            column = np.array(order).reshape(-1, 1)
            equal(F.BUILTINS["V" + name].fn(np.tile(column, 9), (-2,)), [zero] * 9)
            equal(F.BUILTINS["V" + name].fn(np.array(order * 5), (-1,)), zero)
    for same in (0.0, -0.0):  # zeros of one sign keep it
        equal(fn(np.float64(same), np.float64(same)), same)
        equal(fn(np.full(9, same), np.full(9, same)), [same] * 9)
        equal(F.BUILTINS["V" + name].fn(np.full(9, same), (-1,)), same)
    python = {"MIN": mn.minimum, "MAX": mn.maximum}[name]
    equal(python(0.0, -0.0), zero)
    equal(python(-0.0, 0.0), zero)
    assert python(np.array([1, 0]), np.array([0, 2])).dtype.kind == "i"


@pytest.mark.spec("FN-MATH-6", "SEM-DIM-2", "SEM-RUN-3")
def test_a_zero_and_a_minus_zero_under_a_division_with_dimensions_and_written_out():
    """A model with a dimension gave 3.386 where the same model written out gave an
    infinity: seed 73 of the reviewer's random models."""
    lines = {
        "low": "1 / MIN(p{r}, q{r})", "low2": "1 / MIN(q{r}, p{r}, 1)",
        "high": "1 / MAX(q{r}, p{r})", "high2": "1 / MAX(p{r}, -1, q{r})",
        "test": "IF_THEN_ELSE(1 / MIN(p{r}, q{r}) > 0, 3, 4)",
    }  # fmt: skip
    signs = {"low": -inf, "low2": -inf, "high": inf, "high2": inf, "test": 4}
    out = "const p = 0\naux q = p * -1\n"
    out += "".join(f"aux {n} = {eq.format(r='')}\n" for n, eq in lines.items())
    reduced = "aux v[a] = p[a]\naux v[b] = q[b]\naux vlow = 1 / VMIN(v[r!])\naux vhigh = 1 / VMAX(v[r!])\n"
    dims = "dim r: a, b\nconst p[r] = 0\naux q[r] = p * -1\n" + reduced
    dims += "".join(f"aux {n}[r] = {eq.format(r='[r]')}\n" for n, eq in lines.items())
    single, row = last(out + "@sim stop=1"), last(dims + "@sim stop=1")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", mn.SimulationWarning)
        ensemble = mn.parse(out + "@sim stop=1").run(p=[0.0, 0.0])
    for name, expected in signs.items():
        assert single[name] == row[f"{name}[a]"] == row[f"{name}[b]"] == expected
        assert ensemble[name].iloc[-1].tolist() == [expected] * 2
    assert (row["vlow"], row["vhigh"]) == (-inf, inf)


@pytest.mark.spec("FN-MATH-6", "FN-RAND-5", "FN-DIM-5")
def test_the_bounds_of_a_draw_and_vector_select_take_the_same_zero():
    text = (
        "const z = 0\naux m = z * -1\naux low = 1 / RANDOM_NORMAL(z, 9, m, 0)\n"
        "aux high = 1 / RANDOM_NORMAL(-9, m, z, 0)\n"
        "aux low2 = 1 / RANDOM_EXPONENTIAL(z, 9, m, m)\naux high2 = 1 / RANDOM_EXPONENTIAL(-9, m, z, 0)\n"
        "@sim stop=1"
    )
    row = last(text)
    assert [row[n] for n in ("low", "high", "low2", "high2")] == [inf, -inf, inf, -inf]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", mn.SimulationWarning)
        ensemble = mn.parse(text).run(z=[0.0, 0.0])
    assert ensemble["low"].iloc[-1].tolist() == ensemble["low2"].iloc[-1].tolist() == [inf] * 2
    assert ensemble["high"].iloc[-1].tolist() == ensemble["high2"].iloc[-1].tolist() == [-inf] * 2
    row = last(
        "dim r: a, b\nconst z = 0\naux v[a] = z\naux v[b] = z * -1\n"
        "aux low = 1 / VECTOR_SELECT(1 + v[r!], v[r!], 5, 2)\n"
        "aux high = 1 / VECTOR_SELECT(1 + v[r!], v[r!], 5, 3)\n@sim stop=1"
    )
    assert (row["low"], row["high"]) == (-inf, inf)


@pytest.mark.spec("FN-FIXED-2", "SEM-RUN-3", "SEM-DIM-2")
def test_a_fixed_delay_of_whole_steps_gives_the_stored_value_in_every_form():
    """Between two steps the forms for arrays took 0 times the next value: NaN next to an
    infinity, and a zero for a minus zero."""
    eq = "DELAY_FIXED(IF_THEN_ELSE(TIME > 2, 1 / z, z * -1), 1 + z, 5)"
    sim = "@sim stop=5 dt=0.5"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", mn.SimulationWarning)
        single = mn.parse(f"const z = 0\naux y = {eq}\n{sim}").run()["y"]
        ensemble = mn.parse(f"const z = 0\naux y = {eq}\n{sim}").run(z=[0.0, 0.0])["y"]
        dims = mn.parse(f"dim r: a, b\nconst z[r] = 0\naux y[r] = {eq}\n{sim}").run()
    equal(single, [5.0] * 2 + [-0.0] * 5 + [inf] * 4)
    equal(ensemble, np.column_stack([single, single]))
    equal(dims[["y[a]", "y[b]"]], np.column_stack([single, single]))


@pytest.mark.spec("FN-MATH-6")
def test_clip_of_plain_numbers_takes_the_zero_of_minimum_and_maximum():
    equal([mn.clip(-0.0, 0.0), mn.clip(0.0, -0.0), mn.clip(0.0, None, -0.0)], [0.0, 0.0, -0.0])
    equal(mn.clip(np.full(9, -0.0), 0.0, 1.0), [0.0] * 9)
    assert mn.clip([1, -2, 3], 0, 2).tolist() == [1, 0, 2]
    assert isinstance(mn.clip(2.5, 0, 1), float)


# ---- A11: the equations of a macro have the dimensions of its call ----------------------

HEAD = "@sim start=0 stop=3 dt=1\ndim r: a, b\ndim s: p, q\nconst u[r] = 1, 2\n"
NOISY = {
    "aux": "macro NOISY(v):\n  aux e = PINK_NOISE(0, 1, 2)\n  return v + e\nend\n",
    "stock": (
        "macro NOISY(v):\n  stock l = v\n  flow c: -> l = PINK_NOISE(0, 1, 2) - l\n  return l\nend\n"
    ),
    "nested": (
        "macro IN(v):\n  aux e = PINK_NOISE(0, 1, 2)\n  return v + e\nend\n"
        "macro NOISY(v):\n  aux w = IN(v)\n  return w\nend\n"
    ),
}


@pytest.mark.spec("SEM-MACRO-1", "SEM-MACRO-2")
@pytest.mark.parametrize("kind", sorted(NOISY))
@pytest.mark.parametrize("module", [False, True])
def test_noise_in_a_macro_called_with_fewer_dimensions(kind, module):
    where = "m." if module else ""

    def run(line):
        body = f"module m:\n  {line}\nend\n" if module else line + "\n"
        return last(HEAD + NOISY[kind] + body, rng=3)

    if not module:
        row = run("aux v[r, s] = NOISY(u)")
        assert row["v[a,p]"] == row["v[a,q]"] != row["v[b,p]"] == row["v[b,q]"]
    row = run("aux v[s] = NOISY(1)")
    assert row[f"{where}v[p]"] == row[f"{where}v[q]"] and math.isfinite(row[f"{where}v[p]"])
    # one copy of a call without dimensions: what the call gives in a variable without any
    assert row[f"{where}v[p]"] == run("aux v = NOISY(1)")[f"{where}v"]


@pytest.mark.spec("SEM-MACRO-1", "FN-DIM-3")
@pytest.mark.parametrize(
    "call",
    [
        "SMOOTH(v * TIME, 2)", "SMOOTH3(TIME, 2)", "DELAYN(v * TIME, 2, 0, 2)", "DELAY1(TIME, 2)",
        "TREND(v + TIME, 2, 0)", "FORECAST(v + TIME, 2, 1)", "INITIAL(v + 1)", "NPV(v, 0.1, 0, 1)",
        "DELAY_FIXED(v * TIME, 1, 0)", "SAMPLE_IF_TRUE(TIME < 2, v * TIME, 0)",
        "DELAY_CONVEYOR(v * TIME, 1, 0)", "QUEUE_FIFO(v, 1)", "ACTIVE_INITIAL(v, 1)",
        "PINK_NOISE(v, 0, 2)", "RANDOM_NORMAL(-9, 9, v, 0)",
    ],
)  # fmt: skip
def test_every_function_of_the_context_in_an_element_of_a_macro(call):
    macro = f"macro M(v):\n  aux e = {call}\n  stock l = 0\n  flow c: -> l = {call}\n  return e + l\nend\n"
    row = last(HEAD + macro + "aux x[r, s] = M(u)\naux w[s] = M(2)\n")
    for label, value in (("a", 1), ("b", 2)):
        alone = last(f"@sim start=0 stop=3 dt=1\n{macro}aux x = M({value})\n")["x"]
        assert row[f"x[{label},p]"] == row[f"x[{label},q]"] == alone
    assert row["w[p]"] == row["w[q]"] == alone


# ---- A12, B15: random functions in one part ---------------------------------------------

_RANDOM = [
    "RANDOM_UNIFORM(2, 3)", "RANDOM_NORMAL(0, 9, 4, 1)", "RANDOM_EXPONENTIAL(0, 9, 0, 1)",
    "RANDOM_POISSON(0, 99, 4, 0, 1)", "RANDOM_GAMMA(0, 99, 2, 0, 1)", "RANDOM_BETA(0, 1, 2, 2, 0, 1)",
    "RANDOM_BINOMIAL(0, 99, 0.5, 9, 0, 1)", "RANDOM_WEIBULL(0, 99, 2, 0, 1)",
    "RANDOM_TRIANGULAR(0, 9, 1, 2, 3)", "PINK_NOISE(0, 1, 2)",
]  # fmt: skip


@pytest.mark.spec("FN-DIM-4", "LANG-DIM-5")
@pytest.mark.parametrize("call", _RANDOM)
def test_a_random_function_in_one_part(call):
    head = "@sim stop=3\ndim r: a, b\ndim s: p, q\n"
    row = last(head + f"aux x[a] = {call}\naux x[b] = 2\n", rng=4)
    assert math.isfinite(row["x[a]"]) and row["x[b]"] == 2
    assert row["x[a]"] == last(f"@sim stop=3\naux x = {call}\n", rng=4)["x"]
    row = last(head + f"aux x[a, s] = {call} + 5\naux x[b, s] = 2\n", rng=4)
    assert row["x[b,p]"] == row["x[b,q]"] == 2  # one number for each element of the part
    if "BINOMIAL" not in call and "POISSON" not in call:
        assert row["x[a,p]"] != row["x[a,q]"]
    row = last(head + f"stock l[r] = 0\nflow f[a]: -> l = {call} + 5\nflow f[b]: -> l = 1\n", rng=4)
    assert row["l[b]"] == 3 and row["l[a]"] != 0


@pytest.mark.spec("FN-DIM-4")
def test_a_random_function_in_a_part_of_an_ir_document_and_of_a_python_model():
    text = "@sim stop=3\ndim r: a, b\naux x[a] = RANDOM_UNIFORM(0, 1)\naux x[b] = 2\n"
    expected = mn.parse(text).run()
    document = mn.parse(text).to_ir().to_json()
    assert '"cases"' in document
    equal(mn.from_ir(mn.ir.Model.from_json(document)).run(), expected)
    m = mn.Model("python", stop=3)
    m.dim("r", ["a", "b"])
    m.aux("x", {"a": mn.random_uniform(0, 1), "b": 2}, dims="r")
    equal(m.run(), expected)
    # what the check is for is still an error, with the dimension that does not fit
    with pytest.raises(mn.DimensionError, match="'x'"):
        mn.parse(
            "dim r: a, b\nconst u[r] = 1, 2\naux x[a] = u[r] + RANDOM_UNIFORM(0, 1)\naux x[b] = 2"
        ).run()


VENSIM = "INITIAL TIME = 0 ~~|\nFINAL TIME = 4 ~~|\nTIME STEP = 1 ~~|\nSAVEPER = TIME STEP ~~|\n"


@pytest.mark.spec("FN-DIM-4")
@pytest.mark.parametrize("call", ["RANDOM UNIFORM(2, 3, 1)", "RANDOM NORMAL(2, 3, 2.5, 0.2, 1)"])
@pytest.mark.parametrize("form", ["elements", "except"])
def test_a_random_function_for_one_element_of_a_vensim_range(call, form):
    parts = {
        "elements": f"x[r1] = {call} + 5 ~~|\nx[r2] = 0 ~~|\nx[r3] = 1 ~~|\n",
        "except": f"x[r] :EXCEPT: [r2] = {call} + 5 ~~|\nx[r2] = 0 ~~|\n",
    }[form]
    df = mn.read_vensim("{UTF-8}\nr: r1, r2, r3 ~~|\n" + parts + VENSIM).run()
    assert df["x[r1]"].between(7, 8).all() and df["x[r1]"].nunique() == 5
    assert (df["x[r2]"] == 0).all()
    if form == "except":
        assert df["x[r3]"].between(7, 8).all() and (df["x[r3]"] != df["x[r1]"]).all()
    else:
        assert (df["x[r3]"] == 1).all()


# ---- A13: one element of a constant in a module -----------------------------------------


@pytest.mark.spec("SEM-MOD-1", "SEM-DIM-5")
def test_the_key_of_one_element_of_a_constant_in_a_module():
    text = (
        "dim r: a, b\nmodule m:\n  const c[r] = {c}\n  stock s[r] = c\n"
        "  flow f[r]: -> s = c * 0.1\n  module i:\n    const d[r] = 3, 4\n    aux y[r] = d\n  end\n"
        "end\n@sim stop=4\n"
    )
    m = mn.parse(text.format(c="1, 2"))
    expected = mn.parse(text.format(c="7, 2")).run()
    assert "m.c[a]" in m.params
    equal(m.run({"m.c[a]": 7}), expected)
    equal(m.run({" m.c [ a ] ": 7}), expected)
    equal(m.with_params({"m.c[a]": 7}).run(), expected)
    ensemble = m.run({"m.c[a]": [1, 7]})
    equal(ensemble.run(1), expected)
    assert m.run({"m.i.d[b]": 9})["m.i.y[b]"].iloc[-1] == 9
    changed = m.copy()
    changed.set({"m.c[a]": 7})
    equal(changed.run(), expected)
    equal(m.run(), mn.parse(text.format(c="1, 2")).run())
    for key in ("m.c[zz]", "m.c[a,b]", "m.nope[a]", ".c[a]", "m..c[a]"):
        with pytest.raises(mn.MoniacError):
            m.run({key: 1})


@pytest.mark.spec("SEM-DIM-5", "SEM-MOD-1")
@pytest.mark.parametrize("module", [False, True])
def test_a_simulator_takes_the_key_of_an_element(module):
    body = "const c[r] = 1, 2\nstock s[r] = 0\nflow f[r]: -> s = c\n"
    where = "m." if module else ""
    text = "dim r: a, b\n" + (f"module m:\n{body}end\n" if module else body) + "@sim stop=4\n"
    m = mn.parse(text)
    sim = m.simulator(params={f"{where}c[b]": 5})
    sim.step(2)
    sim.set({f"{where}c[a]": 10})
    sim.run_to_end()
    row = sim.history.iloc[-1]
    assert row[f"{where}s[a]"] == 2 + 20 and row[f"{where}s[b]"] == 20
    with pytest.raises(mn.MoniacError):
        sim.set({f"{where}c[zz]": 1})
    with pytest.raises(mn.MoniacError):
        sim.set({f"{where}c[a]": [1, 2]})
    with pytest.raises(mn.SimulationError, match="not a constant"):
        sim.set({f"{where}s": 1})


# ---- A15, A16: DELAY_FIXED --------------------------------------------------------------


def fixed(tau: str, method: str = "euler") -> list[list[float]]:
    """``DELAY_FIXED(TIME, tau, -1)`` in a single run, with a dimension, in an ensemble."""
    head = f"@sim stop=1 dt=0.25 method={method}\nconst z = 0\nconst o = 1\n"
    single = mn.parse(head + f"aux t = {tau}\naux y = DELAY_FIXED(TIME, t, -1)\n")
    dims = mn.parse(
        head + f"dim r: a, b\naux t[r] = {tau}\naux y[r] = DELAY_FIXED(TIME, t[r], -1)\n"
    )
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", mn.SimulationWarning)
        return [
            single.run()["y"].tolist(),
            dims.run()["y[b]"].tolist(),
            single.run(o=[1, 1])["y"].iloc[:, 1].tolist(),
        ]


@pytest.mark.spec("FN-FIXED-2")
@pytest.mark.parametrize("method", ["euler", "rk4"])
def test_a_fixed_delay_with_a_time_that_is_no_finite_number(method):
    previous = [-1, 0, 0.25, 0.5, 0.75]
    equal(fixed("z / z", method), [[-1, nan, nan, nan, nan]] * 3)
    equal(fixed("-o / z", method), [previous] * 3)
    equal(fixed("o / z", method), [[-1] * 5] * 3)
    equal(fixed("IF_THEN_ELSE(TIME < 0.75, 0.25, z / z)"), [[-1, 0, 0.25, nan, nan]] * 3)
    equal(fixed("IF_THEN_ELSE(TIME < 0.75, 0.25, -o / z)"), [previous] * 3)


@pytest.mark.spec("FN-FIXED-2")
@pytest.mark.parametrize("tau", ["0.1", "0.2", "0.25", "0", "-3"])
def test_a_fixed_delay_under_one_step_is_a_delay_of_one_step(tau):
    equal(fixed(tau), [[-1, 0, 0.25, 0.5, 0.75]] * 3)


# ---- A17, B11: the numbers written in a call --------------------------------------------


@pytest.mark.spec("SEM-VAL-1", "FN-MATH-4")
@pytest.mark.parametrize(
    "call,expected",
    [
        ("MODULO(1, 0)", nan),
        ("MODULO(10, 0)", nan),
        ("1 % 0", nan),
        ("ABS(-9223372036854775808)", 9.223372036854776e18),
        ("MODULO(9007199254740993, 2)", 0),
        ("9007199254740993 % 2", 0),
        ("MODULO(1000000000000000000000000000001, 7)", float(10**30 + 1) % 7),
        ("SQRT(1000000000000000000000000000000)", 1e15),
        ("LN(1000000000000000000000000000000)", math.log(1e30)),
        ("LOG(1000000000000000000000000000000, 10)", math.log(1e30) / math.log(10)),
        ("SIN(1000000000000000000000000000000)", math.sin(1e30)),
        ("TANH(1000000000000000000000000000000)", 1),
        ("ARCTAN(1000000000000000000000000000000)", math.pi / 2),
        ("ROUND(1000000000000000000000000000000)", 1e30),
        ("EXP(1000000000000000000000000000000)", inf),
        ("EXP(-1000000000000000000000000000000)", 0),
        ("ABS(-1" + "0" * 400 + ")", inf),
        ("MIN(3, 1" + "0" * 400 + ")", 3),
        ("SIGN(-0)", 0),
    ],
)
def test_a_whole_number_in_a_call_is_a_double(call, expected):
    for text in (f"aux y = {call}\n", f"dim r: a, b\naux y[r] = {call}\n"):
        value = next(iter(last(text + "@sim stop=1").values()))
        assert value == pytest.approx(expected, rel=1e-15, nan_ok=True)


@pytest.mark.spec("SEM-VAL-1", "FN-DIM-5")
def test_the_whole_numbers_of_the_compiler_stay_whole():
    row = last(
        "dim r: a, b, c\nconst x[r] = 3, 1, 2\naux y = SMOOTHN(1, 2, 0, 3)\n"
        "aux v = VECTOR_SELECT(x[r!], x[r!], 0, 3)\naux w = x[b]\naux o[r] = VECTOR_RANK(x, 1)\n"
        "aux n = ELMCOUNT(r)\n@sim stop=1"
    )
    assert (row["v"], row["w"], row["n"]) == (3, 1, 3)


@pytest.mark.spec("SEM-VAL-1", "FN-MATH-4")
def test_a_remainder_by_zero_stays_nan_through_the_files():
    text = "@sim stop=1\nconst a = 10\nconst z = 0\naux lit = MODULO(10, 0)\naux con = MODULO(a, z)\naux op = 10 % 0\n"
    m = mn.parse(text)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", mn.SimulationWarning)
        assert np.isnan(m.run()[["lit", "con", "op"]].to_numpy()).all()
        again = mn.read_xmile(text=m.to_xmile())
        assert np.isnan(again.run()[["lit", "con", "op"]].to_numpy()).all()
        vensim = mn.read_vensim(text="{UTF-8}\nx = MODULO(10, 0) ~~|\n" + VENSIM)
        assert vensim.run()["x"].isna().all()
        xmile = mn.read_xmile(
            text='<xmile version="1.0" xmlns="http://docs.oasis-open.org/xmile/ns/XMILE/v1.0">'
            "<sim_specs><start>0</start><stop>4</stop><dt>1</dt></sim_specs><model><variables>"
            '<aux name="x"><eqn>10 MOD 0</eqn></aux></variables></model></xmile>'
        )
        assert xmile.run()["x"].isna().all()


# ---- A18: random functions outside their domain -----------------------------------------

_OUTSIDE = [
    ("RANDOM_UNIFORM({p}, 2)", 0, (3, inf, -inf)),
    ("RANDOM_UNIFORM(0, {p})", 2, (-1, inf, -inf)),
    ("RANDOM_UNIFORM(-1e308, {p})", 0, (1.7e308,)),
    ("RANDOM_NORMAL(-9, 9, 1, {p})", 2, (-1, -inf, -1e-300)),
]


@pytest.mark.spec("FN-RAND-8")
@pytest.mark.parametrize("call,good,bad", _OUTSIDE)
def test_draws_outside_the_domain_are_nan_for_their_run_and_element_alone(call, good, bad):
    single = mn.parse(f"const p = {good}\naux y = {call.format(p='p')}\n@sim stop=3")
    dims = mn.parse(
        f"dim r: a, b, c\nconst p[r] = {good}\naux y[r] = {call.format(p='p')}\n@sim stop=3"
    )
    plain, plain_dims = single.run(p=[good] * 3, rng=8)["y"], dims.run(rng=8)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", mn.SimulationWarning)
        for value in bad:
            assert single.run(p=value)["y"].isna().all()
            got = single.run(p=[good, value, good], rng=8)["y"]
            assert got.iloc[:, 1].isna().all()
            equal(got.iloc[:, [0, 2]], plain.iloc[:, [0, 2]])
            got = dims.run({"p[b]": value}, rng=8)
            assert got["y[b]"].isna().all()
            equal(got[["y[a]", "y[c]"]], plain_dims[["y[a]", "y[c]"]])
        nans = last(f"const z = 0\naux y = {call.format(p='(z / z)')}\n@sim stop=1")
        assert math.isnan(nans["y"])


@pytest.mark.spec("FN-RAND-8")
def test_draws_at_the_edge_of_the_domain():
    row = last(
        "aux u = RANDOM_UNIFORM(1, 1)\naux n = RANDOM_NORMAL(0, 9, 4, 0)\n"
        "aux m = RANDOM_NORMAL(0, 9, 4, -0.0)\naux c = RANDOM_NORMAL(0, 3, 4, 0)\n@sim stop=1"
    )
    assert row == {"u": 1, "n": 4, "m": 4, "c": 3}


# ---- A19: what the adaptive methods refuse ----------------------------------------------


@pytest.mark.spec("SEM-INT-5")
@pytest.mark.parametrize("method", ["rk45", "rk23", "dop853", "radau", "bdf", "lsoda"])
def test_a_name_is_no_reason_to_refuse_an_adaptive_method(method):
    text = (
        "const x_DT = 1\nconst a_F_RANDOM = 2\nconst b_F__PINK_WHITE = 3\nconst _DTx = 1\n"
        "lookup RANDOM_LIKE = (0, 0), (9, 9)\nstock s_F_RANDOM = 1\n"
        "flow f: -> s_F_RANDOM = x_DT + a_F_RANDOM + b_F__PINK_WHITE + _DTx + RANDOM_LIKE(1)\n@sim stop=2"
    )
    assert mn.parse(text).run(method=method)["s_F_RANDOM"].iloc[-1] == pytest.approx(17)


@pytest.mark.spec("SEM-INT-5")
@pytest.mark.parametrize(
    "call,named",
    [
        ("dt", "TIME_STEP"), ("TIME_STEP * 2", "TIME_STEP"), ("RANDOM_UNIFORM(0, 1)", "random"),
        ("random_normal(0, 1, 0, 1)", "random"), ("PINK_NOISE(0, 1, 2)", "random"),
    ],
)  # fmt: skip
@pytest.mark.parametrize(
    "text",
    [
        "aux y = {call}\n",
        "stock s = {call}\n",
        "stock s = 1\nflow f: -> s = 1 + {call}\n",
        "module m:\n  aux y = {call}\nend\n",
        "macro M(v):\n  aux e = {call}\n  return v + e\nend\naux y = M(1)\n",
        "dim r: a, b\naux y[a] = {call}\naux y[b] = 1\n",
        "aux y = SMOOTH(1 + {call}, 2)\n",
    ],
)
def test_what_an_adaptive_method_refuses_wherever_it_stands(text, call, named):
    if text.startswith("stock s = {call}") and named == "random":
        pytest.skip("an initial value takes no random function (FN-CALL-3)")
    with pytest.raises(mn.SimulationError, match=f"rk45.*{named}"):
        mn.parse(text.format(call=call)).run(method="rk45")


# ---- A21: exactly, and within the tolerance ---------------------------------------------


@pytest.mark.spec("SEM-DIM-2", "SEM-MOD-1", "SEM-MACRO-1", "SEM-INT-5")
def test_adaptive_methods_agree_with_the_model_written_out_within_the_tolerance():
    base = "stock s = 1\nflow f: s -> = s * 0.3\n@sim stop=10 dt=0.5\n"
    dims = mn.parse("dim r: a, b, c\naux y[r] = SMOOTH(s, 2)\n" + base)
    out = mn.parse("".join(f"aux y_{e} = SMOOTH(s, 2)\n" for e in "abc") + base)
    pairs = [("s", "s"), *((f"y[{e}]", f"y_{e}") for e in "abc")]
    for method in ("euler", "rk2", "rk4"):
        a, b = dims.run(method=method), out.run(method=method)
        for x, y in pairs:
            equal(a[x], b[y])
    a, b = dims.run(method="rk45"), out.run(method="rk45")
    for x, y in pairs:
        np.testing.assert_allclose(a[x], b[y], rtol=1e-5, atol=1e-8)


# ---- the notes of the review ------------------------------------------------------------


@pytest.mark.spec("SEM-RUN-3")
def test_a_sum_in_an_ensemble_agrees_to_its_last_digits():
    text = "dim r: a, b, c\ndim q: x, y, z\nconst k = 1\naux v[r, q] = k * 0.1 + RAMP(0.3, 0)\naux t = SUM(v[r!, q!])\n@sim stop=9"
    m = mn.parse(text)
    ensemble = m.run(k=[1, 2.7])
    np.testing.assert_allclose(ensemble.run(1)["t"], m.run(k=2.7)["t"], rtol=1e-14)


@pytest.mark.spec("FN-CONVEYOR-2")
def test_the_length_of_a_belt_with_an_infinite_time():
    text = "const z = 0\nconst o = {o}\naux t = o / z\naux y = DELAY_CONVEYOR(TIME, t, -1)\n@sim stop=3"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", mn.SimulationWarning)
        assert mn.parse(text.format(o=-1)).run()["y"].tolist() == [-1, 0, 1, 2]  # one step
        with pytest.raises(mn.SimulationError, match="DELAY_CONVEYOR"):
            mn.parse(text.format(o=1)).run()


@pytest.mark.spec("FN-CONVEYOR-3")
def test_a_belt_without_capacity_that_starts_below_zero():
    def out(init, capacity):
        text = f"aux y = DELAY_CONVEYOR(3, 2, {init}, {capacity})\n@sim stop=6"
        return mn.parse(text).run()["y"].tolist()

    assert out(1, 0) == [1, 1, 0, 0, 0, 0, 0]
    # the belt holds -2 at the start: room = (0 - -2) / 1 + -1 = 1, then 2 / 1 + ... as written
    belt, waiting, line, expected = -2.0, 0.0, [-1.0, -1.0], []
    for _ in range(7):
        leaving = line.pop(0)
        room = max(0 - belt + leaving, 0)
        taken = min(3 + waiting, room)
        belt, waiting = belt + taken - leaving, waiting + 3 - taken
        line.append(taken)
        expected.append(leaving)
    assert out(-1, 0) == expected and max(expected) > 0


@pytest.mark.spec("LANG-MACRO-1", "SEM-MACRO-2")
def test_a_constant_of_a_macro_uses_numbers_and_constants():
    macro = "macro M(v):\n  const c = 2\n  const d = {d}\n  return v * d\nend\naux y = M(3)\n@sim stop=1"
    assert last(macro.format(d="c * 5"))["y"] == 30
    for bad in ("v", "TIME", "c + v"):
        with pytest.raises(mn.MoniacError, match="may only use numbers and other constants"):
            mn.parse(macro.format(d=bad)).run()


@pytest.mark.spec("FN-CALL-1", "FN-NOISE-1")
@pytest.mark.parametrize("name", ["_PINK_WHITE", "_pink_white", "_Pink_White"])
def test_the_function_inside_pink_noise_is_none_of_a_model(name):
    call = f"{name}(0, 1, 2)"
    with pytest.raises(mn.UndefinedNameError, match=name):
        mn.parse(f"aux y = {call}").run()
    m = mn.Model("python")
    m.aux("y", call)
    with pytest.raises(mn.UndefinedNameError, match=name):
        m.run()
    good = mn.parse("aux y = PINK_NOISE(0, 1, 2)\n@sim stop=2")
    document = good.to_ir().to_json()
    equal(mn.from_ir(mn.ir.Model.from_json(document)).run(), good.run())
    with pytest.raises(mn.MoniacError, match=name):
        mn.from_ir(mn.ir.Model.from_json(document.replace("PINK_NOISE", name))).run()
