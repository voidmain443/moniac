"""The practice notebooks run in the JupyterLite site (set MONIAC_LITE_TESTS=1).

    uv run --extra docs python scripts/build_docs.py
    MONIAC_LITE_TESTS=1 uv run --extra dev --with playwright pytest tests/test_lite.py

A browser opens every notebook of ``site/lite/`` at the address the documentation links
to, runs all of its cells and fails on an error output. Python in the browser is Pyodide,
which the page loads from a CDN, so the test needs the network. ``MONIAC_LITE_URL`` names
a site that is already served (the deployed one, for example) instead of ``site/``, and
``MONIAC_LITE_BROWSER`` a browser that is installed (``chrome``, ``msedge``) instead of
Playwright's own Chromium (``playwright install chromium``).
"""

import functools
import http.server
import importlib.util
import os
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if not (ROOT / "scripts").is_dir():
    # the sdist ships the package and tests, not the notebooks and the scripts
    pytest.skip("Lite tests need a repository checkout", allow_module_level=True)

_spec = importlib.util.spec_from_file_location("build_docs", ROOT / "scripts" / "build_docs.py")
build_docs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build_docs)

NOTEBOOKS = sorted(
    p.relative_to(ROOT / "examples").as_posix() for p in (ROOT / "examples").glob("*/*.ipynb")
)
MINUTES = 60_000  # Playwright counts in milliseconds

# Run in the page: every cell of the open notebook, then what the cells put out.
RUN_ALL = """
async () => {
  const app = window.jupyterapp;
  const panel = app.shell.currentWidget;
  await panel.context.ready;
  await panel.sessionContext.ready;
  // the saved outputs go first, so what is left afterwards comes from this run
  await app.commands.execute("notebook:clear-all-cell-outputs");
  await app.commands.execute("notebook:run-all-cells");
  const cells = panel.context.model.toJSON().cells.filter((cell) => cell.cell_type === "code");
  return cells.map((cell) => ({
    source: [].concat(cell.source).join(""),
    count: cell.execution_count,
    tags: (cell.metadata && cell.metadata.tags) || [],
    outputs: cell.outputs.map((output) => ({
      type: output.output_type,
      name: output.name || "",
      error: output.ename ? output.ename + ": " + output.evalue : "",
      text: [].concat(output.text || []).join(""),
      kinds: Object.keys(output.data || {}),
    })),
  }));
}
"""


@pytest.fixture(scope="module")
def lite_site():
    """The address of the Lite site: ``MONIAC_LITE_URL``, or ``site/lite/`` served here."""
    given = os.environ.get("MONIAC_LITE_URL")
    if given:
        yield given.rstrip("/") + "/"
        return
    site = build_docs.SITE
    if not (site / build_docs.LITE / "notebooks" / "index.html").is_file():
        pytest.fail("no site/lite: run `uv run --extra docs python scripts/build_docs.py` first")

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    handler = functools.partial(Quiet, directory=str(site))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}/{build_docs.LITE}/"
    server.shutdown()
    server.server_close()


@pytest.fixture(scope="module")
def browser():
    sync_api = pytest.importorskip("playwright.sync_api")
    with sync_api.sync_playwright() as playwright:
        channel = os.environ.get("MONIAC_LITE_BROWSER") or None
        browser = playwright.chromium.launch(channel=channel)
        yield browser
        browser.close()


def run_notebook(browser, lite_site: str, path: str) -> list[dict]:
    """Open ``path`` in the Lite site as the documentation links to it and run every cell."""
    lang, name = path.split("/")
    address = lite_site + build_docs.LITE_NOTEBOOK.format(path=f"{lang}/{name}").split("/", 1)[1]
    context = browser.new_context()  # a fresh one: no notebook saved by an earlier run
    try:
        page = context.new_page()
        page.set_default_timeout(5 * MINUTES)
        page.goto(address)
        page.wait_for_function(
            "() => window.jupyterapp && window.jupyterapp.shell.currentWidget"
            " && window.jupyterapp.shell.currentWidget.sessionContext"
        )
        return page.evaluate(RUN_ALL)
    finally:
        context.close()


@pytest.mark.lite
@pytest.mark.parametrize("path", NOTEBOOKS)
def test_notebook_runs_in_the_browser(browser, lite_site, path):
    cells = run_notebook(browser, lite_site, path)
    assert cells, "the notebook has no code cells"
    figures = 0
    for cell in cells:
        shown = cell["source"][:200]
        assert cell["count"] is not None, f"this cell did not run:\n{shown}"
        for output in cell["outputs"]:
            assert output["type"] != "error", f"{output['error']}\n{shown}"
            if output["name"] == "stderr":
                assert "Warning" not in output["text"], f"{output['text'][:300]}\n{shown}"
            figures += "image/png" in output["kinds"] or "image/svg+xml" in output["kinds"]
    assert figures >= 3, f"only {figures} figures were drawn"
