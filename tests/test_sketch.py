"""Diagrams in system dynamics notation (the package moniac.viz.sketch)."""

import json
import xml.etree.ElementTree as ET

import pytest

import moniac as mn
from moniac.library import names
from moniac.viz.sketch import Layout, Sketch, model_links, model_loops

SVG = "{http://www.w3.org/2000/svg}"

DEBT = """
---
labels:
  ko: {debt: 부채, new_loans: 신규 대출, interest: 이자, repayment: 상환, loan_size: 대출 규모, interest_rate: 금리, maturity: 만기}
---
stock debt = 100 [만원]
flow new_loans: -> debt = loan_size [만원/년]
flow interest: -> debt = debt * interest_rate [만원/년]
flow repayment: debt -> = debt / maturity [만원/년]
const loan_size = 20 [만원/년]
const interest_rate = 0.05 [1/년]
const maturity = 10 [년]
@sim stop=50 dt=0.25
"""


def groups(svg: str, cls: str):
    root = ET.fromstring(svg)
    return [g for g in root.iter(f"{SVG}g") if cls in g.get("class", "").split()]


def intersect(a, b) -> bool:
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


@pytest.mark.parametrize("name", names())
def test_every_library_model_draws_without_overlaps(name):
    m = mn.load(name)
    sk = m.diagram(positions={}, expand=True)  # every variable, those of modules too
    assert isinstance(sk, Sketch)
    root = ET.fromstring(sk.svg)
    assert root.tag == f"{SVG}svg"
    assert {g.get("data-var") for g in groups(sk.svg, "pipe")} == set(m.flows)
    assert {g.get("data-var") for g in groups(sk.svg, "node")} == set(m.elements)
    links = model_links(m)
    loops = model_loops(m, links)
    for live in (False, True):
        lay = Layout(m, sparks=live, sliders=live, links=links, loops=loops)
        boxes = [n.bbox() for n in lay.nodes.values()]
        clashes = [
            (i, j)
            for i in range(len(boxes))
            for j in range(i + 1, len(boxes))
            if intersect(boxes[i], boxes[j])
        ]
        assert not clashes


def test_links_carry_polarity_and_loops_get_markers():
    m = mn.parse(DEBT)
    sk = m.diagram(positions={})
    links = {(g.get("data-src"), g.get("data-dst")): g for g in groups(sk.svg, "link")}
    sign = lambda g: "".join(t.text for t in g.iter(f"{SVG}text") if "pol" in t.get("class", ""))  # noqa: E731
    assert sign(links[("interest_rate", "interest")]) == "+"
    assert sign(links[("maturity", "repayment")]) == "−"
    assert sign(links[("debt", "repayment")]) == "+"
    assert {g.get("data-loop") for g in groups(sk.svg, "loopmark")} == {"R1", "B1"}


def test_a_run_puts_a_graph_in_every_variable():
    m = mn.parse(DEBT)
    sk = m.diagram(run=True, baseline=m.run({"interest_rate": 0.08}), positions={})
    sparks = {g.get("data-var"): g for g in groups(sk.svg, "spark")}
    assert set(sparks) == {"debt", "new_loans", "interest", "repayment"}
    for g in sparks.values():
        paths = {p.get("class"): p.get("d") for p in g.iter(f"{SVG}path")}
        assert paths["sp-cur"].startswith("M") and paths["sp-base"].startswith("M")
    assert not groups(m.diagram(positions={}).svg, "spark")


def test_labels_follow_the_language():
    m = mn.parse(DEBT)
    assert "부채" in m.diagram(lang="ko", positions={}).svg
    assert ">debt<" in m.diagram(lang="en", positions={}).svg
    assert "maturity" in m.diagram(lang="en", positions={}).svg


def test_positions_are_kept_and_saved_layouts_used(tmp_path):
    path = tmp_path / "household_debt.md"
    path.write_text(DEBT, encoding="utf-8")
    m = mn.load(path)
    sk = m.diagram(positions={"maturity": (900, -300)})
    assert sk.positions["maturity"] == (900.0, -300.0)
    (tmp_path / "household_debt.layout.json").write_text(
        json.dumps({"positions": {"interest_rate": [-400, 250], "nothing": [1, 2]}}),
        encoding="utf-8",
    )
    assert m.diagram().positions["interest_rate"] == (-400.0, 250.0)
    assert m.diagram(positions={}).positions["interest_rate"] != (-400.0, 250.0)


def test_sketch_saves_and_displays(tmp_path):
    sk = mn.load("bathtub").diagram()
    assert sk._repr_svg_() == sk.svg
    sk.save(tmp_path / "d.svg")
    sk.save(tmp_path / "d.html")
    assert (tmp_path / "d.svg").read_text(encoding="utf-8").startswith("<?xml")
    assert "<svg" in (tmp_path / "d.html").read_text(encoding="utf-8")
    ET.fromstring((tmp_path / "d.svg").read_text(encoding="utf-8").split("\n", 1)[1])


def test_causal_loop_diagrams_draw_as_sketches():
    c = mn.cld(
        """
        소득 -> 소비 (+)
        소비 -> 소득 (+)
        금리 -> 투자 (-)
        투자 -> 소득 (+)
        소득 -> 금리 (+, delay)
        """
    )
    sk = c.diagram()
    assert sk.kind == "cld"
    assert {g.get("data-loop") for g in groups(sk.svg, "loopmark")} == {"R1", "B1"}
    assert "<svg" in c._repr_html_() and "mermaid" in c._repr_markdown_()
    assert mn.load("goodwin_cycle").diagram("cld").kind == "cld"


def test_diagram_arguments_are_checked():
    m = mn.load("bathtub")
    with pytest.raises(ValueError):
        m.diagram(style="graphviz")
    with pytest.raises(ValueError):
        m.diagram("tree")
