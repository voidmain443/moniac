# T27 · Interactive charts, a standalone studio file and animated diagrams

Phase 3 · depends on: none · blocks: none · size: M

## Goal

Let readers explore results where no Python kernel or local server runs: on the
documentation site, in notebooks exported to HTML and in a file sent to a colleague. Charts
get hover read-outs and zoom, the studio can be saved as one HTML file that works offline,
and a stock-and-flow diagram can play back a run in a document.

## What exists

- `src/moniac/viz/plot.py`: matplotlib charts (`plot`, `plot_phase`, `plot_compare`,
  `plot_ensemble`, `plot_fit`) and the `.sd.plot` accessor. They follow the rules in
  `viz/style.py`: one y-axis per panel and small multiples for different units, palette
  colours in a fixed order (checked for colour-vision deficiency), a legend for two or more
  series and end labels for up to four, labels and units in the current language.
- `src/moniac/viz/explore.py`: `Explorer`, behind `m.explore()`. It needs ipywidgets and a
  live kernel, so the saved notebooks and the gallery show only static figures.
- `src/moniac/viz/sketch.py`: stock-and-flow and causal-loop diagrams in system dynamics
  notation as SVG (`m.diagram()`), with an automatic layout, polarity and delay marks, R/B
  loop markers and, with `run=`, a small graph in every variable.
- `src/moniac/viz/studio.py` and `viz/studio_static/`: the studio behind `m.studio()` and
  `moniac studio`, served on 127.0.0.1. Sliders in the diagram re-run the model through
  `POST /api/run`; a time player fills the stocks and animates the flows; a side panel shows
  charts, equations, causes and loops. It needs the Python process that serves it.
- `src/moniac/viz/diagram.py`: Mermaid diagrams, kept as `style="mermaid"`.
- `scripts/make_gallery.py` writes `docs/{en,ko}/gallery.md` and its images;
  `tests/test_docs_examples.py` fails when the pages are stale.

## Scope

1. Choose one library for interactive charts, Plotly or Vega-Lite (through Altair), and
   put it in a new `interactive` extra. Compare install size, standalone HTML that works
   offline, Korean text, keyboard and screen-reader support, and licence; put the
   comparison and the choice in the pull request description.
2. `backend="interactive"` on the five chart functions and the accessor; the default stays
   `"matplotlib"`. Keep the same palette, labels, units and panel rules. The hover read-out
   shows time, value and unit in the current language.
3. `Studio.export(path, grid=5)`: run the model on a grid of slider values (at most three
   constants, 125 runs by default) and write one self-contained HTML file: the studio page
   with the runs inlined, whose sliders snap to the grid and switch between the
   precomputed runs. Reuse `studio_static/` instead of a second front end.
4. `Sketch.animate(run, path)`: the diagram of `m.diagram(run=...)` with stocks that fill
   and flows that move over the run, written as an animated SVG or GIF for documents.
5. Add each new kind of output to `scripts/make_gallery.py` in both languages. Embed the
   HTML in the gallery pages if both Zensical builds serve it; otherwise link to it.

## Out of scope

Dashboard servers (Voilà, Panel, Streamlit) and classroom screens for multiplayer games,
which belong with T30; loop-dominance charts, which T25 adds.

## Acceptance criteria

- `import moniac` and every existing chart work without the `interactive` extra: a test
  blocks the import and checks this, and the new tests skip when the extra is missing.
- An interactive chart and the matplotlib chart of the same run hold the same series,
  labels, units and colours (test the figure data, not pixels).
- The file from `Studio.export` opens offline from the file system, holds every
  precomputed run, makes no network request and shows Korean labels when the language is
  `ko`.
- `python scripts/make_gallery.py --check` passes and both documentation sites build in
  strict mode.
