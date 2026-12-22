"""Rules for modules and macros: LANG-MOD-*, LANG-MACRO-*, IR-MOD-*, SEM-MOD-* and
SEM-MACRO-* of docs/en/spec/."""

from __future__ import annotations

import json
import math
import time
import warnings

import numpy as np
import pandas as pd
import pytest

import moniac as mn
from moniac import ir
from moniac.core.passes import resolve_names

STAGE = """
module {name}:   # one stage of a supply chain
  input demand = {demand} [cases/week]
  stock inventory = 12 [cases]
  stock supply_line = 8 [cases]
  aux expected = SMOOTH(demand, 2) [cases/week]
  aux orders = MAX(0, expected + (12 - inventory) / 4 + (expected * 2 - supply_line) / 4) [cases/week]
  flow arrivals: supply_line -> inventory = supply_line / 2 [cases/week]
  flow ordering: -> supply_line = orders [cases/week]
  flow shipments: inventory -> = MIN(demand, inventory) [cases/week]
  output orders, inventory
end
"""
FLAT_STAGE = """
aux {p}_demand = {demand} [cases/week]
stock {p}_inventory = 12 [cases]
stock {p}_supply_line = 8 [cases]
aux {p}_expected = SMOOTH({p}_demand, 2) [cases/week]
aux {p}_orders = MAX(0, {p}_expected + (12 - {p}_inventory) / 4 + ({p}_expected * 2 - {p}_supply_line) / 4) [cases/week]
flow {p}_arrivals: {p}_supply_line -> {p}_inventory = {p}_supply_line / 2 [cases/week]
flow {p}_ordering: -> {p}_supply_line = {p}_orders [cases/week]
flow {p}_shipments: {p}_inventory -> = MIN({p}_demand, {p}_inventory) [cases/week]
"""
HEAD = "@sim stop=40 dt=0.25 time_unit=week\naux customer = 4 + STEP(4, 5) [cases/week]\n"
STAGES = ["retailer", "wholesaler", "distributor", "factory"]


def chain_text() -> str:
    text, demand = HEAD, "customer"
    for name in STAGES:
        text += STAGE.format(name=name, demand=demand)
        demand = f"{name}.orders"
    return text


def flat_chain() -> mn.Model:
    text, demand = HEAD, "customer"
    for name in STAGES:
        text += FLAT_STAGE.format(p=name, demand=demand)
        demand = f"{name}_orders"
    return mn.parse(text)


class StockManagement(mn.Module):
    """One stage of a supply chain."""

    inputs = ("demand",)
    outputs = ("orders", "inventory")

    def build(self, demand):
        inventory = self.stock("inventory", 12, unit="cases")
        supply = self.stock("supply_line", 8, unit="cases")
        expected = self.aux("expected", mn.smooth(demand, 2), unit="cases/week")
        orders = self.aux(
            "orders",
            mn.maximum(0, expected + (12 - inventory) / 4 + (expected * 2 - supply) / 4),
            unit="cases/week",
        )
        self.flow("arrivals", supply / 2, source=supply, target=inventory, unit="cases/week")
        self.flow("ordering", orders, target=supply, unit="cases/week")
        self.flow("shipments", mn.minimum(demand, inventory), source=inventory, unit="cases/week")


def python_chain() -> mn.Model:
    m = mn.Model("chain", stop=40, dt=0.25, time_unit="week")
    demand = m.aux("customer", 4 + mn.step(4, 5), unit="cases/week")
    for name in STAGES:
        demand = StockManagement(m, name, demand=demand).orders
    return m


def same_numbers(modular, flat, **options) -> None:
    """The columns of ``modular`` are those of ``flat``, with ``_`` for the dots."""
    a, b = modular.run(**options), flat.run(**options)
    assert [c.replace(".", "_") for c in a.columns] == list(b.columns)
    assert np.array_equal(a.to_numpy(), b.to_numpy(), equal_nan=True)


def element(model: mn.Model, name: str) -> ir.Element:
    return next(e for e in model.to_ir().elements if e.name == name)


def error(text: str, kind=mn.MoniacError) -> str:
    with pytest.raises(kind) as caught:
        mn.parse(text).run()
    return str(caught.value)


# --------------------------------------------------------------------------
# modules in SD-Markdown
# --------------------------------------------------------------------------


@pytest.mark.spec("LANG-MOD-1")
def test_a_block_defines_the_elements_of_a_module():
    m = mn.parse("module a:  # the first\n  stock s = 1\n  flow f: -> s = 2\nend\naux y = a.s")
    assert list(m.elements) == ["a.s", "a.f", "y"]
    assert m.elements["a.f"].target == "a.s"
    assert list(m.modules) == ["a"]
    assert m.modules["a"].doc == "the first"
    assert m.run(stop=2)["y"].tolist() == [1, 3, 5]


@pytest.mark.spec("LANG-MOD-1")
def test_a_block_in_a_block_and_a_block_that_goes_on():
    text = """
    module plant:
      module line1:
        stock buffer = 1
      end
      aux twice = line1.buffer * 2
    end
    aux outside = plant.line1.buffer + plant.twice
    module plant:
      aux more = twice + 1
    end
    """
    m = mn.parse(text)
    assert list(m.modules) == ["plant", "plant.line1"]
    assert list(m.elements) == ["plant.line1.buffer", "plant.twice", "outside", "plant.more"]
    assert m.run(stop=1).iloc[0].tolist() == [1, 2, 3, 3]


@pytest.mark.spec("LANG-MOD-1", "LANG-MOD-2", "LANG-MACRO-1")
def test_the_korean_words():
    english = "macro F(x):\n aux y = x * 2\n return y\nend\nmodule a:\n input i = 3\n aux o = F(i)\n output o\nend"
    korean = "매크로 F(x):\n 보조 y = x * 2\n 반환 y\n끝\n모듈 a:\n 입력 i = 3\n 보조 o = F(i)\n 출력 o\n끝"
    assert mn.parse(korean).to_ir() == mn.parse(english).to_ir()
    # the words are names where no block line can be meant
    m = mn.parse(
        "const module = 1\nconst input = 2\nconst end = 3\naux output = module + input + end"
    )
    assert m.run(stop=1)["output"].iloc[0] == 6


@pytest.mark.spec("LANG-MOD-1")
@pytest.mark.parametrize(
    "text,words",
    [
        (
            "const x = 1\nmodule a:\n aux y = 1",
            "line 2: the block 'a' that starts here has no 'end'",
        ),
        ("const x = 1\nend", "line 2: 'end' without"),
        ("module a__b:\n aux x = 1\nend", "line 1: 'a__b' cannot be the name of a module"),
        ("module time:\n aux x = 1\nend", "line 1"),
        ("aux x = 1\nmodule x:\n aux y = 1\nend", "'x' is defined twice (lines 1 and 2)"),
        ("module x:\n aux y = 1\nend\naux x = 1", "'x' is defined twice (lines 1 and 4)"),
        ("dim x: a, b\nmodule x:\n aux y = 1\nend", "x"),
        ("module a:\n aux y = 1\n aux y = 2\nend", "'a.y' is defined twice (lines 2 and 3)"),
    ],
)
def test_blocks_that_are_errors(text, words):
    assert words in error(text)


@pytest.mark.spec("LANG-MOD-1")
def test_settings_and_dimensions_inside_a_block_mean_what_they_mean_outside():
    m = mn.parse("module a:\n @sim stop=3\n dim region: north, south\n aux x[region] = 1\nend")
    assert m.stop == 3
    assert list(m.run().columns) == ["a.x[north]", "a.x[south]"]


@pytest.mark.spec("LANG-MOD-2")
def test_the_equation_of_an_input_is_read_outside_the_module():
    text = """
    const demand = 5
    const scale = 2
    module a:
      const scale = 10
      input demand = demand * scale [cases]   # what the module is given
      aux doubled = demand * scale
      output doubled
    end
    """
    m = mn.parse(text)
    record = m.to_ir().module("a")
    assert (record.inputs, record.outputs) == (("demand",), ("doubled",))
    e = m.elements["a.demand"]
    assert (e.kind, e.equation, e.unit, e.doc) == (
        "aux",
        "demand * scale",
        "cases",
        "what the module is given",
    )
    assert m.elements["a.doubled"].equation == "a.demand * a.scale"
    row = m.run(stop=1).iloc[0]
    assert (row["a.demand"], row["a.doubled"]) == (10, 100)
    # every element of a module can be read from outside, a port or not
    assert mn.parse(text + "\naux y = a.scale").run(stop=1)["y"].iloc[0] == 10


@pytest.mark.spec("LANG-MOD-2")
@pytest.mark.parametrize(
    "text,words",
    [
        ("const x = 1\ninput y = x", "line 2: this line cannot stand outside a module"),
        ("const x = 1\noutput x", "line 2: this line cannot stand outside a module"),
        ("module a:\n aux x = 1\n output y\nend", "'y'"),
        ("module a:\n input x = 1\n input x = 2\nend", "'a.x' is defined twice (lines 2 and 3)"),
        ("module a:\n input x\nend", "line 2"),
    ],
)
def test_ports_that_are_errors(text, words):
    assert words in error(text)


