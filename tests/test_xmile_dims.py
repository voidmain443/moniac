"""Dimensions and arrayed variables in the XMILE reader and writer (T10, item 6)."""

import pandas as pd
import pytest

import moniac as mn
from moniac import ir
from moniac.io.pysd import xmile_for_pysd

NS = 'xmlns="http://docs.oasis-open.org/xmile/ns/XMILE/v1.0"'
DIMS = """
  <dimensions>
    <dim name="Region"><elem name="North East"/><elem name="south"/></dim>
    <dim name="age" size="3"/>
  </dimensions>"""


def document(variables: str, dims: str = DIMS) -> str:
    return f"""<xmile version="1.0" {NS}>
  <sim_specs method="Euler"><start>0</start><stop>2</stop><dt>1</dt></sim_specs>{dims}
  <model><variables>{variables}</variables></model>
</xmile>"""


def read(variables: str, dims: str = DIMS, **kwargs) -> mn.Model:
    return mn.read_xmile(document(variables, dims), **kwargs)


def arrayed(tag: str, name: str, body: str, dims: str = "Region") -> str:
    listed = "".join(f'<dim name="{d.strip()}"/>' for d in dims.split(","))
    return f'<{tag} name="{name}"><dimensions>{listed}</dimensions>{body}</{tag}>'


def entries(m: mn.Model, action: str = "skipped") -> list[tuple[str, str]]:
    return [(e["what"], e["name"]) for e in m.meta["import"]["entries"] if e["action"] == action]


def element(m: mn.Model, name: str) -> ir.Element:
    return next(e for e in m.to_ir().elements if e.name == name)


def last(m: mn.Model) -> dict[str, float]:
    return m.run(include_constants=True).iloc[-1].to_dict()


def test_dimensions_have_named_elements_or_a_size():
    m = read(arrayed("aux", "x", "<eqn>1</eqn>", "Region, age"), strict=True)
    assert m.to_ir().dims == (
        ir.Dimension("Region", ("North East", "south")),
        ir.Dimension("age", ("1", "2", "3")),
    )
    assert element(m, "x").dims == ("Region", "age")
    assert last(m)["x[North East,3]"] == 1


def test_arrayed_stocks_flows_and_auxiliaries_with_one_equation_for_all_elements():
    m = read(
        arrayed("stock", "Level", "<eqn>10</eqn><inflow>growth</inflow><units>people</units>")
        + arrayed("flow", "growth", "<eqn>Level[Region] * rate</eqn>")
        + arrayed("aux", "double", "<eqn>2 * level</eqn>")
        + '<aux name="rate"><eqn>0.5</eqn></aux>',
        strict=True,
    )
    assert element(m, "Level").dims == ("Region",) and element(m, "Level").unit == "people"
    # a subscript that names the dimension of the variable is no subscript in moniac
    assert element(m, "growth").equation == ir.Binary("*", ir.Name("Level"), ir.Name("rate"))
    assert element(m, "growth").target == "Level"
    out = last(m)
    assert out["Level[North East]"] == out["Level[south]"] == 22.5
    assert out["double[south]"] == 45


def test_an_element_has_an_equation_of_its_own():
    m = read(
        arrayed(
            "aux",
            "x",
            '<element subscript="North East"><eqn>TIME</eqn></element>'
            '<element subscript="south"><eqn>3</eqn></element>',
        )
        + arrayed(
            "aux",
            "c",
            '<element subscript="south"><eqn>2</eqn></element>'
            '<element subscript="north_east"><eqn>1</eqn></element>',
        )
        + '<aux name="pick"><eqn>x[south] + c["North East"] + x[north_east]</eqn></aux>',
        strict=True,
    )
    x = element(m, "x")
    assert [c.subs for c in x.cases] == [("North East",), ("south",)]
    assert element(m, "c").values == (1.0, 2.0) and element(m, "c").kind == "const"
    assert last(m)["pick"] == 3 + 1 + 2
    listed = read(arrayed("aux", "v", "<eqn>1, 2, 3</eqn>", "age"))  # as PySD's own files do
    assert element(listed, "v").values == (1.0, 2.0, 3.0)


