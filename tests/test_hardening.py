"""Safety and release checks: where files go, what error messages show, the error
classes, the public names and the version number in every place that carries it."""

import re
import urllib.error
from pathlib import Path

import pytest

import moniac as mn
from moniac.viz.sketch import layout_file

ROOT = Path(__file__).resolve().parents[1]

MODEL = """---
id: ../../escape
source: {source}
---
```sd
stock s = 1 [things]
flow f: -> s = 1 [things/year]
```
"""


def test_front_matter_cannot_choose_where_files_go(tmp_path, monkeypatch):
    elsewhere = tmp_path / "elsewhere" / "x.md"
    text = MODEL.format(source=elsewhere)
    path = tmp_path / "model.v2.md"
    path.write_text(text, encoding="utf-8")

    m = mn.load(path)
    assert m.path == path.resolve()
    assert layout_file(m) == (tmp_path / "model.v2.layout.json").resolve()
    # `source:` belongs to the author (a citation, say): it is kept and written back
    assert m.meta["source"] == str(elsewhere)
    assert f"source: {elsewhere}" in m.to_markdown()
    assert m.copy().path == m.path

    monkeypatch.chdir(tmp_path)
    unsaved = mn.parse(text)  # no file: the name becomes a plain file name in the folder
    assert unsaved.path is None
    assert layout_file(unsaved) == Path.cwd() / "escape.layout.json"


def test_load_reports_a_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        mn.load(tmp_path / "missing.md")
    with pytest.raises(FileNotFoundError):
        mn.load("folder/model")
    with pytest.raises(KeyError):
        mn.load("no_such_library_model")


def test_api_keys_never_reach_error_messages(monkeypatch):
    from moniac.data import sources

    def refuse(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 404, "Not Found", {}, None)

    monkeypatch.setattr(sources.urllib.request, "urlopen", refuse)
    key = "SECRET/KEY 123"
    with pytest.raises(sources.DataSourceError) as info:
        sources.ecos("722Y001", "M", "202001", "202012", "0101000", api_key=key)
    shown = str(info.value)
    assert "SECRET" not in shown and "***" in shown and "ecos.bok.or.kr" in shown
    with pytest.raises(sources.DataSourceError) as info:
        sources.kosis("101", "DT_1B040A3", api_key=key)
    assert "SECRET" not in str(info.value)


def test_every_error_is_a_moniac_error():
    from moniac.data.sources import DataSourceError
    from moniac.llm import LLMError
    from moniac.viz.studio import StudioError

    for cls, old in (
        (DataSourceError, ConnectionError),
        (LLMError, RuntimeError),
        (StudioError, ValueError),
    ):
        assert issubclass(cls, mn.MoniacError) and issubclass(cls, old)


def test_generated_code_has_no_builtins():
    from moniac.core import functions as F

    assert F.namespace()["__builtins__"] == {}
    m = mn.parse("stock s = 1\nflow f: -> s = MIN(s, 2) + ABS(-1)\n@sim stop=2")
    assert m.run()["s"].iloc[-1] > 1


def test_lazy_names_are_listed_and_load():
    names = dir(mn)
    for name in mn._HELPERS:
        assert name in names
        assert callable(getattr(mn, name))
    for name in ("analysis", "data", "experiment", "io", "library", "viz"):
        assert name in names and getattr(mn, name).__name__ == f"moniac.{name}"
    with pytest.raises(AttributeError):
        mn.no_such_name  # noqa: B018


def test_package_is_typed():
    assert (Path(mn.__file__).parent / "py.typed").exists()


def test_command_reports_errors_without_a_traceback(capsys, tmp_path):
    from moniac.cli import main

    assert main(["run", "no_such_model"]) == 1
    err = capsys.readouterr().err
    assert err.startswith("moniac: error: no library model") and "Traceback" not in err
    broken = tmp_path / "broken.md"
    broken.write_text("stock x = 1\nflow f: -> x = y\n", encoding="utf-8")
    assert main(["run", str(broken)]) == 1
    assert "'y' is not defined" in capsys.readouterr().err
    with pytest.raises(SystemExit) as info:
        main(["--version"])
    assert info.value.code == 0 and mn.__version__ in capsys.readouterr().out


def test_help_lists_every_method_and_every_model_file(capsys, tmp_path):
    from moniac.cli import main
    from moniac.core.integrator import METHODS

    doc = mn.Model.run.__doc__ or ""
    assert all(f'``"{method}"``' in doc for method in METHODS)
    assert "only sets how often the results are saved" in doc
    for command in ("studio", "run"):
        with pytest.raises(SystemExit):
            main([command, "--help"])
        help_text = capsys.readouterr().out
        assert all(suffix in help_text for suffix in (".md", ".sd", ".mdl", ".json"))
    path = tmp_path / "bathtub.json"
    mn.load("bathtub").save(path)  # what the help promises: moniac run model.json
    assert main(["run", str(path)]) == 0
    assert capsys.readouterr().out.startswith("time,")


def test_python_m_moniac_runs_the_command(capsys, monkeypatch):
    import runpy

    monkeypatch.setattr("sys.argv", ["moniac", "list", "--lang", "en"])
    with pytest.raises(SystemExit) as info:
        runpy.run_module("moniac", run_name="__main__", alter_sys=True)
    assert info.value.code == 0 and "solow_growth" in capsys.readouterr().out


def test_version_is_the_same_everywhere():
    citation = ROOT / "CITATION.cff"
    if not citation.exists():
        pytest.skip("CITATION.cff is not in this copy")
    found = re.search(r'^version:\s*"?([^"\n]+)"?\s*$', citation.read_text(encoding="utf-8"), re.M)
    assert found and found.group(1) == mn.__version__