@pytest.mark.spec("LANG-MOD-3")
def test_a_name_is_looked_up_from_the_module_outwards():
    text = """
    const a = 1
    const b = 10
    const c = 100
    module outer:
      const b = 20
      const c = 200
      module inner:
        const c = 300
        aux total = a + b + c
        aux path = inner.c + outer.c + outer.inner.c
      end
      aux total = a + b + c
      stock s = c
      flow f: s -> = 0
    end
    aux total = a + b + c
    """
    m = mn.parse(text)
    assert m.elements["outer.inner.total"].equation == "a + outer.b + outer.inner.c"
    assert m.elements["outer.f"].source == "outer.s"
    row = m.run(stop=1).iloc[0]
    assert row["outer.inner.total"] == 321
    assert row["outer.inner.path"] == 800
    assert row["outer.total"] == 221
    assert row["total"] == 111
    assert row["outer.s"] == 200


@pytest.mark.spec("LANG-MOD-3")
def test_a_name_that_nothing_defines_is_an_error_of_the_model():
    message = error("module a:\n aux x = 1\nend\naux y = a.z", mn.UndefinedNameError)
    assert "'a.z' is not defined (used in 'y')" in message and "'a.x'" in message
    assert "'nothing'" in error("module a:\n aux x = nothing\nend", mn.UndefinedNameError)


@pytest.mark.spec("LANG-MOD-4")
def test_a_path_names_one_variable():
    text = """
    module plant:
      module line1:
        stock buffer = 4
      end
      lookup effect = (0, 0), (10, 20)
    end
    aux y = plant.line1.buffer + plant . effect(plant.line1 . buffer)
    """
    m = mn.parse(text)
    tree = element(m, "y").equation
    names = {n.id for n in ir.walk(tree) if isinstance(n, ir.Name)}
    assert names == {"plant.line1.buffer"}
    assert m.run(stop=1)["y"].iloc[0] == 12
    source = m.source()
    assert "v_plant__line1__buffer" in source
    assert "plant.line1" not in source.replace('"plant.line1', "").replace("'plant.line1", "")


@pytest.mark.spec("LANG-MOD-4", "LANG-MOD-7")
def test_a_flow_names_a_stock_of_a_module_by_its_path():
    text = """
    stock warehouse = 10
    module shop:
      stock shelf = 1
      module back:
        stock store = 0
        flow restock: store -> shelf = 0.5
      end
    end
    flow delivery: warehouse -> shop . back.store = 2
    """
    m = mn.parse(text)
    assert m.elements["delivery"].target == "shop.back.store"
    assert m.elements["shop.back.restock"].target == "shop.shelf"
    row = m.run(stop=2).iloc[-1]
    assert (row["warehouse"], row["shop.back.store"], row["shop.shelf"]) == (6, 3, 2)
    assert mn.parse(m.to_text()).to_ir() == m.to_ir()
    assert "  flow restock: store -> shelf = 0.5" in m.to_text()


@pytest.mark.spec("LANG-MOD-4", "LANG-EXPR-8")
@pytest.mark.parametrize(
    "expr",
    [
        "x.__class__",
        "a.s.__class__",
        "__a.s",
        "(a).s",
        "(a.s).real",
        "ABS(a.s).real",
        "a.s.real()",
        "a.s[0].real",
        "1.real",
        "a.s.__dict__['x']",
        "a . __init__",
    ],
)
def test_an_attribute_is_no_expression(expr):
    text = f"const x = 1\nmodule a:\n stock s = 1\nend\naux y = {expr}"
    with pytest.raises(mn.MoniacError):
        mn.parse(text).run()
    m = mn.Model("python")
    m.const("x", 1)
    with pytest.raises(mn.MoniacError):
        m.aux("y", expr)
        m.run()


@pytest.mark.spec("LANG-MOD-4")
def test_no_attribute_access_reaches_the_generated_code():
    import ast

    m = mn.parse(chain_text() + "\ndim r: n, s\nmodule d:\n aux x[r] = retailer.orders\nend")
    source = m.source()
    assert "v_retailer__orders" in source and "v_d__x" in source
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Attribute):
            base = node
            while isinstance(base, ast.Attribute):
                base = base.value
            # attributes are those of the modules the code imports, never of a variable
            assert isinstance(base, ast.Name) and not base.id.startswith("v_"), ast.dump(node)


@pytest.mark.spec("LANG-MOD-5")
@pytest.mark.parametrize(
    "text,words",
    [
        ("module a:\n aux b = 1\nend\naux a__b = 2", "(lines 2 and 4)"),
        ("aux a__b = 2\nmodule a:\n aux b = 1\nend", "(lines 1 and 3)"),
        ("aux a__ｂ = 2\nmodule a:\n aux b = 1\nend", "(lines 1 and 3)"),
        ("module a:\n aux ｂ = 1\nend\naux a__b = 2", "(lines 2 and 4)"),
        ("module a_:\n aux b = 1\nend\nmodule a:\n aux _b = 2\nend", "(lines 2 and 5)"),
        ("module ａ:\n aux b = 1\nend\naux a__b = 2", "(lines 2 and 4)"),
        ("module a:\n module b:\n  aux c = 1\n end\nend\naux a__b__c = 2", "(lines 3 and 6)"),
        ("aux a__b = 2\nmodule a:\n module b:\n  aux c = 1\n end\nend", "(lines 1 and 3)"),
    ],
)
def test_a_flat_name_cannot_be_defined_a_second_time(text, words):
    with pytest.raises(mn.ParseError, match="defined twice") as caught:
        mn.parse(text)
    assert words in str(caught.value)


@pytest.mark.spec("LANG-MOD-5", "IR-MOD-2")
def test_a_flat_name_cannot_be_defined_a_second_time_in_python_or_in_json():
    for first, second in [("a.b", "a__b"), ("a__b", "a.b"), ("a.b", "a＿＿b"), ("a_.b", "a._b")]:
        m = mn.Model("clash")
        m.add_module("a")
        m.add_module("a_")
        m.aux(first, 1)
        with pytest.raises(mn.ModelError, match="one name"):
            m.aux(second, 2)
    document = json.loads(mn.parse("module a:\n aux b = 1\nend\naux c = 2").to_ir().to_json())
    document["elements"][1]["name"] = "a__b"
    with pytest.raises(mn.MoniacError, match="a__b"):
        ir.Model.from_json(json.dumps(document))
    built = ir.Model.from_json(mn.parse("aux a__b = 1").to_ir().to_json())
    clashing = ir.Model(
        name="x",
        settings=built.settings,
        elements=(*built.elements, ir.Element(name="a.b", kind="aux", equation=ir.Number(1.0))),
        modules=(ir.Module("a"),),
    )
    with pytest.raises(mn.MoniacError, match="a__b"):
        mn.from_ir(clashing)
    with pytest.raises(mn.MoniacError, match="a__b"):
        resolve_names(clashing)


@pytest.mark.spec("LANG-MOD-6")
def test_a_copy_of_a_module_of_the_document():
    text = HEAD + STAGE.format(name="retailer", demand="customer")
    text += 'module wholesaler from "retailer" (demand = retailer.orders)\n'
    text += "module distributor from 'wholesaler' (demand = wholesaler.orders,)\n"
    text += 'module factory from "distributor" (demand = distributor.orders)\n'
    assert mn.parse(text).to_ir().elements == mn.parse(chain_text()).to_ir().elements
    copy = mn.parse(text).to_ir().module("factory")
    assert (copy.inputs, copy.outputs) == (("demand",), ("orders", "inventory"))


@pytest.mark.spec("LANG-MOD-6")
def test_an_argument_replaces_a_constant_or_an_auxiliary():
    text = """
    const fertility = 0.06
    module base:
      const rate = 1
      aux twice = rate * 2
      stock s = 0
      flow f: -> s = twice
      module inner:
        const k = 5
      end
    end
    module a from "base" (rate = fertility * 50)
    module b from "base" (twice = a.twice + 1, inner.k = 7)
    """
    m = mn.parse(text)
    assert m.elements["a.rate"].kind == "aux"
    assert m.elements["a.rate"].equation == "fertility * 50"
    assert m.to_ir().module("a").inputs == ("rate",)
    assert m.to_ir().module("b").inputs == ("twice",)
    assert list(m.modules) == ["base", "base.inner", "a", "a.inner", "b", "b.inner"]
    row = m.run(stop=1).iloc[-1]
    assert (row["base.s"], row["a.s"], row["b.s"], row["b.inner.k"]) == (2, 6, 7, 7)
    for bad in ("(s = 1)", "(f = 1)", "(nothing = 1)", "(rate 1)", "(rate = 1, rate = 2)"):
        with pytest.raises(mn.MoniacError):
            mn.parse(text + f'\nmodule c from "base" {bad}')


@pytest.mark.spec("LANG-MOD-6")
def test_a_model_of_the_library_as_a_module():
    text = '@sim stop=100 dt=0.25 method=rk4\nconst fertility = 0.06\nmodule labour from "population" (birth_rate = fertility * 0.5)'
    m = mn.parse(text)
    alone = mn.load("population")
    assert (m.stop, m.name) == (100, "model")  # settings and title are not taken
    assert "experiments" not in m.meta
    assert [n for n in m.elements if n.startswith("labour.")] == [
        f"labour.{n}" for n in alone.elements
    ]
    assert m.meta["labels"]["ko"]["labour.population"] == "인구"
    assert m.elements["labour.birth_rate"].kind == "aux"
    a, b = m.run(), alone.run()
    assert np.allclose(a["labour.population"], b["population"], rtol=1e-12)


