"""The model IR: round trips through JSON and SD-Markdown, the schema, the passes,
``m.explain()`` and ``mn.diff``."""

import json
import math
import re
import warnings
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import moniac as mn
from moniac import ir
from moniac.core.expr import parse_ir
from moniac.core.passes import Order, find_loop, resolve_names, sort_equations, wiring
from moniac.core.stateful import expand_stateful
from moniac.errors import (
    AlgebraicLoopError,
    EquationError,
    ModelError,
    UndefinedNameError,
)

ROOT = Path(__file__).resolve().parents[1]


# --------------------------------------------------------------------------
# the models of examples/: household_debt.md and the models the practice notebooks
# build in Python (scripts/make_notebooks.py writes the notebooks)
# --------------------------------------------------------------------------


def capital_en():
    k = mn.Model("capital", stop=50, dt=0.25, time_unit="year")
    capital = k.stock("capital", 100, unit="USD", doc="capital stock")
    saving_rate = k.const("saving_rate", 0.2, unit="1")
    productivity = k.const("productivity", 0.25, unit="1/year")
    depreciation_rate = k.const("depreciation_rate", 0.05, unit="1/year")
    output = k.aux("output", productivity * capital, unit="USD/year")
    k.flow("investment", saving_rate * output, target=capital, unit="USD/year")
    k.flow("depreciation", capital * depreciation_rate, source=capital, unit="USD/year")
    return k


def capital_ko():
    k = mn.Model("자본_축적", stop=50, dt=0.25, time_unit="년")
    자본 = k.stock("자본", 100, unit="억원", doc="자본 스톡")
    저축률 = k.const("저축률", 0.2, unit="1")
    생산성 = k.const("생산성", 0.25, unit="1/년")
    감가상각률 = k.const("감가상각률", 0.05, unit="1/년")
    산출 = k.aux("산출", 생산성 * 자본, unit="억원/년")
    k.flow("투자", 저축률 * 산출, target=자본, unit="억원/년")
    k.flow("감가상각", 자본 * 감가상각률, source=자본, unit="억원/년")
    return k


def delays_en():
    d = mn.Model("delays", stop=16, dt=0.0625)
    step_input = d.aux("input", 10 + mn.step(10, 2))
    d.aux("smooth", mn.smooth(step_input, 4))
    d.aux("delay3", mn.delay(step_input, 4, order=3))
    d.aux("pipeline", mn.delay_fixed(step_input, 4, 10))
    return d


def delays_ko():
    d = mn.Model("지연", stop=16, dt=0.0625)
    입력 = d.aux("입력", 10 + mn.step(10, 2))
    d.aux("지수평활", mn.smooth(입력, 4))
    d.aux("지연_3차", mn.delay(입력, 4, order=3))
    d.aux("고정_지연", mn.delay_fixed(입력, 4, 10))
    return d


def korea_en():
    pop = mn.Model("korea", start=1960, stop=2024, dt=0.25, time_unit="year")
    initial = pop.const("initial_population", 25e6, unit="people")
    rate = pop.const("growth_rate", 0.03, unit="1/year")
    capacity = pop.const("capacity", 55e6, unit="people")
    people = pop.stock("population", initial, unit="people")
    pop.flow(
        "net_growth", rate * people * (1 - people / capacity), target=people, unit="people/year"
    )
    return pop


def korea_ko():
    pop = mn.Model("한국_인구", start=1960, stop=2024, dt=0.25, time_unit="년")
    초기_인구 = pop.const("초기_인구", 25e6, unit="명")
    성장률 = pop.const("성장률", 0.03, unit="1/년")
    수용_한계 = pop.const("수용_한계", 55e6, unit="명")
    인구 = pop.stock("인구", 초기_인구, unit="명")
    pop.flow("순증가", 성장률 * 인구 * (1 - 인구 / 수용_한계), target=인구, unit="명/년")
    return pop


MODELS = {f"library/{n}": (lambda n=n: mn.load(n)) for n in mn.library.names()}
MODELS["examples/household_debt"] = lambda: mn.load(ROOT / "examples" / "household_debt.md")
for _fn in (capital_en, capital_ko, delays_en, delays_ko, korea_en, korea_ko):
    MODELS[f"examples/notebooks/{_fn.__name__}"] = _fn


