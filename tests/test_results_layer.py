"""The results layer: tables in any library, polars and xarray out, grid sweeps, ``rng``."""

from __future__ import annotations

import gc
import inspect
import json
import subprocess
import sys
import textwrap
import warnings
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
import pytest

import moniac as mn
from moniac.core import frames
from moniac.core.seeding import caller_stacklevel, resolve_rng

matplotlib.use("Agg")

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def _pandas_after_each_test():
    yield
    mn.options.reset()
    import matplotlib.pyplot as plt

    plt.close("all")


def _growth():
    m = mn.Model("growth", stop=10, dt=0.5, time_unit="year")
    k = m.stock("capital", 100, unit="USD")
    s = m.const("saving_rate", 0.2, unit="1")
    d = m.const("depreciation", 0.05, unit="1/year")
    y = m.aux("output", 0.3 * k, unit="USD/year")
    m.flow("investment", s * y, target=k, unit="USD/year")
    m.flow("wear", k * d, source=k, unit="USD/year")
    return m


def _noisy():
    return mn.parse(
        "aux n = RANDOM_NORMAL(-10, 10, 0, 1)\nstock s = 0\nflow f: -> s = n\n@sim stop=5 dt=1"
    )


# ----------------------------------------------------------------------------
# mn.options
# ----------------------------------------------------------------------------
def test_options_default_set_and_restore():
    assert mn.options.dataframe == "pandas"
    with mn.options(dataframe="polars") as opts:
        assert opts.dataframe == "polars"
    assert mn.options.dataframe == "pandas"
    mn.options.dataframe = "POLARS"
    assert mn.options.dataframe == "polars"
    assert repr(mn.options) == "mn.options(dataframe='polars')"
    mn.options.reset()
    assert mn.options.dataframe == "pandas"


def test_options_reject_unknown_values_and_names():
    with pytest.raises(ValueError, match="pandas"):
        mn.options.dataframe = "arrow"
    with pytest.raises(TypeError, match="dataframe"):
        with mn.options(colour="red"):
            pass
    with pytest.raises(AttributeError):
        mn.options.colour = "red"  # pyright: ignore[reportAttributeAccessIssue]
    with pytest.raises(ValueError):
        with mn.options(dataframe="polars"):
            mn.options.dataframe = "nope"
    assert mn.options.dataframe == "pandas"


def test_options_need_polars(monkeypatch):
    import importlib.util

    real = importlib.util.find_spec
    monkeypatch.setattr(
        importlib.util, "find_spec", lambda name, *a: None if name == "polars" else real(name, *a)
    )
    with pytest.raises(ImportError, match="moniac\\[polars\\]"):
        mn.options.dataframe = "polars"


# ----------------------------------------------------------------------------
# tables in
# ----------------------------------------------------------------------------
def test_to_pandas_passes_pandas_and_other_objects_through():
    df = pd.DataFrame({"a": [1.0]})
    assert frames.to_pandas(df) is df
    assert frames.to_pandas(None) is None
    assert frames.to_pandas([1, 2]) == [1, 2]
    assert frames.to_pandas(3.0) == 3.0


def test_to_pandas_uses_the_inputs_own_method():
    class Table:
        def to_pandas(self):
            return pd.DataFrame({"year": [2000.0, 2001.0], "gdp": [1.0, 2.0]})

    out = frames.to_pandas(Table())
    assert list(out.index) == [2000.0, 2001.0] and list(out.columns) == ["gdp"]


def test_to_pandas_reads_polars_tables():
    pl = pytest.importorskip("polars")
    out = frames.to_pandas(pl.DataFrame({"gdp": [1.0, 2.0], "time": [0.0, 1.0]}))
    assert out.index.name == "time" and list(out.columns) == ["gdp"]
    out = frames.to_pandas(pl.DataFrame({"year": [2000, 2001], "gdp": [1.0, 2.0]}))
    assert out.index.name == "year"
    single = frames.to_pandas(pl.DataFrame({"gdp": [1.0, 2.0]}))
    assert list(single.columns) == ["gdp"] and isinstance(single.index, pd.RangeIndex)
    series = frames.to_pandas(pl.Series("gdp", [1.0, 2.0]))
    assert isinstance(series, pd.Series) and series.name == "gdp"
    lazy = frames.to_pandas(pl.DataFrame({"time": [0.0], "x": [1.0]}).lazy())
    assert lazy.loc[0.0, "x"] == 1.0
    assert frames.to_pandas(pl.col("x")) is not None  # an expression passes unchanged