@pytest.mark.spec("LANG-MOD-6")
@pytest.mark.parametrize(
    "source",
    [
        "evil.md",
        "./evil.md",
        "../evil.md",
        "evil",
        "/etc/passwd",
        "population.md",
        "models/population",
        "population/../population",
        "file:///etc/passwd",
        "https://example.com/model.md",
        "",
        "POPULATION",
        "popul\u0430tion",
    ],
)
def test_the_text_in_quotes_is_never_a_path(source, tmp_path, monkeypatch):
    (tmp_path / "evil.md").write_text("```sd\naux x = 1\n```\n", encoding="utf-8")
    (tmp_path / "evil").write_text("aux x = 1\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    opened = []
    real = open

    def spy(file, *args, **kwargs):
        opened.append(str(file))
        return real(file, *args, **kwargs)

    monkeypatch.setattr("builtins.open", spy)
    for text, line in [
        (f'const c = 1\nmodule a from "{source}"', 2),
        (f'```sd\nconst c = 1\nmodule a from "{source}"\n```\n', 3),
    ]:
        with pytest.raises(mn.ParseError, match=f"line {line}: module 'a' from") as caught:
            mn.parse(text)
        assert caught.value.line == line
    path = tmp_path / "main.md"
    path.write_text(f'```sd\nmodule a from "{source}"\n```\n', encoding="utf-8")
    with pytest.raises(mn.ParseError):
        mn.parse_file(path)
    assert not [f for f in opened if "evil" in f or "passwd" in f]


@pytest.mark.spec("LANG-MOD-6")
def test_library_models_that_include_each_other(monkeypatch):
    from moniac import library

    models = {
        "first": 'aux x = 1\nmodule b from "second"',
        "second": 'module c from "third"',
        "third": 'module a from "first"',
    }
    monkeypatch.setattr(library, "names", lambda: list(models))
    monkeypatch.setattr(library, "read", lambda name: models[name])
    began = time.perf_counter()
    with pytest.raises(mn.ModelError) as caught:
        mn.parse('const c = 1\nmodule top from "first"')
    assert time.perf_counter() - began < 1
    assert "first → second → third → first" in str(caught.value)
    with pytest.raises(mn.ModelError, match="first → second → third → first"):
        mn.Model("m").module("top", "first")
    models["third"] = "aux z = 3"
    m = mn.parse('module top from "first"')
    assert list(m.elements) == ["top.x", "top.b.c.z"]


@pytest.mark.spec("LANG-MOD-7")
def test_a_module_is_written_as_a_block_and_reads_back():
    text = chain_text() + "\nmodule plant:\n module line1:\n  stock buffer = 1\n end\nend\n"
    text += "aux total = retailer.inventory + plant.line1.buffer\n"
    text += "module plant:\n aux late = total + line1.buffer\nend\n"
    text += 'module labour from "population" (birth_rate = 0.02 + total / 1e6)\n'
    m = mn.parse(text)
    written = m.to_text()
    assert "from" not in written and "population.md" not in written
    assert written.count("module plant:") == 2
    assert "  input demand = retailer.orders [cases/week]" in written
    assert "  output orders, inventory" in written
    assert "    stock buffer = 1" in written
    again = mn.parse(written)
    assert mn.parse(m.to_markdown()).to_ir() == m.to_ir()
    for part in ("elements", "modules", "macros", "settings"):
        assert getattr(again.to_ir(), part) == getattr(m.to_ir(), part)
    assert again.to_text() == written
    assert np.array_equal(again.run().to_numpy(), m.run().to_numpy())


@pytest.mark.spec("LANG-MOD-7")
def test_python_to_sd_markdown_to_python_keeps_the_modules(tmp_path):
    m = python_chain()
    plant = mn.Module(m, "plant")
    line = mn.Module(plant, "line1")
    line.stock("buffer", 1)
    m.module("labour", "population", birth_rate=m["retailer"].inventory / 400)
    path = tmp_path / "chain.md"
    m.save(path)
    assert (
        "population"
        not in path.read_text(encoding="utf-8").split("```sd")[1].split("module labour")[0]
    )
    again = mn.parse_file(path)
    assert again.to_ir() == m.to_ir()
    assert list(again.modules) == [*STAGES, "plant", "plant.line1", "labour"]
    assert again.modules["factory"].inputs == ("demand",)
    assert again.modules["factory"].outputs == ("orders", "inventory")
    assert np.array_equal(again.run().to_numpy(), m.run().to_numpy())


@pytest.mark.spec("LANG-MOD-7")
def test_every_line_of_a_block_stays_on_its_line():
    m = mn.Model("lines")
    m.add_module("a", doc="first\nmodule evil:\n  aux x = 1")
    m.aux("a.x", 1, unit="u]\nend\naux injected = 1 [v", doc="note\nend\naux injected2 = 2")
    m.add_macro(
        ir.Macro(
            "F",
            ("p",),
            (ir.Element(name="y", kind="aux", equation=ir.Name("p"), doc="d\nend\naux z = 1"),),
            ir.Name("y"),
            doc="about\nend\naux injected3 = 3",
        )
    )
    for name in ("F\nend", "F(x):\nend\naux q = 1\nmacro G", "a b", "a.b", "a__b", "ａ"):
        with pytest.raises(mn.ModelError):  # a name that could leave its line is no name
            m.add_macro(ir.Macro(name, ("p",), (), ir.Name("p")))
        with pytest.raises(mn.ModelError):
            m.add_macro(ir.Macro("G", (name,), (), ir.Name("p")))
        if name != "a.b":  # the path of a module inside the module a
            with pytest.raises(mn.ModelError):
                m.add_module(name)
    for write in (m.to_text, m.to_markdown):  # a unit that leaves its brackets has no form
        with pytest.raises(mn.ModelError, match="the unit of 'a.x', 'u].*same unit"):
            write()
    m["a.x"].element.unit = "u\nend\naux injected = 1\rv"
    written = m.to_text()
    assert len(written.splitlines()) == 10  # settings, the macro's block, the module's block
    again = mn.parse(written)
    assert set(again.elements) == {"a.x"}
    assert list(again.modules) == ["a"]
    assert [e.name for e in again.to_ir().macro("F").elements] == ["y"]


@pytest.mark.spec("LANG-MOD-7")
def test_a_hidden_name_cannot_be_written():
    m = mn.Model("shadow")
    m.const("x", 1)
    m.add_module("a")
    m.const("a.x", 2)
    m.aux("a.y", "x + 1")  # the model's x, which a.x hides inside the block
    assert m.run(stop=1)["a.y"].iloc[0] == 2
    with pytest.raises(mn.ModelError, match="'a.y'.*'x'"):
        m.to_text()


# --------------------------------------------------------------------------
# macros in SD-Markdown
# --------------------------------------------------------------------------

ADJUST = """
macro ADJUST(x, tau):   # a first-order smooth
  stock level = x
  flow change: -> level = (x - level) / tau
  return level
end
"""


@pytest.mark.spec("LANG-MACRO-1", "LANG-MACRO-2")
def test_a_macro_block():
    text = "aux before = ADJUST(time, 2)\n" + ADJUST + "aux after = ADJUST(time, 2)\n"
    m = mn.parse(text)
    macro = m.to_ir().macro("ADJUST")
    assert macro.params == ("x", "tau")
    assert [(e.name, e.kind) for e in macro.elements] == [("level", "stock"), ("change", "flow")]
    assert macro.result == ir.Name("level")
    assert macro.doc == "a first-order smooth"
    df = m.run(stop=5)
    assert df["before"].tolist() == df["after"].tolist()
    written = m.to_text()
    assert written.index("macro ADJUST(x, tau):") < written.index("aux before")
    assert mn.parse(written).to_ir() == m.to_ir()
    assert mn.parse(m.to_markdown()).to_ir() == m.to_ir()


@pytest.mark.spec("LANG-MACRO-1")
@pytest.mark.parametrize(
    "text,words",
    [
        ("macro F(x):\n aux y = x\nend", "line 3: macro 'F' has no 'return' line"),
        ("macro F(x):\n return x\n aux y = x\nend", "line 3"),
        ("macro F(x):\n return x\n return x\nend", "line 3"),
        ("macro F(x):\n aux y = x", "line 1: the block 'F' that starts here has no 'end'"),
        ("macro F(x):\n module a:\n end\n return x\nend", "line 2"),
        ("macro F(x):\n macro G(y):\n return y\n end\n return x\nend", "line 2"),
        (
            "module a:\n macro F(x):\n return x\n end\nend",
            "line 2: this line cannot stand in a module",
        ),
        ("const c = 1\nreturn c", "line 2"),
        ("macro F(x):\n return x + outside\nend\nconst outside = 1\naux y = F(1)", "outside"),
        ("macro F(x):\n lookup g = (0, 0), (1, 1)\n return g(x)\nend\naux y = F(1)", "'g'"),
        ("dim r: a, b\nmacro F(x):\n aux y[r] = x\n return x\nend\naux z = F(1)", "F"),
        ("macro F(x):\n aux y = x[a]\n return y\nend\naux z = F(1)", "F"),
        ("macro F(x, x):\n return x\nend\naux z = F(1, 2)", "'x'"),
        ("macro F(x):\n aux x = 1\n return x\nend\naux z = F(1)", "'x'"),
        ("macro F(x):\n aux y = 1\n aux y = 2\n return y\nend\naux z = F(1)", "'y'"),
        ("macro F(x__y):\n return x__y\nend", "line 1"),
        ("macro F__G(x):\n return x\nend", "line 1"),
        ("macro smooth(x):\n return x\nend\naux z = 1", "'smooth'"),
        ("macro F(x):\n return x\nend\naux F = 1", "'F'"),
        ("macro F(x):\n return x\nend\nmacro F(y):\n return y\nend", "line 4"),
        ("macro time(x):\n return x\nend", "line 1"),
    ],
)
def test_macros_that_are_errors(text, words):
    assert words in error(text)


@pytest.mark.spec("LANG-MACRO-2")
def test_where_a_macro_is_called():
    assert "ADJUST" in error(ADJUST + "aux y = ADJUST(1)")
    assert "ADJUST" in error(ADJUST + "aux y = ADJUST(1, 2, 3)")
    assert "'adjust'" in error(ADJUST + "aux y = adjust(1, 2)", mn.UndefinedNameError)
    for line in ("const c = ADJUST(1, 2)", "stock s = ADJUST(1, 2)\nflow f: -> s = 0"):
        assert "ADJUST" in error(ADJUST + line)
    m = mn.parse(
        ADJUST + "stock s = INTEG(ADJUST(time, 1), 0)\nflow f: -> q = ADJUST(time, 1)\nstock q = 0"
    )
    df = m.run(stop=4)
    assert df["s"].tolist() == df["q"].tolist() == [0, 0, 0, 1, 3]


# --------------------------------------------------------------------------
# the IR
# --------------------------------------------------------------------------


@pytest.mark.spec("IR-MOD-1", "IR-MOD-3", "IR-DOC-3")
def test_modules_and_macros_in_the_json_form():
    jsonschema = pytest.importorskip("jsonschema")
    m = mn.parse(
        ADJUST
        + chain_text()
        + "\naux e = ADJUST(retailer.orders, 3)\nmodule p:\n module q:\n  aux x = 1\n end\nend"
    )
    text = m.to_ir().to_json()
    document = json.loads(text)
    jsonschema.Draft202012Validator(ir.schema()).validate(document)
    assert [x["name"] for x in document["modules"]] == [*STAGES, "p", "p.q"]
    assert document["modules"][0] == {
        "doc": "one stage of a supply chain",
        "inputs": ["demand"],
        "name": "retailer",
        "outputs": ["orders", "inventory"],
    }
    assert document["modules"][-1] == {"name": "p.q"}
    assert [x["name"] for x in document["elements"]][:2] == ["customer", "retailer.demand"]
    macro = document["macros"][0]
    assert (macro["name"], macro["params"]) == ("ADJUST", ["x", "tau"])
    assert [e["name"] for e in macro["elements"]] == ["level", "change"]
    assert macro["result"] == {"type": "name", "id": "level"}
    back = ir.Model.from_json(text)
    assert back == m.to_ir() and back.to_json() == text
    again = mn.from_ir(back)
    assert again.to_ir() == m.to_ir()
    assert np.array_equal(again.run().to_numpy(), m.run().to_numpy())
    plain = json.loads(mn.parse("aux x = 1").to_ir().to_json())
    assert "modules" not in plain and "macros" not in plain


def _document(text: str) -> dict:
    return json.loads(mn.parse(text).to_ir().to_json())


def _refused(document: dict) -> str:
    with pytest.raises(mn.MoniacError) as caught:
        mn.from_ir(ir.Model.from_json(json.dumps(document))).run()
    return str(caught.value)


@pytest.mark.spec("IR-MOD-2")
def test_documents_whose_modules_are_wrong():
    text = "module a:\n input i = 1\n stock s = i\n module b:\n  aux x = 1\n end\n output s\nend"
    good = _document(text)
    tree = good["elements"][1]["equation"]
    assert tree == {"type": "name", "id": "a.i"}  # a path is one name
    assert "attribute" not in json.dumps(ir.schema()["$defs"]["expression"])

    def changed(**fields) -> dict:
        document = json.loads(json.dumps(good))
        document["modules"][0].update(fields)
        return document

    assert "a.b" in _refused({**good, "modules": good["modules"][::-1]})  # the outer one later
    assert "a.b" in _refused({**good, "modules": good["modules"][1:]})
    assert "'a'" in _refused({**good, "modules": [*good["modules"], good["modules"][0]]})
    assert "nothing" in _refused(changed(outputs=["nothing"]))
    assert "nothing" in _refused(changed(inputs=["nothing"]))
    assert "'s'" in _refused(changed(inputs=["s"]))  # an input is an auxiliary
    assert "a__b" in _refused(changed(name="a__b"))
    for name in ("a..b", ".a", "a.", "a.__x", "a.1", "a.if", "a b"):
        document = json.loads(json.dumps(good))
        document["elements"][0]["name"] = name
        _refused(document)
    document = json.loads(json.dumps(good))
    document["elements"].append(
        {"name": "a", "kind": "aux", "equation": {"type": "number", "value": 1}}
    )
    assert "'a'" in _refused(document)
    document = json.loads(json.dumps(good))
    document["elements"].append(
        {"name": "c.x", "kind": "aux", "equation": {"type": "number", "value": 1}}
    )
    assert "c" in _refused(document)  # an element of a module that the document does not list


@pytest.mark.spec("IR-MOD-3")
def test_documents_whose_macros_are_wrong():
    good = _document(ADJUST + "aux y = ADJUST(time, 2)")

    def changed(**fields) -> dict:
        document = json.loads(json.dumps(good))
        document["macros"][0].update(fields)
        return document

    name = {"type": "name", "id": "y"}
    assert "ADJUST" in _refused(changed(result={"type": "name", "id": "y"}))
    assert "ADJUST" in _refused(changed(params=["x"]))
    assert _refused(changed(name="SMOOTH"))
    assert _refused(changed(name="y"))
    assert _refused(changed(params=["x", "x"]))
    assert _refused(changed(params=["x", "__t"]))
    assert _refused(
        changed(elements=[{"name": "level", "kind": "lookup", "points": [[0, 0], [1, 1]]}])
    )
    assert _refused(changed(elements=[{"name": "a.level", "kind": "aux", "equation": name}]))
    assert _refused({**good, "macros": good["macros"] * 2})
    call = {
        "type": "call",
        "func": "ADJUST",
        "args": [{"type": "name", "id": "x"}, {"type": "name", "id": "tau"}],
    }
    assert "ADJUST → ADJUST" in _refused(changed(result=call))


# --------------------------------------------------------------------------
# what modules mean
# --------------------------------------------------------------------------


@pytest.mark.spec("SEM-MOD-1")
@pytest.mark.parametrize("method", ["euler", "rk2", "rk4"])
def test_four_stages_give_the_numbers_of_the_model_written_by_hand(method):
    flat = flat_chain()
    same_numbers(mn.parse(chain_text()), flat, method=method)
    same_numbers(python_chain(), flat, method=method)


@pytest.mark.spec("SEM-MOD-1")
def test_solow_with_population_gives_the_numbers_of_the_model_written_by_hand():
    by_hand = mn.parse(
        """
        @sim start=0 stop=150 dt=0.25 method=rk4 time_unit=year
        stock population = initial_population
        flow births: -> population = population * birth_rate
        flow deaths: population -> = population / lifetime
        aux growth_rate = birth_rate - 1 / lifetime
        aux doubling_time = IF_THEN_ELSE(growth_rate > 0, LN(2) / growth_rate, 0)
        const initial_population = 1000
        const birth_rate = 0.03
        const lifetime = 50
        stock k = initial_capital
        flow investment: -> k = saving_rate * y
        flow dilution: k -> = (depreciation + population_growth) * k
        aux y = productivity * k ^ capital_share
        aux consumption = (1 - saving_rate) * y
        aux output_growth = TREND(y, 1, 0)
        aux k_star = (saving_rate * productivity / (depreciation + population_growth)) ^ (1 / (1 - capital_share))
        const initial_capital = 1
        const saving_rate = 0.2
        const capital_share = 0.3
        const productivity = 1
        const depreciation = 0.05
        aux population_growth = growth_rate
        aux total_output = y * population
        """
    )
    library = mn.load("solow_population")
    python = mn.Model("composed", start=0, stop=150, dt=0.25, method="rk4", time_unit="year")
    labour = python.module("labour", "population")
    python.module("economy", "solow_growth", population_growth=labour.growth_rate)
    python.aux("total_output", python["economy"].y * labour.population)
    for composed in (library, python):
        a, b = composed.run(), by_hand.run()
        assert [c.rpartition(".")[2] for c in a.columns] == list(b.columns)
        assert np.array_equal(a.to_numpy(), b.to_numpy())
        a = composed.run(**{"labour.birth_rate": 0.02, "economy.saving_rate": 0.3})
        b = by_hand.run(birth_rate=0.02, saving_rate=0.3)
        assert np.array_equal(a.to_numpy(), b.to_numpy())
    assert library.run()["economy.k"].iloc[-1] == pytest.approx(5.574, abs=1e-3)


@pytest.mark.spec("SEM-MOD-1", "SEM-DIM-2")
def test_a_module_with_dimensions():
    text = """
    dim region: north, south
    const rate[region] = 0.1, 0.2
    module stockpile:
      input inflow[region] = rate * 10
      stock level[region] = 1, 2
      flow fill[region]: -> level = inflow - level / 5
      aux total = SUM(level[region!])
    end
    aux share[region] = stockpile.level / stockpile.total
    """
    m = mn.parse(text)
    df = m.run(stop=3)
    assert "stockpile.level[south]" in df.columns
    flat = mn.parse(
        text.replace("module stockpile:", "")
        .replace("end", "")
        .replace("stockpile.", "")
        .replace("input", "aux")
    )
    assert np.array_equal(df.to_numpy(), flat.run(stop=3).to_numpy())
    assert mn.parse(m.to_text()).to_ir() == m.to_ir()
    ensemble = m.run(stop=3, **{"rate[north]": np.array([0.1, 0.5])})
    assert ensemble is not None


@pytest.mark.spec("SEM-MOD-2")
def test_a_cycle_between_modules_names_the_paths():
    text = "module a:\n input x = b.y\n aux y = x + 1\nend\nmodule b:\n input x = a.y\n aux y = x * 2\nend"
    message = error(text, mn.AlgebraicLoopError)
    assert "a.x → b.y → b.x → a.y → a.x" in message
    mn.set_lang("ko")
    assert "a.y" in error(text, mn.AlgebraicLoopError)
    mn.set_lang("en")
    fixed = text.replace("aux y = x * 2", "stock y = 1\n flow f: -> y = x")
    assert mn.parse(fixed).run(stop=2)["a.y"].tolist() == [2, 4, 8]
    initial = "module a:\n stock s = b.s\n flow f: -> s = 0\nend\nmodule b:\n stock s = a.s\n flow f: -> s = 0\nend"
    assert "a.s" in error(initial) and "b.s" in error(initial)


# --------------------------------------------------------------------------
# what macros mean
# --------------------------------------------------------------------------


@pytest.mark.spec("SEM-MACRO-1")
def test_a_macro_used_twice_keeps_two_states():
    text = (
        ADJUST
        + """
    aux demand = 100 + STEP(20, 2)
    aux fast = ADJUST(demand, 2)
    aux slow = ADJUST(demand * 2, 8)
    aux fast_ref = SMOOTH(demand, 2)
    aux slow_ref = SMOOTH(demand * 2, 8)
    """
    )
    m = mn.parse(text)
    df = m.run(stop=30, dt=0.25)
    assert np.array_equal(df["fast"], df["fast_ref"])
    assert np.array_equal(df["slow"], df["slow_ref"])
    assert not np.allclose(df["slow"], 2 * df["fast"])
    hidden = [e.name for e in m.explain(stage="expanded").ir.elements if e.name.startswith("__")]
    assert len([n for n in hidden if n.endswith("level")]) == 2
    by_hand = mn.parse(
        """
        aux demand = 100 + STEP(20, 2)
        stock l1 = demand
        flow c1: -> l1 = (demand - l1) / 2
        aux d2 = demand * 2
        stock l2 = d2
        flow c2: -> l2 = (d2 - l2) / 8
        """
    ).run(stop=30, dt=0.25)
    assert np.array_equal(df["fast"], by_hand["l1"])
    assert np.array_equal(df["slow"], by_hand["l2"])


@pytest.mark.spec("SEM-MACRO-1")
def test_a_macro_defined_in_python():
    m = mn.Model("python", stop=30, dt=0.25)

    def adjust(body, x, tau):
        level = body.stock("level", x)
        body.flow("change", (x - level) / tau, target=level)
        return level

    adjust_ = m.macro("ADJUST", adjust, doc="a first-order smooth")
    demand = m.aux("demand", 100 + mn.step(20, 2))
    m.aux("fast", adjust_(demand, 2))
    m.aux("slow", adjust_(demand * 2, 8))
    m.aux("fast_ref", mn.smooth(demand, 2))
    m.aux("slow_ref", mn.smooth(demand * 2, 8))
    text = (
        ADJUST
        + "aux demand = 100 + STEP(20, 2)\naux fast = ADJUST(demand, 2)\naux slow = ADJUST(demand * 2, 8)\naux fast_ref = SMOOTH(demand, 2)\naux slow_ref = SMOOTH(demand * 2, 8)"
    )
    assert m.to_ir().macros == mn.parse(text).to_ir().macros
    assert m.to_ir().elements == mn.parse(text).to_ir().elements
    df = m.run()
    assert np.array_equal(df["fast"], df["fast_ref"])
    assert list(m.macros) == ["ADJUST"]
    assert mn.parse(m.to_text()).to_ir().macros == m.to_ir().macros


@pytest.mark.spec("SEM-MACRO-2")
@pytest.mark.parametrize("method", ["euler", "rk4"])
def test_stocks_flows_and_dimensions_in_a_macro(method):
    text = """
    dim region: north, south
    macro CHAIN(x, tau):
      const half = 0.5
      stock first = x * half
      stock second = INTEG((first - second) / tau, first)
      flow fill: -> first = x / tau
      flow drain: first -> = first / tau
      aux both = first + second
      return both * half
    end
    const input[region] = 4, 8
    aux y[region] = CHAIN(input, 2)
    aux one = CHAIN(4, 2)
    aux two = CHAIN(8, 2)
    """
    df = mn.parse(text).run(stop=6, dt=0.5, method=method)
    assert np.array_equal(df["y[north]"], df["one"])
    assert np.array_equal(df["y[south]"], df["two"])
    by_hand = mn.parse(
        """
        stock first = 4 * 0.5
        stock second = first
        flow fill: -> first = 4 / 2
        flow drain: first -> = first / 2
        flow move: -> second = (first - second) / 2
        aux one = (first + second) * 0.5
        """
    ).run(stop=6, dt=0.5, method=method)
    assert np.allclose(df["one"], by_hand["one"], rtol=1e-13, atol=0)


@pytest.mark.spec("SEM-MACRO-2", "SEM-MOD-1", "SEM-VAL-1", "SEM-VAL-3")
@pytest.mark.parametrize("dims", [False, True], ids=["no dimensions", "dimensions"])
def test_values_are_doubles_and_truth_values_are_one_or_zero(dims):
    sub = "[r]" if dims else ""
    text = f"""
    dim r: a, b
    macro LOGIC(x, z):
      aux truth = (x > 1) + (x > 1 and z == 0) + (not z)
      aux ratio = x / z
      aux power = (-8 * x) ** (1 / 3)
      aux whole = 7 // 2 + x * 0
      return truth
    end
    macro RATIO(x, z):
      return x / z
    end
    macro ROOT(x):
      return (-8 * x) ** (1 / 3)
    end
    macro TRUTH(x):
      return x > 1
    end
    const zero{sub} = 0
    const two{sub} = 2
    module m:
      aux logic{sub} = LOGIC(two, zero)
      aux ratio{sub} = RATIO(two, zero)
      aux root{sub} = ROOT(two / 2)
      aux truth{sub} = TRUTH(two) + (two > 1) + (not zero)
      aux literal{sub} = 7 // 2 + 1 / 2 + zero
      aux int_div{sub} = 1 / (zero + 0)
    end
    """
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)  # NumPy's warnings stay off
        warnings.simplefilter("ignore", mn.SimulationWarning)
        df = mn.parse(text).run(stop=1)
    row = df.iloc[0]
    for column in df.columns:
        assert df[column].dtype == np.float64, column
    key = (lambda n: f"m.{n}[a]") if dims else (lambda n: f"m.{n}")
    assert row[key("logic")] == 3.0
    assert row[key("ratio")] == math.inf
    assert math.isnan(row[key("root")])
    assert row[key("truth")] == 3.0
    assert row[key("literal")] == 3.5
    assert row[key("int_div")] == math.inf


