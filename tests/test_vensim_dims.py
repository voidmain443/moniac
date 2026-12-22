"""Subscripts of Vensim models become dimensions (T10, item 6).

The reader keeps an equation whose subscripts name the dimensions of its variables as one
equation, and writes every other use of subscripts out over the elements.
"""

import pytest

import moniac as mn
from moniac import ir
from moniac.io.arrays import MAX_ELEMENTS

END = """
INITIAL TIME = 0 ~~|
FINAL TIME = 2 ~~|
TIME STEP = 1 ~~|
SAVEPER = TIME STEP ~~|
"""


def read(text: str, **kwargs) -> mn.Model:
    return mn.read_vensim(text + END, **kwargs)


def entries(m: mn.Model, action: str = "skipped") -> list[tuple[str, str]]:
    return [(e["what"], e["name"]) for e in m.meta["import"]["entries"] if e["action"] == action]


def element(m: mn.Model, name: str) -> ir.Element:
    return next(e for e in m.to_ir().elements if e.name == name)


def last(m: mn.Model) -> dict[str, float]:
    return m.run(include_constants=True).iloc[-1].to_dict()


def test_a_range_becomes_a_dimension_and_a_subscripted_variable_one_variable():
    m = read(
        """
        region: north, south ~~|
        population[region] = INTEG(births[region], 10) ~ people ~ the people of a region |
        births[region] = population[region] * rate ~~|
        rate = 0.5 ~~|
        total = SUM(population[region!]) ~~|
        """,
        strict=True,
    )
    tree = m.to_ir()
    assert tree.dims == (ir.Dimension("region", ("north", "south")),)
    stock = element(m, "population")
    assert (stock.kind, stock.dims, stock.unit) == ("stock", ("region",), "people")
    # subscripts that name the dimensions of the variable are no subscripts in moniac
    assert element(m, "births").equation == ir.Binary("*", ir.Name("population"), ir.Name("rate"))
    assert element(m, "total").equation == ir.Call(
        "SUM", (ir.Subscript(ir.Name("population"), ("region",), ("region",)),)
    )
    out = last(m)
    assert out["population[north]"] == out["population[south]"] == 22.5
    assert out["total"] == 45.0


def test_numbered_ranges_and_ranges_inside_ranges():
    m = read(
        """
        age: (a1-a3), old ~~|
        young: a1, a2 ~~|
        all: young, a3, old ~~|
        x[all] = 1, 2, 3, 4 ~~|
        n = ELMCOUNT(all) ~~|
        """,
        strict=True,
    )
    assert m.to_ir().dims == (ir.Dimension("all", ("a1", "a2", "a3", "old")),)
    assert element(m, "x").values == (1.0, 2.0, 3.0, 4.0)
    assert last(m)["n"] == 4


def test_constants_are_lists_with_commas_and_semicolons():
    m = read(
        """
        row: r1, r2 ~~|
        col: c1, c2, c3 ~~|
        table[row, col] = 1, 2, 3; 4, 5, 6; ~~|
        by row[r1, col] = 1, 2, 3 ~~|
        by row[r2, col] = 4, 5, 6 ~~|
        same[row, col] = 7 ~~|
        """,
        strict=True,
    )
    assert element(m, "table").values == (1.0, 2.0, 3.0, 4.0, 5.0, 6.0)
    assert element(m, "by_row").values == element(m, "table").values
    assert element(m, "table").kind == "const"
    assert last(m)["same[r2,c3]"] == 7
    with pytest.raises(mn.ParseError, match=r"line \d+.*'table'.*6.*5"):
        read("row: r1, r2 ~~|\ncol: c1, c2, c3 ~~|\ntable[row, col] = 1, 2, 3; 4, 5 ~~|")


def test_equations_for_single_elements_become_parts():
    m = read(
        """
        region: north, south ~~|
        base[region] = 1, 2 ~~|
        x[north] = Time ~~|
        x[south] = 2 * base[north] + base[south] ~~|
        """,
        strict=True,
    )
    x = element(m, "x")
    assert [c.subs for c in x.cases] == [("north",), ("south",)]
    assert x.cases[1].equation == ir.Binary(
        "+",
        ir.Binary("*", ir.Number(2), ir.Subscript(ir.Name("base"), ("north",), ())),
        ir.Subscript(ir.Name("base"), ("south",), ()),
    )
    assert last(m)["x[south]"] == 4


