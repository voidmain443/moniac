"""Named dimensions (subscripts): the Python API, SD-Markdown, the engine, the results and
the analyses, against models whose elements are written out one by one."""

from __future__ import annotations

import json
import re

import numpy as np
import pandas as pd
import pytest

import moniac as mn
from moniac import ir

REGIONS = ("seoul", "busan")
AGES = ("0-14", "15-64", "65+")

POPULATION = """
@sim start=0 stop=20 dt=0.25 time_unit=year
dim region: seoul, busan

stock population[region] = 100, 50 [person]
flow births[region]: -> population = population * birth_rate * crowding [person/year]
flow deaths[region]: population -> = population / lifetime [person/year]
const birth_rate[region] = 0.05, 0.04 [1/year]
const lifetime = 50 [year]
const capacity[region] = 400, 300 [person]
aux crowding[region] = effect(population / capacity) [1]
lookup effect = (0, 1), (0.5, 0.8), (1, 0), (2, -0.5)
aux perceived[region] = SMOOTH(population, 3) [person]
aux pipeline[region] = DELAY3(births, 2) + DELAY_FIXED(deaths, 1, 0) [person/year]
aux pulse[region] = population * STEP(0.1, 5) + RAMP(1, 2, 8) [person]
aux total = SUM(population[region!]) [person]
aux share[region] = population / total [1]
"""

# the same model with every element written out as a variable of its own
POPULATION_COPIES = """
@sim start=0 stop=20 dt=0.25 time_unit=year
stock population_seoul = 100
stock population_busan = 50
flow births_seoul: -> population_seoul = population_seoul * birth_rate_seoul * crowding_seoul
flow births_busan: -> population_busan = population_busan * birth_rate_busan * crowding_busan
flow deaths_seoul: population_seoul -> = population_seoul / lifetime
flow deaths_busan: population_busan -> = population_busan / lifetime
const birth_rate_seoul = 0.05
const birth_rate_busan = 0.04
const lifetime = 50
const capacity_seoul = 400
const capacity_busan = 300
aux crowding_seoul = effect(population_seoul / capacity_seoul)
aux crowding_busan = effect(population_busan / capacity_busan)
lookup effect = (0, 1), (0.5, 0.8), (1, 0), (2, -0.5)
aux perceived_seoul = SMOOTH(population_seoul, 3)
aux perceived_busan = SMOOTH(population_busan, 3)
aux pipeline_seoul = DELAY3(births_seoul, 2) + DELAY_FIXED(deaths_seoul, 1, 0)
aux pipeline_busan = DELAY3(births_busan, 2) + DELAY_FIXED(deaths_busan, 1, 0)
aux pulse_seoul = population_seoul * STEP(0.1, 5) + RAMP(1, 2, 8)
aux pulse_busan = population_busan * STEP(0.1, 5) + RAMP(1, 2, 8)
aux total = population_seoul + population_busan
aux share_seoul = population_seoul / total
aux share_busan = population_busan / total
"""

COHORTS = """
@sim start=0 stop=10 dt=0.5
dim region: seoul, busan
dim age: "0-14", "15-64", "65+"
stock population[region, age] = 10, 60, 30; 5, 30, 15
flow deaths[region, age]: population -> = population * mortality
const mortality[age] = 0.001, 0.002, 0.05
aux total = SUM(population[region!, age!])
"""


def flat(name: str) -> str:
    """The name of a written-out copy: ``population[seoul]`` is ``population_seoul``."""
    return name.replace("[", "_").replace("]", "").replace(",", "_")


# --------------------------------------------------------------------------
# the engine: a model with dimensions against its written-out copies
# --------------------------------------------------------------------------


@pytest.mark.spec("SEM-DIM-1", "SEM-DIM-2", "LANG-DIM-3", "FN-DIM-3")
@pytest.mark.parametrize("method", ["euler", "rk2", "rk4", "rk45"])
def test_two_regions_equal_two_scalar_copies_exactly(method):
    text, copied = POPULATION, POPULATION_COPIES
    if method == "rk45":  # an adaptive method steps over no discontinuity
        text, copied = (
            "\n".join(x for x in t.splitlines() if "DELAY_FIXED" not in x and "STEP" not in x)
            for t in (text, copied)
        )
    df = mn.parse(text).run(method=method)
    copies = mn.parse(copied).run(method=method)
    assert len(df.columns) == len(copies.columns) == (13 if method == "rk45" else 17)
    assert list(df.index) == list(copies.index)
    for column in df.columns:
        assert np.array_equal(df[column].to_numpy(), copies[flat(column)].to_numpy()), column


@pytest.mark.spec("SEM-DIM-1")
def test_values_are_matched_by_the_names_of_their_dimensions():
    m = mn.Model("m", stop=1)
    a = m.dim("a", ["a1", "a2"])
    b = m.dim("b", ["b1", "b2", "b3"])
    x = m.const("x", np.array([[1.0, 2, 3], [4, 5, 6]]), dims=[a, b])
    y = m.const("y", np.array([[10.0, 20], [30, 40], [50, 60]]), dims=[b, a])
    z = m.const("z", {"b1": 100.0, "b2": 200.0, "b3": 300.0}, dims=b)
    both = m.aux("both", x + y + z)
    turned = m.aux("turned", y - x, dims=[b, a])
    row = m.run().iloc[0]
    assert both.dims == ("a", "b") and turned.dims == ("b", "a")
    assert row["both[a2,b3]"] == 6 + 60 + 300
    assert row["both[a1,b2]"] == 2 + 30 + 200
    assert row["turned[b3,a1]"] == 50 - 3
    # a function, a lookup and a condition apply element by element
    table = m.lookup("table", [(0, 0), (10, 100)])
    m.aux("f", mn.where(x > 3, mn.maximum(x, 5), table(x)))
    row = m.run().iloc[0]
    assert [row[f"f[a1,{k}]"] for k in b.elements] == [10, 20, 30]
    assert [row[f"f[a2,{k}]"] for k in b.elements] == [5, 5, 6]