@pytest.mark.spec("SEM-MACRO-3")
def test_macros_that_call_macros_and_functions_with_memory():
    text = (
        ADJUST
        + """
    macro TWICE(x, tau):
      aux first = ADJUST(x, tau)
      return ADJUST(first, tau) + SMOOTH(x, tau) * 0
    end
    aux demand = 100 + STEP(20, 2)
    aux a = TWICE(demand, 3)
    aux b = TWICE(demand, 6)
    aux a_ref = SMOOTH(SMOOTH(demand, 3), 3)
    aux b_ref = SMOOTH(SMOOTH(demand, 6), 6)
    """
    )
    m = mn.parse(text)
    df = m.run(stop=30, dt=0.5)
    assert np.allclose(df["a"], df["a_ref"], rtol=1e-13)
    assert np.allclose(df["b"], df["b_ref"], rtol=1e-13)
    assert mn.parse(m.to_text()).to_ir() == m.to_ir()
    assert m.loops() is not None and m.check() is not None


def _within_a_second(text: str) -> str:
    began = time.perf_counter()
    message = error(text, mn.ModelError)
    assert time.perf_counter() - began < 1
    return message


@pytest.mark.spec("SEM-MACRO-3")
def test_a_macro_that_calls_itself():
    assert "F → F" in _within_a_second("macro F(x):\n return F(x) + 1\nend\naux y = F(1)")
    ring = "macro A(x):\n return B(x)\nend\nmacro B(x):\n aux y = C(x)\n return y\nend\nmacro C(x):\n stock s = INTEG(A(x), 0)\n return s\nend\naux y = B(1)"
    message = _within_a_second(ring)
    assert "A → B → C → A" in message or "B → C → A → B" in message
    # the definitions are checked, called or not
    assert "F → F" in _within_a_second("macro F(x):\n return F(x) + 1\nend\naux y = 1")
    mn.set_lang("ko")
    assert "F → F" in _within_a_second("macro F(x):\n return F(x) + 1\nend\naux y = F(1)")


