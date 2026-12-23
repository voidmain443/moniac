"""The studio for models with dimensions and with modules: a line for each element, a
slider for each element of a constant, thought experiments by their id, the columns of a
large model, and modules that close to a box and open again."""

import json
import os
import re
import shutil
import subprocess
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

import numpy as np
import pytest

import moniac as mn
from moniac.viz.studio import ALL_SERIES, MAX_LINES, Studio

PEOPLE = """
---
labels:
  en: {people: People, growth: Growth rate, crowding: Crowding}
experiments:
  - id: richer_north
    params: {"growth[north]": 0.06}
    watch: ["people[north,young]", total]
  - id: longer_run
    params: {lifetime: 60}
    run: {stop: 30, dt: 0.5, seed: 4}
  - id: own_baseline
    baseline: {"growth[south]": 0.005}
    params: {"growth[south]": 0.03}
  - id: steeper_crowding
    params: {crowding: [[0, 1], [500, 0.6], [1000, 0.2]]}
  - id: a_shock
    params: {shock: 3}
  - id: shock_in_both
    run: {data: {shock: 2}}
---
dim region: north, south, east
dim age: young, old
stock people[region, age] = 10
flow births[region, age]: -> people = people * growth * crowding(total) + shock
flow deaths[region, age]: people -> = people / lifetime
aux total = SUM(people[region!, age!])
const growth[region] = 0.02, 0.025, 0.03
const lifetime = 70
lookup crowding = (0, 1), (500, 0.9), (1000, 0.5), (2000, 0.1)
data shock = 0
@sim stop=20 dt=0.25
"""

PLANT = """
---
labels:
  en: {plant: The plant, plant.line1: First line}
---
const demand = 10
module plant:
  input orders = demand
  output shipped
  module line1:
    input supply = plant.orders * 0.6
    output done
    stock buffer = 5
    flow made: -> buffer = supply
    flow done: buffer -> = buffer / 2
  end
  module line2:
    input supply = plant.orders * 0.4
    output done
    stock buffer = 5
    flow made: -> buffer = supply
    flow done: buffer -> = buffer / 3
  end
  aux shipped = plant.line1.done + plant.line2.done
end
aux gap = demand - plant.shipped
@sim stop=10 dt=0.25
"""


def wide(n: int) -> str:
    cities = ", ".join(f"c{i}" for i in range(n))
    return (
        f"dim city: {cities}\nstock pop[city] = 100\nflow born[city]: -> pop = pop * g\n"
        "const g[city] = 0.02\naux top = VMAX(pop[city!])\n@sim stop=5 dt=0.5\n"
    )


@pytest.fixture
def serve(tmp_path):
    started = []

    def start(model, **kwargs):
        st = Studio(model, lang="en", layout_file=tmp_path / "layout.json", **kwargs)
        st.start(port=0, open_browser=False)
        started.append(st)
        return st

    yield start
    for st in started:
        st.stop()