@pytest.mark.spec("SEM-DIM-3")
def test_a_flow_with_fewer_dimensions_changes_every_element():
    text = """
    dim region: seoul, busan
    stock x[region] = 1, 2
    flow f: -> x = 3
    flow g[region]: x -> = 0.5, 1
    @sim stop=2 dt=1
    """.replace(
        "flow g[region]: x -> = 0.5, 1", "flow g[region]: x -> = rate\nconst rate[region] = 0.5, 1"
    )
    df = mn.parse(text).run()
    assert list(df["x[seoul]"]) == [1, 3.5, 6]
    assert list(df["x[busan]"]) == [2, 4, 6]


@pytest.mark.spec("FN-DIM-3")
def test_functions_with_memory_keep_state_for_every_element():
    m = mn.parse(POPULATION)
    expanded = {e.name: e for e in m.compiled.expanded.model.elements}
    hidden = [e for e in expanded.values() if e.owner == "perceived"]
    assert hidden and all(e.dims == ("region",) for e in hidden if e.kind == "stock")
    with pytest.raises(mn.DimensionError, match="not inside SUM"):
        mn.parse("dim r: a, b\nstock s[r] = 1\naux y = SUM(SMOOTH(s[r!], 2))").run()
    # sum first, or sum the result of the function
    ok = mn.parse(
        "dim r: a, b\nstock s[r] = 1, 2\naux t = SUM(s[r!])\naux y = SMOOTH(t, 2)\n"
        "aux w[r] = SMOOTH(s, 2)\naux z = SUM(w[r!])\n@sim stop=1"
    ).run()
    assert ok["y"].iloc[0] == ok["z"].iloc[0] == 3


@pytest.mark.spec("FN-DIM-4", "FN-RAND-2")
def test_a_random_function_draws_for_every_element():
    text = """
    dim region: seoul, busan, rest
    aux noise[region] = RANDOM_UNIFORM(0, 1)
    aux scaled[region] = noise * 2
    stock walk[region] = INTEG(PINK_NOISE(0, 1, 2), 0)
    aux one = RANDOM_NORMAL(-5, 5, 0, 1)
    @sim stop=50
    """
    m = mn.parse(text)
    df = m.run(rng=3)
    noise = df.sd.get("noise")
    assert noise.shape == (51, 3)
    assert len(np.unique(noise.to_numpy())) == 153  # every element has its own draws
    assert np.array_equal(df.sd.get("scaled").to_numpy(), 2 * noise.to_numpy())
    assert len(np.unique(df.sd.get("walk").iloc[-1])) == 3
    assert df.equals(m.run(rng=3)) and not df.equals(m.run(rng=4))
    ens = m.run(params={}, rng=3)
    assert isinstance(ens, pd.DataFrame)


# --------------------------------------------------------------------------
# the Python API
# --------------------------------------------------------------------------


def cohorts() -> mn.Model:
    m = mn.Model("model", start=0, stop=10, dt=0.5)
    region = mn.Dim("region", REGIONS)
    age = mn.Dim("age", AGES)
    initial = pd.DataFrame(
        [[10, 60, 30], [5, 30, 15]],
        index=pd.Index(REGIONS, name="region"),
        columns=pd.Index(AGES, name="age"),
    )
    population = m.stock("population", initial, dims=[region, age])
    mortality = m.const(
        "mortality", pd.Series([0.001, 0.002, 0.05], index=pd.Index(AGES, name="age")), dims=age
    )
    m.flow("deaths", population * mortality, source=population)
    m.aux("total", population.sum())
    return m


@pytest.mark.spec("IR-DIM-2", "LANG-DIM-2")
def test_the_python_api_builds_the_model_the_text_describes():
    m = cohorts()
    assert m.dims == {"region": mn.Dim("region", REGIONS), "age": mn.Dim("age", AGES)}
    assert m["deaths"].dims == ("region", "age")  # the dimensions of its equation
    assert m["mortality"].dims == ("age",) and m["total"].dims == ()
    ours, theirs = m.to_ir(), mn.parse(COHORTS).to_ir()
    assert ours.dims == theirs.dims and ours.settings == theirs.settings
    assert sorted(ours.elements, key=lambda e: e.name) == sorted(
        theirs.elements, key=lambda e: e.name
    )
    assert repr(m["mortality"]) == "<const mortality[age] = 0.001, 0.002, 0.05>"
    df, df2 = m.run(), mn.parse(COHORTS).run()
    assert df[df2.columns].equals(df2)
    assert list(df.columns[:6]) == [f"population[{r},{a}]" for r in REGIONS for a in AGES]