def test_to_pandas_reads_pyarrow_tables():
    pa = pytest.importorskip("pyarrow")
    out = frames.to_pandas(pa.table({"time": [0.0, 1.0], "gdp": [1.0, 2.0]}))
    assert out.index.name == "time" and list(out["gdp"]) == [1.0, 2.0]


def test_polars_round_trip_keeps_index_and_attrs():
    pytest.importorskip("polars")
    df = _growth().run()
    back = frames.to_pandas(df.sd.to_polars())
    pd.testing.assert_frame_equal(back, df, check_names=False)
    assert back.attrs["units"] == df.attrs["units"]
    assert back.attrs["time_unit"] == "year"


def test_remembered_attrs_go_with_the_table():
    pytest.importorskip("polars")
    frame = _growth().run().sd.to_polars()
    key = id(frame)
    assert frames.attrs_of(frame) is not None
    del frame
    gc.collect()
    assert key not in frames._ATTRS  # noqa: SLF001 - the registry empties itself


def test_calibrate_with_a_polars_frame_gives_the_pandas_estimates():
    pl = pytest.importorskip("polars")
    m = _growth()
    truth = m.copy().set(saving_rate=0.3).run()
    data = truth[["capital"]].iloc[::4]
    frame = pl.DataFrame({"time": data.index.to_numpy(), "capital": data["capital"].to_numpy()})
    a = mn.calibrate(m, data, {"saving_rate": (0.05, 0.5)})
    b = mn.calibrate(m, frame, {"saving_rate": (0.05, 0.5)})
    assert b.params["saving_rate"] == pytest.approx(a.params["saving_rate"], rel=1e-9)
    assert a.params["saving_rate"] == pytest.approx(0.3, rel=1e-4)


def test_data_variables_lookups_and_fit_take_polars_tables():
    pl = pytest.importorskip("polars")
    m = mn.Model("store", stop=4, time_unit="week")
    demand = m.data("demand")
    on_hand = m.stock("on_hand", 100)
    m.flow("sales", demand, source=on_hand)
    weekly = pl.DataFrame({"time": [0.0, 4.0], "demand": [10.0, 30.0]})
    expected = m.run(data={"demand": pd.Series([10.0, 30.0], index=[0.0, 4.0])})
    pd.testing.assert_frame_equal(m.run(data=weekly), expected)
    m.data("demand", weekly)
    pd.testing.assert_frame_equal(m.run(), expected)
    table = m.lookup("effect", pl.DataFrame({"x": [0.0, 1.0], "y": [0.0, 2.0]}))
    assert m.elements[table].points == ((0.0, 0.0), (1.0, 2.0))
    observed = pl.DataFrame({"time": [0.0, 2.0, 4.0], "on_hand": [100.0, 70.0, 20.0]})
    stats = expected.sd.fit(observed)
    assert stats.loc["on_hand", "n"] == 3


# ----------------------------------------------------------------------------
# polars out
# ----------------------------------------------------------------------------
def test_run_and_analyses_return_polars_under_the_option():
    pl = pytest.importorskip("polars")
    m = _growth()
    with mn.options(dataframe="polars"):
        df = m.run()
        assert isinstance(df, pl.DataFrame) and df.columns[0] == "time"
        assert df.sd.units()["capital"] == "USD"
        assert isinstance(m.loops(), pl.DataFrame)
        assert isinstance(mn.links(m), pl.DataFrame)
        assert isinstance(mn.dt_test(m), pl.DataFrame)
        assert isinstance(mn.extreme_conditions(m), pl.DataFrame)
        assert isinstance(mn.sample({"saving_rate": ("uniform", 0, 1)}, 4), pl.DataFrame)
        fit = mn.calibrate(m, m.run(), {"saving_rate": (0.05, 0.5)})
        assert isinstance(fit.simulated, pd.DataFrame)  # kept inside the result: pandas
        assert fit.params["saving_rate"] == pytest.approx(0.2, rel=1e-6)
        best = mn.optimize(m, "final:capital", {"saving_rate": (0.1, 0.3)}, maximize=True)
        assert best.params["saving_rate"] == pytest.approx(0.3, rel=1e-3)
        sim = m.simulator()
        assert isinstance(sim.run_to_end(), pl.DataFrame)
        assert isinstance(sim.history, pl.DataFrame) and isinstance(sim.changes, pl.DataFrame)
        exp = mn.Experiment(m).add("thrifty", saving_rate=0.3).run()
        assert isinstance(exp.table(), pl.DataFrame)
    assert isinstance(m.run(), pd.DataFrame)