def _doubling(levels: int) -> str:
    text = "".join(
        f"macro F{i}(x):\n return F{i + 1}(x) + F{i + 1}(x)\nend\n" for i in range(levels)
    )
    return text + f"macro F{levels}(x):\n stock s = INTEG(x, 0)\n return s\nend\naux y = F0(time)\n"


@pytest.mark.spec("SEM-MACRO-3")
def test_an_expansion_that_grows_past_the_limit():
    from moniac.core import macros

    assert (macros.MAX_BODIES, macros.MAX_DEPTH) == (1000, 20)
    message = _within_a_second(_doubling(10))  # 2047 copies
    assert "F1 → F2 → F3" in message and "1000" in message and "20" in message
    _within_a_second(_doubling(60))
    _within_a_second(_doubling(400))
    small = mn.parse(_doubling(8))  # 511 copies
    assert small.run(stop=2)["y"].tolist() == [0, 0, 256]
    deep = "".join(f"macro G{i}(x):\n return G{i + 1}(x)\nend\n" for i in range(25))
    deep += "macro G25(x):\n return x\nend\naux y = G0(1)\n"
    assert "G5 → G6" in _within_a_second(deep)
    shallow = deep.replace("aux y = G0(1)", "aux y = G7(1)")
    assert "G" in _within_a_second(shallow)  # G0 is too deep, called or not
    ok = "".join(f"macro G{i}(x):\n return G{i + 1}(x)\nend\n" for i in range(18))
    ok += "macro G18(x):\n return x + 1\nend\naux y = G0(1)\n"
    assert mn.parse(ok).run(stop=1)["y"].iloc[0] == 2