def test_values_by_element_in_every_form():
    m = mn.Model("m", stop=1)
    region = m.dim("region", REGIONS)
    age = m.dim("age", AGES)
    want = np.array([[1.0, 2, 3], [4, 5, 6]])
    forms = {
        "array": want,
        "nested": [[1, 2, 3], [4, 5, 6]],
        "frame": pd.DataFrame(want, index=list(REGIONS), columns=list(AGES)),
        "series": pd.Series(
            want.reshape(-1),
            index=pd.MultiIndex.from_product([REGIONS, AGES], names=["region", "age"]),
        ),
        "turned": pd.Series(
            want.T.reshape(-1),
            index=pd.MultiIndex.from_product([AGES, REGIONS], names=["age", "region"]),
        ),
        "mapping": {(r, a): want[i, j] for i, r in enumerate(REGIONS) for j, a in enumerate(AGES)},
    }
    for name, value in forms.items():
        c = m.const(name, value, dims=[region, age])
        assert np.array_equal(c.value.to_numpy().reshape(2, 3), want), name
        assert c.value.index.names == ["region", "age"]
    m.const("same", 7, dims=age)
    assert m.params["same[65+]"] == 7 and m.params["array[busan,0-14]"] == 4
    m.const("by_age", {"0-14": 1, "15-64": 2, "65+": 3}, dims="age")
    m.aux("parts", {"seoul": m["by_age"] * 2, "busan": "by_age + array[busan]"}, dims=[region, age])
    row = m.run().iloc[0]
    assert [row[f"parts[seoul,{a}]"] for a in AGES] == [2, 4, 6]
    assert [row[f"parts[busan,{a}]"] for a in AGES] == [5, 7, 9]
    for bad, words in (
        (np.ones((3, 2)), "shape"),
        ({"0-14": 1}, "no entry"),
        ({"0-14": 1, "15-64": 2, "old": 3}, "'old' is not an element"),
        (pd.Series([1.0, 2.0], index=["a", "b"]), "is not an element"),
    ):
        with pytest.raises(mn.DimensionError, match=words):
            m.const("bad", bad, dims=age)
    with pytest.raises(mn.DimensionError, match="needs its dimensions"):
        m.const("bad", [1, 2, 3])
    with pytest.raises(mn.DimensionError, match="unknown dimension 'ages'.*Did you mean 'age'"):
        m.const("bad", 1, dims="ages")


@pytest.mark.spec("FN-DIM-1", "FN-DIM-2", "LANG-DIM-6")
def test_expression_methods_select_and_reduce():
    m = cohorts()
    population, mortality = m["population"], m["mortality"]
    assert str(population.sel(region="seoul")) == "population[seoul]"
    assert str(population.sel(region="seoul", age="65+")) == 'population[seoul, "65+"]'
    assert str(population.isel(age=-1)) == 'population["65+"]'
    assert str((population * mortality).sel(age="0-14")) == 'population["0-14"] * mortality["0-14"]'
    assert str(population.sum("age")) == "SUM(population[age!])"
    assert str(population.sum()) == "SUM(population[region!, age!])"
    assert str(population.max(["region", "age"])) == "VMAX(population[region!, age!])"
    assert str(population.min(mn.Dim("age", AGES))) == "VMIN(population[age!])"
    assert str(mortality.prod()) == "PROD(mortality[age!])"
    assert str(population.mean("age")) == "SUM(population[age!]) / ELMCOUNT(age)"
    assert str(population.sum("age").sum("region")) == "SUM(population[age!, region!])"
    chained = population.mean("age").mean("region")
    assert str(chained) == "SUM(population[age!, region!]) / ELMCOUNT(age) / ELMCOUNT(region)"
    assert population.sum("age").dims == ("region",) and chained.dims == ()
    assert (population * mortality).sum("age").dims == ("region",)
    m.aux("oldest", population.sel(age="65+").sum())
    m.aux("largest", population.max("region"))
    m.aux("smallest", population.min())
    m.aux("product", (1 - mortality).prod())
    m.aux("mean_age", population.mean("age"))
    m.aux("count", "ELMCOUNT(region) * ELMCOUNT(age)")
    row = m.run().iloc[0]
    assert row["oldest"] == 45 and row["smallest"] == 5 and row["count"] == 6
    assert [row[f"largest[{a}]"] for a in AGES] == [10, 60, 30]
    assert row["product"] == pytest.approx(0.999 * 0.998 * 0.95, rel=1e-15)
    assert row["mean_age[busan]"] == pytest.approx(50 / 3, rel=1e-15)
    with pytest.raises(mn.DimensionError, match="has no dimension 'area'"):
        population.sum("area")
    with pytest.raises(mn.DimensionError, match="'jeju' is not an element of dimension 'region'"):
        population.sel(region="jeju")
    with pytest.raises(mn.DimensionError, match="auxiliary of its own"):
        (population.sum("age") + 1).max("region").sum()  # a mark inside another function
    with pytest.raises(TypeError, match="one element"):
        population.sel(region=["seoul", "busan"])
    with pytest.raises(IndexError):
        population.isel(region=5)