def _same_run(a: pd.DataFrame, b: pd.DataFrame) -> None:
    assert list(a.columns) == list(b.columns)
    assert a.equals(b)


@pytest.mark.parametrize("key", list(MODELS))
def test_python_ir_json_ir_model_gives_identical_runs(key):
    m = MODELS[key]()
    model_ir = m.to_ir()
    again = ir.Model.from_json(model_ir.to_json())
    assert again == model_ir
    m2 = mn.from_ir(again)
    assert m2.source() == m.source()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        _same_run(m2.run(), m.run())
        _same_run(m2.run(method="rk4"), m.run(method="rk4"))


@pytest.mark.parametrize("key", list(MODELS))
def test_ir_sd_markdown_ir_gives_an_equal_ir(key):
    model_ir = MODELS[key]().to_ir()
    text = mn.from_ir(model_ir).to_markdown()
    assert mn.parse(text).to_ir() == model_ir


@pytest.mark.parametrize("key", list(MODELS))
def test_schema_validates_the_ir(key):
    jsonschema = pytest.importorskip("jsonschema")
    m = MODELS[key]()
    validator = jsonschema.Draft202012Validator(ir.schema())
    validator.validate(json.loads(m.to_ir().to_json()))
    # the expanded IR, with hidden elements and sites, is valid too
    validator.validate(json.loads(m.explain(stage="expanded").ir.to_json()))


def test_schema_is_a_valid_schema_and_rejects_unknown_nodes():
    jsonschema = pytest.importorskip("jsonschema")
    schema = ir.schema()
    jsonschema.Draft202012Validator.check_schema(schema)
    doc = json.loads(mn.load("bathtub").to_ir().to_json())
    doc["elements"][1]["equation"] = {"type": "lambda", "body": "x"}
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(doc, schema)


# --------------------------------------------------------------------------
# the IR itself
# --------------------------------------------------------------------------


def test_to_ir_gives_frozen_trees():
    m = mn.load("population")
    model_ir = m.to_ir()
    births = model_ir["births"]
    assert births.kind == "flow" and births.target == "population"
    assert isinstance(births.equation, ir.Binary)
    assert ir.names(births.equation) == ["population", "birth_rate"]
    assert model_ir.settings.method == m.method
    assert "births" in model_ir and len(model_ir) == len(m)
    assert model_ir.names("stock") == m.stocks
    with pytest.raises(KeyError):
        model_ir["nothing"]
    with pytest.raises(AttributeError):
        births.name = "x"  # type: ignore[misc]


@pytest.mark.parametrize(
    "text",
    [
        "a * (b + c) - d / e",
        "-x ** 2",
        "(-2) ** 2",
        "x ** -2",
        "a // b % c",
        "a and b and c",
        "a and (b or c)",
        "not a < b",
        "0 <= x < 1",
        "a if a > b else b",
        "IF_THEN_ELSE(x > 0, x, -x)",
        "SMOOTH(price, 3) + DELAY3(orders, 2)",
        "WITH_LOOKUP(x, ((0, 0), (1, 0.5), (2, -1)))",
        "1e-05 * 2.5e20 + 3",
        "TIME + time + PI",
    ],
)
def test_expression_text_round_trips(text):
    tree = parse_ir(text)
    assert parse_ir(str(tree)) == tree


def test_vensim_spellings_give_the_same_ir():
    assert parse_ir("IF THEN ELSE(a = b, x ^ 2, y)") == parse_ir("IF_THEN_ELSE(a == b, x ** 2, y)")
    assert parse_ir("a :AND: b") == parse_ir("a and b")
    assert parse_ir("x <> 1") == parse_ir("x != 1")


def test_number_nodes_keep_the_written_form():
    assert parse_ir("2") == ir.Number(2) and isinstance(parse_ir("2").value, int)
    assert isinstance(parse_ir("2.0").value, float)
    assert str(parse_ir("-0.5")) == "-0.5" and isinstance(parse_ir("-0.5"), ir.Unary)
    assert str(ir.Binary("**", ir.Number(-2), ir.Number(2))) == "(-2) ** 2"


def test_from_ast_rejects_what_is_not_a_table():
    with pytest.raises(EquationError, match="lookup point"):
        parse_ir("WITH_LOOKUP(x, ((0, 0), (1, a)))")
    with pytest.raises(EquationError, match="lookup point"):
        parse_ir("WITH_LOOKUP(x, (1, 2, 3))")


