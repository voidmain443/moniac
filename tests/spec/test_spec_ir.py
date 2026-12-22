"""Rules of docs/en/spec/ir.md: the JSON form of the model IR, and the page against the
published schema."""

from __future__ import annotations

import dataclasses
import json
import math
import re

import pandas as pd
import pytest
from spec_docs import ROOT, SPEC_EN, SPEC_KO

import moniac as mn
from moniac import ir

SCHEMA_SOURCE = ROOT / "src" / "moniac" / "ir" / "schema.json"
LIBRARY = mn.library.names()


def validator():
    jsonschema = pytest.importorskip("jsonschema")
    return jsonschema.Draft202012Validator(ir.schema())


def document(model: mn.Model) -> dict:
    return json.loads(model.to_ir().to_json())


# --------------------------------------------------------------------------
# the page and the published schema
# --------------------------------------------------------------------------


@pytest.mark.spec("IR-DOC-1")
def test_the_schema_is_published_on_both_sites():
    source = SCHEMA_SOURCE.read_text(encoding="utf-8")
    assert (SPEC_EN / "ir-schema.json").read_text(encoding="utf-8") == source
    assert (SPEC_KO / "ir-schema.json").read_text(encoding="utf-8") == source
    assert json.loads(source) == ir.schema()


def _schema_words() -> set[str]:
    schema = ir.schema()
    words = set(schema["properties"])
    for name, part in schema["$defs"].items():
        if name.endswith("_node"):
            words.add(part["properties"]["type"]["const"])
        else:
            words.add(name)
        for key, prop in part.get("properties", {}).items():
            words.add(key)
            for value in prop.get("enum", []):
                words.add(value)
            for value in prop.get("items", {}).get("enum", []):
                words.add(value)
    return words


@pytest.mark.spec("IR-DOC-1", "IR-SET-1", "IR-ELEM-1", "IR-EXPR-1")
@pytest.mark.parametrize("page", [SPEC_EN / "ir.md", SPEC_KO / "ir.md"], ids=["en", "ko"])
def test_the_page_names_every_part_of_the_schema(page):
    text = page.read_text(encoding="utf-8")
    shown = set(re.findall(r"`([^`]+)`", text))
    missing = sorted(w for w in _schema_words() if w not in shown)
    assert not missing, f"{page.name} does not name {missing}"


@pytest.mark.spec("IR-SET-1", "IR-ELEM-1")
@pytest.mark.parametrize("page", [SPEC_EN / "ir.md", SPEC_KO / "ir.md"], ids=["en", "ko"])
def test_the_tables_of_the_page_list_the_schema_properties(page):
    """Each table of fields lists exactly the properties of the schema, in its order."""
    schema = ir.schema()
    text = page.read_text(encoding="utf-8")
    tables = {
        "document": list(schema["properties"]),
        "settings": list(schema["$defs"]["settings"]["properties"]),
        "element": list(schema["$defs"]["element"]["properties"]),
        "data": list(schema["$defs"]["data"]["properties"]),
    }
    found = []
    for block in re.findall(r"((?:^\|.*\|\n)+)", text, re.M):
        rows = [r for r in block.splitlines()[2:]]
        found.append([re.match(r"\| `([^`]+)`", r).group(1) for r in rows if r.startswith("| `")])
    for name, keys in tables.items():
        assert keys in found, f"no table of the {name} fields on {page.name}"


def _with(model_ir: ir.Model, **changes) -> ir.Model:
    return dataclasses.replace(
        model_ir,
        elements=tuple(
            dataclasses.replace(e, **changes[e.name]) if e.name in changes else e
            for e in model_ir.elements
        ),
    )


# --------------------------------------------------------------------------
# documents
# --------------------------------------------------------------------------


@pytest.mark.spec("IR-DOC-1")
@pytest.mark.parametrize("key", LIBRARY)
def test_every_library_model_validates(key):
    validator().validate(document(mn.load(key)))


@pytest.mark.spec("IR-DOC-1")
def test_documents_with_every_field_validate():
    m = mn.Model("all", stop=2, saveper=1, time_unit="year", title={"en": "All", "ko": "모두"})
    m.stock("s", 1, unit="widget", doc="stock", inflows=["i"], label={"en": "S", "ko": "에스"})
    m.stock("t", 0, net="1")
    m.flow("i", "IF_THEN_ELSE(s > 1, 1, 0) + (1 if not s < 2 else 0)", target="s")
    m.flow("o", "-s ** 2 // 3 % 2", source="s")
    m.const("c", 2.5, unit="1/year")
    m.const("k", "c * 2 and c or 0")
    m.lookup("g", [(0, 0), (1, 1)], extrapolate=True)
    m.aux("w", "WITH_LOOKUP(time, ((0, 0), (1, 1))) + g(1) + 0 <= 1 < 2")
    m.data("d", pd.Series([1.0, 2.0], index=[0, 1]))
    doc = document(m)
    validator().validate(doc)
    validator().validate(json.loads(m.explain(stage="expanded").ir.to_json()))