@pytest.mark.spec("FN-DIM-1")
def test_a_mark_belongs_to_the_innermost_function_and_all_its_argument():
    text = """
    dim r: a, b
    dim k: x, y, z
    const v[r, k] = 1, 2, 3; 4, 5, 6
    const w[r] = 10, 100
    aux by_k[k] = SUM(v[r!])
    aux weighted = SUM(v[r!, k!] * w)
    aux nested[r] = VMAX(v[k!]) + SUM(w[r!])
    aux both = SUM(VMAX(v[k!])[r!])
    @sim stop=1
    """.replace(
        "aux both = SUM(VMAX(v[k!])[r!])\n",
        "aux top[r] = VMAX(v[k!])\n    aux both = SUM(top[r!])\n",
    )
    row = mn.parse(text).run().iloc[0]
    assert [row[f"by_k[{k}]"] for k in "xyz"] == [5, 7, 9]
    assert row["weighted"] == 10 * 6 + 100 * 15  # w is added up over r as well
    assert [row["nested[a]"], row["nested[b]"]] == [3 + 110, 6 + 110]
    assert row["both"] == 9
    for bad, words in (
        ("aux y = SUM(v)", "does not say which dimension"),
        ("aux y[k] = v[r!]", "'r!' in 'y' is not inside SUM"),
        ("aux y = SUM(v[a!])", "'!' marks a dimension, and 'a' is an element"),
        ("aux y = ELMCOUNT(v)", "takes the name of a dimension"),
        ("aux y = r + 1", "'r' is a dimension, not a variable"),
    ):
        with pytest.raises(mn.DimensionError, match=re.escape(words)):
            mn.parse("dim r: a, b\ndim k: x, y, z\nconst v[r, k] = 1\n" + bad).run()


# --------------------------------------------------------------------------
# SD-Markdown
# --------------------------------------------------------------------------


@pytest.mark.spec("LANG-DIM-1")
def test_dim_lines():
    m = mn.parse("aux y[지역] = 1\n차원 지역: 서울, 부산\ndim age: \"0-14\", old, '65+',")
    assert m.dims["지역"].elements == ("서울", "부산")
    assert m.dims["age"].elements == ("0-14", "old", "65+")
    assert list(m.run().columns) == ["y[서울]", "y[부산]"]
    assert mn.parse("dim = 5").params == {"dim": 5}  # still a name where it is not the keyword
    for text, words in (
        ("dim r: a, a", "has the element 'a' twice"),
        ("dim r: a\ndim r: b", "already defined"),
        ("dim r: a\nconst r = 1", "the name of a dimension and of a variable"),
        ("dim r: a, k\ndim k: x", "is also the name of a dimension"),
        ("dim r:", "cannot read this dimension"),
        ("dim r: 1, 2", "cannot read this dimension"),
        ('dim r: "a:b"', "cannot read this dimension"),
        ("dim time: a", "cannot be used as the name of a dimension"),
    ):
        with pytest.raises(mn.MoniacError, match=re.escape(words)) as caught:
            mn.parse("const one = 1\n" + text)
        assert str(caught.value).startswith("line ") and caught.value.line in (2, 3)


@pytest.mark.spec("LANG-DIM-2", "LANG-DEF-10")
def test_subscripts_of_a_definition():
    m = mn.parse(
        "dim r: a, b\nstock s[r] [person] = 1\nflow f[r]: s -> [person/year] = s / z\n"
        "aux y[r] = s * 2 [person]\naux z [year] = 3\n@sim time_unit=year"
    )
    assert m.units == {"s": "person", "f": "person/year", "y": "person", "z": "year"}
    assert [m[n].dims for n in "sfyz"] == [("r",), ("r",), ("r",), ()]
    assert m.check() == []
    # without dimensions the bracket is a unit, as before
    assert mn.parse("stock s[person] = 1").units == {"s": "person"}
    with pytest.raises(mn.DimensionError, match="needs a blank in front of its bracket") as caught:
        mn.parse("dim r: a, b\n\nstock s[person] = 1")
    assert (caught.value.line, caught.value.name) == (3, "s")
    for text, words in (
        ("aux y[r, r] = 1", "has the dimension 'r' twice"),
        ("lookup g[r] = (0, 0), (1, 1)", "is a lookup and cannot have dimensions"),
        ("data d[r]", "is a data and cannot have dimensions"),
        ("aux y[q] = 1", "unknown dimension 'q'"),
        ("aux y[] = 1", "unknown dimension"),
    ):
        with pytest.raises(mn.DimensionError, match=re.escape(words)) as caught:
            mn.parse("dim r: a, b\n" + text)
        assert caught.value.line == 2


@pytest.mark.spec("LANG-DIM-3", "SEM-DIM-3")
def test_errors_name_the_variable_and_its_line():
    cases = [
        ("aux total = population", "total", "has the dimension 'region', which 'total' does not"),
        ("aux y[region] = population[jeju]", "y", "'jeju' in population[jeju]"),
        ("aux y[region] = rate[seoul]", "y", "'rate' has no dimensions"),
        ("aux y[age] = population", "y", "has the dimension 'region'"),
        ("stock s[age] = population", "s", "has the dimension 'region'"),
        ("stock s[age] = INTEG(population, 0)", "s", "has the dimension 'region'"),
        ("const c[age] = population", "c", "has the dimension 'region'"),
        ("flow f[region]: -> scalar = 1\nstock scalar = 0", "f", "its stock 'scalar' does not"),
        ("aux y = population[seoul, seoul]", "y", "gives the dimension 'region' twice"),
        ("aux y = population[region, seoul]", "y", "gives the dimension 'region' twice"),
    ]
    head = 'dim region: seoul, busan\ndim age: "0-14", "65+"\n\nstock population[region] = 1\nconst rate = 2\n'
    for text, name, words in cases:
        with pytest.raises(mn.DimensionError, match=re.escape(words)) as caught:
            mn.parse(head + text)
        assert caught.value.name == name
        assert caught.value.line == 6 and str(caught.value).startswith("line 6: ")
    mn.set_lang("ko")
    with pytest.raises(mn.DimensionError, match="6번째 줄: 'total'의 식에 차원 'region'가 있지만"):
        mn.parse(head + "aux total = population")
    mn.set_lang("en")
    # the same errors from Python name the variable, when the model is compiled
    m = mn.Model("m")
    region = m.dim("region", REGIONS)
    population = m.stock("population", 1, dims=region)
    m.aux("total", population, dims=())
    with pytest.raises(mn.DimensionError, match="'total' does not have") as caught:
        m.run()
    assert caught.value.name == "total" and caught.value.line is None
    assert issubclass(mn.DimensionError, mn.ModelError)