def test_walk_calls_and_transform():
    tree = parse_ir("MAX(a, SMOOTH(b, 2)) + c")
    assert [c.func for c in ir.calls(tree)] == ["MAX", "SMOOTH"]
    assert ir.names(tree) == ["a", "b", "c"]
    renamed = ir.transform(tree, lambda n: ir.Name("z") if n == ir.Name("c") else n)
    assert ir.names(renamed) == ["a", "b", "z"]
    assert ir.literal_number(parse_ir("-(+3)")) == -3
    assert ir.literal_number(parse_ir("a")) is None


def test_json_is_stable_and_readable():
    m = mn.load("stock_management")
    text = m.to_ir().to_json()
    assert text == m.to_ir().to_json() == mn.load("stock_management").to_ir().to_json()
    doc = json.loads(text)
    assert doc["moniac_ir"] == ir.IR_VERSION
    assert list(doc) == sorted(doc)
    lines = text.splitlines()
    # each equation sits on one line
    assert any(ln.strip().startswith('"equation": {"args"') for ln in lines)
    assert all(ln.count('"equation"') <= 1 for ln in lines)
    assert text.endswith("}\n")


def test_json_keeps_every_kind_of_field():
    m = mn.Model("fields", stop=3)
    m.stock("s", 1, inflows=["f"], label={"en": "S", "ko": "에스"})
    m.flow("f", "x * 2 + curve(time) + d + level")
    m.const("cap", 1e300, doc={"en": "no limit", "ko": "한계 없음"})
    m.aux("x", "MIN(cap, 3)")
    m.lookup("curve", [(0, 0), (1, 2)], extrapolate=True)
    m.data("d", pd.Series([1.0, 2.0, np.nan, 4.0], index=[0, 1, 2, 3]))
    m.data("level", 5.0)
    model_ir = m.to_ir()
    again = ir.Model.from_json(model_ir.to_json())
    assert again == model_ir
    assert again["d"].data == ir.DataRef(points=((0.0, 1.0), (1.0, 2.0), (3.0, 4.0)))
    assert again["level"].data == ir.DataRef(value=5.0)
    assert again["curve"].extrapolate and again["s"].inflows == ("f",)
    assert again["s"].label == {"en": "S", "ko": "에스"}
    _same_run(mn.from_ir(again).run(), m.run())


def test_json_keeps_non_finite_numbers():
    model_ir = ir.Model(
        "limits",
        ir.Settings(stop=2),
        (
            ir.Element("cap", "const", value=math.inf),
            ir.Element("floor", "const", value=-math.inf),
            ir.Element("x", "aux", equation=parse_ir("MIN(cap, 3) + MAX(floor, 1)")),
            ir.Element("odd", "lookup", points=((0.0, math.nan), (1.0, 1.0))),
        ),
    )
    text = model_ir.to_json()
    assert '"value": "Infinity"' in text and '"value": "-Infinity"' in text
    assert '"NaN"' in text
    again = ir.Model.from_json(text)
    assert again.elements[:3] == model_ir.elements[:3]
    assert math.isnan(again["odd"].points[0][1])
    with pytest.raises(ModelError, match="'odd' cannot hold NaN"):  # a model does not (IR-DOC-4)
        mn.from_ir(again)
    model = mn.from_ir(replace(again, elements=again.elements[:3]))
    assert model.run()["x"].iloc[-1] == 4


def test_infinite_constants_work_end_to_end(tmp_path):
    m = mn.Model("limits", stop=2)
    m.const("cap", math.inf)
    m.const("floor", -np.float64(math.inf))
    m.aux("x", "MIN(cap, 3) + MAX(floor, 1)")
    assert m.params == {"cap": math.inf, "floor": -math.inf}
    assert m.run()["x"].tolist() == [4, 4, 4]
    assert "v_cap = _as_float(_p['cap'])" in m.source()
    text = m.to_markdown()
    assert "const cap = INF" in text and "const floor = -INF" in text
    assert mn.parse(text).to_ir().elements == m.to_ir().elements
    assert ir.Model.from_json(m.to_ir().to_json()) == m.to_ir()
    m.save(tmp_path / "limits.json")
    m.save(tmp_path / "limits.md")
    for path in ("limits.json", "limits.md"):
        assert mn.load(tmp_path / path).run()["x"].tolist() == [4, 4, 4]
    m.set(cap=2)
    assert m.run()["x"].iloc[-1] == 3
    m.set(cap=math.inf)
    assert m.params["cap"] == math.inf


