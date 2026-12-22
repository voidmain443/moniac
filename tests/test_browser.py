"""In a browser kernel (Pyodide, JupyterLite) moniac says what cannot work there, and
draws Korean text with the font its wheel carries."""

import sys
from pathlib import Path

import pytest

import moniac as mn
from moniac._runtime import in_browser
from moniac.viz import style

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def browser(monkeypatch):
    """A kernel that runs in the browser, as far as moniac can tell."""
    monkeypatch.setattr(sys, "platform", "emscripten")
    assert in_browser()


def test_an_ordinary_python_is_not_a_browser():
    assert not in_browser()


@pytest.mark.parametrize(
    "call",
    [
        lambda: mn.data.worldbank("SP.POP.TOTL", "KOR"),
        lambda: mn.data.fred("GDPC1"),  # before it asks for a key
        lambda: mn.data.ecos("200Y001", "A", "2000", "2020", "10101"),
        lambda: mn.data.kosis("101", "DT_1B040A3"),
    ],
    ids=["worldbank", "fred", "ecos", "kosis"],
)
@pytest.mark.parametrize(
    "lang, words", [("en", "runs in the browser"), ("ko", "브라우저에서 실행되는")]
)
def test_data_services_name_the_snapshots(browser, monkeypatch, call, lang, words):
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: pytest.fail("no request"))
    for variable in ("FRED_API_KEY", "ECOS_API_KEY", "KOSIS_API_KEY"):
        monkeypatch.delenv(variable, raising=False)
    mn.set_lang(lang)
    with pytest.raises(mn.MoniacError) as info:
        call()
    assert words in str(info.value) and "examples/data/" in str(info.value)
    assert isinstance(info.value, mn.data.DataSourceError)


@pytest.mark.parametrize("lang, words", [("en", "m.explore()"), ("ko", "m.explore()")])
def test_the_studio_names_what_to_use_instead(browser, opened_urls, lang, words):
    mn.set_lang(lang)
    model = mn.load("bathtub")
    with pytest.raises(mn.MoniacError) as info:
        model.studio()
    assert words in str(info.value) and "m.diagram(run=m.run())" in str(info.value)
    assert ("브라우저" in str(info.value)) == (lang == "ko")
    assert opened_urls == []


def test_the_llm_helpers_say_so_and_take_a_client_of_ones_own(browser):
    from moniac import llm

    with pytest.raises(mn.MoniacError, match="cannot call Claude from a kernel that runs in"):
        llm._client(None)
    mn.set_lang("ko")
    with pytest.raises(mn.MoniacError, match="브라우저에서 실행되는 커널"):
        llm.generate("a bathtub")
    mine = object()
    assert llm._client(mine) is mine


def test_models_run_and_charts_draw_in_a_browser_kernel(browser):
    # what the practice guides do does not depend on the platform
    model = mn.load("bathtub")
    frame = model.run()
    assert frame["water"].iloc[0] == 50
    assert mn.plot(frame, ["water"]) is not None


@pytest.fixture
def shipped(tmp_path, monkeypatch):
    """The package with the font of the Lite site in ``moniac/viz/fonts``, as in its wheel."""
    import shutil

    from matplotlib import font_manager

    source = ROOT / "lite" / "fonts"
    if not source.is_dir():
        pytest.skip("the font of the Lite site needs a repository checkout")
    shutil.copytree(source, tmp_path / "fonts")
    before = list(font_manager.fontManager.ttflist)
    monkeypatch.setattr(style, "SHIPPED_FONTS", tmp_path / "fonts")
    monkeypatch.setattr(style, "_shipped", None)
    monkeypatch.setattr(style, "_fallback", None)
    yield tmp_path / "fonts"
    font_manager.fontManager.ttflist[:] = before


def test_a_wheel_from_pypi_carries_no_font(monkeypatch):
    monkeypatch.setattr(style, "_shipped", None)
    assert not style.SHIPPED_FONTS.exists()
    assert style.shipped_font() is None


def test_the_shipped_font_is_registered_once(shipped):
    from matplotlib import font_manager

    assert style.shipped_font() == "NanumGothic"
    paths = [f.fname for f in font_manager.fontManager.ttflist if f.name == "NanumGothic"]
    assert str(shipped / "NanumGothic-Regular.ttf") in paths
    count = len(font_manager.fontManager.ttflist)
    assert style.shipped_font() == "NanumGothic"
    assert len(font_manager.fontManager.ttflist) == count


def test_korean_charts_use_the_shipped_font_where_none_is_installed(shipped, monkeypatch, recwarn):
    import matplotlib as mpl

    monkeypatch.setattr(style, "KOREAN_FONTS", [])  # as in a browser: no installed font
    monkeypatch.setattr(style, "_warned", False)
    family = list(mpl.rcParams["font.family"])
    try:
        assert style.korean_font() == "NanumGothic"
        mn.set_lang("ko")
        mn.plot(mn.load("bathtub").run(), ["water"], title="욕조의 물")
        assert "NanumGothic" in mpl.rcParams["font.family"]
        assert not [w for w in recwarn if "Korean font" in str(w.message)]
    finally:
        mpl.rcParams["font.family"] = family


def test_an_installed_korean_font_comes_before_the_shipped_one(shipped, monkeypatch):
    from matplotlib import font_manager

    installed = font_manager.fontManager.ttflist[0].name
    monkeypatch.setattr(style, "KOREAN_FONTS", [installed])
    assert style.korean_font() == installed
