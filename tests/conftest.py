import os

import matplotlib
import pytest

matplotlib.use("Agg")
os.environ.setdefault("MONIAC_LANG", "en")


@pytest.fixture(autouse=True)
def _english_and_no_figures():
    import matplotlib.pyplot as plt

    import moniac as mn

    previous = mn.get_lang()
    mn.set_lang("en")
    yield
    mn.set_lang(previous)
    plt.close("all")


@pytest.fixture(autouse=True)
def opened_urls(monkeypatch):
    """Tests never open a browser: ``webbrowser.open`` only records the address. The
    examples in the documentation call ``m.studio()``, which opens one by default."""
    urls: list[str] = []

    def record(url, *args, **kwargs):
        urls.append(url)
        return True

    monkeypatch.setattr("webbrowser.open", record)
    return urls


OPT_IN = {
    "network": ("MONIAC_NETWORK_TESTS", "network test: set MONIAC_NETWORK_TESTS=1 to run"),
    "notebook": ("MONIAC_NOTEBOOK_TESTS", "notebook test: set MONIAC_NOTEBOOK_TESTS=1 to run"),
    "lite": ("MONIAC_LITE_TESTS", "JupyterLite test: set MONIAC_LITE_TESTS=1 to run"),
    "browser": ("MONIAC_BROWSER_TESTS", "browser test: set MONIAC_BROWSER_TESTS=1 to run"),
}


def pytest_collection_modifyitems(config, items):
    for marker, (variable, reason) in OPT_IN.items():
        if os.environ.get(variable):
            continue
        skip = pytest.mark.skip(reason=reason)
        for item in items:
            if marker in item.keywords:
                item.add_marker(skip)