def test_a_nan_constant_is_refused_where_it_is_defined():
    m = mn.Model("nan")
    with pytest.raises(ModelError, match="constant 'c' cannot be NaN"):
        m.const("c", math.nan)
    m.const("c", 1)
    with pytest.raises(ModelError, match="'c'"):
        m.set(c=np.float64("nan"))
    model_ir = ir.Model("nan", ir.Settings(stop=1), (ir.Element("c", "const", value=math.nan),))
    with pytest.raises(ModelError, match="NaN"):
        mn.from_ir(model_ir)


def test_data_given_as_a_function_cannot_be_stored():
    m = mn.Model("fn")
    m.data("d", lambda t: t)
    with pytest.raises(ModelError, match="Python function of time"):
        m.to_ir()


@pytest.mark.parametrize(
    "text, match",
    [
        ("{}", "moniac_ir"),
        ("not json", "not a moniac model IR"),
        ('{"moniac_ir": "9.0"}', "version 9.0"),
        ('{"moniac_ir": "0.99"}', "version 0.99"),
        ('{"moniac_ir": "zero"}', "moniac_ir"),
        ('{"moniac_ir": "0.1", "elements": [{"kind": "aux"}]}', "without 'name'"),
        (
            '{"moniac_ir": "0.1", "elements": [{"name": "a", "kind": "aux", '
            '"equation": {"type": "binary", "op": "+"}}]}',
            "binary without 'left'",
        ),
        (
            '{"moniac_ir": "0.1", "elements": [{"name": "a", "kind": "aux", '
            '"equation": {"type": "number", "value": "ten"}}]}',
            "number expected",
        ),
        (
            '{"moniac_ir": "0.1", "elements": [{"name": "a", "kind": "aux", '
            '"equation": {"type": "lambda"}}]}',
            "not an expression",
        ),
    ],
)
def test_reading_bad_json_says_what_is_wrong(text, match):
    with pytest.raises(ModelError, match=match):
        ir.Model.from_json(text)


def test_every_node_type_survives_json():
    tree = parse_ir("IF_THEN_ELSE(not a < b <= 2, -x ** 2 // 3, WITH_LOOKUP(y, ((0, 1),)))")
    tree = ir.Binary("and", tree, ir.Conditional(ir.Name("c"), ir.Number(1.5), ir.Number(0)))
    model_ir = ir.Model("all", elements=(ir.Element("z", "aux", equation=tree),))
    assert ir.Model.from_json(model_ir.to_json()) == model_ir


def test_save_and_load_json(tmp_path):
    m = mn.load("goodwin_cycle")
    path = tmp_path / "goodwin.json"
    m.save(path)
    again = mn.load(path)
    assert again.path == path.resolve()
    assert again.to_ir() == m.to_ir()
    assert again.experiments == m.experiments
    _same_run(again.run(), m.run())
    assert mn.read_json(path).name == m.name
    with pytest.raises(FileNotFoundError):
        mn.load(tmp_path / "missing.json")


def test_a_model_with_python_functions_cannot_be_saved_as_json(tmp_path):
    m = mn.Model("fn")
    double = mn.vectorize(lambda x: 2 * x, name="double")
    m.aux("y", double(m.const("x", 1)))
    assert m.to_ir()["y"].equation == ir.Call("double", (ir.Name("x"),))
    with pytest.raises(ModelError, match="Python function"):
        m.save(tmp_path / "fn.json")


def test_from_ir_rejects_an_expanded_ir_and_other_objects():
    expanded = mn.load("stock_management").explain(stage="expanded").ir
    with pytest.raises(ModelError, match="expanded IR"):
        mn.from_ir(expanded)
    with pytest.raises(TypeError):
        mn.from_ir(mn.load("bathtub"))  # type: ignore[arg-type]
    bad = ir.Model("t", settings=ir.Settings(stop=math.inf))
    with pytest.raises(ModelError):
        mn.from_ir(bad)