# --------------------------------------------------------------------------
# the Python API
# --------------------------------------------------------------------------


@pytest.mark.spec("SEM-MOD-1", "IR-MOD-1")
def test_modules_in_python():
    m = python_chain()
    assert list(m.modules) == STAGES
    retailer = m.modules["retailer"]
    assert (
        repr(retailer.orders) == repr(m["retailer.orders"])
        and retailer.orders.name == "retailer.orders"
    )
    assert (retailer.inputs, retailer.outputs) == (("demand",), ("orders", "inventory"))
    assert m["retailer"].name == "retailer" and "inventory" in retailer
    assert m.to_ir().module("retailer").doc == "One stage of a supply chain."
    assert "retailer.inventory" in m.run().columns
    plant = mn.Module(m, "plant")
    line = mn.Module(plant, "line1")
    buffer = line.stock("buffer", 1)
    line.flow("fill", retailer.orders / 10 - buffer / 5, target=buffer)
    assert buffer.name == "plant.line1.buffer"
    assert list(plant.modules) == ["line1"] and plant["line1"].path == "plant.line1"
    assert (
        m.elements["plant.line1.fill"].equation == "retailer.orders / 10 - plant.line1.buffer / 5"
    )
    assert "plant.line1.buffer" in m.run().columns
    for bad in ("a.b", "a__b", "__a", "time", "1a", "retailer"):
        with pytest.raises(mn.MoniacError):
            mn.Module(m, bad)
    with pytest.raises(mn.MoniacError, match="demand"):
        StockManagement(m, "extra")


@pytest.mark.spec("LANG-MOD-6")
def test_a_model_file_as_a_module_comes_from_a_program_only(tmp_path):
    part = mn.parse("@sim stop=99\nconst rate = 0.5\nstock s = 1\nflow f: -> s = rate * s")
    part.save(tmp_path / "part.md")
    part.save(tmp_path / "part.json")
    for source in (tmp_path / "part.md", str(tmp_path / "part.md"), tmp_path / "part.json", part):
        m = mn.Model("whole", stop=2)
        m.const("outside", 1)
        module = m.module("p", source, rate=m["outside"] * 2)
        assert module.inputs == ("rate",) and module.name == "p"
        assert m.run()["p.s"].tolist() == [1, 3, 9]
        written = m.to_text()
        assert "part" not in written and str(tmp_path) not in m.to_markdown()
        assert mn.parse(written).to_ir().elements == m.to_ir().elements
    m = mn.Model("whole")
    for bad in (tmp_path / "missing.md", "missing", 5, None):
        with pytest.raises(mn.MoniacError):
            m.module("q", bad)
    for binding in ({"s": 1}, {"f": 1}, {"nothing": 1}):
        with pytest.raises(mn.MoniacError):
            mn.Model("w").module("q", part, **binding)


# --------------------------------------------------------------------------
# with the functions that keep a belt, a queue, a table or a series (T18)
# --------------------------------------------------------------------------

PLANT = """
@sim stop=10 dt=0.5
const want = 3
module plant:
  lookup curve = (0, 0), (5, 10), (10, 30)
  data orders_in
  aux inverse = LOOKUP_INVERT(curve, want * 4)
  aux area = LOOKUP AREA(curve, 0, time)
  aux earlier = GET DATA AT TIME(orders_in, time - 2)
  aux belt = DELAY CONVEYOR(earlier, 2, 0, 1)
  aux line = QUEUE FIFO(earlier, 3)
  aux guess = ACTIVE INITIAL(belt + level, 7)
  stock level = guess
  flow fill: -> level = belt - line
end
aux outside = LOOKUP_INVERT(plant.curve, 5) + GET_DATA_AT_TIME(plant.orders_in, 1) + plant.belt
"""
FLAT_PLANT = PLANT.replace("module plant:", "").replace("\nend\n", "\n").replace("plant.", "")


def _series():
    import pandas as pd

    return pd.Series([1.0, 2, 4, 8], index=[0, 2, 5, 10])


@pytest.mark.spec("SEM-MOD-1", "LANG-MOD-4", "LANG-MOD-3")
def test_members_read_as_tables_data_belts_and_queues():
    import ast

    m, flat = mn.parse(PLANT), mn.parse(FLAT_PLANT)
    df = m.run(data={"plant.orders_in": _series()})
    want = flat.run(data={"orders_in": _series()})
    assert [c.rpartition(".")[2] for c in df.columns] == list(want.columns)
    assert np.array_equal(df.to_numpy(), want.to_numpy(), equal_nan=True)
    assert m.elements["plant.inverse"].equation == "LOOKUP_INVERT(plant.curve, want * 4)"
    source = m.source()
    for name in ("_lk_plant__curve", "_dy_plant__orders_in", "v_plant__belt", "v_plant__guess"):
        assert name in source
    for node in ast.walk(ast.parse(source)):  # a dot in generated code is never a variable's
        if isinstance(node, ast.Attribute):
            base = node
            while isinstance(base, ast.Attribute):
                base = base.value
            assert isinstance(base, ast.Name), ast.dump(node)
            assert not base.id.startswith(("v_", "_lk_", "_dy_", "plant")), ast.dump(node)
    given = {"run_kwargs": {"data": {"plant.orders_in": _series()}}}
    flat_given = {"run_kwargs": {"data": {"orders_in": _series()}}}
    loops, links = m.loops(**given), m.links(**given)
    assert len(loops) == len(flat.loops(**flat_given))
    assert {(r.source, r.target) for r in links.itertuples()} == {
        (
            f"plant.{r.source}" if r.source != "want" else r.source,
            r.target if r.target == "outside" else f"plant.{r.target}",
        )
        for r in flat.links(**flat_given).itertuples()
    }
    for again in (
        mn.parse(m.to_markdown()),
        mn.parse(m.to_text()),
        mn.from_ir(ir.Model.from_json(m.to_ir().to_json())),
    ):
        assert again.to_ir().elements == m.to_ir().elements
        back = again.run(data={"plant.orders_in": _series()})
        assert np.array_equal(back.to_numpy(), df.to_numpy(), equal_nan=True)
    assert m.explain(stage="expanded") is not None and m.check() is not None


@pytest.mark.spec("LANG-MOD-4", "LANG-EXPR-8")
@pytest.mark.parametrize(
    "expr,ok",
    [
        ("DELAY CONVEYOR(plant.belt, 2, 0)", True),
        ("LOOKUP INVERT(plant . curve, 5)", True),
        ("plant.DELAY CONVEYOR(1, 2, 0)", False),
        ("plant.LOOKUP INVERT(plant.curve, 5)", False),
        ("plant.belt.LOOKUP AREA", False),
        ("DELAY CONVEYOR.x", False),
        ("LOOKUP INVERT(plant.curve, 5).real", False),
        ("QUEUE FIFO.__class__", False),
        ("plant.__class__", False),
        ("plant.belt.__class__", False),
        ("GET DATA AT TIME.__globals__", False),
        ("ACTIVE INITIAL(plant.belt, 1).__class__", False),
    ],
)
def test_names_with_blanks_do_not_reach_into_a_path(expr, ok):
    text = PLANT + f"aux probe = {expr}\n"
    if ok:
        mn.parse(text).run(data={"plant.orders_in": _series()})
        return
    with pytest.raises(mn.MoniacError):
        mn.parse(text).run(data={"plant.orders_in": _series()})


@pytest.mark.spec("LANG-MOD-4")
def test_a_member_called_like_a_function_with_blanks_keeps_its_name():
    # "queue fifo" is a function only as a whole name; a member is no part of it
    m = mn.parse(
        "module delay:\n aux conveyor = 2\n aux fifo = 3\nend\naux y = delay.conveyor + delay . fifo"
    )
    assert {n.id for n in ir.walk(element(m, "y").equation) if isinstance(n, ir.Name)} == {
        "delay.conveyor",
        "delay.fifo",
    }
    assert m.run(stop=1)["y"].iloc[0] == 5


