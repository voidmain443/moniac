"""The PySD bridge: m.to_pysd() gives the model to PySD through XMILE.

The comparisons run only when PySD is installed (pip install "moniac[interop]").
"""

import builtins
import warnings

import numpy as np
import pytest

import moniac as mn
from moniac.core import functions as F
from moniac.io.pysd import PYSD_LACKS, lacking, xmile_for_pysd


def test_without_pysd_the_error_says_how_to_install_it(monkeypatch):
    real = builtins.__import__

    def no_pysd(name, *args, **kwargs):
        if name == "pysd" or name.startswith("pysd."):
            raise ImportError(name)
        return real(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", no_pysd)
    with pytest.raises(mn.MoniacError, match=r"moniac\[interop\]"):
        mn.load("bathtub").to_pysd()


def test_the_bridge_hands_pysd_a_file_and_cleans_up(monkeypatch):
    # a stand-in for PySD, so that the bridge is tested where PySD is not installed
    import gc
    import sys
    import types
    from pathlib import Path

    seen = {}

    class Loaded:
        pass

    def read_xmile(path, **kwargs):
        seen.update(path=Path(path), text=Path(path).read_text(encoding="utf-8"), kwargs=kwargs)
        if kwargs.get("fail"):
            raise RuntimeError("cannot translate")
        return Loaded()

    monkeypatch.setitem(sys.modules, "pysd", types.SimpleNamespace(read_xmile=read_xmile))
    m = mn.load("bathtub")
    loaded = m.to_pysd(initialize=False)
    assert isinstance(loaded, Loaded) and seen["kwargs"] == {"initialize": False}
    assert seen["text"] == xmile_for_pysd(m) and seen["path"].parent.is_dir()
    assert "<doc>" not in seen["text"] and "<name>model</name>" in seen["text"]  # no text of people
    del loaded
    gc.collect()
    assert not seen["path"].parent.exists()  # the folder goes with the model
    with pytest.raises(mn.ModelError, match="RuntimeError: cannot translate") as caught:
        m.to_pysd(fail=True)
    assert isinstance(caught.value.__cause__, RuntimeError)
    assert not seen["path"].parent.exists()
    with pytest.raises(mn.ModelError, match="TANH"):
        mn.load("market_reflexivity").to_pysd()


# Text as people write it: quotes of every kind, a backslash, line breaks, a tag
AWKWARD = [
    'a """quoted""" word',
    "it's '''quoted''' twice",
    'one "two" three',
    "first line\nsecond line",
    "ends with a backslash \\",
    "<b>bold</b> & more",
]


def awkward_model(text: str) -> mn.Model:
    m = mn.Model("probe", stop=2, dt=1, time_unit=text)
    stock = m.stock("level", 1.0, unit=text, doc=text)
    m.flow("change", stock * 0.1, target="level", unit=text, doc=text)
    m.meta["title"] = text
    m.meta["labels"] = {"level": {"en": text}}
    return m


@pytest.mark.parametrize("text", AWKWARD)
def test_pysd_gets_no_text_that_people_wrote(text):
    """PySD translates the document into a program: text of people stays out of it."""
    document = xmile_for_pysd(awkward_model(text))
    for word in ("quoted", "two", "second", "backslash", "bold"):
        assert word not in document
    assert "<doc>" not in document and "<units>" not in document
    assert "time_units" not in document and "<name>model</name>" in document
    assert '<stock name="level">' in document and "<eqn>level * 0.1</eqn>" in document
    assert "<doc>" in awkward_model(text).to_xmile()  # the file for people keeps it


def test_pysd_still_gets_the_units_that_are_units():
    m = mn.Model("units", stop=2, dt=1, time_unit="year")
    people = m.stock("people", 100.0, unit="명", doc="residents")
    m.flow("births", people * 0.02, target="people", unit="명/year")
    m.const("price", 3.0, unit="$ / (m^2 * year)")
    document = xmile_for_pysd(m)
    for unit in ("<units>명</units>", "<units>명/year</units>", "<units>$ / (m^2 * year)</units>"):
        assert unit in document
    assert 'time_units="year"' in document and "residents" not in document
    assert "residents" in m.to_xmile()


@pytest.mark.parametrize("text", AWKWARD)
def test_pysd_runs_a_model_whatever_its_descriptions_hold(text):
    pytest.importorskip("pysd")
    m = awkward_model(text)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        theirs = m.to_pysd().run()
        ours = m.run(method="euler")
    np.testing.assert_allclose(theirs["level"].to_numpy(dtype=float), ours["level"].to_numpy())


@pytest.mark.parametrize("name", ["bass_diffusion", "stock_management", "godley_lavoie_sim"])
def test_pysd_computes_what_moniac_computes(name):
    pytest.importorskip("pysd")
    m = mn.load(name)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        theirs = m.to_pysd().run()
        ours = m.run(method="euler")  # PySD integrates with Euler's method
    assert len(theirs) == len(ours)
    np.testing.assert_allclose(theirs.index.to_numpy(), ours.index.to_numpy(), rtol=1e-12)
    assert set(ours.columns) <= set(theirs.columns)
    for column in ours.columns:
        np.testing.assert_allclose(
            theirs[column].to_numpy(dtype=float), ours[column].to_numpy(), rtol=1e-6, err_msg=column
        )


def with_dimensions() -> mn.Model:
    """Parts for single elements, a table, every array function and two dimensions."""
    m = mn.Model("arrays", stop=5, dt=0.5)
    m.dim("region", ["north", "south"])
    m.dim("age", ["young", "adult", "old"])
    m.const("growth", [0.03, 0.01, -0.02], dims="age")
    m.const("weight", np.arange(1.0, 7.0).reshape(2, 3), dims=["region", "age"])
    m.stock("people", np.arange(10.0, 70.0, 10.0).reshape(2, 3), dims=["region", "age"])
    m.flow("change", "people * growth", target="people", dims=["region", "age"])
    m.aux("by_region", "SUM(people[region, age!])", dims="region")
    m.aux("total", "SUM(people[region!, age!])")
    m.aux("largest", "VMAX(people[region!, old]) - VMIN(people[north, age!])")
    m.aux("product", "PROD(growth[age!] + 1)")
    m.aux(
        "share",
        {"north": "by_region[north] / total", "south": "1 - by_region[north] / total"},
        dims="region",
    )
    m.aux("weighted", "people * weight / total", dims=["region", "age"])
    m.aux("one", "people[south, adult] + weight[north, young]")
    return m


@pytest.mark.parametrize("name", ["regional_migration", "arrays"])
def test_pysd_computes_what_moniac_computes_for_a_model_with_dimensions(name):
    pytest.importorskip("pysd")
    m = mn.load(name) if name != "arrays" else with_dimensions()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        theirs = m.to_pysd().run()
        ours = m.run(method="euler")  # PySD integrates with Euler's method
    assert len(theirs) == len(ours) and len(ours.columns) > 10
    np.testing.assert_allclose(theirs.index.to_numpy(), ours.index.to_numpy(), rtol=1e-12)
    assert set(ours.columns) <= set(theirs.columns)  # the same names for every element
    for column in ours.columns:
        np.testing.assert_allclose(
            theirs[column].to_numpy(dtype=float), ours[column].to_numpy(), rtol=1e-6, err_msg=column
        )


def test_names_of_dimensions_and_elements_that_pysd_would_not_escape_are_refused():
    # needs no PySD: the names are checked before PySD is called
    for dim, labels in (("region", ["north east", "south"]), ("age", ["0-14", "15+"])):
        m = mn.Model("t", stop=1)
        m.dim(dim, labels)
        m.const("x", 1, dims=dim)
        with pytest.raises(mn.ModelError, match=f"PySD.*'{labels[0]}'"):
            xmile_for_pysd(m)
        with pytest.raises(mn.MoniacError):
            m.to_pysd()
        assert f'<elem name="{labels[0]}"/>' in m.to_xmile()  # the file for people has them
    mn.set_lang("ko")
    with pytest.raises(mn.ModelError, match="PySD는 차원과 원소의 이름을"):
        xmile_for_pysd(m)


def test_functions_pysd_lacks_are_named_before_pysd_is_called():
    pytest.importorskip("pysd")
    with pytest.raises(mn.ModelError, match="TANH"):
        mn.load("market_reflexivity").to_pysd()


# ---- every built-in function, and every name with a meaning, at PySD -------------------

# One use of each built-in function: the equation of ``y``, after lines that it needs.
SAMPLES = {
    "IF_THEN_ELSE": "IF_THEN_ELSE(time > 2, 1, x)",
    "AND": "IF_THEN_ELSE(AND(time > 1, x > 0), 1, 2)",
    "OR": "IF_THEN_ELSE(OR(time > 3, x < 0), 1, 2)",
    "NOT": "IF_THEN_ELSE(NOT(time > 2), 1, 2)",
    "MIN": "MIN(x, time)",
    "MAX": "MAX(x, time)",
    "ABS": "ABS(x - time)",
    "EXP": "EXP(x / 2)",
    "LN": "LN(x + time)",
    "LOG": "LOG(x + time, 3)",
    "LOG10": "LOG10(x + time)",
    "SQRT": "SQRT(x + time)",
    "SIN": "SIN(time)",
    "COS": "COS(time)",
    "TAN": "TAN(time / 4)",
    "ARCSIN": "ARCSIN(time / 5)",
    "ARCCOS": "ARCCOS(time / 5)",
    "ARCTAN": "ARCTAN(time)",
    "TANH": "TANH(time)",
    "SIGN": "SIGN(time - 2)",
    "INTEGER": "INTEGER(time * 1.4 - 3)",
    "ROUND": "ROUND(time * 1.4)",
    "MODULO": "MODULO(time, 3)",
    "POWER": "POWER(x, time)",
    "QUANTUM": "QUANTUM(time, 2)",
    "XIDZ": "XIDZ(x, time - 2, 7)",
    "ZIDZ": "ZIDZ(x, time - 2)",
    "SUM": "SUM(v[r!])",
    "PROD": "PROD(v[r!])",
    "VMIN": "VMIN(v[r!])",
    "VMAX": "VMAX(v[r!])",
    "ELMCOUNT": "ELMCOUNT(r)",
    "VECTOR_SELECT": "VECTOR_SELECT(v[r!], v[r!], 0, 0)",
    "VECTOR_SORT_ORDER": "SUM(w[r!])\naux w[r] = VECTOR_SORT_ORDER(v, 1)",
    "VECTOR_RANK": "SUM(w[r!])\naux w[r] = VECTOR_RANK(v, 1)",
    "ALLOCATE_BY_PRIORITY": "SUM(w[r!])\naux w[r] = ALLOCATE_BY_PRIORITY(v, v, 1, 4)",
    "STEP": "STEP(3, 2)",
    "PULSE": "PULSE(1.25, 0.6)",
    "RAMP": "RAMP(2, 1)",
    "PULSE_TRAIN": "PULSE_TRAIN(1, 1, 2, 4)",
    "RANDOM_UNIFORM": "RANDOM_UNIFORM(0, 1, 3)",
    "RANDOM_NORMAL": "RANDOM_NORMAL(-INF, INF, 0, 1, 3)",
    "RANDOM_EXPONENTIAL": "RANDOM_EXPONENTIAL(-INF, INF, 0, 2, 3)",
    "RANDOM_POISSON": "RANDOM_POISSON(-INF, INF, 2, 0, 1, 3)",
    "RANDOM_GAMMA": "RANDOM_GAMMA(0, 10, 2, 0, 1, 3)",
    "RANDOM_BETA": "RANDOM_BETA(0, 1, 2, 3, 0, 1, 3)",
    "RANDOM_BINOMIAL": "RANDOM_BINOMIAL(0, 10, 0.5, 4, 0, 1, 3)",
    "RANDOM_WEIBULL": "RANDOM_WEIBULL(0, 10, 2, 0, 1, 3)",
    "RANDOM_TRIANGULAR": "RANDOM_TRIANGULAR(0, 10, 1, 2, 3, 3)",
    "LOOKUP_FORWARD": "LOOKUP_FORWARD(tab, time)",
    "LOOKUP_BACKWARD": "LOOKUP_BACKWARD(tab, time)",
    "LOOKUP_INVERT": "LOOKUP_INVERT(tab, time)",
    "LOOKUP_AREA": "LOOKUP_AREA(tab, 0, time)",
    "GET_DATA_AT_TIME": "GET_DATA_AT_TIME(series, time)\ndata series = 3",
    "SMOOTH": "SMOOTH(time, 2)",
    "SMOOTHI": "SMOOTHI(time, 2, 1)",
    "SMOOTH3": "SMOOTH3(time, 2)",
    "SMOOTH3I": "SMOOTH3I(time, 2, 1)",
    "SMOOTHN": "SMOOTHN(time, 2, 1, 2)",
    "DELAY1": "DELAY1(time, 2)",
    "DELAY1I": "DELAY1I(time, 2, 1)",
    "DELAY3": "DELAY3(time, 2)",
    "DELAY3I": "DELAY3I(time, 2, 1)",
    "DELAYN": "DELAYN(time, 2, 1, 2)",
    "DELAY_FIXED": "DELAY_FIXED(time, 2, 1)",
    "TREND": "TREND(time + 1, 2, 0)",
    "FORECAST": "FORECAST(time + 1, 2, 1)",
    "INITIAL": "INITIAL(x + time)",
    "NPV": "NPV(time, 0.1, 0, 1)",
    "PINK_NOISE": "PINK_NOISE(0, 1, 2, 3)",
    "SAMPLE_IF_TRUE": "SAMPLE_IF_TRUE(time > 2, time, 0)",
    "ACTIVE_INITIAL": "ACTIVE_INITIAL(time * 2, 7)",
    "DELAY_CONVEYOR": "DELAY_CONVEYOR(time, 2, 0)",
    "QUEUE_FIFO": "QUEUE_FIFO(time, 2)",
    "WITH_LOOKUP": "WITH_LOOKUP(time, ((0, 0), (5, 10)))",
    "INTEG": "s * 2",  # the stock of every sample
}
# The names that have a meaning without a definition, and the operators that are no call
NAMES = {
    "time": "time * 2",
    "dt": "x * dt",
    "TIME_STEP": "x * TIME_STEP",
    "initial_time": "initial_time + x",
    "final_time": "final_time - time",
    "saveper": "saveper * x",
    "PI": "PI * x",
    "INF": "MIN(x, INF)",
    "%": "time % 3",
    "//": "time // 2",
    "^": "x ^ 2",
    "a lookup": "tab(time)",
}
PREAMBLE = (
    "dim r: a, b, c\nconst x = 2\nconst v[r] = 3, 1, 2\n"
    "lookup tab = (0, 0), (2, 3), (5, 10)\nstock s = 1\nflow f: -> s = y\n"
)


def sample(equation: str) -> mn.Model:
    front = "---\ntime:\n  start: 1\n  stop: 5\n  dt: 0.25\n---\n"
    return mn.parse(f"{front}```sd\n{PREAMBLE}aux y = {equation}\n```\n")


def test_every_built_in_function_has_a_sample():
    public = {name for name in F.BUILTINS if not name.startswith("_")}
    assert set(SAMPLES) == public, "add a use of the new function to SAMPLES"
    for name, equation in SAMPLES.items():
        assert name == "INTEG" or f"{name}(" in equation


@pytest.mark.parametrize("name", [*SAMPLES, *NAMES])
def test_pysd_runs_a_function_with_moniacs_numbers_or_the_error_names_it(name):
    pysd = pytest.importorskip("pysd")
    m = sample({**SAMPLES, **NAMES}[name])
    ours = m.run(method="euler")
    try:
        names = lacking(m)
    except mn.ModelError as exc:  # XMILE itself has no place for it
        assert name in str(exc)
        with pytest.raises(mn.ModelError, match=name):
            m.to_pysd()
        return
    expected = {"%": "MODULO", "//": "FLOORDIV"}.get(name, name)
    if names:
        assert names == [expected]
        for lang, words in (("en", "cannot run"), ("ko", "실행하지 못합니다")):
            mn.set_lang(lang)
            with pytest.raises(mn.ModelError, match=rf"{expected}.*{words}|{words}.*{expected}"):
                m.to_pysd()
        return
    assert expected not in PYSD_LACKS and "moniac." not in xmile_for_pysd(m)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        theirs = m.to_pysd().run()
    assert isinstance(theirs, pysd.py_backend.model.pd.DataFrame)
    for column in ("y", "s"):
        np.testing.assert_allclose(
            theirs[column].to_numpy(dtype=float), ours[column].to_numpy(), rtol=1e-6, atol=1e-9
        )


@pytest.mark.parametrize("name", [*PYSD_LACKS, "%", "INF"])
def test_pysd_still_lacks_what_the_bridge_says_it_lacks(name, tmp_path):
    # the list is PySD's, not moniac's: when PySD learns one of these, this test fails,
    # and the name leaves PYSD_LACKS (io/pysd.py)
    pysd = pytest.importorskip("pysd")
    m = sample({**SAMPLES, **NAMES}[name])
    assert lacking(m) == [{"%": "MODULO"}.get(name, name)]
    path = tmp_path / "model.xmile"
    path.write_text(xmile_for_pysd(m), encoding="utf-8")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        with pytest.raises(Exception) as caught:  # noqa: B017, PT011 - PySD's own errors
            pysd.read_xmile(str(path)).run()
    assert not isinstance(caught.value, mn.MoniacError)


def test_pysd_gets_its_own_names_for_the_time_settings():
    text = xmile_for_pysd(sample("x * dt + initial_time + final_time + saveper + PI + PULSE(2, 1)"))
    assert "x * time_step + initial_time + final_time + saveper + 3.141592653589793" in text
    assert "TIME + time_step / 2" in text and "DT" not in text and "STARTTIME" not in text
    standard = sample("x * dt + initial_time + final_time + PI").to_xmile()
    assert "<eqn>x * DT + STARTTIME + STOPTIME + PI</eqn>" in standard


# ---- names, forms and numbers that PySD takes differently -------------------------------


def test_the_names_of_functions_that_the_bridge_knows_are_pysds():
    """A lookup with the name of a function gets another name in the document: the list of
    these names holds every one of the installed PySD."""
    pytest.importorskip("pysd")
    from pysd.builders.python.python_functions import functionspace
    from pysd.translators.xmile.xmile_structures import structures

    names = {n.lower() for n in (*functionspace, *structures) if not n.endswith("_ops")}
    from moniac.io.pysd import PYSD_FUNCTIONS

    assert names - PYSD_FUNCTIONS == set()


def compare(text: str) -> None:
    """The columns of ``text``, a model, from moniac's run and from PySD's."""
    pytest.importorskip("pysd")
    m = mn.parse(text)
    ours = m.run(method="euler")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        theirs = m.to_pysd().run()
    for column in ours.columns:
        np.testing.assert_allclose(
            theirs[column].to_numpy(dtype=float),
            ours[column].to_numpy(dtype=float),
            rtol=1e-6,
            atol=1e-9,
            err_msg=column,
        )


HEAD = (
    "@sim start=0 stop=4 dt=0.5\ndim r: r1, r2, r3\ndim k: k1, k2\nconst a = 1\nconst b = 2.5\n"
    "const c = 5\nconst v[r] = 1, 3, -2\nconst u[r] = 2, 0, 4\nconst m[r, k] = 1, 2, 3, 4, 5, 6\n"
    "const t[k] = 1, 2\nstock s = 1\nflow f: -> s = 0.5\n"
)


@pytest.mark.parametrize(
    "name", ["int", "INIT", "min", "Max", "ramp", "abs", "sum", "xidz", "smth1", "delay_n", "logic"]
)
def test_a_lookup_named_like_a_function_of_pysd_is_still_the_lookup(name):
    text = f"{HEAD}lookup {name} = (0, 0), (2, 7), (4, 1)\naux x = {name}(time) * 2\n"
    assert f"{name}_table(TIME)" in xmile_for_pysd(mn.parse(text))
    compare(text)


SCALARS = [
    "-(-a)",
    "a - -b",
    "MIN(a, b, c)",
    "MAX(a, time, b, c, s)",
    "(not a > b) * c",
    "c * (not a > b)",
    "(not a > b) + c",
    "-(not a > b)",
    "-((a < b) * b)",
    "(a < b) + (b < c)",
    "(a < b) - (b < c)",
    "IF_THEN_ELSE((not a > b) == (b > a), 1, 2)",
    "a < b < c",
    "AND(a < b, NOT(b < c)) + OR(a > b, time > 2)",
    "SMOOTHN(b, 3, 1, 2)",  # whole numbers at the start, decimals after it
    "SMOOTHI(b, 3, a)",
    "SMOOTH3I(b, 3, 1)",
    "DELAY1I(b, 3, 1)",
    "DELAYN(b, 3, a, 2)",
    "(VMIN(v[r!] * u[r!]) > v[r1]) * time",
    "IF_THEN_ELSE(a > 5, VMAX(v[r!]), time)",
    "SUM(v[r!] * u[r!]) / PROD(m[r!, k!])",
]
ARRAYS = [
    "VMAX(v[r!])",
    "VMIN(m[r!, k!]) + v[r]",
    "MAX(v[r] - 1, VMAX(v[r!] * a), u[r])",
    "(v[r] > 1) + (v[r] > 0)",
    "(v[r] > 1) - (u[r] > 1)",
    "(not (time != time)) * b",
    "SUM(m[r, k!] * t[k!])",
    "SUM(m[r, k!]) * v[r]",
    "PROD(m[r, k!])",
    "IF_THEN_ELSE(v[r] > a, VMAX(v[r!]), s)",
    "SMOOTHI(b, 2, 1)",
    "SMOOTH(v[r] * time, 2)",
    "DELAY3(u[r] + time, 2)",
    "m[r, k2] - m[r1, k1]",
]


def test_logic_extremes_and_starting_values_have_moniacs_numbers():
    text = HEAD + "".join(f"aux x{i} = {e}\n" for i, e in enumerate(SCALARS))
    text += "".join(f"aux y{i}[r] = {e}\n" for i, e in enumerate(ARRAYS))
    text += "stock q[r] = VMAX(v[r!])\nflow g[r]: -> q = 0.1 * v[r]\n"
    text += "stock p[r] = 1, 2, 3\nflow h[r]: p -> = 0.1 * p[r]\n"
    text += "const n[r] = 1, 2, 3\n"
    compare(text)


def test_small_random_models_have_moniacs_numbers():
    pytest.importorskip("pysd")
    import random

    rnd = random.Random(20261223)

    def logic(depth: int, leaf) -> str:
        a, b = number(depth - 1, leaf), number(depth - 1, leaf)
        one = f"{a} {rnd.choice(['<', '<=', '>', '>=', '==', '!='])} {b}"
        kind = rnd.randrange(4) if depth > 0 else 0
        if kind == 1:
            return f"not ({logic(depth - 1, leaf)})"
        return (
            one if kind != 2 else f"({one}) {rnd.choice(['and', 'or'])} ({logic(depth - 1, leaf)})"
        )

    def number(depth: int, leaf) -> str:
        if depth <= 0:
            return rnd.choice([*leaf, "a", "b", "s", "time", "2", "0.5"])
        a, b, c = (number(depth - 1, leaf) for _ in range(3))
        return rnd.choice(
            [
                f"({a} + {b})",
                f"({a} - {b})",
                f"({a} * {b})",
                f"{a} / (ABS({b}) + 1)",
                f"-(-({a}))",
                f"({logic(depth - 1, leaf)}) * {number(0, leaf)}",
                f"IF_THEN_ELSE({logic(depth - 1, leaf)}, {a}, {b})",
                f"MIN({a}, {b}, {c})",
                f"MAX({a}, {b})",
                f"ZIDZ({number(0, leaf)}, {number(0, leaf)})",
                "SUM(v[r!] * u[r!])",
                "VMAX(m[r!, k!] - t[k!])",
            ]
        )

    for _ in range(4):
        text = HEAD
        for i in range(12):
            text += f"aux x{i} = {number(3, ())}\naux y{i}[r] = {number(2, ('v[r]', 'u[r]'))}\n"
            text += f"aux z{i}[r, k] = {number(2, ('v[r]', 't[k]', 'm[r, k]'))}\n"
        compare(text)


@pytest.mark.parametrize("name", ["VMIN", "VMAX"])
def test_an_extreme_that_leaves_a_dimension_is_named(name):
    m = mn.parse(f"{HEAD}aux x[r] = {name}(m[r, k!]) * v[r]\n")
    assert lacking(m) == [name]
    m = mn.parse(f"{HEAD}aux x[r] = {name}(m[r!, k!]) * v[r]\n")
    assert lacking(m) == []


@pytest.mark.parametrize("name", ["time__step", "Initial__Time", "final_time_", "saveper_"])
def test_a_variable_named_like_a_setting_of_pysd_is_refused(name):
    m = mn.parse(f"{HEAD}aux x = time_step * 2\nconst {name} = 3\n")
    if name.endswith("_"):  # another name for PySD
        compare(f"{HEAD}aux x = time_step * 2\nconst {name} = 3\n")
        return
    with pytest.raises(mn.ModelError, match=f"'{name}'.*rename"):
        xmile_for_pysd(m)


@pytest.mark.parametrize("name", ["pi", "_dt", "time_", "starttime", "Inf", "stoptime"])
def test_a_variable_named_like_a_built_in_of_xmile_runs_in_pysd(name):
    equations = f"aux x = PI * {name} + initial_time + TIME_STEP + PULSE(1, 1) * time\n"
    compare(f"{HEAD}const {name} = 3\n{equations}")


def test_whatever_pysd_raises_is_a_short_error_of_moniac(monkeypatch):
    import sys
    import types

    def read_xmile(path, **kwargs):
        raise ValueError("first line " + "tree " * 5000 + "\n" + "more\n" * 500)

    monkeypatch.setitem(sys.modules, "pysd", types.SimpleNamespace(read_xmile=read_xmile))
    with pytest.raises(mn.ModelError, match="ValueError: first line") as caught:
        mn.load("bathtub").to_pysd()
    assert len(str(caught.value)) < 500 and isinstance(caught.value.__cause__, ValueError)


def test_an_equation_too_long_for_a_document_is_refused_before_pysd_gets_it():
    """A sum of 330 terms and more ended in RecursionError: the passes that prepare the
    document called themselves for each term before the terms were counted. So did the
    longest sum of a document, for a caller that was 250 frames deep."""
    import importlib.util

    def model(terms):
        return mn.parse("const a = 1\naux x = " + " + ".join(["a"] * terms) + "\n")

    def deep(frames, call):
        return call() if frames <= 0 else deep(frames - 1, call)

    with_pysd = importlib.util.find_spec("pysd") is not None  # an optional package
    for terms in (251, 330, 340, 500, 700):
        m = model(terms)
        for write in (lambda m=m: xmile_for_pysd(m), *([m.to_pysd] if with_pysd else [])):
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")  # of PySD's own imports
                with pytest.raises(mn.ModelError, match="'x'.*250 terms"):
                    write()
    m = model(250)  # the longest sum that a document holds
    assert deep(100, lambda: xmile_for_pysd(m)).count("<eqn>") == 2
    for write in (lambda: xmile_for_pysd(m), m.to_xmile):  # a deep caller hears the same
        with pytest.raises(mn.ModelError, match="the program that called moniac"):
            deep(500, write)