def test_ensemble_tables_follow_the_option():
    pl = pytest.importorskip("polars")
    ens = _growth().run(saving_rate=[0.1, 0.2, 0.3])
    with mn.options(dataframe="polars"):
        assert isinstance(ens["capital"], pl.DataFrame)
        assert isinstance(ens.run(0), pl.DataFrame)
        assert ens.run(0).sd.units()["capital"] == "USD"
        assert isinstance(ens.final(), pl.DataFrame) and ens.final().columns[0] == "run"
        assert isinstance(ens.at(5.0), pl.DataFrame)
        assert isinstance(ens.quantiles("capital"), pl.DataFrame)
        assert isinstance(ens.to_long(), pl.DataFrame)
        assert all(isinstance(df, pl.DataFrame) for _, df in ens.runs())
        assert isinstance(ens.final("capital"), pd.Series)  # a Series keeps its index
        assert isinstance(ens.mean("capital"), pd.Series)
        ens.plot("capital")


def test_polars_sd_namespace():
    pl = pytest.importorskip("polars")
    df = _growth().run().sd.to_polars()
    assert isinstance(df, pl.DataFrame)
    assert df.sd.units()["capital"] == "USD"
    assert df.sd.time_label() == "Time (year)"
    assert df.sd.at(5.0)["capital"] == pytest.approx(_growth().run().sd.at(5.0)["capital"])
    long = df.sd.to_long()
    assert isinstance(long, pl.DataFrame) and long.columns == ["time", "variable", "value"]
    assert df.sd.to_pandas().index.name == "time"
    assert df.sd.plot() is not None
    assert df.sd.phase("capital", "output") is not None
    assert df.sd.fit(df).loc["capital", "rmse"] == 0.0
    assert df.filter(pl.col("time") > 5).sd.units() == {}  # a new table has no units


def test_practice_guide_1_runs_with_polars_tables():
    pl = pytest.importorskip("polars")
    path = ROOT / "examples" / "en" / "01_stocks_flows_feedback.ipynb"
    nb = json.loads(path.read_text(encoding="utf-8"))
    # the install cell is a %pip line for Colab and JupyterLite: nothing to run here
    cells = [
        "".join(c["source"])
        for c in nb["cells"]
        if c["cell_type"] == "code" and "install" not in c["metadata"].get("tags", [])
    ]
    namespace: dict = {}
    with mn.options(dataframe="polars"):
        for i, cell in enumerate(cells):
            exec(compile(cell, f"guide 1, cell {i + 1}", "exec"), namespace)  # noqa: S102
        df = namespace["tub"].run()
        assert isinstance(df, pl.DataFrame)
        assert df.sd.plot() is not None
        assert isinstance(namespace["res"].table(), pl.DataFrame)
        assert isinstance(namespace["k"].loops(), pl.DataFrame)


@pytest.mark.filterwarnings("ignore:FigureCanvasAgg is non-interactive")
def test_notebook_magic_stores_the_option_type():
    pl = pytest.importorskip("polars")
    pytest.importorskip("IPython")
    from IPython.testing.globalipapp import get_ipython

    ip = get_ipython()
    ip.extension_manager.load_extension("moniac")
    with mn.options(dataframe="polars"):
        ip.run_cell_magic("sd", "tank --run", "stock w = 1\nflow f: -> w = 1\n@sim stop=2")
    assert isinstance(ip.user_ns["tank_result"], pl.DataFrame)


