# T50 · Practice in the browser (JupyterLite) and Colab links

Phase 2 · depends on: T01 · blocks: T53 · size: M

## Goal

Let a student run the practice notebooks with nothing installed. The documentation site
hosts a JupyterLite deployment, where Python runs in the browser through Pyodide, and every
notebook also opens in Google Colab.

## What exists

- Notebooks in `examples/{en,ko}/`, written by `scripts/make_notebooks.py`; the site is
  built by Zensical and deployed to GitHub Pages by `.github/workflows/docs.yml`.
- moniac is a pure-Python wheel, and its required dependencies (NumPy, pandas, SciPy,
  matplotlib, PyYAML) are distributed by Pyodide. Nobody has tried moniac there yet.
- The studio server, the data connectors (network) and the LLM features will not work in a
  browser kernel as they are.
- Korean labels in figures need a Korean font, which `viz` finds among installed fonts.

## Scope

1. Build a JupyterLite site with `jupyterlite-core` and `jupyterlite-pyodide-kernel`
   (0.9 at the time of writing) into `site/lite/` as part of the docs build, with the
   practice notebooks in both languages and a moniac wheel built from the repository, so
   the site matches the docs.
2. In a browser kernel (`sys.platform == "emscripten"`), features that cannot work raise a
   `MoniacError` with a message in both languages that says what to use instead (for data
   connectors, the snapshots in `examples/data/`).
3. Korean figures: ship a Korean font under the SIL Open Font License with the Lite site and
   register it when moniac starts in the browser; record the font and its licence.
4. "Run in the browser" and "Open in Colab" links on every notebook page and in the
   READMEs. Each notebook gets a first cell that installs moniac only on Colab and in
   JupyterLite (`%pip install moniac` behind a check), so local runs are unaffected.
5. A smoke test: Playwright opens the Lite site, runs every cell of practice guide 1 in
   both languages and fails on any error output. It may run only on `main` and weekly if
   it is slow.

## Acceptance criteria

- Practice guides 1–3 run in the Lite site in both languages, except cells that need a
  live widget or the network, which say so.
- Every Colab link opens the right notebook.
- The docs workflow still finishes in under 15 minutes.