def test_subscripts_stand_in_the_order_of_the_dimensions():
    m = read(
        arrayed("aux", "t", "<eqn>1, 2, 3; 4, 5, 6</eqn>", "Region, age")
        + '<aux name="one"><eqn>t[south, 2]</eqn></aux>'
        + arrayed("aux", "row", "<eqn>t[south, age]</eqn>", "age")
        + arrayed("aux", "col", "<eqn>t[Region, 3]</eqn>"),
        strict=True,
    )
    assert element(m, "one").equation == ir.Subscript(ir.Name("t"), ("south", "2"), ())
    out = last(m)
    assert (out["one"], out["row[1]"], out["col[North East]"], out["col[south]"]) == (5, 4, 3, 6)


@pytest.mark.parametrize(
    "equation, value",
    [
        ("SUM(t[*, *])", 21),
        ("SUM(t)", 21),
        ("SUM(t[south, *])", 15),
        ("SUM(t[Region!, 3])", 9),
        ("MIN(t[*, 2])", 2),
        ("MAX(t)", 6),
        ("MAX(t[south, 1], 2)", 4),
        ("PROD(t[north_east, *])", 6),
        ("MEAN(t[*, *])", 3.5),
        ("SIZE(t[south, *])", 3),
        ("SIZE(t)", 6),
        ("SUM(t[*, *] * 2) / moniac.ELMCOUNT(age)", 14),
    ],
)
def test_the_array_functions(equation, value):
    m = read(
        arrayed("aux", "t", "<eqn>1, 2, 3; 4, 5, 6</eqn>", "Region, age")
        + f'<aux name="y"><eqn>{equation}</eqn></aux>',
        strict=True,
    )
    assert last(m)["y"] == value


@pytest.mark.parametrize(
    "variables, what, name",
    [
        (arrayed("aux", "x", "<eqn>1</eqn>", "nowhere"), "array", "x"),
        (arrayed("aux", "x", "<eqn>1</eqn><eqn>2</eqn>"), "array", "x"),
        (
            arrayed("aux", "x", "<eqn>TIME</eqn><gf><xpts>0,1</xpts><ypts>0,1</ypts></gf>"),
            "array",
            "x",
        ),
        (
            arrayed("aux", "t", "<eqn>1</eqn>") + '<aux name="x"><eqn>t[1 + 1]</eqn></aux>',
            "array",
            "x",
        ),
        (
            arrayed("aux", "t", "<eqn>1</eqn>") + '<aux name="x"><eqn>t[south, 1]</eqn></aux>',
            "array",
            "x",
        ),
        (
            arrayed("aux", "t", "<eqn>1</eqn>") + '<aux name="x"><eqn>t[west]</eqn></aux>',
            "array",
            "x",
        ),
        ('<aux name="t"><eqn>1</eqn></aux><aux name="x"><eqn>t[south]</eqn></aux>', "array", "x"),
    ],
)
def test_arrays_that_moniac_cannot_read_are_left_out_and_reported(variables, what, name):
    m = read(variables + '<aux name="ok"><eqn>1</eqn></aux>')
    assert entries(m) == [(what, name)]
    assert name not in m.elements and "ok" in m.elements
    with pytest.raises(mn.ParseError, match="strict=True"):
        read(variables, strict=True)


def test_an_element_that_two_dimensions_share_cannot_be_picked_by_its_name():
    dims = """<dimensions><dim name="a"><elem name="x"/><elem name="y"/></dim>
      <dim name="b"><elem name="y"/><elem name="z"/></dim></dimensions>"""
    m = read(
        arrayed("aux", "t", "<eqn>1</eqn>", "a, b") + '<aux name="p"><eqn>t[y, z]</eqn></aux>',
        dims,
    )
    assert entries(m) == [("subscript_shared", "p")]
    entry = m.meta["import"]["entries"][0]
    assert "'y'" in mn.io.report.msg_text(entry)
    mn.set_lang("ko")
    assert "'y'" in mn.io.report.msg_text(entry) and "두 차원" in mn.io.report.msg_text(entry)


@pytest.mark.parametrize(
    "variables, dims, message",
    [
        ("", '<dimensions><dim name="a" size="2"/><dim name="A" size="2"/></dimensions>', "twice"),
        (
            "",
            '<dimensions><dim name="a"><elem name="x"/><elem name="X"/></dim></dimensions>',
            "twice",
        ),
        ("", '<dimensions><dim name="a"/></dimensions>', "dimension"),
        (arrayed("aux", "x", '<element subscript="west"><eqn>1</eqn></element>'), DIMS, "west"),
        (
            arrayed("aux", "x", '<element subscript="south, 1"><eqn>1</eqn></element>'),
            DIMS,
            "south, 1",
        ),
        (arrayed("aux", "x", "<eqn>MIN(TIME)</eqn>"), DIMS, "MIN"),
    ],
)
def test_a_broken_dimension_or_part_is_an_error_with_its_place(variables, dims, message):
    with pytest.raises(mn.ParseError, match=message):
        read(variables, dims)