# ----------------------------------------------------------------------------
# xarray out, grid sweeps and sel
# ----------------------------------------------------------------------------
def test_single_run_to_xarray_keeps_units():
    pytest.importorskip("xarray")
    df = _growth().run()
    ds = df.sd.to_xarray()
    assert ds["capital"].dims == ("time",)
    np.testing.assert_array_equal(ds["capital"].to_numpy(), df["capital"].to_numpy())
    assert ds["capital"].attrs["units"] == "USD" and ds["capital"].attrs["kind"] == "stock"
    assert ds["time"].attrs["units"] == "year"
    assert ds.attrs["model"] == "growth" and ds.attrs["rng"] == 0
    pytest.importorskip("polars")
    assert df.sd.to_polars().sd.to_xarray().identical(ds)


def test_grid_sweep_to_xarray_has_the_swept_dimensions():
    pytest.importorskip("xarray")
    m = _growth()
    grid = m.sweep(saving_rate=[0.1, 0.2, 0.3], depreciation=[0.03, 0.05])
    assert grid.n_runs == 6 and list(grid.grid) == ["saving_rate", "depreciation"]
    ds = grid.to_xarray()
    assert ds["capital"].dims == ("time", "saving_rate", "depreciation")
    assert ds["capital"].attrs["units"] == "USD" and ds["saving_rate"].attrs["units"] == "1"
    for i, (params, run) in enumerate(grid.runs()):
        cell = ds["capital"].sel(
            saving_rate=params["saving_rate"], depreciation=params["depreciation"]
        )
        np.testing.assert_array_equal(cell.to_numpy(), grid.values[:, 0, i])
        expected = m.run(saving_rate=params["saving_rate"], depreciation=params["depreciation"])
        np.testing.assert_allclose(run["capital"], expected["capital"])


def test_other_ensembles_to_xarray_have_a_run_dimension():
    pytest.importorskip("xarray")
    ens = _growth().monte_carlo({"saving_rate": ("uniform", 0.1, 0.3)}, n=5)
    ds = ens.to_xarray()
    assert ds["capital"].dims == ("time", "run")
    np.testing.assert_array_equal(ds["capital"].to_numpy(), ens.values[:, 0, :])
    np.testing.assert_array_equal(ds["saving_rate"].to_numpy(), ens.params["saving_rate"])


def test_sel_picks_runs_by_their_parameters():
    grid = _growth().sweep(saving_rate=[0.1, 0.2, 0.3], depreciation=[0.03, 0.05])
    sub = grid.sel(saving_rate=0.2)
    assert sub.n_runs == 2 and list(sub.grid) == ["depreciation"]
    assert sub.varying() == ["depreciation"]
    np.testing.assert_array_equal(sub.values, grid.values[:, :, [2, 3]])
    both = grid.sel({"saving_rate": [0.1, 0.3]}, depreciation=0.05)
    assert both.n_runs == 2 and list(both.grid["saving_rate"]) == [0.1, 0.3]
    assert grid.sel(saving_rate=0.1 + 0.2).n_runs == 2  # 0.30000000000000004
    with pytest.raises(KeyError, match="lifetime"):
        grid.sel(lifetime=1)
    with pytest.raises(KeyError, match="0.25"):
        grid.sel(saving_rate=0.25)
    with pytest.raises(KeyError, match="0.25"):
        grid.sel(saving_rate=[0.1, 0.25])
    xr = pytest.importorskip("xarray")
    ds = sub.to_xarray()
    assert ds["capital"].dims == ("time", "depreciation")
    assert float(ds["saving_rate"]) == 0.2
    assert isinstance(ds, xr.Dataset)


def test_sel_without_matching_combination():
    ens = _growth().run(saving_rate=[0.1, 0.2], depreciation=[0.03, 0.05])  # zipped, not a grid
    assert ens.grid == {}
    with pytest.raises(KeyError, match="no run matches"):
        ens.sel(saving_rate=0.1, depreciation=0.05)