@pytest.mark.spec("IR-DOC-2")
def test_the_written_form():
    m = mn.parse("stock s [widget] = 1.5  # level\nflow f: -> s = s * 0.1\nconst c = 2")
    text = m.to_ir().to_json()
    raw = json.loads(text)
    assert text.endswith("}\n") and not text.endswith("\n\n")
    assert text.startswith('{\n  "elements": [\n    {\n      "doc": "level",')
    assert '      "equation": {"left": {"id": "s", "type": "name"}, "op": "*", ' in text
    assert list(raw) == sorted(raw)
    for e in raw["elements"]:
        assert list(e) == sorted(e)
        assert not {"inflows", "outflows", "extrapolate", "dims", "label", "owner"} & set(e)
    assert '"부채"' in mn.parse("const 부채 = 1").to_ir().to_json()
    assert (
        mn.parse("lookup g = (0, 1), (0.1, 2)").to_ir().to_json().count("[[0.0, 1.0], [0.1, 2.0]]")
        == 1
    )
    assert ir.Model.from_json(text).to_json() == text


@pytest.mark.spec("IR-DOC-3")
@pytest.mark.parametrize("key", LIBRARY)
def test_reading_back_what_moniac_wrote(key):
    m = mn.load(key)
    model_ir = m.to_ir()
    back = ir.Model.from_json(model_ir.to_json())
    assert back == model_ir
    pd.testing.assert_frame_equal(mn.from_ir(back).run(), m.run())
    assert mn.parse(m.to_text()).to_ir().elements == model_ir.elements


@pytest.mark.spec("IR-DOC-4")
def test_numbers():
    model_ir = mn.parse("const a = 1\nconst b = 1\nconst c = 1\naux y = 2 + 2.0").to_ir()
    model_ir = _with(model_ir, a={"value": math.inf}, b={"value": -math.inf}, c={"value": math.nan})
    text = model_ir.to_json()
    raw = json.loads(text)
    values = {e["name"]: e.get("value") for e in raw["elements"]}
    assert values == {"a": "Infinity", "b": "-Infinity", "c": "NaN", "y": None}
    equation = raw["elements"][3]["equation"]
    assert equation["left"] == {"type": "number", "value": 2}
    assert '"right": {"type": "number", "value": 2.0}' in text
    back = ir.Model.from_json(text)
    assert back.elements[0].value == math.inf and back.elements[1].value == -math.inf
    assert math.isnan(back.elements[2].value)
    assert back.elements[3].equation == model_ir.elements[3].equation
    with pytest.raises(mn.ModelError, match="NaN"):
        mn.from_ir(back)
    mn.from_ir(_with(back, c={"value": 1.0}))


# --------------------------------------------------------------------------
# settings and elements
# --------------------------------------------------------------------------


@pytest.mark.spec("IR-SET-1")
def test_settings():
    raw = document(mn.parse("@sim start=1 stop=9 dt=0.5 saveper=2 method=rk4 unit=year"))
    assert raw["settings"] == {
        "start": 1.0,
        "stop": 9.0,
        "dt": 0.5,
        "saveper": 2.0,
        "method": "rk4",
        "time_unit": "year",
    }
    assert "saveper" not in document(mn.parse("const a = 1"))["settings"]


@pytest.mark.spec("IR-ELEM-1")
def test_fields_by_kind():
    raw = document(
        mn.parse(
            "stock s = 1\nflow f: s -> = 1\naux a = 2\nconst c = 1\nconst k = c * 2\n"
            "lookup g = (0, 0), (1, 1)\ndata d"
        )
    )
    fields = {e["name"]: set(e) - {"name", "kind"} for e in raw["elements"]}
    assert fields == {
        "s": {"equation"},
        "f": {"equation", "source"},
        "a": {"equation"},
        "c": {"value"},
        "k": {"equation"},
        "g": {"points"},
        "d": set(),
    }