def _pop(*subs: str, reduce: tuple[str, ...] = ()) -> ir.Expr:
    return ir.Subscript(ir.Name("pop"), subs, reduce)


def model_with_parts(table: bool = True) -> mn.Model:
    """A model whose parts name elements with blanks and signs, and whole dimensions."""
    lowest: ir.Expr = ir.Call("VMIN", (_pop("north east", "age", reduce=("age",)),))
    if table:
        points = ir.Points(((0.0, 0.0), (10.0, 5.0)))
        lowest = ir.Binary("+", ir.Call("WITH_LOOKUP", (ir.Name("time"), points)), lowest)
    w = (
        ir.Case(("region", "0-14"), ir.Binary("*", _pop("region", "0-14"), ir.Number(2))),
        ir.Case(("region", "15+"), _pop("region", "old")),
        ir.Case(
            ("north east", "old"),
            ir.Call("SUM", (_pop("region", "age", reduce=("region", "age")),)),
        ),
        ir.Case(("south", "old"), lowest),
    )
    highest = ir.Call("VMAX", (ir.Subscript(ir.Name("w"), ("region", "age"), ("region", "age")),))
    count = ir.Call("ELMCOUNT", (ir.Name("age"),))
    product = ir.Call("PROD", (ir.Subscript(ir.Name("g"), ("age",), ("age",)),))
    both = ("region", "age")
    elements = (
        ir.Element("g", "const", dims=("age",), values=(0.1, 0.2, 0.3), unit="1/year"),
        ir.Element("pop", "stock", dims=both, values=(1.0, 2.0, 3.0, 4.0, 5.0, 6.0), unit="people"),
        ir.Element(
            "growth",
            "flow",
            dims=both,
            equation=ir.Binary("*", ir.Name("pop"), ir.Name("g")),
            target="pop",
        ),
        ir.Element("w", "aux", dims=both, cases=w),
        ir.Element("t", "aux", equation=ir.Binary("+", ir.Binary("+", highest, count), product)),
        ir.Element("p", "aux", equation=_pop("south", "15+")),
    )
    dims = (
        ir.Dimension("region", ("north east", "south")),
        ir.Dimension("age", ("0-14", "15+", "old")),
    )
    return mn.core.lowering.from_ir(ir.Model("parts", ir.Settings(stop=3.0), elements, dims=dims))


def test_a_model_with_parts_reads_back_with_the_same_ir(tmp_path):
    m = model_with_parts()
    text = m.to_xmile(tmp_path / "parts.xmile")
    assert text == m.to_xmile()  # the same model gives the same text
    assert '<element subscript="north east, 0-14" moniac:part="region, 0-14"' in text
    assert "<eqn>MAX(w[*, *]) + moniac.ELMCOUNT(age) + PROD(g[*])</eqn>" in text
    assert '<eqn>pop[south, "15+"]</eqn>' in text
    back = mn.read_xmile(tmp_path / "parts.xmile", strict=True)
    assert back.meta["import"]["entries"] == []
    ours, theirs = m.to_ir(), back.to_ir()
    assert theirs.dims == ours.dims
    tables = [e for e in theirs.elements if e.kind == "lookup"]
    assert len(tables) == 1  # the table inside an equation is a graphical function of its own
    for e in ours.elements:
        if e.name != "w":
            assert next(x for x in theirs.elements if x.name == e.name) == e, e.name
    pd.testing.assert_frame_equal(back.run()[list(m.run().columns)], m.run())
    # without a table inside an equation every element is the same
    m = model_with_parts(table=False)
    back = mn.read_xmile(m.to_xmile(), strict=True)
    assert back.to_ir().elements == m.to_ir().elements and back.to_ir().dims == m.to_ir().dims


def test_other_tools_read_the_parts_as_elements_of_xmile():
    # without moniac's attributes every element still has its equation
    text = model_with_parts().to_xmile()
    import re

    plain = re.sub(r' moniac:(part|eqn)=("[^"]*"|\'[^\']*\')', "", text)
    assert "moniac:part" not in plain
    back = mn.read_xmile(plain, strict=True)
    pd.testing.assert_frame_equal(
        back.run()[list(model_with_parts().run().columns)], model_with_parts().run()
    )
    assert all(len(set(c.subs) & {"region", "age"}) == 0 for c in element(back, "w").cases)