def test_sweep_forms():
    m = _growth()
    one = m.sweep("saving_rate", [0.1, 0.2])
    assert one.n_runs == 2 and list(one.grid) == ["saving_rate"]
    assert m.sweep(param="saving_rate", values=[0.1, 0.2]).n_runs == 2
    assert mn.sweep(m, {"saving_rate": [0.1, 0.2]}, stop=5).times[-1] == 5
    fixed = m.sweep("saving_rate", [0.1, 0.2], depreciation=0.1)
    assert list(fixed.grid) == ["saving_rate"]
    np.testing.assert_allclose(
        fixed.run(0)["capital"], m.run(saving_rate=0.1, depreciation=0.1)["capital"]
    )
    with pytest.raises(TypeError, match="sweep"):
        m.sweep()
    with pytest.raises(TypeError, match="sweep"):
        m.sweep("saving_rate")


# ----------------------------------------------------------------------------
# rng
# ----------------------------------------------------------------------------
def test_rng_int_matches_seed_and_seed_warns():
    m = _noisy()
    with pytest.warns(DeprecationWarning, match="rng") as caught:
        old = m.run(seed=7)
    assert caught[0].filename == __file__  # the warning names the user's line
    pd.testing.assert_frame_equal(m.run(rng=7), old)
    assert not m.run(rng=8).equals(old)
    assert m.run().equals(m.run(rng=0))  # the default stays 0


def test_rng_generator_and_none():
    m = _noisy()
    a = m.run(rng=np.random.default_rng(1))
    b = m.run(rng=np.random.default_rng(1))
    pd.testing.assert_frame_equal(a, b)
    gen = np.random.default_rng(1)
    first, second = m.run(rng=gen), m.run(rng=gen)
    assert not first.equals(second)  # each run takes one draw from the generator
    pd.testing.assert_frame_equal(m.run(rng=first.attrs["rng"]), first)
    fresh = [m.run(rng=None) for _ in range(3)]
    assert len({df["s"].iloc[-1] for df in fresh}) == 3
    with pytest.warns(DeprecationWarning):
        assert not m.run(seed=None).equals(m.run(seed=None))  # seed=None is now fresh too
    with pytest.raises(TypeError, match="rng"):
        m.run(rng="7")  # pyright: ignore[reportArgumentType]
    with pytest.raises(TypeError, match="rng"):
        m.run(rng=True)


def test_rng_in_every_function_that_draws():
    m = _noisy()
    dists = {"x": ("uniform", 0, 1)}
    pd.testing.assert_frame_equal(mn.sample(dists, 5, rng=3), mn.sample(dists, 5, 3))
    with pytest.warns(DeprecationWarning, match="rng"):
        pd.testing.assert_frame_equal(mn.sample(dists, 5, seed=3), mn.sample(dists, 5, rng=3))
    with pytest.warns(DeprecationWarning, match="rng") as caught:
        old = m.monte_carlo(n=4, seed=3)
    assert caught[0].filename == __file__
    np.testing.assert_array_equal(m.monte_carlo(n=4, rng=3).values, old.values)
    sim = mn.Simulator(m, rng=3)
    with pytest.warns(DeprecationWarning):
        old_sim = mn.Simulator(m, seed=3)
    pd.testing.assert_frame_equal(sim.run_to_end(), old_sim.run_to_end())
    pd.testing.assert_frame_equal(sim.history, m.run(rng=3), check_like=True)
    m.const("policy", 1.0)
    game = mn.DecisionGame(m, "policy", rng=3)
    with pytest.warns(DeprecationWarning):
        old_game = mn.DecisionGame(m, "policy", seed=3)
    assert game.sim.ctx.seed == old_game.sim.ctx.seed == 3


def test_rng_in_calibrate_and_optimize():
    m = _growth()
    data = m.copy().set(saving_rate=0.3).run()[["capital"]]
    kwargs = {"method": "differential_evolution", "maxiter": 5, "popsize": 5}
    new = mn.calibrate(m, data, {"saving_rate": (0.05, 0.5)}, rng=4, **kwargs)
    with pytest.warns(DeprecationWarning, match="rng"):
        old = mn.calibrate(m, data, {"saving_rate": (0.05, 0.5)}, seed=4, **kwargs)
    assert new.params == old.params
    gen = mn.calibrate(
        m, data, {"saving_rate": (0.05, 0.5)}, rng=np.random.default_rng(0), **kwargs
    )
    assert gen.params["saving_rate"] == pytest.approx(0.3, rel=1e-3)
    best = mn.optimize(m, "final:capital", {"saving_rate": (0.1, 0.3)}, rng=4, maxiter=5)
    with pytest.warns(DeprecationWarning):
        again = mn.optimize(m, "final:capital", {"saving_rate": (0.1, 0.3)}, seed=4, maxiter=5)
    assert best.params == again.params