@pytest.mark.spec("LANG-DIM-4")
def test_lists_of_values():
    m = mn.parse(
        "dim r: a, b\ndim k: x, y, z\n"
        "const c[r, k] = 1, 2, 3; 4, 5, 6;\n"
        "stock s[k] = 1, -2,\n  3e0\n"
        "t[r] = INTEG(c[x], 10; 20)\n"
        "plain[r] = 7, 8\n"
        "const same[r] = 9\n@sim stop=1"
    )
    assert m["c"].value.to_numpy().tolist() == [1, 2, 3, 4, 5, 6]
    assert m["plain"].kind == "const" and m["t"].kind == "stock"
    row = m.run().iloc[-1]
    assert [row["s[x]"], row["s[y]"], row["s[z]"]] == [1, -2, 3]
    assert [row["t[a]"], row["t[b]"]] == [11, 24]
    assert m.params["same[a]"] == m.params["same[b]"] == 9
    for text, words in (
        ("const c[r] = 1, 2, 3", "'c' needs 2 values, one for each element of [r], and has 3"),
        ("const c = 1, 2", "(lookup points)"),
        ("stock s[r] = INTEG(1, 1, 2, 3)", "'s' needs 2 values"),
    ):
        with pytest.raises(mn.MoniacError, match=re.escape(words)) as caught:
            mn.parse("dim r: a, b\n" + text)
        assert caught.value.line == 2


@pytest.mark.spec("LANG-DIM-5", "LANG-DEF-1", "IR-DIM-3")
def test_a_variable_defined_part_by_part():
    text = """
    dim r: a, b
    dim k: x, y, z
    const base = 2
    aux w[a] = base [person]   # the weight
    aux w[b] = base * time
    flow f[a, k]: -> s = 1
    flow f[b, x]: -> s = 2
    flow f[b, y]: -> s = w[b]
    flow f[b, z]: -> s = 0
    stock s[r, k] = 0
    const c[a, k] = 1, 2, 3
    const c[b, x] = 4
    const c[b, y] = 5
    const c[b, z] = 6
    const e[a] = base
    const e[b] = 1
    @sim stop=2
    """
    m = mn.parse(text)
    assert m["w"].unit == "person" and m["w"].doc == "the weight"
    assert m.elements["w"].cases == {("a",): "base", ("b",): "base * time"}
    assert m["c"].value.to_numpy().tolist() == [1, 2, 3, 4, 5, 6]  # numbers: a list of values
    assert [c.subs for c in m.to_ir().elements[2].cases] == [
        ("a", "k"),
        ("b", "x"),
        ("b", "y"),
        ("b", "z"),
    ]
    df = m.run()
    assert list(df["w[b]"]) == [0, 2, 4]
    assert list(df["s[b,y]"]) == [0, 0, 2] and list(df["s[a,z]"]) == [0, 1, 2]
    assert m.params["e[a]"] == 2 and m.params["e[b]"] == 1
    for bad, words, line in (
        ("aux y[a] = 1", "y[b] has no equation", 2),
        ("aux y[a] = 1\naux y[a] = 2\naux y[b] = 3", "y[a] has more than one equation", 3),
        ("aux y[a] = 1\nconst y[b] = 2", "'y' is defined as aux on line 2 and as const here", 3),
        ("aux y[a] = 1\naux y[b] = 2 [m]\naux y[a] = 3 [s]", "must have the same unit", 4),
        ("aux y[r] = 1\naux y[a] = 2", "defined for all elements on line 2", 3),
        ("aux y[a] = 1\naux y[r] = 2", "defined for all elements on line 2", 3),
        ("stock y[a] = INTEG(1, 0)", "INTEG() defines 'y' for all its elements at once", 2),
        ("aux y = 1\naux y = 2", "'y' is defined twice", 3),
        ("flow y[a]: -> s = 1\nflow y[b]: s -> = 1\nstock s = 0", "same source and target", 3),
    ):
        with pytest.raises(mn.MoniacError, match=re.escape(words)) as caught:
            mn.parse("dim r: a, b\n" + bad)
        assert caught.value.line == line, bad
    with pytest.raises(mn.DimensionError, match="more than one dimension"):
        mn.parse("dim r: a, b\ndim q: a, c\naux y[a] = 1")