def test_a_stock_with_a_rate_gets_an_arrayed_flow():
    rate = ir.Binary("*", ir.Name("s"), ir.Number(0.5))
    stock = ir.Element("s", "stock", dims=("region",), values=(1.0, 2.0), rate=rate)
    dims = (ir.Dimension("region", ("a", "b")),)
    m = mn.core.lowering.from_ir(ir.Model("t", ir.Settings(stop=2.0), (stock,), dims=dims))
    text = m.to_xmile()
    assert '<flow name="s_net_flow">\n        <dimensions>' in text
    back = mn.read_xmile(text, strict=True)
    pd.testing.assert_frame_equal(back.run()[["s[a]", "s[b]"]], m.run()[["s[a]", "s[b]"]])


def test_names_that_xmile_cannot_tell_apart_are_an_error():
    for dims, first in (
        ({"region": ["a", "A"]}, "a"),
        ({"region": ["a b", "a_b"]}, "a b"),
        ({"region": ["a", "b"], "Region": ["c", "d"]}, "region"),
        ({"x": ["a", "b"]}, "X"),
    ):
        m = mn.Model("t", stop=1)
        for name, elements in dims.items():
            m.dim(name, elements)
        m.const("X", 1, dims=next(iter(dims)))
        with pytest.raises(mn.ModelError, match=f"'{first}'"):
            m.to_xmile()


def test_pysd_gets_marks_that_it_reads_and_initial_values_in_a_variable():
    m = mn.Model("t", stop=2)
    m.dim("region", ["a", "b"])
    m.stock("s", [1, 2], dims="region")
    m.flow("f", "s * 0.5", target="s", dims="region")
    m.aux("total", "SUM(s[region!])")
    text = xmile_for_pysd(m)
    assert "<eqn>SUM(s[region!])</eqn>" in text and "[*]" not in text
    assert '<aux name="s_initial">' in text and "<eqn>s_initial[region]</eqn>" in text
    assert "s_initial" not in m.to_xmile()


# ---- the functions over dimensions of T18 ---------------------------------------------

ARRAY_MODEL = """dim r: a, b, c
dim q: d, e
const x[q, r] = 3, 1, 2; 5, 9, 4
const s[r] = 2, 0, 1
const p[r] = 1, 2, 3
aux chosen[q] = VECTOR_SELECT(s[r!], s[r!] * x[q, r!], -1, 0)
aux order[q, r] = VECTOR_SORT_ORDER(x[q, r!], 1)
aux rank[q, r] = VECTOR_RANK(x[q, r!], 0)
aux share[q, r] = ALLOCATE_BY_PRIORITY(x[q, r!], p, 1, 4)
aux total = SUM(order[q!, r!])
"""


def test_the_vector_functions_read_back_from_moniacs_namespace():
    m = mn.parse(ARRAY_MODEL)
    text = m.to_xmile()
    assert "<eqn>moniac.VECTOR_SELECT(s[*], s[*] * x[q, *], -1, 0)</eqn>" in text
    assert "<eqn>moniac.ALLOCATE_BY_PRIORITY(x[q, *], p[r], 1, 4)</eqn>" in text
    back = mn.read_xmile(text)
    assert back.meta["import"]["entries"] == []
    assert back.to_ir().elements == m.to_ir().elements
    pd.testing.assert_frame_equal(back.run(), m.run())


@pytest.mark.parametrize(
    "equation",
    [
        "VECTOR_SELECT(level[*], level[*], 0, 0)",
        "VECTOR_SORT_ORDER(level, 1)",
        "VECTOR_RANK(level, 1)",
        "ALLOCATE_BY_PRIORITY(level, level, 1, 4)",
        "RANK(level, 1)",  # XMILE's own: the place of one element, not a rank for each
        "DELAY_CONVEYOR(level[south], 2, 0)",
        "QUEUE_FIFO(level[south], 2)",
    ],
)
def test_xmile_has_no_standard_form_of_these_functions(equation):
    # outside moniac's namespace the name belongs to the tool that wrote the file, and
    # its meaning is not moniac's: the file is refused, never read as moniac's function
    level = arrayed("aux", "level", "<eqn>1</eqn>")
    name = equation.split("(")[0]
    with pytest.raises(mn.ParseError, match=f"no function '{name}'"):
        read(level + arrayed("aux", "y", f"<eqn>{equation}</eqn>"))