def call(st, path, body=None):
    headers = {"Content-Type": "application/json", "X-Moniac-Token": st.token}
    data = None if body is None else json.dumps(body).encode()
    method = "POST" if data else "GET"
    req = urllib.request.Request(st.url + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            raw = r.read()
            kind = r.headers.get("Content-Type", "")
            return r.status, (json.loads(raw) if "json" in kind else raw)
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def column(run, name):
    return np.asarray(run["v"][name], dtype=float)


# -- constants and variables with dimensions -------------------------------------------
def test_a_constant_with_dimensions_has_a_slider_for_each_element(serve):
    m = mn.load("regional_migration")
    st = serve(m)
    code, state = call(st, "api/state")
    assert code == 200
    keys = [k for k in state["constants"] if "[" in k]
    assert keys == [
        "amenity[capital]",
        "amenity[provinces]",
        "capacity[capital]",
        "capacity[provinces]",
    ]
    cap = state["constants"]["capacity[provinces]"]
    assert cap["var"] == "capacity" and cap["value"] == 30
    assert cap["min"] <= 30 <= cap["max"] and cap["step"] > 0
    assert state["elements"]["capacity"]["dims"] == ["region"]
    assert state["elements"]["capacity"]["sliders"] is True
    assert state["elements"]["population"]["dims"] == ["region"]
    assert state["dims"] == {"region": {"elements": ["capital", "provinces"], "size": 2}}
    # the key goes to the run as m.run() takes it
    code, out = call(st, "api/run", {"params": {"capacity[provinces]": 60}})
    assert code == 200
    expect = m.run({"capacity[provinces]": 60})
    for name in ("population[capital]", "population[provinces]"):
        np.testing.assert_allclose(column(out, name), expect[name].to_numpy(), rtol=1e-5)
    # the diagram has a row for each element, with the slider the page gives its key
    svg = ET.fromstring(state["svg"])
    rows = svg.findall(".//{*}g[@data-var='capacity']//{*}g[@class='slider']")
    assert [r.get("data-row") for r in rows] == ["0", "1"]


def test_a_constant_with_dimensions_and_one_value_is_no_single_constant(serve):
    """Before: ``const k[r] = 5`` had a slider of one number, and a run that moved it
    gave the whole constant that number."""
    st = serve(mn.parse("dim r: a, b\nconst k[r] = 5\naux y[r] = k * 2\n@sim stop=2"))
    _, state = call(st, "api/state")
    assert "k" not in state["constants"]
    assert set(state["constants"]) == {"k[a]", "k[b]"}
    code, error = call(st, "api/run", {"params": {"k": 1}})
    assert code == 400 and "not a constant with a number value" in error["error"]
    code, out = call(st, "api/run", {"params": {"k[b]": 1}})
    assert code == 200 and column(out, "y[a]")[-1] == 10 and column(out, "y[b]")[-1] == 2


@pytest.mark.parametrize(
    "key",
    ["growth[nowhere]", "growth[north,young]", "growth[]", "growth", "people[north,young]"],
)
def test_a_key_that_is_no_element_of_a_constant_is_refused(serve, key):
    st = serve(mn.parse(PEOPLE))
    assert call(st, "api/run", {"params": {"growth[north]": 0.1}})[0] == 200
    code, error = call(st, "api/run", {"params": {key: 0.1}})
    assert code == 400 and "not a constant with a number value" in error["error"]


def test_a_constant_too_large_for_sliders_has_none(serve, monkeypatch):
    monkeypatch.setattr("moniac.viz.studio.MAX_ELEMENTS", 2)
    st = serve(mn.parse(PEOPLE))
    _, state = call(st, "api/state")
    assert state["elements"]["growth"]["sliders"] is False
    assert not [k for k in state["constants"] if k.startswith("growth")]
    assert state["dims"]["region"] == {"elements": ["north", "south"], "size": 3}
    assert call(st, "api/run", {"params": {"growth[north]": 0.1}})[0] == 400


# -- thought experiments --------------------------------------------------------------
def test_a_thought_experiment_runs_by_its_id_as_run_thought_experiment_does(serve):
    m = mn.load("regional_migration")
    st = serve(m)
    _, state = call(st, "api/state")
    shown = {x["id"]: x for x in state["experiments"]}
    assert shown["equal_amenity"]["params"] == {"amenity[capital]": 1.0}
    assert shown["build_in_the_provinces"]["params"] == {"capacity[provinces]": 60.0}
    for x in state["experiments"]:
        code, out = call(st, "api/run", {"params": x["params"], "exp": x["id"]})
        assert code == 200
        expect = m.experiment(x["id"])[x["id"]]
        for name in ("population[capital]", "population_share[provinces]"):
            np.testing.assert_allclose(column(out, name), expect[name].to_numpy(), rtol=1e-5)


def test_an_experiment_runs_everything_it_changes(serve):
    m = mn.parse(PEOPLE)
    st = serve(m)
    _, state = call(st, "api/state")
    shown = {x["id"]: x for x in state["experiments"]}
    # the lookup, the data variable and the settings of the run have no slider
    assert shown["steeper_crowding"]["params"] == {}
    assert shown["steeper_crowding"]["changes"] == [
        {"part": "params", "label": "Crowding", "value": "3 points", "slider": False}
    ]
    code, out = call(st, "api/run", {"params": {}, "exp": "steeper_crowding"})
    expect = m.run({"crowding": [[0, 1], [500, 0.6], [1000, 0.2]]})
    np.testing.assert_allclose(column(out, "total"), expect["total"].to_numpy(), rtol=1e-5)
    assert not np.allclose(column(out, "total"), m.run()["total"].to_numpy())
    code, out = call(st, "api/run", {"params": {}, "exp": "a_shock"})
    np.testing.assert_allclose(column(out, "total"), m.run({"shock": 3})["total"], rtol=1e-5)
    code, out = call(st, "api/run", {"params": {}, "exp": "shock_in_both", "base": True})
    np.testing.assert_allclose(column(out, "total"), m.run(data={"shock": 2})["total"], rtol=1e-5)
    np.testing.assert_allclose(column(out["b"], "total"), column(out, "total"), rtol=1e-5)
    # the settings of the run: stop, dt and seed
    longer = shown["longer_run"]
    assert longer["params"] == {"lifetime": 60.0} and longer["own_baseline"] is True
    assert [c["label"] for c in longer["changes"] if c["part"] == "run"] == ["stop", "dt", "seed"]
    code, out = call(st, "api/run", {"params": longer["params"], "exp": "longer_run", "base": True})
    assert code == 200 and out["t"][-1] == 30 and out["t"][1] == 0.5
    expect = m.run({"lifetime": 60}, stop=30, dt=0.5)
    np.testing.assert_allclose(column(out, "total"), expect["total"].to_numpy(), rtol=1e-5)
    np.testing.assert_allclose(
        column(out["b"], "total"), m.run(stop=30, dt=0.5)["total"], rtol=1e-5
    )
    # the page's sliders win over the experiment's values
    code, out = call(st, "api/run", {"params": {"lifetime": 40}, "exp": "longer_run"})
    expect = m.run({"lifetime": 40}, stop=30, dt=0.5)
    np.testing.assert_allclose(column(out, "total"), expect["total"].to_numpy(), rtol=1e-5)


def test_an_experiment_with_its_own_baseline_is_compared_with_it(serve):
    m = mn.parse(PEOPLE)
    st = serve(m)
    _, state = call(st, "api/state")
    own = next(x for x in state["experiments"] if x["id"] == "own_baseline")
    assert own["own_baseline"] is True and own["params"] == {"growth[south]": 0.03}
    assert own["changes"] == [
        {"part": "params", "label": "Growth rate[south]", "value": "0.03", "slider": True},
        {"part": "baseline", "label": "Growth rate[south]", "value": "0.005", "slider": False},
    ]
    code, out = call(st, "api/run", {"params": own["params"], "exp": "own_baseline", "base": True})
    assert code == 200
    base = m.run({"growth[south]": 0.005})
    np.testing.assert_allclose(column(out["b"], "total"), base["total"].to_numpy(), rtol=1e-5)
    # without base the run is sent alone; with it and no experiment, the default run
    assert "b" not in call(st, "api/run", {"params": {}, "exp": "own_baseline"})[1]
    code, out = call(st, "api/run", {"params": {}, "base": True})
    np.testing.assert_allclose(column(out["b"], "total"), m.run()["total"].to_numpy(), rtol=1e-5)


def test_a_change_that_no_slider_shows_is_marked(serve):
    m = mn.parse(
        "---\nexperiments:\n  - id: huge\n    params: {rate: 1.0e307, b: 2}\n---\n"
        "stock s = 1\nflow f: -> s = 0 * MIN(rate, 1) + b\nconst rate = 1e308\nconst b = 1\n"
        "@sim stop=2"
    )
    st = serve(m)
    _, state = call(st, "api/state")
    assert state["constants"]["rate"]["step"] is None  # too large for a slider
    huge = state["experiments"][0]
    assert [(c["label"], c["slider"]) for c in huge["changes"]] == [("rate", False), ("b", True)]
    # the page holds the value and sends it, and the server takes it
    code, out = call(st, "api/run", {"params": huge["params"], "exp": "huge"})
    assert code == 200 and out["v"]["s"][-1] == m.run({"rate": 1e307, "b": 2})["s"].iloc[-1]


def test_an_experiment_watches_an_element(serve):
    st = serve(mn.parse(PEOPLE))
    _, state = call(st, "api/state")
    north = next(x for x in state["experiments"] if x["id"] == "richer_north")
    assert north["watch"] == ["people[north,young]", "total"]
    assert north["params"] == {"growth[north]": 0.06}


@pytest.mark.parametrize(
    "body",
    [
        {"params": {}, "exp": "nobody"},
        {"params": {}, "exp": "baseline"},
        {"params": {}, "exp": 3},
        {"params": {}, "exp": ["richer_north"]},
        {"params": {}, "exp": {"id": "richer_north"}},
        {"params": {"crowding": [[0, 1]]}},
        {"params": {"shock": 3}},
        {"params": {"stop": 1000}},
    ],
)
def test_what_a_request_may_set_is_a_closed_list(serve, body):
    m = mn.parse(PEOPLE)
    st = serve(m)
    # an experiment changes a lookup, a data variable and the settings; a request does not
    code, out = call(st, "api/run", {"params": {}, "exp": "steeper_crowding"})
    assert code == 200 and column(out, "total")[-1] != pytest.approx(m.run()["total"].iloc[-1])
    code, error = call(st, "api/run", body)
    assert code == 400 and error["error"], body


def test_a_request_cannot_set_the_settings_of_a_run(serve):
    """Settings that are no part of the request are not read: the run of an experiment
    has the experiment's settings and no others."""
    m = mn.parse(PEOPLE)
    st = serve(m)
    body = {
        "params": {"growth[north]": 0.06},  # the page sends what its sliders show
        "exp": "richer_north",
        "run": {"stop": 1e9, "dt": 1e-9},
        "stop": 1e9,
        "data": {"shock": 9},
        "baseline": {"lifetime": 1},
    }
    code, out = call(st, "api/run", {**body, "base": True})
    assert code == 200 and out["t"][-1] == 20
    expect = m.run({"growth[north]": 0.06})["total"].to_numpy()
    np.testing.assert_allclose(column(out, "total"), expect, rtol=1e-5)
    np.testing.assert_allclose(column(out["b"], "total"), m.run()["total"], rtol=1e-5)


# -- the columns of a large model ------------------------------------------------------
def test_a_large_model_sends_the_columns_the_page_draws(serve):
    m = mn.parse(wide(120))
    st = serve(m)
    assert len(st.columns) > ALL_SERIES
    _, state = call(st, "api/state")
    assert state["series"] == "some" and state["limits"]["lines"] == MAX_LINES == 8
    sent = set(state["baseline"]["v"])
    assert sent == {"top", *(f"pop[c{i}]" for i in range(8)), *(f"born[c{i}]" for i in range(8))}
    wanted = [f"pop[c{i}]" for i in (3, 50, 119)]
    code, out = call(st, "api/run", {"params": {"g[c50]": 0.1}, "series": wanted, "base": True})
    assert code == 200 and set(out["v"]) == {"top", *wanted} and set(out["b"]["v"]) == set(out["v"])
    expect = m.run({"g[c50]": 0.1})
    np.testing.assert_allclose(column(out, "pop[c50]"), expect["pop[c50]"].to_numpy(), rtol=1e-5)


@pytest.mark.parametrize(
    "series",
    [
        "pop[c1]",
        [1],
        [None],
        ["pop"],
        ["top"],
        ["pop[nowhere]"],
        ["pop[c1,c2]"],
        ["g[c1]"],
        ["pop[c1"],
        ["nobody[c1]"],
        [f"pop[c{i}]" for i in range(MAX_LINES + 1)],
    ],
)
def test_a_request_for_columns_is_checked(serve, series):
    st = serve(mn.parse(wide(120)))
    code, error = call(st, "api/run", {"params": {}, "series": series})
    assert code == 400 and error["error"]


@pytest.mark.parametrize("columns", [120, 10])
@pytest.mark.parametrize("series", [["pop[ c1 ]"], ["pop[c1 ]"], [" pop[c1]"], ["pop[c1]]"]])
def test_a_column_is_written_as_the_run_names_it(serve, columns, series):
    """A name with a space passed the check and was no column of the run: the server
    answered 500, where a request that it refuses gets 400. A model that sends every
    column took any spelling of a column."""
    st = serve(mn.parse(wide(columns)))
    code, error = call(st, "api/run", {"params": {}, "series": series})
    assert code == 400 and "no column of a variable with dimensions" in error["error"]
    code, out = call(st, "api/run", {"params": {}, "series": ["pop[c1]"]})
    assert code == 200 and "pop[c1]" in out["v"]


def test_a_small_model_sends_every_column(serve):
    m = mn.parse(wide(10))
    st = serve(m)
    _, state = call(st, "api/state")
    assert state["series"] == "all" and len(state["baseline"]["v"]) == len(m.run().columns)
    code, out = call(st, "api/run", {"params": {}, "series": ["pop[c9]"]})
    assert code == 200 and len(out["v"]) == len(state["baseline"]["v"])


def as_sent(values) -> list[float]:
    """The numbers of a column as the server sends them: six significant digits."""
    return [float(f"{v:.6g}") for v in values.tolist()]


EQUATION = """
dim q: x, y
const a = 2
const k[q] = 1, 2
const c[q] = a * k[q]
const b = 1
stock s[q] = 0
flow f[q]: -> s = c[q] * b
@sim stop=2 dt=1
"""


@pytest.mark.parametrize(
    "params",
    [
        {"a": 5, "c[y]": 1},
        {"c[y]": 1, "a": 5},
        {"k[x]": 7, "c[y]": 1},
        {"c[y]": 1, "k[x]": 7},
        {"c[y]": 1},
        {"c": 3, "a": 5},
        {"a": 5},
        {"k": 3, "c[y]": 1, "k[x]": 9},
    ],
    ids=lambda params: " then ".join(params),
)
def test_an_experiment_on_a_constant_that_is_an_equation_runs_as_in_python(tmp_path, params):
    """A constant whose value is an equation of other constants starts from its value at
    the changes before it (``c[y]`` then ``a`` leaves ``c[x]`` at the default of ``a``).
    The studio gave such a constant with dimensions a slider for each element, and the
    page sends its sliders in an order of its own: two of these experiments ran with
    other numbers than ``m.experiment()``. It has no slider, as one without dimensions,
    and the server gives it the values that the experiment leaves it with."""
    m = mn.parse(EQUATION)
    m.meta["experiments"] = [{"id": "one", "params": params, "watch": ["s"]}]
    want = m.experiment("one").results["one"]
    st = Studio(m, lang="en", layout_file=tmp_path / "layout.json")
    state = st.state()
    assert list(state["constants"]) == ["a", "b", "k[x]", "k[y]"]
    assert "c" not in st.sliders_of and st.rows.keys() == {"k"}
    spec = state["experiments"][0]
    assert all(key in state["constants"] for key in spec["params"])
    assert [row["slider"] for row in spec["changes"]] == [not key.startswith("c") for key in params]
    # the page sends the constants that differ from their default, in the order of the state
    values = {**{n: c["value"] for n, c in state["constants"].items()}, **spec["params"]}
    sent = {n: values[n] for n, c in state["constants"].items() if values[n] != c["value"]}
    run = st.run(sent, exp="one")
    for column in want.columns:
        assert run["v"][column] == as_sent(want[column]), column
    # another slider moves: what the experiment set stays as it was
    more = st.run({**sent, "b": 1.5}, exp="one")
    assert more["v"]["s[x]"][-1] == 1.5 * run["v"]["s[x]"][-1]
    assert more["v"]["s[y]"][-1] == 1.5 * run["v"]["s[y]"][-1]
    # and without the experiment the constant is its equation again
    plain = st.run({"a": 5})
    assert [plain["v"]["s[x]"][-1], plain["v"]["s[y]"][-1]] == [10, 20]


def test_the_server_keeps_the_own_baseline_of_one_experiment(tmp_path):
    """It kept the whole run of every baseline that was asked for, for as long as it ran."""
    m = mn.parse(PEOPLE)
    m.meta["experiments"] = [
        *m.meta["experiments"],
        {"id": "another", "baseline": {"lifetime": 50}, "params": {"lifetime": 40}},
    ]
    st = Studio(m, lang="en", layout_file=tmp_path / "layout.json")
    held = []
    for exp in ("own_baseline", "another", "longer_run", "own_baseline", "richer_north"):
        got = m.experiment(exp).results
        state = st.state()
        spec = next(x for x in state["experiments"] if x["id"] == exp)
        run = st.run(spec["params"], exp=exp, base=True)
        for sent, frame in ((run["v"], got[exp]), (run["b"]["v"], got["baseline"])):
            for column in frame.columns:
                assert sent[column] == as_sent(frame[column]), (exp, column)
        held.append(st._reference_of[0])
    assert held == ["own_baseline", "another", "longer_run", "own_baseline", "own_baseline"]


# -- modules ---------------------------------------------------------------------------
def test_the_diagram_frames_every_module_at_every_depth(serve):
    m = mn.parse(PLANT)
    st = serve(m)
    _, state = call(st, "api/state")
    assert set(state["modules"]) == {"plant", "plant.line1", "plant.line2"}
    assert state["modules"]["plant"] == {
        "label": "The plant",
        "inputs": ["orders"],
        "outputs": ["shipped"],
    }
    svg = ET.fromstring(state["svg"])
    frames = {f.get("data-module"): f for f in svg.iter("{http://www.w3.org/2000/svg}g")
              if f.get("class") == "frame"}  # fmt: skip
    assert set(frames) == {"plant", "plant.line1", "plant.line2"}
    names = {p: "".join(f.itertext()) for p, f in frames.items()}
    assert names["plant.line1"] == "First line" and names["plant"].startswith("The plant")
    assert '<g class="mtoggle" data-toggle="plant.line1" data-open="1"' in state["svg"]
    # every variable of a module stands inside its frame
    for name, (x, y) in state["positions"].items():
        for path, f in frames.items():
            if name.startswith(path + "."):
                rect = f.find("{http://www.w3.org/2000/svg}rect")
                x0, y0 = float(rect.get("x")), float(rect.get("y"))
                w, h = float(rect.get("width")), float(rect.get("height"))
                assert x0 <= x <= x0 + w and y0 <= y <= y0 + h, (name, path)
    # on paper the diagram is as it was: no frames, no buttons
    paper = m.diagram()._repr_svg_()
    assert 'class="frame"' not in paper and "mtoggle" not in paper


def test_a_module_closes_to_a_box_and_opens_again(serve):
    st = serve(mn.parse(PLANT))
    _, opened = call(st, "api/state")
    code, closed = call(st, "api/state?closed=plant.line2")
    assert code == 200
    assert '<g class="node module" data-var="plant.line2">' in closed["svg"]
    assert '<g class="mtoggle" data-toggle="plant.line2" data-open="0"' in closed["svg"]
    assert 'data-var="plant.line2.buffer"' not in closed["svg"]
    assert 'data-module="plant.line1"' in closed["svg"]  # the other one stays open
    # the box stands in the middle of its variables, which keep their places
    members = [xy for n, xy in opened["positions"].items() if n.startswith("plant.line2.")]
    box = closed["positions"]["plant.line2"]
    assert min(x for x, _ in members) <= box[0] <= max(x for x, _ in members)
    for name, xy in opened["positions"].items():
        assert closed["positions"][name] == pytest.approx(xy)
    # a module inside a closed one is no box of its own
    _, outer = call(st, "api/state?closed=plant")
    assert '<g class="node module" data-var="plant">' in outer["svg"]
    assert 'data-var="plant.line1"' not in outer["svg"] and "plant.line1" not in outer["positions"]
    code, back = call(st, "api/layout", {"positions": {}, "closed": []})
    assert code == 200 and back["svg"] == opened["svg"]


@pytest.mark.parametrize(
    "closed", [["nowhere"], "plant", [3], [None], ["plant.line1.buffer"], {"plant": True}]
)
def test_only_modules_of_the_model_close(serve, closed):
    st = serve(mn.parse(PLANT))
    code, error = call(st, "api/layout", {"positions": {}, "closed": closed})
    assert code == 400 and error["error"]
    if isinstance(closed, list) and all(isinstance(c, str) for c in closed):
        code, _ = call(st, "api/state?closed=" + closed[0])
        assert code == 400


def test_moving_a_closed_module_moves_its_variables(serve, tmp_path):
    st = serve(mn.parse(PLANT))
    _, before = call(st, "api/state?closed=plant.line1")
    bx, by = before["positions"]["plant.line1"]
    code, out = call(
        st,
        "api/layout",
        {"positions": {"plant.line1": [bx + 40, by - 30]}, "closed": ["plant.line1"], "save": True},
    )
    assert code == 200
    assert out["positions"]["plant.line1"] == pytest.approx([bx + 40, by - 30])
    for name, (x, y) in before["positions"].items():
        if name.startswith("plant.line1."):
            assert out["positions"][name] == pytest.approx([x + 40, y - 30]), name
        elif name in st.model.elements:
            assert out["positions"][name] == pytest.approx([x, y]), name
    # the file keeps places of variables only, as it did before modules closed
    saved = json.loads((tmp_path / "layout.json").read_text(encoding="utf-8"))
    assert set(saved) == {"positions"} and set(saved["positions"]) == set(st.model.elements)
    # a box that the diagram does not show is no name to move
    code, _ = call(st, "api/layout", {"positions": {"plant.line2": [0, 0]}, "closed": []})
    assert code == 400
    code, _ = call(st, "api/layout", {"positions": {"plant.line1": [0, 0]}, "closed": ["plant"]})
    assert code == 400


def test_an_old_saved_layout_still_loads(serve, tmp_path):
    m = mn.parse(PLANT)
    places = {name: [10.0 * i, 20.0] for i, name in enumerate(m.elements)}
    (tmp_path / "layout.json").write_text(json.dumps({"positions": places}), encoding="utf-8")
    st = serve(m)
    _, state = call(st, "api/state")
    for name, xy in places.items():
        assert state["positions"][name] == pytest.approx(xy)
    _, closed = call(st, "api/state?closed=plant.line1")
    assert closed["positions"]["plant.line2.buffer"] == pytest.approx(places["plant.line2.buffer"])
    inside = [xy for n, xy in places.items() if n.startswith("plant.line1.")]
    middle = [(min(v) + max(v)) / 2 for v in zip(*inside)]
    assert closed["positions"]["plant.line1"] == pytest.approx(middle, abs=60)


def test_a_model_with_modules_starts_with_each_module_as_one_block(serve):
    """Before: the variables of the modules were laid out together and interleaved."""
    m = mn.parse(PLANT)
    st = serve(m)
    _, state = call(st, "api/state")
    pos = {n: xy for n, xy in state["positions"].items() if n in m.elements}
    for path in m.module_records:
        inside = [xy for n, xy in pos.items() if n.startswith(path + ".")]
        x0, y0 = (min(v) for v in zip(*inside))
        x1, y1 = (max(v) for v in zip(*inside))
        strangers = [
            n
            for n, (x, y) in pos.items()
            if not n.startswith(path + ".") and x0 < x < x1 and y0 < y < y1
        ]
        assert strangers == [], path  # no variable of another module among its own


# -- what the page and the server show -------------------------------------------------
EVIL = "<img src=x onerror=alert(1)>"


def test_markup_in_names_of_elements_and_modules_stays_text(serve):
    m = mn.parse(
        "---\nlabels:\n  en: {box: '" + EVIL + "', k: '\"><script>alert(1)</script>'}\n---\n"
        'dim r: "<b>x</b>", "a&b", "</text><script>"\n'
        "const k[r] = 1, 2, 3\nmodule box:\n  stock s[r] = k\nend\n@sim stop=2"
    )
    st = serve(m)
    code, state = call(st, "api/state?closed=box")
    assert code == 200
    assert state["dims"]["r"]["elements"] == ["<b>x</b>", "a&b", "</text><script>"]
    assert state["modules"]["box"]["label"] == EVIL
    for text in (state["svg"], call(st, "api/state")[1]["svg"]):
        ET.fromstring(text)  # well formed: no name ended an element or an attribute
        assert not re.search(r"<img|<script|<b>", text), text[:300]
    code, out = call(st, "api/run", {"params": {"k[a&b]": 5}, "series": ["box.s[<b>x</b>]"]})
    assert code == 200 and out["v"]["box.s[a&b]"][0] == 5


def test_the_favicon_is_served_and_named(serve):
    st = serve(mn.parse("const k = 1\n@sim stop=1"))
    with urllib.request.urlopen(st.url + "favicon.svg", timeout=10) as r:
        assert r.status == 200 and r.headers["Content-Type"] == "image/svg+xml"
        ET.fromstring(r.read())
    with urllib.request.urlopen(st.url + "favicon.ico", timeout=10) as r:
        assert r.status == 204 and r.read() == b""
    with urllib.request.urlopen(st.url, timeout=10) as r:
        assert '<link rel="icon" href="favicon.svg" type="image/svg+xml">' in r.read().decode()


# -- the page in a browser (MONIAC_BROWSER_TESTS=1) ------------------------------------
def _chrome():
    for c in (
        os.environ.get("CHROME"),
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        shutil.which("google-chrome"),
        shutil.which("chromium"),
    ):
        if c and os.path.exists(c):
            return c
    return None


@pytest.mark.browser
def test_chrome_draws_lines_sliders_and_modules_with_names_as_text(serve, tmp_path):
    exe = _chrome()
    if exe is None:
        pytest.skip("Google Chrome or Chromium is not installed")
    m = mn.parse(
        "---\nlabels:\n  en: {box: '" + EVIL + "'}\n---\n"
        'dim r: "<b>x</b>", "a&b", plain\nconst k[r] = 1, 2, 3\n'
        "module box:\n  stock s[r] = k\n  flow f[r]: -> s = s * 0.1\nend\n@sim stop=2"
    )
    st = serve(m)
    command = [exe, "--headless=new", "--no-first-run", f"--user-data-dir={tmp_path / 'c'}",
               "--window-size=1280,760", "--virtual-time-budget=6000", "--dump-dom"]  # fmt: skip
    if os.environ.get("CI"):
        command.append("--no-sandbox")
    done = subprocess.run(
        [*command, st.url + "?sel=box.s[a%26b]"], capture_output=True, encoding="utf-8", timeout=120
    )
    dom = done.stdout
    assert "<html" in dom, done.stderr[-300:]
    assert not re.search(r"<img|<b>x|<script>alert", dom)
    assert "&lt;b&gt;x&lt;/b&gt;" in dom and "a&amp;b" in dom
    # a line for each element, a row of sliders for each element of k, a frame for box
    assert dom.count('class="el-row"') == 3
    assert len(re.findall(r'<g class="slider"[^>]*data-key="k\[', dom)) == 3
    assert 'aria-label="Close the module &lt;img src=x onerror=alert(1)&gt;"' in dom
