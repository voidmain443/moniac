# T05 · Split the diagram module and the studio script without changing their output

Phase 0 · depends on: T04 (it moves shared plot helpers; start after it is merged) · size: M

## Goal

Small units with one job each in the diagram code and the studio page, with byte-identical
SVG output and the same studio behaviour.

## What exists

- `src/moniac/viz/sketch.py` (about 1,590 lines) holds text measurement, geometry, the
  `Layout` class (shelf layout, placement search, link routing, sign and loop-marker
  placement), `render()` (211 lines), the model graph (`model_links`, `model_loops`), the
  layout files (`layout_file`, `saved_positions`), the CLD adapter (`cld_sketch`) and the
  `Sketch` result object. `_draw_links()` is 126 lines and `_chain()` 106.
- `src/moniac/viz/studio_static/studio.js` is one function of about 1,240 lines: API calls,
  pan, zoom and drag, the SVG chart, the side panel, the time player and the loop highlight.
  The page runs under a Content-Security-Policy (`script-src 'self'`) and reads its token
  and language from `<meta>` tags. `tests/test_studio.py` only runs `node --check` on it.
- `python scripts/make_gallery.py --check` compares the gallery SVGs with fresh ones, so any
  change in the diagram output fails it.
- The analysis behind this task: `docs/blueprint/architecture.ko.md` (Korean), section 2.2.

## Scope

1. A `viz/sketch/` package: `text.py` (measurement), `geometry.py`, `graph.py`
   (`model_links`, `model_loops`), `layout.py` (placement), `routing.py` (links, signs,
   markers), `render.py` (`render()` split into one function per element kind), `store.py`
   (`layout_file`, `saved_positions`) and `cld.py`. `viz/sketch/__init__.py` re-exports the
   names other modules and tests use today.
2. The studio page as ES modules loaded with `<script type="module">`, with no bundler:
   `api.js`, `chart.js`, `panel.js`, `canvas.js`, `player.js` and `main.js`. List them in
   `STATIC` in `viz/studio.py` and keep the Content-Security-Policy as it is.
3. Tests: `node --test` for the pure functions (`fmt`, `pct`, `niceTicks`, `snap`, `pathOf`),
   run from pytest when `node` is installed; a check that headless Chrome draws the diagram
   (`--dump-dom`, skipped without Chrome).

## Acceptance criteria

- `python scripts/make_gallery.py --check` passes without regenerating anything.
- No function in `viz/sketch/` is longer than 80 lines, and no module longer than 600.
- `python scripts/make_studio_screenshot.py --no-gif` gives the same picture as before, and
  dragging, sliders, the time player and saving a layout work in Chrome.