def test_resolve_rng_and_stacklevel():
    assert resolve_rng(5) == 5
    assert resolve_rng(np.int64(5)) == 5
    assert 0 <= resolve_rng(None) < 2**63
    assert resolve_rng(np.random.default_rng(0)) == resolve_rng(np.random.default_rng(0))
    assert caller_stacklevel() == 1  # called from outside moniac: the caller itself
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        resolve_rng(0)  # no seed, no warning


# ----------------------------------------------------------------------------
# without the optional libraries
# ----------------------------------------------------------------------------
def test_everything_else_works_without_polars_and_xarray():
    script = textwrap.dedent(
        """
        import sys
        sys.modules["polars"] = None   # an import of these now fails
        sys.modules["xarray"] = None
        sys.modules["narwhals"] = None
        sys.modules["pyarrow"] = None
        import moniac as mn

        m = mn.load("solow_growth")
        df = m.run()
        df.sd.units()
        grid = m.sweep(saving_rate=[0.1, 0.2], depreciation=[0.03, 0.05])
        grid.sel(saving_rate=0.2).final()
        mn.calibrate(m, df[["k"]], {"saving_rate": (0.05, 0.5)})
        m.monte_carlo(n=3, rng=None)
        for call in (lambda: df.sd.to_polars(), lambda: grid.to_polars()):
            try:
                call()
            except ImportError as e:
                assert "moniac[polars]" in str(e)
            else:
                raise AssertionError("polars was importable")
        for call in (lambda: df.sd.to_xarray(), lambda: grid.to_xarray()):
            try:
                call()
            except ImportError as e:
                assert "moniac[xarray]" in str(e)
            else:
                raise AssertionError("xarray was importable")
        try:
            mn.options.dataframe = "polars"
        except ImportError:
            print("ok")
        """
    )
    done = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "ok"


# ----------------------------------------------------------------------------
# the type of table inputs
# ----------------------------------------------------------------------------
TABLE_INPUTS = """
import pandas as pd
import polars as pl

import moniac as mn

data = pl.DataFrame({"time": [0.0, 1.0], "population": [1.0, 2.0]})
m = mn.load("population")
m.calibrate(data, {"birth_rate": (0.01, 0.05)})
mn.calibrate(m, data.lazy(), {"birth_rate": (0.01, 0.05)})
m.data("rain", data)
m.lookup("effect", pl.Series([1.0, 2.0]))
m.run(data=data)
m.simulator(data=data)
mn.fit_table(data, pd.Series([1.0]))
mn.plot(data)
mn.plot_fit(data, data)
m.diagram(run=data, baseline=True)
"""


def test_table_inputs_accept_polars_for_a_type_checker(tmp_path):
    import shutil

    pytest.importorskip("polars")
    exe = shutil.which("pyright", path=str(Path(sys.executable).parent))
    if exe is None:
        pytest.skip("pyright is not installed (pip install 'moniac[dev]')")
    (tmp_path / "tables.py").write_text(TABLE_INPUTS, encoding="utf-8")
    result = subprocess.run(
        [exe, "--pythonpath", sys.executable, "tables.py"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert result.returncode == 0, result.stdout
    for fn, name in [
        (mn.Model.run, "data"),
        (mn.Model.data, "series"),
        (mn.Model.calibrate, "data"),
        (mn.calibrate, "data"),
        (mn.fit_table, "observed"),
        (mn.plot, "df"),
        (mn.Model.diagram, "run"),
    ]:
        assert "TableLike" in str(inspect.signature(fn).parameters[name].annotation)


def test_the_table_type_imports_neither_polars_nor_pyarrow():
    script = "import sys, moniac.core.frames as f, moniac; print(f.TableLike); " + (
        "print('polars' in sys.modules, 'pyarrow' in sys.modules)"
    )
    out = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    ).stdout
    assert out.splitlines()[-1] == "False False" and "SupportsToPandas" in out
