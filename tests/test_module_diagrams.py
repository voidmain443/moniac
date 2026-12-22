"""Modules in diagrams: one box with ports, and ``expand=`` to show the inside."""

from __future__ import annotations

import xml.etree.ElementTree as ET

import pytest

import moniac as mn

TEXT = """
aux customer = 4 + STEP(4, 5)
module retailer:   # one stage
  input demand = customer
  stock inventory = 12
  flow shipments: inventory -> = MIN(demand, inventory)
  flow arrivals: -> inventory = orders
  aux orders = MAX(0, demand + (12 - inventory) / 4)
  module store:
    stock shelf = 1
    flow restock: -> shelf = orders - shelf
  end
  output orders, inventory
end
module wholesaler from "retailer" (demand = retailer.orders)
stock warehouse = 5
flow delivery: warehouse -> retailer.inventory = retailer.orders / 2
aux total = retailer.inventory + wholesaler.inventory + warehouse
"""


def nodes(svg: str) -> dict[str, str]:
    """The class of every drawn node by its name."""
    root = ET.fromstring(svg)
    return {
        g.get("data-var"): g.get("class").split()[1]
        for g in root.iter("{http://www.w3.org/2000/svg}g")
        if (g.get("class") or "").startswith("node ")
    }


def ports(svg: str, module: str) -> list[str]:
    root = ET.fromstring(svg)
    for g in root.iter("{http://www.w3.org/2000/svg}g"):
        if g.get("data-var") == module:
            return [
                p.get("data-port")
                for p in g.iter("{http://www.w3.org/2000/svg}g")
                if p.get("data-port")
            ]
    raise AssertionError(module)


def test_a_module_is_one_box_with_its_ports():
    m = mn.parse(TEXT)
    d = m.diagram()
    drawn = nodes(d.svg)
    assert drawn == {
        "customer": "aux",
        "retailer": "module",
        "wholesaler": "module",
        "warehouse": "stock",
        "delivery": "flow",
        "total": "aux",
    }
    assert ports(d.svg, "retailer") == ["demand", "orders", "inventory"]
    assert set(d.positions) == set(drawn)
    links = {
        (g.get("data-src"), g.get("data-dst"))
        for g in ET.fromstring(d.svg).iter("{http://www.w3.org/2000/svg}g")
        if g.get("data-src")
    }
    assert links == {
        ("customer", "retailer"),
        ("retailer", "wholesaler"),
        ("retailer", "delivery"),  # its equation reads the module
        ("delivery", "retailer"),  # and it fills a stock of the module
        ("retailer", "total"),
        ("wholesaler", "total"),
        ("warehouse", "total"),
    }


def test_expand_shows_the_inside():
    m = mn.parse(TEXT)
    drawn = nodes(m.diagram(expand="retailer").svg)
    assert drawn["retailer.inventory"] == "stock" and drawn["retailer.shipments"] == "flow"
    assert drawn["retailer.store"] == "module" and drawn["wholesaler"] == "module"
    assert "retailer" not in drawn and "retailer.store.shelf" not in drawn
    inner = nodes(m.diagram(expand=["retailer.store"]).svg)  # opens the module around it too
    assert inner["retailer.store.shelf"] == "stock" and inner["wholesaler"] == "module"
    everything = nodes(m.diagram(expand=True).svg)
    assert set(everything) == set(m.elements)
    assert nodes(m.diagram(expand=m.modules["wholesaler"]).svg)["wholesaler.inventory"] == "stock"
    with pytest.raises(mn.ModelError, match="no module 'retailr'.*'retailer'"):
        m.diagram(expand="retailr")
    mn.set_lang("ko")
    with pytest.raises(mn.ModelError, match="retailr"):
        m.diagram(expand="retailr")


def test_a_model_without_modules_is_drawn_as_before():
    m = mn.load("bathtub")
    assert m.diagram().svg == m.diagram(expand=True).svg
    assert "module" not in nodes(m.diagram().svg).values()
    assert m.diagram(style="mermaid").source == m.diagram(style="mermaid", expand=True).source


def test_a_run_and_the_library_model():
    m = mn.load("solow_population")
    d = m.diagram(run=True, baseline=True)
    assert nodes(d.svg) == {"labour": "module", "economy": "module", "total_output": "aux"}
    assert "Labour force" in d.svg and ports(d.svg, "economy") == ["population_growth"]
    mn.set_lang("ko")
    assert "노동력" in m.diagram().svg
    ET.fromstring(m.diagram(expand="economy", run=True).svg)


def test_the_mermaid_form():
    m = mn.parse(TEXT)
    source = m.diagram(style="mermaid").source
    assert '[["retailer · → demand · orders → · inventory →"]]:::module' in source
    assert "retailer.inventory" not in source
    assert source.count(":::module") == 2
    opened = m.diagram(style="mermaid", expand="retailer", polarity=True).source
    assert '["retailer.inventory"]:::stock' in opened and '[["retailer.store"]]:::module' in opened


HOSTILE = '</text><script>alert(1)</script>"]]\n  click n0 "javascript:alert(1)"\n%%{init: {}}%%'


def test_names_of_modules_and_ports_are_escaped_as_labels_are():
    m = mn.parse(TEXT)
    m.meta = {"labels": {"en": {"retailer": HOSTILE, "wholesaler": "a & b < c"}}}
    svg = m.diagram().svg
    root = ET.fromstring(svg)  # well formed
    assert not list(root.iter("{http://www.w3.org/2000/svg}script"))
    assert "<script" not in svg and "&lt;script&gt;" in svg and "a &amp; b &lt; c" in svg
    source = m.diagram(style="mermaid").source
    line = next(x for x in source.splitlines() if "alert" in x)
    assert source.count("\n") == m.diagram(style="mermaid", expand=None).source.count("\n")
    assert '"]]' not in line[: line.rindex('"]]')] and "<" not in line and "%%{" not in source
    assert "click" not in [x.split()[0] for x in source.splitlines() if x.split()]
    # a port is a name of the model, which cannot hold such text
    for bad in ('a"b', "a<b", "a b", "a\nb"):
        with pytest.raises(mn.MoniacError):
            m.add_module("x", outputs=[bad])
        with pytest.raises(mn.MoniacError):
            m.add_module(bad)


def test_a_wrong_expand_is_the_error_of_a_wrong_argument():
    """`expand=5` raised TypeError from inside the drawing."""
    m = mn.parse("module a:\n  aux x = 1\nend\naux y = a.x")
    for bad in (5, 2.5, [5], object()):
        with pytest.raises(ValueError, match="expand"):
            m.diagram(expand=bad)
    with pytest.raises(ValueError, match="kind"):
        m.diagram(kind="zzz")
    with pytest.raises(mn.ModelError, match="no module 'b'"):
        m.diagram(expand="b")
    assert m.diagram(expand=("a",))._repr_svg_().startswith("<svg")