def test_from_ir_builds_a_model_from_scratch():
    model_ir = ir.Model(
        "growth",
        ir.Settings(stop=10, dt=0.5, method="rk4", time_unit="year"),
        (
            ir.Element("x", "stock", equation=ir.Number(1), unit="people"),
            ir.Element(
                "f",
                "flow",
                equation=ir.Binary("*", ir.Name("r"), ir.Name("x")),
                target="x",
                unit="people/year",
            ),
            ir.Element("r", "const", value=0.1, unit="1/year"),
        ),
        {"title": {"en": "Growth"}},
    )
    m = mn.from_ir(model_ir)
    assert m.title == "Growth" and m.method == "rk4"
    assert m.check() == []
    assert m.run()["x"].iloc[-1] == pytest.approx(math.e, rel=1e-5)
    assert m.to_ir() == model_ir


# --------------------------------------------------------------------------
# the writer keeps what the IR holds
# --------------------------------------------------------------------------


def test_writer_keeps_definition_order_digits_and_data_values():
    m = mn.Model("order")
    m.const("third", 1 / 3)
    m.stock("s", "third")
    m.data("d", 2.5)
    m.flow("f", "d", target="s")
    text = m.to_markdown()
    assert "const third = 0.3333333333333333" in text
    assert "data d = 2.5" in text
    assert text.index("const third") < text.index("stock s") < text.index("flow f")
    again = mn.parse(text)
    assert list(again.elements) == list(m.elements)
    assert again.to_ir() == m.to_ir()


@pytest.mark.parametrize("name", mn.library.names())
def test_library_files_keep_their_layout(name):
    model = mn.load(name)
    if model.modules:  # a module is a block of its own, with groups inside it
        assert mn.parse(model.to_text()).to_text() == model.to_text()
        return
    blocks = model.to_text().split("\n\n")[1:]
    kinds = [{line.split()[0] for line in b.splitlines()} for b in blocks]
    assert all(len(k) == 1 for k in kinds)
    assert len({k.pop() for k in kinds}) == len(blocks)


# --------------------------------------------------------------------------
# passes
# --------------------------------------------------------------------------


def test_passes_run_one_after_another():
    m = mn.load("stock_management")
    model_ir = m.compiled.ir
    resolve_names(model_ir)
    expanded = expand_stateful(model_ir)
    order = sort_equations(expanded.model)
    assert isinstance(order, Order)
    assert order.step == tuple(m.compiled.eval_order)
    hidden = [e for e in expanded.model.elements if e.hidden]
    assert {e.owner for e in hidden} == {"acquisitions", "expected_demand"}
    assert [c.function for c in expanded.calls] == ["DELAY_FIXED", "SMOOTH"]
    smooth = expanded.calls[1]
    assert smooth.created == ("__2",) and smooth.result == ir.Name("__2")
    pipeline = expanded.model["__1"].equation
    assert isinstance(pipeline, ir.Call) and pipeline.site == 1
    inflows, outflows = wiring(model_ir)
    assert inflows["net_inventory"] == ["acquisitions"]
    assert outflows["supply_line"] == ["acquisitions"]


def test_every_stock_has_a_rate_in_the_expanded_ir():
    expanded = mn.load("bathtub").explain(stage="expanded").ir
    for e in expanded.elements:
        if e.kind == "stock":
            assert e.rate is not None


def test_a_stateful_call_in_a_chained_comparison_is_expanded_once():
    m = mn.parse("aux x = 0 < SMOOTH(time, 1) < 5\n@sim stop=2")
    calls = m.compiled.expanded.calls
    assert len(calls) == 1
    assert "_F_AND(0 < v___1, v___1 < 5)" in m.source()


def test_random_calls_get_a_site_each():
    m = mn.parse(
        "aux a = RANDOM_UNIFORM(0, 1)\naux b = RANDOM_NORMAL(0, 1, 0, 1) + PINK_NOISE(0, 1, 2)"
    )
    sites = [
        c.site
        for e in m.compiled.expanded.model.elements
        if e.equation is not None
        for c in ir.calls(e.equation)
        if c.site is not None
    ]
    assert sorted(sites) == [1, 2, 3]


