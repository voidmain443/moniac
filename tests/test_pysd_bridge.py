"""The PySD bridge: m.to_pysd() gives the model to PySD through XMILE.

The comparisons run only when PySD is installed (pip install "moniac[interop]").
"""

import builtins
import warnings

import numpy as np
import pytest

import moniac as mn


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
    assert seen["text"] == m.to_xmile() and seen["path"].parent.is_dir()
    del loaded
    gc.collect()
    assert not seen["path"].parent.exists()  # the folder goes with the model
    with pytest.raises(RuntimeError):
        m.to_pysd(fail=True)
    assert not seen["path"].parent.exists()
    with pytest.raises(mn.ModelError, match="TANH"):
        mn.load("market_reflexivity").to_pysd()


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


def test_functions_pysd_lacks_are_named_before_pysd_is_called():
    pytest.importorskip("pysd")
    with pytest.raises(mn.ModelError, match="TANH"):
        mn.load("market_reflexivity").to_pysd()