@pytest.mark.spec("LANG-DIM-6", "LANG-EXPR-8", "IR-EXPR-1")
def test_subscripts_in_expressions():
    tree = mn.parse('dim r: a, b\naux y = x[r!, "0-14" , b]').to_ir().elements[0].equation
    assert tree == ir.Subscript(ir.Name("x"), ("r", "0-14", "b"), ("r",))
    assert str(tree) == 'x[r!, "0-14", b]'
    assert mn.parse(f"dim r: a, b\naux y = {tree}").to_ir().elements[0].equation == tree
    text = """
    dim r: a, b
    dim k: x, y, z
    const v[r, k] = 1, 2, 3; 4, 5, 6
    aux row[k] = v[b]
    aux cell = v[z, a] + v[a, k][y]
    aux same[r, k] = v[k, r] + v[r] - v
    @sim stop=1
    """.replace(" + v[a, k][y]", "")
    row = mn.parse(text).run().iloc[0]
    assert [row[f"row[{k}]"] for k in "xyz"] == [4, 5, 6]
    assert row["cell"] == 3 and row["same[b,y]"] == 5
    for bad in ("x[0]", "x[a + b]", "x[a][b]", "(x)[a]", "x[*a]", "x[a!b]", "f(x)[a]", "x[1:2]"):
        with pytest.raises(mn.EquationError):
            mn.parse(f"dim r: a, b\naux y = {bad}")
    assert mn.parse("aux y = x [a]").units == {"y": "a"}  # after a blank: a unit


@pytest.mark.spec("LANG-DIM-7", "IR-DIM-1", "IR-DIM-2", "IR-DIM-3", "IR-DOC-1")
@pytest.mark.filterwarnings("ignore:simulation produced")  # an initial value of infinity
def test_a_model_with_dimensions_round_trips():
    jsonschema = pytest.importorskip("jsonschema")
    text = """
    @sim start=0 stop=4 dt=0.5 time_unit=year
    dim region: seoul, busan
    dim age: "0-14", "15-64", "65+"
    stock population[region, age] = 10, 60, 30; 5, 30, 15 [person]  # people
    flow deaths[region, age]: population -> = population * mortality [person/year]
    const mortality[age] = 0.001, 0.002, 0.05 [1/year]
    aux weight[seoul] = 1
    aux weight[busan] = SUM(population[busan, age!]) / 50
    stock wealth[region] = INTEG(weight * rate[region], 1, 1e309)
    const rate[seoul] = mortality["65+"] * 2
    const rate[busan] = 0.5
    aux oldest = VMAX(population[region!, "65+"]) + ELMCOUNT(age)
    """
    m = mn.parse(text)
    written = m.to_text()
    assert written.splitlines()[2:4] == [
        "dim region: seoul, busan",
        'dim age: "0-14", "15-64", "65+"',
    ]
    assert "stock population[region, age] = 10, 60, 30; 5, 30, 15 [person]  # people" in written
    assert "stock wealth[region] = INTEG(weight * rate[region], 1, 1e309)" in written
    assert "aux weight[busan] = SUM(population[busan, age!]) / 50" in written
    model_ir = m.to_ir()
    assert mn.parse(written).to_ir() == model_ir
    assert mn.parse(m.to_markdown()).to_ir() == model_ir
    as_json = model_ir.to_json()
    jsonschema.Draft202012Validator(ir.schema()).validate(json.loads(as_json))
    assert ir.Model.from_json(as_json) == model_ir
    assert mn.from_ir(model_ir).to_ir() == model_ir
    assert mn.from_ir(model_ir).run().equals(m.run())
    document = json.loads(as_json)
    assert document["dims"] == [
        {"elements": ["seoul", "busan"], "name": "region"},
        {"elements": ["0-14", "15-64", "65+"], "name": "age"},
    ]
    by_name = {e["name"]: e for e in document["elements"]}
    assert by_name["mortality"]["values"] == [0.001, 0.002, 0.05]
    assert by_name["mortality"]["dims"] == ["age"] and "dims" not in by_name["oldest"]
    assert [c["subs"] for c in by_name["weight"]["cases"]] == [["seoul"], ["busan"]]
    assert "equation" not in by_name["weight"] and "value" not in by_name["mortality"]
    # a Python model without dims= is written with the dimensions of its equations
    assert "flow deaths[region, age]: population ->" in cohorts().to_text()
    assert mn.parse(cohorts().to_text()).to_ir() == cohorts().to_ir()
    # a document that breaks a rule is refused when it is compiled
    document["dims"][0]["elements"] = ["seoul", "seoul"]
    with pytest.raises(mn.DimensionError, match="twice"):
        mn.from_ir(ir.Model.from_json(json.dumps(document)))


# --------------------------------------------------------------------------
# results
# --------------------------------------------------------------------------