def test_random_function_in_an_initial_value_is_an_equation_error():
    with pytest.raises(EquationError, match="RANDOM_UNIFORM"):
        mn.parse("stock s = RANDOM_UNIFORM(0, 1)\nflow f: -> s = 1").run()


@pytest.mark.parametrize(
    "text, error, match",
    [
        ("aux y = MAX((0, 1), 2)", EquationError, "lookup point"),
        ("aux y = WITH_LOOKUP(time, 3)", EquationError, "lookup points"),
        ("const c = WITH_LOOKUP(1, ((0, 0), (1, 1)))", EquationError, "WITH_LOOKUP"),
        ("aux y = __1 * 2", UndefinedNameError, "__1"),
        ("aux y = SMOOTHN(time, 2, 0, 1.5)", EquationError, "positive whole number"),
    ],
)
def test_resolution_errors(text, error, match):
    with pytest.raises(error, match=match):
        _ = mn.parse(text).compiled


@pytest.mark.parametrize(
    "equation, form",
    [
        ("SMOOTH(x, time=3)", "write the arguments in order: SMOOTH(x, 3)"),
        ("SMOOTHI(x, 3, init=0)", "SMOOTHI(x, 3, 0)"),
        ("SMOOTH3(x, delay = 2) + 1", "SMOOTH3(x, 2)"),
        ("DELAYN(x, tau=2, 0, n=3)", "DELAYN(x, 2, 0, 3)"),
        ("DELAY_FIXED(x, 1, x > 0)", "argument 3 (an initial value): x > 0"),
        ("DELAY_FIXED(x, 1, x > 0)", "DELAY_FIXED(x, 1, init)"),
        ("TREND(x, avg=4, 0)", "TREND(x, 4, 0)"),
        ("FORECAST(x, 4, horizon=10)", "FORECAST(x, 4, 10)"),
        ("NPV(x, rate=0.05, 0, 1)", "NPV(x, 0.05, 0, 1)"),
    ],
)
def test_a_comparison_as_a_time_or_initial_value_is_an_equation_error(equation, form):
    with pytest.raises(EquationError, match=re.escape(form)):
        _ = mn.parse(f"const x = 1\naux y = {equation}").compiled


def test_comparisons_stay_legal_as_conditions_inputs_and_in_arithmetic():
    m = mn.parse(
        "const x = 1\naux a = SAMPLE_IF_TRUE(time = 2, x, 0)\naux b = IF_THEN_ELSE(x = 1, 2, 3)"
        "\naux c = SMOOTH(time > 1, 2)\naux d = DELAY1(x, (time = 0) + 1)\n@sim stop=3"
    )
    assert m.run()["a"].tolist() == [0, 0, 1, 1]
    mn.set_lang("ko")
    with pytest.raises(EquationError, match=r"2번째 인수\(시간\).*SMOOTH\(x, 3\)"):
        _ = mn.parse("const x = 1\naux y = SMOOTH(x, time=3)").compiled


def test_wiring_errors():
    with pytest.raises(ModelError, match="nowhere"):
        mn.parse("flow f: -> nowhere = 1").compiled  # noqa: B018
    m = mn.Model("w")
    m.stock("s", 0, inflows=["g"])
    m.aux("g", 1)
    with pytest.raises(ModelError):
        _ = m.compiled


def test_find_loop_names_the_cycle():
    deps = {"a": {"b"}, "b": {"c"}, "c": {"a"}, "d": {"a"}}
    assert find_loop({"a", "b", "c", "d"}, deps) == ["a", "b", "c", "a"]
    assert find_loop({"x"}, {"x": set()}) == ["x"]
    with pytest.raises(AlgebraicLoopError, match=r"y\(…\)|x → y → x|y → x → y"):
        _ = mn.parse("aux x = y\naux y = SMOOTH(time, 1) + x").compiled


def test_inline_conditional_and_logic_generate_the_same_code_as_functions():
    a = mn.parse("aux y = time if time > 1 else 0\naux z = time > 1 and time < 3 or not time")
    b = mn.parse(
        "aux y = IF_THEN_ELSE(time > 1, time, 0)\naux z = OR(AND(time > 1, time < 3), NOT(time))"
    )
    assert a.source() == b.source()


def test_user_trees_and_code_still_accept_python_syntax_trees():
    m = mn.load("population")
    comp = m.compiled
    tree = comp.user_trees["births"]
    assert comp.code(tree) == comp.code(m.to_ir()["births"].equation)


