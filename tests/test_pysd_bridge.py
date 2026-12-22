"""The PySD bridge: m.to_pysd() gives the model to PySD through XMILE.

The comparisons run only when PySD is installed (pip install "moniac[interop]").
"""

import builtins
import warnings

import numpy as np
import pytest

import moniac as mn
from moniac.io.pysd import xmile_for_pysd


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
    with pytest.raises(RuntimeError):
        m.to_pysd(fail=True)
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