@pytest.mark.spec("SEM-DIM-4")
def test_columns_get_xarray_and_charts():
    xr = pytest.importorskip("xarray")
    m = mn.parse(
        COHORTS.replace(
            "stock population[region, age] = 10", "stock population[region, age] [person] = 10"
        )
    )
    df = m.run()
    columns = [f"population[{r},{a}]" for r in REGIONS for a in AGES]
    assert list(df.columns) == columns + [c.replace("population", "deaths") for c in columns] + [
        "total"
    ]
    assert df.attrs["units"]["population[seoul,65+]"] == df.attrs["units"]["population"] == "person"
    assert df.attrs["kinds"]["deaths[busan,0-14]"] == "flow"
    assert df.attrs["var_dims"] == {"population": ["region", "age"], "deaths": ["region", "age"]}
    got = df.sd.get("population")
    assert got.columns.names == ["region", "age"] and got.shape == (21, 6)
    assert got["seoul"]["65+"].equals(df["population[seoul,65+]"].rename("65+"))
    assert got.T.groupby("region").sum().T["busan"].iloc[0] == 50
    assert df.sd.get("total").equals(df["total"])
    with pytest.raises(KeyError, match="'populaton' is not a variable.*population"):
        df.sd.get("populaton")
    ds = df.sd.to_xarray()
    assert isinstance(ds, xr.Dataset)
    assert ds["population"].dims == ("time", "region", "age") and ds["total"].dims == ("time",)
    assert list(ds["age"].values) == list(AGES) and ds["population"].attrs["units"] == "person"
    assert float(ds["population"].sel(region="busan", age="15-64").isel(time=0)) == 30
    ax = df.sd.plot("population")
    assert len(ax.lines) == 6
    assert len(df.sd.plot(["population", "total"]).lines) == 7
    one = mn.parse("dim r: a\naux y[r] = time").run()
    assert one.sd.get("y").columns.name == "r" and one.sd.to_xarray()["y"].dims == ("time", "r")


@pytest.mark.spec("SEM-DIM-5", "SEM-RUN-2")
def test_a_run_overrides_a_constant_by_element():
    m = mn.parse(COHORTS)
    base = m.run()

    def old(df):
        return df["deaths[seoul,65+]"].iloc[0], df["deaths[busan,0-14]"].iloc[0]

    assert old(base) == (30 * 0.05, 5 * 0.001)
    assert old(m.run(params={"mortality": 0.1})) == (3, 0.5)
    assert old(m.run(params={"mortality": {"65+": 0.2}})) == (6, 0.005)  # the others stay
    series = pd.Series({"0-14": 0.01, "65+": 0.3})
    assert old(m.run(params={m["mortality"]: series})) == (9, 0.05)
    assert old(m.run(params={"mortality": np.array([0.1, 0.2, 0.4])})) == (12, 0.5)
    assert old(m.run(params={"mortality[65+]": 0.5})) == (15, 0.005)
    assert old(m.run(params={'mortality["65+"]': 0.5, "mortality[0-14]": 1})) == (15, 5)
    run = m.run(params={"mortality[65+]": 0.5}, include_constants=True)
    assert run["mortality[65+]"].iloc[0] == 0.5 and run.attrs["params"]["mortality[0-14]"] == 0.001
    for bad, words in (
        ({"mortality": lambda t: t}, "cannot vary in time"),
        ({"mortality": np.ones(2)}, "shape"),
        ({"mortality": {"old": 1}}, "'old' is not an element"),
        ({"mortality[old]": 1}, "'old' is not an element"),
    ):
        with pytest.raises(mn.ModelError, match=words):
            m.run(params=bad)
    m.set(mortality={"0-14": 0.01})
    assert m.params["mortality[0-14]"] == 0.01 and m.params["mortality[65+]"] == 0.05
    m.set(mortality=0.5)
    assert set(m.params.values()) == {0.5}
    # a computed constant with dimensions
    c = mn.parse("dim r: a, b\nconst base[r] = 1, 2\nconst twice[r] = base * 2\naux y[r] = twice")
    assert c.params == {"base[a]": 1, "base[b]": 2, "twice[a]": 2, "twice[b]": 4}
    assert c.run(params={"base[b]": 5}).iloc[0].tolist() == [2, 10]
    assert c.run(params={"twice[a]": 7}).iloc[0].tolist() == [7, 4]


@pytest.mark.spec("SEM-DIM-6", "SEM-RUN-3")
def test_ensembles_keep_the_runs_apart_from_the_dimensions(monkeypatch):
    xr = pytest.importorskip("xarray")
    shapes = []
    m = mn.parse(COHORTS)
    comp = m.compiled
    namespace = comp.namespace

    def spy():  # the shape of the values that SUM is given inside the engine
        ns = namespace()
        total = ns["_F_SUM"]
        ns["_F_SUM"] = lambda x, axes: (shapes.append(np.shape(x)), total(x, axes))[1]
        return ns

    monkeypatch.setattr(comp, "namespace", spy)
    m.run()
    assert shapes[-1] == (2, 3)  # the dimensions
    values = [0.01, 0.05, 0.2, 0.4]
    ens = m.run(params={"mortality[65+]": values})
    assert shapes[-1] == (4, 2, 3)  # the runs first, then the dimensions
    assert ens.shape == (21, 13, 4) and list(ens.params.columns) == ["mortality[65+]"]
    for i, value in enumerate(values):
        alone = m.run(params={"mortality[65+]": value})
        assert np.array_equal(ens.run(i).to_numpy(), alone.to_numpy())
    whole = np.array([[0.001, 0.002, v] for v in values])
    assert np.array_equal(m.run(params={"mortality": whole}).values, ens.values)
    ds = ens.to_xarray()
    assert isinstance(ds, xr.Dataset)
    assert ds["population"].dims == ("time", "run", "region", "age")
    assert ds["population"].shape == (21, 4, 2, 3) and ds["total"].dims == ("time", "run")
    assert np.array_equal(ds["population"].values[:, 2, 1, 2], ens["population[busan,65+]"][2])
    grid = m.sweep({"mortality[65+]": [0.01, 0.2], "mortality[0-14]": [0.0, 0.1, 0.2]})
    gx = grid.to_xarray()
    assert gx["population"].dims == ("time", "mortality[65+]", "mortality[0-14]", "region", "age")
    picked = gx["population"].sel({"mortality[65+]": 0.2, "mortality[0-14]": 0.1, "age": "0-14"})
    alone = m.run(params={"mortality[65+]": 0.2, "mortality[0-14]": 0.1})
    assert np.array_equal(picked.sel(region="seoul").values, alone["population[seoul,0-14]"])
    with pytest.raises(KeyError, match="has dimensions; ask for one of its columns"):
        ens["population"]
    with pytest.raises(mn.ModelError):
        m.run(params={"mortality": np.ones((4, 2))})
    e = m.run(params={"mortality[65+]": values}, method="rk4")
    alone = m.run(params={"mortality[65+]": values[1]}, method="rk4")
    assert np.array_equal(e.run(1).to_numpy(), alone.to_numpy())
    assert m.run(params={"mortality[65+]": values}, method="rk45").shape == (21, 13, 4)