def test_the_array_functions_run_over_marked_subscripts():
    m = read(
        """
        row: r1, r2 ~~|
        col: c1, c2, c3 ~~|
        t[row, col] = 1, 2, 3; 4, 5, 6; ~~|
        s[row] = SUM(t[row, col!]) ~~|
        p = PROD(t[row!, col!]) ~~|
        lo[col] = VMIN(t[row!, col]) ~~|
        hi = VMAX(t[r2, col!]) ~~|
        n = ELMCOUNT(col) ~~|
        """,
        strict=True,
    )
    out = last(m)
    assert (out["s[r1]"], out["s[r2]"], out["p"]) == (6, 15, 720)
    assert (out["lo[c1]"], out["lo[c3]"], out["hi"], out["n"]) == (1, 3, 6, 3)


def test_a_subrange_is_written_out_over_its_elements():
    m = read(
        """
        age: young, adult, old ~~|
        grown: adult, old ~~|
        x[age] = 1, 2, 3 ~~|
        y[young] = 0 ~~|
        y[grown] = x[grown] * 10 ~~|
        over grown = SUM(x[grown!]) ~~|
        """,
        strict=True,
    )
    assert m.to_ir().dims == (ir.Dimension("age", ("young", "adult", "old")),)
    assert [c.subs for c in element(m, "y").cases] == [("young",), ("adult",), ("old",)]
    out = last(m)
    assert (out["y[young]"], out["y[adult]"], out["y[old]"], out["over_grown"]) == (0, 20, 30, 5)


def test_a_mapping_by_position_picks_the_element_at_the_same_place():
    m = read(
        """
        from: f1, f2 -> to ~~|
        to: t1, t2 ~~|
        a[from] = 1, 2 ~~|
        b[to] = a[from] * 10 ~~|
        """,
        strict=True,
    )
    out = last(m)
    assert (out["b[t1]"], out["b[t2]"]) == (10, 20)
    listed = read(
        """
        from: f1, f2 -> (to: t2, t1) ~~|
        to: t1, t2 ~~|
        a[from] = 1, 2 ~~|
        b[to] = a[from] * 10 ~~|
        """
    )
    assert entries(listed) == [("mapping", "from"), ("subscript_use", "b")]
    assert "b" not in listed.elements and "a" in listed.elements


def test_except_leaves_parts_out():
    m = read(
        """
        region: north, south, east ~~|
        x[region] :EXCEPT: [south] = 1 ~~|
        x[south] = 5 ~~|
        """,
        strict=True,
    )
    out = last(m)
    assert (out["x[north]"], out["x[south]"], out["x[east]"]) == (1, 5, 1)


def test_a_range_or_an_element_as_a_value_is_the_number_of_the_element():
    m = read(
        """
        region: north, south, east ~~|
        late: south, east ~~|
        place[region] = region ~~|
        of late[late] = late ~~|
        is south[region] = IF THEN ELSE(region = south, 1, 0) ~~|
        """,
        strict=True,
    )
    out = last(m)
    assert [out[f"place[{r}]"] for r in ("north", "south", "east")] == [1, 2, 3]
    assert (out["of_late[south]"], out["of_late[east]"]) == (2, 3)  # the place in the largest range
    assert [out[f"is_south[{r}]"] for r in ("north", "south", "east")] == [0, 1, 0]


def test_a_stock_defined_part_by_part_gets_a_flow_for_its_rates():
    m = read(
        """
        region: north, south ~~|
        s[north] = INTEG(1, 10) ~~|
        s[south] = INTEG(s[north], 20) ~~|
        """
    )
    assert entries(m, "changed") == [("stock_parts", "s")]
    flow = element(m, "s_net_flow")
    assert (flow.kind, flow.target, flow.dims) == ("flow", "s", ("region",))
    out = last(m)
    assert (out["s[north]"], out["s[south]"]) == (12, 41)