@pytest.mark.spec("LANG-MOD-3")
@pytest.mark.parametrize(
    "line,words",
    [
        (
            "aux bad = LOOKUP_INVERT(plant.belt, 1)",
            "LOOKUP_INVERT() in 'bad' is the name of a lookup, not 'plant.belt'",
        ),
        ("aux bad = GET_DATA_AT_TIME(plant.curve, 1)", "plant.curve"),
        (
            "aux bad = GET_DATA_AT_TIME(plant.belt, 1)",
            "GET_DATA_AT_TIME() in 'bad' is the name of a data variable, not 'plant.belt'",
        ),
        ("aux bad = LOOKUP_AREA(plant.nothing, 0, 1)", "plant.nothing"),
        ("aux bad = plant.curve + 1", "plant.curve"),
        ("module other:\n aux bad = LOOKUP_INVERT(curve, 1)\nend", "'curve'"),
        ("module plant:\n aux bad = LOOKUP_INVERT(belt, 1)\nend", "not 'plant.belt'"),
    ],
)
def test_a_table_or_a_series_is_named_by_its_path(line, words):
    assert words in error(PLANT + line + "\n")


@pytest.mark.spec("SEM-MACRO-3", "SEM-MACRO-1")
def test_two_expansions_of_a_macro_with_a_belt_are_two_belts():
    text = """
    @sim stop=12 dt=0.5
    macro BELT(x, tau):
      aux moved = DELAY CONVEYOR(x, tau, 0)
      aux queued = QUEUE FIFO(moved, 2)
      return queued + ACTIVE INITIAL(moved, 5) * 0
    end
    aux x = 1 + STEP(2, 3)
    aux a = BELT(x, 2)
    aux b = BELT(x * 2, 4)
    aux a_ref = QUEUE FIFO(DELAY CONVEYOR(x, 2, 0), 2)
    aux b_ref = QUEUE FIFO(DELAY CONVEYOR(x * 2, 4, 0), 2)
    """
    m = mn.parse(text)
    df = m.run()
    assert np.array_equal(df["a"], df["a_ref"]) and np.array_equal(df["b"], df["b_ref"])
    assert not np.array_equal(df["a"], df["b"])
    calls = [c.function for c in m.compiled.expanded.calls]
    assert calls.count("DELAY_CONVEYOR") == 4 and calls.count("QUEUE_FIFO") == 4
    assert mn.parse(m.to_text()).to_ir() == m.to_ir()
    assert m.loops() is not None
    for line in ("const c = BELT(1, 2)", "stock s = BELT(1, 2)\nflow f: -> s = 0"):
        assert "BELT" in error(text + line)


TABLES = """
@sim stop=6
lookup curve = (0, 0), (5, 10), (10, 30)
data d
aux x = time
module part:
  lookup inner = (0, 0), (1, 5)
  data series
end
macro INV(tbl, y):
  return LOOKUP_INVERT(tbl, y) + LOOKUP_AREA(tbl, 0, y) + tbl(y)
end
macro AT(when, series):
  return GET_DATA_AT_TIME(series, when)
end
macro OUTER(y, t2):
  return INV(t2, y)
end
"""


@pytest.mark.spec("LANG-MACRO-2")
def test_a_parameter_that_stands_for_a_lookup_or_a_data_variable():
    data = {"d": _series(), "part.series": _series() * 10}
    text = (
        TABLES
        + """
    aux a = INV(curve, 5)
    aux a_ref = LOOKUP_INVERT(curve, 5) + LOOKUP_AREA(curve, 0, 5) + curve(5)
    aux b = AT(time - 1, d)
    aux b_ref = GET_DATA_AT_TIME(d, time - 1)
    aux c = OUTER(2, part.inner) + AT(1, part.series)
    aux c_ref = LOOKUP_INVERT(part.inner, 2) + LOOKUP_AREA(part.inner, 0, 2) + part.inner(2) + GET_DATA_AT_TIME(part.series, 1)
    """
    )
    m = mn.parse(text)
    df = m.run(data=data)
    for name in "abc":
        assert np.array_equal(df[name], df[name + "_ref"]), name
    assert mn.parse(m.to_markdown()).to_ir() == m.to_ir()
    assert m.loops(run_kwargs={"data": data}) is not None
    for line, words in [
        ("aux bad = INV(x, 5)", "argument 1 of INV() in 'bad' is the name of a lookup, not 'x'"),
        ("aux bad = INV(curve + 1, 5)", "curve"),
        ("aux bad = INV(d, 5)", "name of a lookup, not 'd'"),
        # the place of the argument is the place in the call, also when it is not the first
        (
            "aux bad = OUTER(5, x)",
            "argument 2 of OUTER() in 'bad' is the name of a lookup, not 'x'",
        ),
        (
            "aux bad = AT(1, x)",
            "argument 2 of AT() in 'bad' is the name of a data variable, not 'x'",
        ),
        ("aux bad = AT(1, x + 1)", "name of a data variable"),
        ("aux bad = AT(1, curve)", "curve"),
        ("aux bad = AT(curve, d)", "curve"),
        ("macro MIX(t, y):\n return LOOKUP_INVERT(t, y) + t\nend\naux bad = MIX(curve, 1)", "MIX"),
        ("macro MIX(t, y):\n return LOOKUP_INVERT(y + 1, t)\nend\naux bad = MIX(1, 1)", "MIX"),
    ]:
        with pytest.raises(mn.MoniacError) as caught:
            mn.parse(TABLES + line).run(data=data)
        assert words in str(caught.value), line


# --------------------------------------------------------------------------
# a module made with "from" and its later blocks
# --------------------------------------------------------------------------

LABOUR = 'module labour from "population"\n'


def _last(text: str, **kwargs):
    return mn.parse(text + "\n@sim stop=1\n").run(**kwargs).iloc[-1]


@pytest.mark.spec("LANG-MOD-1", "LANG-MOD-3", "LANG-MOD-6")
def test_a_later_block_sees_the_members_that_the_copy_brought():
    """The reader knew the names that the document writes and not those of the copy, so
    `population` in a later block of `labour` was the variable outside."""
    later = "module labour:\n  aux twice = population * 2\nend\n"
    row = _last("aux population = 5\n" + LABOUR + later)
    assert (row["labour.population"], row["labour.twice"]) == (1010.0, 2020.0)
    row = _last(LABOUR + later)  # without the name outside it was "not defined"
    assert row["labour.twice"] == 2020.0
    m = mn.parse("aux population = 5\n" + LABOUR + later)
    assert mn.parse(m.to_markdown()).to_ir().elements == m.to_ir().elements

    # a flow of the later block fills the stock of the module
    row = _last(
        "stock population = 0\nflow other: -> population = 0\n"
        + LABOUR
        + "module labour:\n  flow extra: -> population = 1000\nend\n"
    )
    assert (row["population"], row["labour.population"]) == (0.0, 2010.0)
    m = mn.parse(LABOUR + "module labour:\n  flow leave: population -> = 10\nend\n")
    assert (m.elements["labour.leave"].source, m.elements["labour.leave"].target) == (
        "labour.population",
        None,
    )

    # the copy of a module of the document
    row = _last(
        "const k = 100\nmodule a:\n  const k = 3\n  aux y = k\nend\n"
        'module b from "a"\nmodule b:\n  aux z = k\nend\n'
    )
    assert (row["b.y"], row["b.z"]) == (3.0, 3.0)

    # a module inside the copy, and a name read from the module around a copy that
    # stands further down
    row = _last(
        "module a:\n  module i:\n    const k = 3\n  end\nend\nconst k = 50\n"
        "module b from 'a'\nmodule b:\n  module i:\n    aux z = k\n  end\nend\n"
    )
    assert row["b.i.z"] == 3.0
    row = _last("module a:\n  aux z = b.population\n  module b from 'population'\nend\n")
    assert row["a.z"] == 1010.0


@pytest.mark.spec("LANG-MOD-3", "LANG-MOD-6", "FN-CALL-1")
def test_a_later_block_sees_the_lookups_and_the_data_that_the_copy_brought():
    text = (
        "lookup curve = (0, 0), (10, 100)\ndata series\n"
        "module a:\n  lookup curve = (0, 0), (10, 20)\n  data series\nend\n"
        'module b from "a"\n'
        "module b:\n"
        "  aux called = curve(5)\n"
        "  aux inverse = LOOKUP_INVERT(curve, 10)\n"
        "  aux area = LOOKUP AREA(curve, 0, 10)\n"
        "  aux read = GET DATA AT TIME(series, 1)\n"
        "end\n"
    )
    index = [0.0, 1.0]
    data = {"series": pd.Series([1.0, 2.0], index), "a.series": pd.Series([10.0, 20.0], index)}
    data["b.series"] = pd.Series([100.0, 200.0], index)
    row = _last(text, data=data)
    assert row["b.called"] == 10.0  # 50 from the lookup outside
    assert row["b.inverse"] == 5.0  # 1 from the lookup outside
    assert row["b.area"] == 100.0
    assert row["b.read"] == 200.0