# --------------------------------------------------------------------------
# units and analyses
# --------------------------------------------------------------------------


@pytest.mark.spec("UNIT-8", "UNIT-5")
def test_units_of_variables_with_dimensions():
    assert mn.parse(POPULATION.replace(" + RAMP(1, 2, 8)", "")).check() == []
    bad = mn.parse(
        "dim r: a, b\nstock s[r] = 1 [person]\nconst k = 2 [year]\n"
        "aux total = SUM(s[r!]) + k [person]\n"
        "aux part[a] = s[a] [person]\naux part[b] = k\n"
        "aux n = ELMCOUNT(r) + VMAX(s[r!]) / VMIN(s[r!]) [1]\n"
        "aux p = PROD(s[r!]) [person]\n@sim time_unit=year"
    )
    issues = {(i.name, i.code) for i in bad.check() if i.level != "info"}
    assert issues == {("total", "unit_add"), ("part", "unit_mismatch")}


def test_loops_equilibrium_explain_and_the_simulator():
    m = mn.parse(POPULATION)
    loops = m.loops()
    assert sorted(map(tuple, loops["variables"])) == [
        ("population", "births"),
        ("population", "crowding", "births"),
        ("population", "deaths"),
    ]  # one loop for each family, not for each element
    links = m.links().set_index(["source", "target"])["polarity"]
    assert links["population", "deaths"] == "+" and links["capacity", "crowding"] == "+"
    eq = m.equilibrium(guess={"population": {"seoul": 300, "busan": 200}})
    assert eq.success and list(eq.stocks.index[:2]) == ["population[seoul]", "population[busan]"]
    copies = mn.parse(POPULATION_COPIES).equilibrium(
        guess={"population_seoul": 300, "population_busan": 200}
    )
    assert eq.stocks["population[seoul]"] == pytest.approx(
        copies.stocks["population_seoul"], rel=1e-9
    )
    assert eq.values["share[busan]"] == pytest.approx(copies.values["share_busan"], rel=1e-9)
    plan = str(m.explain())
    assert "population[region]" in plan and "SUM(population[region!])" in plan
    assert "100, 50" in plan
    assert "(population)" not in str(mn.parse(COHORTS).explain(stage="expanded"))
    sim = m.simulator()
    sim.step(4)
    assert sim["population"].index.tolist() == ["population[seoul]", "population[busan]"]
    assert (
        sim["population[seoul]"]
        == sim["population"].iloc[0]
        == m.run()["population[seoul]"].iloc[4]
    )
    sim.set(birth_rate={"seoul": 0})
    assert sim["birth_rate"].tolist() == [0, 0.04] and sim["births[seoul]"] == 0
    assert sim.run_to_end().sd.get("population").shape == (81, 2)
    assert "population" in m.diagram()._repr_svg_()


def test_calibration_and_sensitivity_reach_single_elements():
    m = mn.parse(COHORTS)
    target = m.run(params={"mortality[65+]": 0.12})[["population[seoul,65+]"]]
    fit = m.calibrate(target, {"mortality[65+]": (0.01, 0.5)})
    assert fit.params["mortality[65+]"] == pytest.approx(0.12, rel=1e-4)
    ens = m.monte_carlo({"mortality[15-64]": ("uniform", 0.001, 0.01)}, n=8, rng=1)
    assert ens.n_runs == 8 and len(set(ens.final("population[busan,15-64]"))) == 8


def test_ten_thousand_elements_run_as_arrays():
    m = mn.Model("big", start=0, stop=10, dt=0.25)
    a = m.dim("a", [f"a{i}" for i in range(100)])
    b = m.dim("b", [f"b{i}" for i in range(100)])
    rng = np.random.default_rng(0)
    start = rng.uniform(50, 150, (100, 100))
    population = m.stock("population", start, dims=[a, b])
    rate = m.const("rate", rng.uniform(0.01, 0.03, 100), dims=a)
    m.flow("growth", population * rate, target=population)
    m.aux("total", population.sum())
    df = m.run()
    assert df.shape == (41, 20001)
    got = df.sd.get("population").iloc[-1].to_numpy().reshape(100, 100)
    want = start * (1 + 0.25 * m["rate"].value.to_numpy()[:, None]) ** 40
    np.testing.assert_allclose(got, want, rtol=1e-12)
    assert df["total"].iloc[-1] == pytest.approx(want.sum(), rel=1e-12)