@pytest.mark.spec("IR-ELEM-2")
def test_the_order_of_the_elements():
    m = mn.parse("aux z = s\nstock s = 1\nflow f: -> s = 1\naux a = 2")
    assert [e.name for e in m.to_ir().elements] == ["z", "s", "f", "a"]
    assert list(m.run(stop=1).columns) == ["z", "s", "f", "a"]


@pytest.mark.spec("IR-ELEM-2")
def test_names_are_unique():
    model_ir = mn.parse("aux a = 1\naux b = 2").to_ir()
    twice = dataclasses.replace(model_ir, elements=model_ir.elements * 2)
    with pytest.raises(mn.ModelError, match="'a' twice"):
        mn.from_ir(twice)
    with pytest.raises(mn.ModelError, match="'a' twice"):
        mn.ir.Model.from_json(twice.to_json())
    # a name is what it is after NFKC (LANG-LEX-5): a full-width a is the name a, and a
    # second element under it must not take the place of the first without a word
    wide = "\uff41"
    other = dataclasses.replace(model_ir.elements[1], name=wide)
    same = dataclasses.replace(model_ir, elements=(model_ir.elements[0], other))
    with pytest.raises(mn.ModelError, match="twice"):
        mn.from_ir(same)
    with pytest.raises(mn.ModelError, match="twice"):
        mn.ir.Model.from_json(same.to_json())
    assert mn.from_ir(dataclasses.replace(model_ir, elements=(other,))).run(stop=1)["a"][0] == 2


@pytest.mark.spec("IR-ELEM-3")
def test_the_rate_of_a_stock():
    base = mn.parse("stock s = 0\nflow i = 3\nflow o = 1\naux a = 1").to_ir()
    side = mn.from_ir(_with(base, s={"inflows": ("i",), "outflows": ("o",)}))
    assert side.run(stop=1)["s"].tolist() == [0, 2]
    ends = mn.from_ir(_with(base, i={"target": "s"}, o={"source": "s"}))
    assert ends.run(stop=1)["s"].tolist() == [0, 2]
    both = mn.from_ir(_with(base, s={"inflows": ("i",)}, i={"target": "s"}))
    assert both.run(stop=1)["s"].tolist() == [0, 3]  # counted once
    rate = mn.from_ir(_with(base, s={"rate": ir.Number(5)}))
    assert rate.run(stop=1)["s"].tolist() == [0, 5]
    for bad in (
        {"s": {"rate": ir.Number(5), "inflows": ("i",)}},
        {"i": {"target": "a"}},
        {"s": {"inflows": ("a",)}},
    ):
        with pytest.raises(mn.ModelError):
            mn.from_ir(_with(base, **bad)).run(stop=1)


@pytest.mark.spec("IR-ELEM-4")
def test_sd_markdown_to_ir():
    text = """---
id: m
title: T
---
```sd
stock s [widget] = 1  # level
stock t = INTEG(1, 2)
flow f: s -> t = 1
const c = 0.03
const k = c * 2
aux a = c
lookup g = (0, 1), (1, 2)
data d
data e = 4
```"""
    raw = document(mn.parse(text))
    els = {e["name"]: e for e in raw["elements"]}
    assert els["s"] == {
        "name": "s",
        "kind": "stock",
        "equation": {"type": "number", "value": 1},
        "unit": "widget",
        "doc": "level",
    }
    assert set(els["t"]) == {"name", "kind", "rate", "equation"}
    assert (els["f"]["source"], els["f"]["target"]) == ("s", "t")
    assert els["c"]["value"] == 0.03 and "equation" in els["k"] and "equation" in els["a"]
    assert els["g"]["points"] == [[0, 1], [1, 2]]
    assert "data" not in els["d"] and els["e"]["data"] == {"value": 4}
    assert (raw["name"], raw["meta"]) == ("m", {"title": "T"})


@pytest.mark.spec("IR-ELEM-1")
def test_data_with_points():
    m = mn.Model("d", stop=2)
    m.data("d", pd.Series([1.0, 3.0], index=[0, 2]))
    m.aux("y", "d")
    raw = document(m)
    assert raw["elements"][0]["data"] == {"points": [[0, 1], [2, 3]]}
    assert mn.from_ir(ir.Model.from_json(json.dumps(raw))).run()["y"].tolist() == [1, 2, 3]


# --------------------------------------------------------------------------
# expressions
# --------------------------------------------------------------------------