@pytest.mark.parametrize(
    "text, what, name",
    [
        ("region: a, b ~~|\nx[a] = 1 ~~|", "subscript_cover", "x"),
        ("region: a, b ~~|\nx[region, region] = 1 ~~|", "subscript_twice", "x"),
        ("region: a, b ~~|\nt[region]((0, 0), (1, 1)) ~~|", "subscript_lookup", "t"),
        ("region: a, b ~~|\nx = region ~~|", "subscript_value", "x"),
        (
            "one: a, b ~~|\ntwo: a, b ~~|\nx[one, two] = 1 ~~|\ny = x[a, b] ~~|",
            "subscript_shared",
            "y",
        ),
        ("one: a, b ~~|\nx[one] = 1 ~~|\ny = x[one] ~~|", "subscript_use", "y"),
    ],
)
def test_what_the_model_cannot_hold_is_left_out_and_reported(text, what, name):
    m = read(text + "\nok = 1 ~~|")
    assert (what, name) in entries(m)
    assert name not in m.elements and "ok" in m.elements
    entry = next(e for e in m.meta["import"]["entries"] if e["what"] == what)
    assert f"'{name}'" in mn.io.report.msg_text(entry)
    with pytest.raises(mn.ParseError, match="strict=True"):
        read(text + "\nok = 1 ~~|", strict=True)
    mn.set_lang("ko")
    try:
        korean = mn.io.report.msg_text(entry)
    finally:
        mn.set_lang("en")
    assert f"'{name}'" in korean and korean != mn.io.report.msg_text(entry)


@pytest.mark.parametrize(
    "text, message",
    [
        ("region: a, b ~~|\nx[region, age] = 1 ~~|", r"line 2: 'age' is not a subscript range"),
        ("region: a, b ~~|\nx[region] = 1 ~~|\nx[region, region] = 2 ~~|", "same subscripts"),
        ("region: a, b, a ~~|\nx[region] = 1 ~~|", r"'region' has the element 'a' twice"),
        ("region: a, b ~~|\nx[region] = 1 ~~|\ny = x[c] ~~|", "'c' is not a subscript range"),
        ("region: a, b ~~|\nregion: c, d ~~|", "twice"),
        ("region: (a1-b3) ~~|\nx[region] = 1 ~~|", "cannot read Vensim equation"),
        (
            "one: a, b ~~|\ntwo: c, d ~~|\nx[one] = 1 ~~|\ny[two] = x[two] ~~|",
            "line 4: 'c' is not an element of 'one'",
        ),
    ],
)
def test_a_wrong_use_of_subscripts_is_an_error_with_its_line(text, message):
    with pytest.raises(mn.ParseError, match=message):
        read(text)


def test_names_of_ranges_and_elements_keep_their_words():
    m = read(
        """
        One Dimensional Subscript: Entry 1, Entry 2 ~~|
        Rate A[One Dimensional Subscript] = 1, 2 ~~|
        Second[One Dimensional Subscript] = Rate A[Entry 2] + Rate A[One Dimensional Subscript] ~~|
        """
    )
    assert m.to_ir().dims == (ir.Dimension("One_Dimensional_Subscript", ("Entry 1", "Entry 2")),)
    assert ("name", "One Dimensional Subscript") in entries(m, "changed")
    assert last(m)["Second[Entry 1]"] == 3


def test_a_range_that_no_variable_has_is_no_dimension():
    m = read("region: a, b ~~|\nother: c, d ~~|\nx[region] = 1 ~~|\nn = ELMCOUNT(other) ~~|")
    assert [d.name for d in m.to_ir().dims] == ["region"]
    assert last(m)["n"] == 2


def test_a_range_may_have_as_many_elements_as_the_limit_and_no_more():
    m = read(f"region: (r1-r{MAX_ELEMENTS}) ~~|\nx[region] = 1 ~~|\nn = ELMCOUNT(region) ~~|")
    assert len(m.to_ir().dims[0].elements) == MAX_ELEMENTS
    with pytest.raises(
        mn.ParseError, match=rf"{MAX_ELEMENTS + 1} elements.*at most {MAX_ELEMENTS}"
    ):
        read(f"region: (r1-r{MAX_ELEMENTS + 1}) ~~|\nx[region] = 1 ~~|")