def test_units_are_inferred_on_the_ir():
    m = mn.parse(
        "@sim time_unit=year\nstock s = 1 [people]\nflow f: -> s = s * r [people/year]\n"
        "const r = 0.1 [1/year]\naux a = s * 2\naux b = 3"
    )
    from moniac.core.units import infer_units

    report = infer_units(m.compiled.ir, m.compiled.inflows, m.compiled.outflows)
    assert str(report.inferred["a"]) == "person"
    assert report.inferred["b"] is None
    assert [i.code for i in report.issues] == ["unit_missing", "unit_missing"]


# --------------------------------------------------------------------------
# explain
# --------------------------------------------------------------------------


def test_explain_shows_the_hidden_stocks_of_delays_and_smoothings():
    text = str(mn.load("stock_management").explain())
    assert "Plan of 'stock_management'" in text
    assert "method euler" in text
    stocks = text.split("Stocks")[1].split("Stateful")[0]
    assert "__2 (expected_demand)" in stocks
    assert "SMOOTH(customer_demand, expectation_time)" in text
    assert "__2 (stock)" in text
    assert "DELAY_FIXED(orders, acquisition_delay, initial_demand)" in text
    assert "__1 (pipeline)" in text
    assert "cases/week" in text


def test_explain_lists_every_hidden_stock_of_a_third_order_delay():
    plan = delays_en().explain()
    text = str(plan)
    for name in ("__2_s1", "__2_s2", "__2_s3", "__1"):
        assert f"{name} (delay3)" in text or f"{name} (smooth)" in text
    assert "DELAY3(input, 4)" in text and "DELAY_FIXED(input, 4, 10)" in text
    html = plan._repr_html_()
    assert html.startswith("<div>") and "<table>" in html and "__2_s1" in html


def test_explain_stages_and_language():
    m = mn.load("bathtub")
    ir_text = str(m.explain(stage="ir"))
    assert "IR of 'bathtub'" in ir_text and "INTEG" not in ir_text
    expanded = m.explain(stage="expanded")
    assert "Expanded IR" in str(expanded)
    assert expanded.ir["water"].rate is not None
    assert repr(expanded) == str(expanded)
    mn.set_lang("ko")
    try:
        assert "실행 계획" in str(m.explain())
    finally:
        mn.set_lang("en")
    with pytest.raises(ValueError, match="stage"):
        m.explain(stage="optimized")


def test_explain_shows_inferred_units_in_parentheses():
    k = mn.Model("k", time_unit="year")
    s = k.stock("s", 1, unit="people")
    k.aux("a", mn.smooth(s, 2))
    k.flow("f", "a * 0.1 / 1", target="s", unit="people/year")
    plan = k.explain()
    step = plan.sections[-1]
    units = {row[1]: row[3] for row in step.rows}
    assert units["a"] == "(person)"
    assert units["f"] == "people/year"


def test_explain_of_a_model_without_stocks():
    text = str(mn.parse("aux y = time * 2\n@sim stop=1").explain())
    assert "none" in text


# --------------------------------------------------------------------------
# diff
# --------------------------------------------------------------------------


def test_diff_lists_added_removed_and_changed_elements():
    a = mn.load("population")
    b = a.copy()
    b.set(birth_rate=0.04)
    b.aux("density", "population / 100")
    b.remove("lifetime") if "lifetime" in b else None
    table = mn.diff(a, b)
    assert list(table.columns) == ["kind", "change", "fields", "before", "after"]
    assert table.loc["birth_rate", "change"] == "changed"
    assert table.loc["birth_rate", "fields"] == "value"
    assert table.loc["density", "change"] == "added"
    assert mn.diff(a, a.copy()).empty


def test_diff_ignores_formatting_and_reports_settings():
    a = mn.parse("aux y = (time*2)\n@sim stop=10")
    b = mn.parse("aux y = time * 2\n@sim stop=20")
    table = mn.diff(a, b)
    assert list(table.index) == ["stop"]
    assert table.loc["stop", "kind"] == "setting"
    c = mn.parse("@sim stop=10")
    assert mn.diff(a.to_ir(), c).loc["y", "change"] == "removed"
    with pytest.raises(TypeError):
        mn.diff(a, "not a model")