@pytest.mark.spec("IR-EXPR-1")
def test_nine_node_types():
    assert set(ir.NODE_TYPES) == {
        "number",
        "name",
        "subscript",
        "call",
        "unary",
        "binary",
        "compare",
        "conditional",
        "points",
    }
    eq = (
        mn.parse(
            "aux y = -a + MAX(1, 2) * (b if c else 0) ** 2 // 3 % 4 - (a < b <= c)"
            " + WITH_LOOKUP(a, ((0, 0), (1, 1))) + (a and b or not c)"
        )
        .to_ir()
        .elements[0]
        .equation
    )
    seen = {type(node).__name__ for node in ir.walk(eq)}
    assert seen == {
        "Number",
        "Name",
        "Call",
        "Unary",
        "Binary",
        "Compare",
        "Conditional",
        "Points",
    }
    ops = {node.op for node in ir.walk(eq) if isinstance(node, ir.Binary)}
    assert ops == {"+", "-", "*", "**", "//", "%", "and", "or"}
    chain = mn.parse("aux y = a and b and c").to_ir().elements[0].equation
    assert isinstance(chain.left, ir.Binary) and chain.left.op == "and"


@pytest.mark.spec("IR-EXPR-2")
@pytest.mark.parametrize(
    "text",
    [
        "-a ** 2",
        "(-a) ** 2",
        "a - (b - c)",
        "a / (b * c)",
        "2 ** 3 ** 2",
        "(2 ** 3) ** 2",
        "not (a and b)",
        "a if b else c if d else e",
        "(a if b else c) + 1",
        "a < b <= c",
        "MAX(a, -b) + WITH_LOOKUP(a, ((0, 0), (1, 1)))",
    ],
)
def test_every_tree_has_a_text(text):
    tree = mn.parse(f"aux y = {text}").to_ir().elements[0].equation
    again = mn.parse(f"aux y = {tree}").to_ir().elements[0].equation
    assert again == tree


@pytest.mark.spec("IR-EXPR-2")
def test_spellings_give_one_tree():
    a = mn.parse("aux y = a ^ 2 × b ÷ c − d").to_ir().elements[0].equation
    b = mn.parse("aux y = a ** 2 * b / c - d").to_ir().elements[0].equation
    assert a == b


# --------------------------------------------------------------------------
# the expanded IR and versions
# --------------------------------------------------------------------------


@pytest.mark.spec("IR-EXP-1")
def test_the_expanded_ir():
    m = mn.parse(
        "stock s = 1\nflow f: -> s = 1\n"
        "aux y = SMOOTH(time, 2) + RANDOM_UNIFORM(0, 1) + DELAY_FIXED(time, 1, 0)"
    )
    expanded = m.explain(stage="expanded").ir
    hidden = [e for e in expanded.elements if e.name.startswith("__")]
    assert hidden and all(e.owner == "y" for e in hidden)
    assert all(e.rate is not None for e in expanded.elements if e.kind == "stock")
    sites = sorted(
        node.site
        for e in expanded.elements
        for node in ir.walk(e.equation)
        if isinstance(node, ir.Call) and node.site
    )
    assert sites == [1, 2]
    with pytest.raises(mn.ModelError, match="expanded IR"):
        mn.from_ir(expanded)


@pytest.mark.spec("IR-VER-1")
def test_the_version_is_written():
    assert ir.IR_VERSION == "0.2"
    assert document(mn.parse("const a = 1"))["moniac_ir"] == "0.2"


@pytest.mark.spec("IR-VER-2")
@pytest.mark.parametrize(
    "version,ok",
    [("0.2", True), ("0.1", True), ("0.0", True), ("0.3", False), ("1.0", False), ("x", False)],
)
def test_versions_a_reader_accepts(version, ok):
    raw = document(mn.parse("const a = 1"))
    raw["moniac_ir"] = version
    text = json.dumps(raw)
    if ok:
        assert ir.Model.from_json(text).elements[0].name == "a"
    else:
        with pytest.raises(mn.ModelError, match=re.escape(version)):
            ir.Model.from_json(text)


@pytest.mark.spec("IR-DOC-1")
def test_python_functions_are_named_but_not_saved(tmp_path):
    @mn.vectorize
    def twice(x):
        return 2 * x

    m = mn.Model("py", stop=1)
    m.aux("y", twice(m.const("c", 1)))
    equation = document(m)["elements"][1]["equation"]
    assert (equation["type"], equation["func"]) == ("call", "twice")
    for name in ("py.json", "py.md"):
        with pytest.raises(mn.ModelError, match="twice"):
            m.save(tmp_path / name)