@pytest.mark.spec("LANG-MOD-6", "LANG-DEF-1")
def test_a_later_block_cannot_define_what_the_copy_brought():
    """It replaced the member without a word: `const birth_rate = 0` changed the library
    model, and `aux births = 0` made an auxiliary of a flow."""
    assert _last(LABOUR)["labour.population"] == 1010.0
    cases = [
        ("const birth_rate = 0", "labour.birth_rate"),
        ("aux births = 0", "labour.births"),
        ("stock population = 3", "labour.population"),
        ("lookup births = (0, 0), (1, 1)", "labour.births"),
        ("input birth_rate = 0.5", "labour.birth_rate"),
        ("module births:\n    aux k = 1\n  end", "labour.births"),
    ]
    for line, name in cases:
        with pytest.raises(mn.ParseError) as caught:
            mn.parse(LABOUR + f"module labour:\n  {line}\nend\n")
        assert f"'{name}' is defined twice (lines 1 and 3)" in str(caught.value)
        assert caught.value.line == 3
    # a block inside the block, for a module that the copy brought
    text = "module a:\n  module i:\n    const k = 3\n  end\nend\nmodule b from 'a'\n"
    with pytest.raises(mn.ParseError, match=r"'b\.i\.k' is defined twice \(lines 6 and 9\)"):
        mn.parse(text + "module b:\n  module i:\n    const k = 5\n  end\nend\n")
    with pytest.raises(mn.ParseError, match=r"'b\.k' is defined twice \(lines 2 and 5\)"):
        mn.parse("module b:\n  const k = 3\nend\nmodule b:\n  const k = 50\nend")
    with pytest.raises(mn.ParseError, match="defined twice"):
        mn.parse(LABOUR + LABOUR)

    # the arguments replace, and a later block adds members and ports
    m = mn.parse(
        'module labour from "population" (birth_rate = 0)\n'
        "module labour:\n  output population\n  input extra = 3\n  aux more = births + extra\nend\n"
        "@sim stop=2\n"
    )
    row = m.run().iloc[-1]
    assert (row["labour.population"], row["labour.more"]) == (pytest.approx(960.4), 3.0)
    record = m.module_records["labour"]
    assert (record.inputs, record.outputs) == (("birth_rate", "extra"), ("population",))
    back = mn.parse(m.to_markdown())
    assert back.to_ir().modules == m.to_ir().modules
    assert back.to_ir().elements == m.to_ir().elements


@pytest.mark.spec("LANG-MACRO-1", "FN-CALL-1")
def test_a_lookup_does_not_take_the_calls_of_a_macro():
    """FN-CALL-1 puts a lookup of the model before a built-in function of its name, also
    in the tree of a macro: `ABS(x)` in a macro gave 100 for -3."""
    macro = "macro M(x):\n  return ABS(x)\nend\naux y = M(-3)\n"
    assert _last(macro)["y"] == 3.0
    for lookup in ("lookup ABS = (0, 100), (10, 100)\n", "lookup abs = (0, 1), (1, 1)\n"):
        if "abs" in lookup:  # a lookup is called by its name as written (FN-CALL-1)
            assert _last(lookup + macro)["y"] == 3.0
            continue
        for text in (lookup + macro, macro + lookup):
            with pytest.raises(mn.ModelError) as caught:
                mn.parse(text + "@sim stop=1").run()
            assert "macro 'M'" in str(caught.value) and "lookup named 'ABS'" in str(caught.value)
    two = "macro M(x):\n  return MAX(x, 5)\nend\naux y = M(1)\n"
    with pytest.raises(mn.ModelError, match="lookup named 'MAX'"):
        mn.parse("lookup MAX = (0, 100), (10, 100)\n" + two).run()
    inner = (
        "macro M(x):\n  stock s = MAX(x, 0)\n  flow f: -> s = x\n  return s\nend\naux y = M(1)\n"
    )
    with pytest.raises(mn.ModelError, match="lookup named 'MAX'"):
        mn.parse("lookup MAX = (0, 100), (10, 100)\n" + inner).run()
    # the macro is checked whether it is called or not, and a member of a module is no
    # lookup of that name
    with pytest.raises(mn.ModelError, match="lookup named 'ABS'"):
        mn.parse("lookup ABS = (0, 1), (1, 1)\nmacro M(x):\n  return ABS(x)\nend\naux y = 1").run()
    assert _last("module p:\n  lookup ABS = (0, 100), (10, 100)\nend\n" + macro)["y"] == 3.0
    # through a parameter the macro is given the lookup, and an equation of the document
    # calls the lookup as before
    given = "lookup ABS = (0, 100), (10, 100)\nmacro M(f, x):\n  return f(x)\nend\n"
    row = _last(given + "aux y = M(ABS, 3)\naux z = ABS(3)\n")
    assert (row["y"], row["z"]) == (100.0, 100.0)


@pytest.mark.spec("LANG-MOD-6", "LANG-MOD-3", "FN-CALL-1")
def test_a_lookup_does_not_take_the_calls_of_a_library_model():
    """`lookup LN = ...` in the document gave the library module `population` a doubling
    time of 700 instead of 69.3."""
    lookup = "lookup LN = (0, 7), (10, 7)\n"
    assert _last(LABOUR)["labour.doubling_time"] == pytest.approx(69.3147, abs=1e-4)
    for text, line in ((lookup + LABOUR, 2), (LABOUR + lookup, 1)):
        with pytest.raises(mn.ParseError) as caught:
            mn.parse(text)
        message = str(caught.value)
        assert message.startswith(f"line {line}: ") and caught.value.line == line
        assert "'population' calls LN()" in message and "the lookup 'LN'" in message
    around = "module o:\n  lookup LN = (0, 7), (10, 7)\n  module labour from 'population'\nend\n"
    with pytest.raises(mn.ParseError, match=r"line 3: .*the lookup 'o\.LN'"):
        mn.parse(around)
    with pytest.raises(mn.ParseError, match=r"line 2: .*the lookup 'LN'"):
        mn.parse("module o:\n  module labour from 'population'\nend\n" + lookup)
    # a lookup that the module does not look for: in a module beside it, or its own
    beside = "module o:\n  lookup LN = (0, 7), (10, 7)\nend\n" + LABOUR
    assert _last(beside)["labour.doubling_time"] == pytest.approx(69.3147, abs=1e-4)
    own = LABOUR + "module labour:\n  lookup LN = (0, 7), (10, 7)\n  aux mine = LN(2)\nend\n"
    row = _last(own)
    assert row["labour.doubling_time"] == pytest.approx(69.3147, abs=1e-4)
    assert row["labour.mine"] == 7.0
    # a module of the document and its copy: the author sees both (FN-CALL-1)
    row = _last(lookup + "module a:\n  aux y = LN(2)\nend\nmodule b from 'a'\n")
    assert (row["a.y"], row["b.y"]) == (7.0, 7.0)


@pytest.mark.spec("LANG-MACRO-1")
def test_a_macro_does_not_see_the_name_that_stands_for_its_return():
    """`return __result + x` passed the check, whose own element was called that, and
    failed in the run with "name 'v___result' is not defined"."""
    cases = (("  return __result + x\n", "return"), ("  aux a = __result\n  return a + x\n", "a"))
    for body, owner in cases:
        with pytest.raises(mn.UndefinedNameError) as caught:
            mn.parse("macro M(x):\n" + body + "end\naux y = M(1)\n@sim stop=1").run()
        # the name that the author wrote, and where
        assert f"'__result' is not defined (used in '{owner}')" in str(caught.value)
        assert str(caught.value).startswith("macro 'M': ")
    m = mn.Model("built", stop=1)
    m.aux("y", "M(1)")
    result = ir.Binary("+", ir.Name("__result"), ir.Name("x"))
    m.add_macro(ir.Macro("M", ("x",), (), result))
    with pytest.raises(mn.UndefinedNameError, match="macro 'M'"):
        m.run()


@pytest.mark.spec("LANG-MOD-6", "LANG-DIM-1")
def test_a_dimension_or_a_macro_of_a_copied_model_with_a_name_of_the_document():
    """Equal, it is the same dimension or macro; different, it is an error that names
    the line once; it never replaces the other."""
    regions = "module r from 'regional_migration'\n"
    same = "dim region: capital, provinces\naux x[region] = 1\n"
    m = mn.parse(same + regions + "module q from 'regional_migration'\n")
    assert m.dims["region"].elements == ("capital", "provinces")
    for text, line in (("dim region: a, b\naux x[region] = 1\n\n" + regions, 4),):
        with pytest.raises(mn.DimensionError) as caught:
            mn.parse(text)
        message = str(caught.value)
        assert message.startswith(f"line {line}: dimension 'region'") and "line" not in message[8:]
        assert caught.value.line == line
    with pytest.raises(mn.DimensionError) as caught:
        mn.parse(regions + "dim region: a, b\naux x[region] = 1\n")
    assert str(caught.value).count("line ") == 1 and "'region'" in str(caught.value)
    with pytest.raises(mn.DimensionError) as caught:
        mn.parse("aux region = 1\n" + regions)
    assert str(caught.value).count("line ") == 1

    source = mn.parse("macro M(x):\n  return x + 1\nend\naux y = M(1)")
    other = mn.parse("macro M(x):\n  return x + 2\nend\naux y = M(1)\n@sim stop=1")
    with pytest.raises(mn.ModelError, match="macro 'M' is defined twice"):
        other.module("a", source)
    assert other.run()["y"].iloc[-1] == 3.0  # the macro of the model is as it was
    equal = mn.parse("macro M(x):\n  return x + 1\nend\naux y = M(1)\n@sim stop=1")
    equal.module("a", source)
    equal.module("b", source)
    assert equal.run().iloc[-1].tolist() == [2.0, 2.0, 2.0]
    assert list(equal.macro_records) == ["M"]
