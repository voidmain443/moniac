"""moniac studio: a model in system dynamics notation, live in the browser on this computer.

The stock-and-flow diagram carries a slider under every constant and a small graph
of every variable's behaviour, as in Vensim's SyntheSim: moving a slider re-runs the
model at once and redraws every graph against the default run in grey. A time
player fills the stocks and runs the flows; a side panel shows the chart of the
chosen variable, the variables that drive it and the feedback loops.

    st = m.studio()            # opens http://127.0.0.1:8765 in the browser
    st.stop()

From a terminal: ``moniac studio household_debt.md`` or ``moniac studio solow_growth``.

The server listens on 127.0.0.1 only and answers requests that carry the token it
put into its own page, so other web pages cannot drive it. Its pages run only the
studio's own scripts (a Content-Security-Policy says so), and it saves layouts only to
the place :func:`moniac.viz.sketch.layout_file` names.

What a request may set is a closed list that the server checks: the constants that have
a number (a constant with dimensions by its elements, ``capacity[provinces]``), the id of
one of the model's thought experiments, which the server then runs from the model's own
text, the columns of a run that the page shows, and the modules that the diagram shows
closed. A variable with dimensions sends at most :data:`MAX_LINES` columns of a run to the
page, unless the whole run has at most :data:`ALL_SERIES`.
"""

from __future__ import annotations

import contextlib
import html
import json
import math
import os
import secrets
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import numpy as np

from .._runtime import in_browser
from ..core.model import changed_constants
from ..errors import MoniacError, shown_text
from ..experiment.scenarios import experiment_settings
from ..i18n import MESSAGES, SUPPORTED, get_lang, msg, pick, unit_text
from .explore import slider_range
from .modules import collapse, crossing_flows
from .sketch import (
    Layout,
    bad_position,
    display_label,
    given_positions,
    model_links,
    model_loops,
    position,
    render,
    saved_positions,
)
from .sketch import layout_file as default_layout_file
from .sketch.groups import box_positions, frames, grouped_positions, open_paths
from .style import PALETTE

MAX_POINTS = 600
MAX_BODY = 1_000_000  # bytes in one request
#: The lines of one chart, which is the number of colours of the page: the elements of a
#: variable with dimensions that a chart and the small graphs draw, and the slider rows of
#: a constant with dimensions in the diagram.
MAX_LINES = len(PALETTE)
#: The elements of a dimension that the page lists, and the elements of the largest
#: constant with dimensions that has sliders.
MAX_ELEMENTS = 10_000
#: A run of at most this many columns goes to the page whole; of a larger one the page
#: gets the variables without dimensions and the columns it asks for.
ALL_SERIES = 200
CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; "
    "form-action 'none'"
)
PORTS = range(8765, 8776)
SCRIPTS = (
    "main.js",
    "format.js",
    "api.js",
    "page.js",
    "dims.js",
    "chart.js",
    "player.js",
    "panel.js",
    "run.js",
    "canvas.js",
)  # ES modules: the page loads main.js, which imports the rest
STATIC = ("index.html", "studio.css", "favicon.svg", *SCRIPTS)
TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".svg": "image/svg+xml",
}


def write_layout(path: Path, text: str, language: str | None = None) -> None:
    """Write the layout file ``path`` without following a link.

    The folder of a model that someone else made can hold a link with the name of the
    layout file, which points at another file of the person who opens the model. So the
    text goes into a new file beside it, and the new file then takes the name: a link is
    never written through, and no reader sees half a file. What is there and is no
    ordinary file stays as it is, and the studio says so.
    """
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise StudioError(msg("layout_not_a_file", language=language, path=path))
    new = path.with_name(f".{path.name}.{secrets.token_hex(8)}.tmp")
    try:
        with open(new, "x", encoding="utf-8") as handle:  # "x": never a file that exists
            handle.write(text)
        os.replace(new, path)
    except BaseException:
        with contextlib.suppress(OSError):
            new.unlink()
        raise


def _num(x) -> float | None:
    x = float(x)
    return float(f"{x:.6g}") if math.isfinite(x) else None


def _series(df, max_points: int = MAX_POINTS, columns=None) -> dict:
    """A run as plain lists, thinned to at most ``max_points`` time points: every column,
    or those of ``columns``."""
    n = len(df.index)
    idx = np.arange(n)
    if n > max_points:
        idx = np.unique(np.linspace(0, n - 1, max_points).round().astype(int))
    times = df.index.to_numpy(dtype=float)[idx]
    # A frame copies what it says about its columns into every column it is asked for,
    # which takes the square of their number. This one shares the values and says nothing.
    plain = df.copy(deep=False)
    plain.attrs = {}
    values = {}
    for col in plain.columns if columns is None else columns:
        arr = plain[col].to_numpy(dtype=float)[idx]
        values[str(col)] = [_num(v) for v in arr]
    return {"t": [_num(t) for t in times], "v": values}


def _mapping(value, key: str) -> dict:
    """The part ``key`` of a request, which maps names to values."""
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise StudioError(f"{key} must be an object that maps names to values")
    return value


def _names(value, key: str) -> list[str]:
    """The part ``key`` of a request, which lists names."""
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise StudioError(f"{key} must be a list of names")
    return value


def _text(v) -> str:
    """A value of a thought experiment as the page shows it."""
    if isinstance(v, str):
        return v
    return f"{float(v):.6g}"


class StudioError(MoniacError, ValueError):
    """A request the studio cannot serve (answered with HTTP 400)."""


class Studio:
    """The state behind one studio page: the model, the default run and the layout."""

    def __init__(
        self, model, *, lang: str | None = None, positions=None, layout_file=None, **run_kwargs
    ):
        self.model = model
        self.lang = lang or get_lang()
        if self.lang not in SUPPORTED:
            raise ValueError(f"unsupported language {lang!r}; use one of {SUPPORTED}")
        self.run_kwargs = run_kwargs
        self.token = secrets.token_urlsafe(18)
        self.lock = threading.Lock()  # one model run at a time
        self.layout_lock = threading.RLock()  # guards self.positions and the layout file
        self.links = model_links(model)
        self.loops = model_loops(model, self.links)
        self.layout_file = Path(layout_file) if layout_file else default_layout_file(model)
        self.positions: dict[str, tuple[float, float]] = saved_positions(model, self.layout_file)
        self.positions.update(
            {k: v for k, v in given_positions(positions).items() if k in model.elements}
        )
        self._grouped: dict[str, dict] = {}  # the first layout of a model with modules
        comp = model.compiled
        self.families = comp.families()  # the variables of a run that have dimensions
        self._space = model.dims  # asked once: the model gives a copy each time
        self.defaults = {
            n: float(e.value)
            for n, e in model.elements.items()
            if e.kind == "const"
            and isinstance(e.value, (int, float))
            and not isinstance(e.value, bool)
            and not self.dims(n)
        }
        # the constants with dimensions that have a slider for each element, by key. One
        # whose value is an equation of other constants has none, as one without dimensions
        self.element_defaults: dict[str, float] = {}
        self.element_of: dict[str, str] = {}
        self.sliders_of: dict[str, list[str]] = {}
        self._arrays: dict[str, np.ndarray] = {}  # their default values, an element each
        for n, e in model.elements.items():
            dims = self.dims(n)
            if e.kind != "const" or e.value is None or not dims:
                continue
            if comp.space.size(dims) > MAX_ELEMENTS:
                continue
            full = np.broadcast_to(e.value, comp.space.shape(dims))
            values = np.array(full, dtype=float).reshape(-1)
            if not np.isfinite(values).all():
                continue
            keys = comp.space.columns(n)
            self.sliders_of[n], self._arrays[n] = keys, values
            for k, v in zip(keys, values.tolist()):
                self.element_defaults[k], self.element_of[k] = v, n
        self.experiments = model.experiments  # checked (LANG-FM-3)
        tried: dict[str, list[float]] = {}
        for spec in self.experiments:
            for key in ("params", "baseline"):
                for n, v in self._split(spec.get(key) or {})[0].items():
                    tried.setdefault(n, []).append(v)
        # None: a constant without a slider
        self.ranges = {
            n: slider_range(v, model.elements[n].unit, also=tried.get(n, ()))
            for n, v in self.defaults.items()
        }
        self.element_ranges = {
            k: slider_range(v, model.elements[self.element_of[k]].unit, also=tried.get(k, ()))
            for k, v in self.element_defaults.items()
        }
        for n in [
            n for n, keys in self.sliders_of.items() if None in map(self.element_ranges.get, keys)
        ]:
            del self._arrays[n]
            for k in self.sliders_of.pop(n):  # an element without a range: no sliders
                del self.element_defaults[k], self.element_of[k], self.element_ranges[k]
        self.rows = {n: self._first_lines(n, labels=True) for n in self.sliders_of}
        # what each thought experiment changes, read once: what the page sets with its
        # sliders, what holds as long as the experiment is chosen, and the constants that
        # are equations and of which it sets some elements
        self._page: dict[str, dict[str, float]] = {}
        self._fixed: dict[str, dict] = {}
        self._pinned: dict[str, tuple[str, ...]] = {}
        for s in self.experiments:
            self._page[s["id"]], self._fixed[s["id"]], self._pinned[s["id"]] = self._split(
                s.get("params") or {}
            )
        self._reference_of: tuple[str, object] | None = None  # the last own baseline
        with self.lock:
            self.baseline_df = model.run(None, **run_kwargs)
        self.columns = [str(c) for c in self.baseline_df.columns]
        self._column_set = set(self.columns)
        self.all_series = len(self.columns) <= ALL_SERIES
        self.plain_columns = [c for c in self.columns if "[" not in c]
        self.default_columns = [
            *self.plain_columns,
            *(c for n in self.families for c in self._first_lines(n)),
        ]
        self.baseline = self._send(
            self.baseline_df, None if self.all_series else self.default_columns
        )
        self.baseline["ms"] = 0
        self.server: ThreadingHTTPServer | None = None
        self.thread: threading.Thread | None = None
        self.url: str | None = None

    # -- model ------------------------------------------------------------------------
    def dims(self, name: str) -> tuple[str, ...]:
        """The dimensions of the variable ``name`` (none for a single value)."""
        comp = self.model.compiled
        node = comp.nodes.get(name) if comp.space else None
        return tuple(node.dims) if node is not None else ()

    def _first_lines(self, name: str, labels: bool = False):
        """What the page shows of a variable with dimensions until the reader chooses: a
        line for each of the first elements of its first dimension, at the first element
        of every other one. Their columns, or with ``labels`` the elements and the text
        that says where the other dimensions stand."""
        dims = [self._space[d] for d in self.dims(name)]
        first = list(dims[0].elements[:MAX_LINES])
        rest = [d.elements[0] for d in dims[1:]]
        if labels:
            return first, ", ".join(rest) or None
        return [f"{name}[{','.join([e, *rest])}]" for e in first]

    def _split(self, changes: dict) -> tuple[dict[str, float], dict, tuple[str, ...]]:
        """The changes of a thought experiment in three parts: those that the page makes
        with its sliders, as numbers by key (a constant, or an element of one); the others
        as they are; and the names of the constants with dimensions that are equations
        and that the changes name.

        The value of such a constant depends on the changes before it, and the page
        sends its sliders after the others. So :meth:`run` gives it the values that the
        experiment leaves it with, for every element."""
        page: dict[str, float] = {}
        rest: dict = {}
        ours: dict = {}  # the changes of constants with a slider for each element
        pinned: dict[str, None] = {}
        for key, value in changes.items():
            name = key.partition("[")[0]
            e = self.model.elements.get(name)
            if key in self.defaults:
                page[key] = float(value)
            elif name in self.sliders_of:
                ours[key] = value
            elif e is not None and e.kind == "const" and e.value is None and self.dims(name):
                pinned[name] = None
            else:
                rest[key] = value
        for name, values in changed_constants(self.model, ours)[0].items():
            flat = np.reshape(values, -1)
            keys = self.sliders_of[name]
            for i in np.flatnonzero(flat != self._arrays[name]).tolist():
                page[keys[i]] = float(flat[i])
        return page, rest, tuple(pinned)

    def _equations(self, spec: dict) -> dict:
        """The constants with dimensions that are equations and that the thought experiment
        names, with the value of every element as the experiment leaves it: what a run
        with its changes, in their order, gives them."""
        names = self._pinned[spec["id"]]
        if not names:
            return {}
        arrays = changed_constants(self.model, spec.get("params") or {})[0]
        return {n: arrays[n] for n in names}

    def _spec(self, exp) -> dict | None:
        """The thought experiment with the id ``exp`` (None for none)."""
        if exp is None or exp == "":
            return None
        spec = next((s for s in self.experiments if s["id"] == exp), None)
        if spec is None:
            raise StudioError(f"no thought experiment {shown_text(exp)}")
        return spec

    def _column(self, text) -> str:
        """The variable of the column ``text`` of a variable with dimensions: the name and
        one element of each of its dimensions, ``population[capital]``, written as the
        run names the column."""
        name = text.partition("[")[0] if isinstance(text, str) else ""
        if name not in self.families or text not in self._column_set:
            raise StudioError(f"no column of a variable with dimensions: {shown_text(text)}")
        return name

    def _columns(self, series) -> list[str] | None:
        """The columns of a run that go to the page (None for all of them): the variables
        without dimensions, and those of ``series``, at most :data:`MAX_LINES` for each
        variable."""
        if series is None:
            return None if self.all_series else self.default_columns
        count: dict[str, int] = {}
        for text in _names(series, "series"):
            name = self._column(text)
            count[name] = count.get(name, 0) + 1
            if count[name] > MAX_LINES:
                raise StudioError(f"more than {MAX_LINES} columns of {shown_text(name)}")
        return None if self.all_series else [*self.plain_columns, *dict.fromkeys(series)]

    @staticmethod
    def _send(df, columns) -> dict:
        return _series(df, columns=columns)

    def _reference(self, spec, kwargs):
        """The run that a thought experiment is compared with: its own baseline when it
        changes the baseline or the settings of the run, else the default run. The server
        keeps the own baseline of one experiment, the last that was asked for."""
        if spec is None or not (spec.get("baseline") or spec.get("run")):
            return self.baseline_df
        if self._reference_of is None or self._reference_of[0] != spec["id"]:
            run = self.model.run(spec.get("baseline") or None, **kwargs)
            self._reference_of = (spec["id"], run)
        return self._reference_of[1]

    def run(self, params: dict, exp=None, series=None, base: bool = False) -> dict:
        """A run with the constants of ``params`` changed, of the thought experiment
        ``exp`` when it is given: its settings, and what it changes that the page has no
        slider for. ``base`` adds the run it is compared with, as ``b``."""
        clean = {}
        for name, value in _mapping(params, "params").items():
            if name not in self.defaults and name not in self.element_defaults:
                raise StudioError(f"not a constant with a number value: {shown_text(name)}")
            try:
                v = float(value)
            except (TypeError, ValueError, OverflowError):
                v = math.nan
            if not math.isfinite(v):
                raise StudioError(f"not a finite number: {name}={shown_text(repr(value))}")
            clean[name] = v
        spec = self._spec(exp)
        columns = self._columns(series)
        kwargs, changes = self.run_kwargs, clean
        if spec is not None:
            kwargs = experiment_settings(spec, self.run_kwargs)
            changes = {**self._fixed[spec["id"]], **self._equations(spec), **clean}
        started = time.perf_counter()
        with self.lock:
            df = self.model.run(changes or None, **kwargs)
            reference = self._reference(spec, kwargs) if base else None
        out = self._send(df, columns)
        out["ms"] = round((time.perf_counter() - started) * 1000, 1)
        if reference is not None:
            out["b"] = self._send(reference, columns)
        return out

    # -- layout -----------------------------------------------------------------------
    def _closed(self, closed) -> tuple[str, ...]:
        """The modules of a request that the diagram shows closed."""
        names = _names(closed, "closed")
        for p in names:
            if p not in self.model.module_records:
                raise StudioError(f"no module {shown_text(p)}")
        return tuple(dict.fromkeys(names))

    def _boxes(self, closed) -> set[str]:
        """The closed modules that the diagram draws as boxes: those in no closed module."""
        opened = set(open_paths(self.model, closed))
        return {
            p
            for p in self.model.module_records
            if p not in opened and (p.rpartition(".")[0] in opened or "." not in p)
        }

    def layout(self, lang: str | None = None, closed=()) -> tuple[str, dict]:
        """The diagram as SVG and the place of every variable, and of every module of
        ``closed`` that is a box. A model with modules whose layout was never saved starts
        with each module laid out as one block."""
        lang = lang or self.lang
        m = self.model
        with self.layout_lock:
            positions = dict(self.positions)
        drawn = {
            "sparks": True,
            "sliders": {n for n, r in self.ranges.items() if r is not None},
            "rows": self.rows,
            "lang": lang,
        }
        if m.module_records and not positions:
            if lang not in self._grouped:
                self._grouped[lang] = grouped_positions(m, self.links, **drawn)
            positions = dict(self._grouped[lang])
        title = pick(m.meta.get("title"), lang) or m.name
        lay = Layout(m, positions=positions, links=self.links, loops=self.loops, **drawn)
        placed = lay.positions()
        opened = open_paths(m, closed)
        if closed:
            view = collapse(m, opened)
            assert view is not None  # a module is closed
            boxes = box_positions(placed, view.boxes)
            shown = {n: xy for n, xy in placed.items() if n in view.model.elements}
            lay = Layout(
                view.model,
                positions={**shown, **boxes},
                links=view.links(self.links, crossing_flows(m, view)),
                loops=view.loops(self.loops),
                boxes=view.boxes,
                **drawn,
            )
            placed = {**placed, **{p: xy for p, xy in lay.positions().items() if p in boxes}}
        lay.frames = frames(lay, m, opened, lang)
        return render(lay, interactive=True, title=title), placed

    def state(self, lang: str | None = None, closed=None) -> dict:
        lang = lang if lang in ("en", "ko") else self.lang
        m = self.model
        svg, positions = self.layout(lang, self._closed(closed))
        elements = {}
        comp = m.compiled
        for name, e in m.elements.items():
            equation = e.describe()
            if e.kind == "stock" and e.net is None:
                ins = " + ".join(comp.inflows.get(name, []))
                outs = " - ".join(comp.outflows.get(name, []))
                rate = f"{ins} - {outs}" if ins and outs else ins or (f"-{outs}" if outs else "0")
                initial = e.describe() if e.is_array or e.cases else e.equation or 0
                equation = f"INTEG({rate}, {initial})"
            elements[name] = {
                "kind": e.kind,
                "label": display_label(m, name, lang),
                "unit": unit_text(e.unit, lang) if e.unit else "",
                "equation": equation,
                "doc": pick(e.doc, lang) if e.doc else "",
            }
            if self.dims(name):
                elements[name]["dims"] = list(self.dims(name))
            if e.kind == "const" and self.dims(name):
                elements[name]["sliders"] = name in self.sliders_of
                elements[name]["size"] = comp.space.size(self.dims(name))
            if e.kind == "lookup" and e.points:
                elements[name]["points"] = [[float(x), float(y)] for x, y in e.points]
        constants: dict[str, dict] = {
            n: {
                "value": v if math.isfinite(v) else None,  # JSON has no infinity
                **dict(zip(("min", "max", "step"), self.ranges[n] or (None, None, None))),
            }
            for n, v in self.defaults.items()
        }
        for k, v in self.element_defaults.items():  # an element of a constant: its key
            lo, hi, step = self.element_ranges[k] or (None, None, None)
            constants[k] = {
                "value": v,
                "min": lo,
                "max": hi,
                "step": step,
                "var": self.element_of[k],
            }
        experiments = []
        for spec in self.experiments:
            experiments.append(
                {
                    "id": spec["id"],
                    "question": pick(spec.get("question"), lang) or "",
                    "params": self._page[spec["id"]],
                    "watch": list(spec.get("watch") or []),
                    "changes": self._changes(spec, lang),
                    "own_baseline": bool(spec.get("baseline") or spec.get("run")),
                }
            )
        loops = [
            {
                "id": lp["id"],
                "polarity": lp["polarity"],
                "variables": lp["variables"],
                "delayed": lp["delayed"],
                "path": " → ".join(
                    display_label(m, v, lang) for v in lp["variables"] + lp["variables"][:1]
                ),
            }
            for lp in self.loops
        ]
        flows = {
            f: {
                "source": m.elements[f].source if m.elements[f].source in m.elements else None,
                "target": m.elements[f].target if m.elements[f].target in m.elements else None,
            }
            for f in m.flows
        }
        ui = {k[7:]: v.get(lang) or v["en"] for k, v in MESSAGES.items() if k.startswith("studio_")}
        for k in (
            "explore_default",
            "explore_current",
            "explore_experiment",
            "explore_none",
            "explore_reset",
            "time",
            "reinforcing",
            "balancing",
            "undetermined",
        ):
            ui[k.replace("explore_", "")] = MESSAGES[k].get(lang) or MESSAGES[k]["en"]
        ui.update(
            {
                k: MESSAGES[k].get(lang) or MESSAGES[k]["en"]
                for k in MESSAGES
                if k.startswith("kind_")
            }
        )
        return {
            "lang": lang,
            "title": pick(m.meta.get("title"), lang) or m.name,
            "description": pick(m.meta.get("description") or m.meta.get("summary"), lang) or "",
            "svg": svg,
            "positions": positions,
            "elements": elements,
            "stocks": m.stocks,
            "flows": flows,
            "constants": constants,
            "experiments": experiments,
            "loops": loops,
            "links": [
                {k: r[k] for k in ("source", "target", "polarity", "delayed", "kind")}
                for r in self.links
            ],
            "dims": {
                d: {"elements": list(dim.elements[:MAX_ELEMENTS]), "size": len(dim.elements)}
                for d, dim in m.dims.items()
            },
            "modules": {
                p: {
                    "label": display_label(m, p, lang),
                    "inputs": list(r.inputs),
                    "outputs": list(r.outputs),
                }
                for p, r in m.module_records.items()
            },
            "limits": {"lines": MAX_LINES, "elements": MAX_ELEMENTS},
            "series": "all" if self.all_series else "some",
            "time": {
                "start": m.start,
                "stop": m.stop,
                "unit": unit_text(m.time_unit, lang) if m.time_unit else "",
            },
            "baseline": self.baseline,
            "ui": ui,
            "layout_file": str(self.layout_file),
        }

    def _changes(self, spec: dict, lang: str) -> list[dict]:
        """What a thought experiment changes, as the page lists it: for each change the
        part of the experiment, the name, the value as text and whether a slider shows it."""
        m = self.model
        rows = []
        for part in ("params", "baseline"):
            for key, value in (spec.get(part) or {}).items():
                name, bracket, rest = key.partition("[")
                label = display_label(m, name, lang) + bracket + rest
                # a lookup has points; a constant without a range, or with too many
                # elements, has no slider, and the server sets it
                on_slider = part == "params" and (
                    self.ranges.get(key) is not None or name in self.sliders_of
                )
                if isinstance(value, list):
                    value = msg("studio_points", language=lang, n=len(value))
                    on_slider = False
                rows.append(
                    {"part": part, "label": label, "value": _text(value), "slider": on_slider}
                )
        for key, value in (spec.get("run") or {}).items():
            if key == "data":
                for name, v in value.items():
                    label = display_label(m, name, lang)
                    rows.append({"part": "run", "label": label, "value": _text(v), "slider": False})
            else:
                rows.append({"part": "run", "label": key, "value": _text(value), "slider": False})
        return rows

    # -- layout -----------------------------------------------------------------------
    def move(
        self, positions: dict, save: bool = False, lang: str | None = None, closed=None
    ) -> dict:
        """Move variables to new places. The first move fixes every variable where it is,
        so the rest of the diagram stays put while one variable moves. A closed module
        moves with all of its variables."""
        closed = self._closed(closed)
        boxes = self._boxes(closed)
        moved = {}
        for name, value in _mapping(positions, "positions").items():
            if name not in self.model.elements and name not in boxes:
                raise StudioError(f"no variable named {shown_text(name)}")
            xy = position(value)
            if xy is None:
                raise StudioError(bad_position(name, value, lang or self.lang))
            moved[name] = xy
        with self.layout_lock:
            if moved:
                _, placed = self.layout(lang, closed)
                new = {k: tuple(v) for k, v in placed.items() if k in self.model.elements}
                for name, (x, y) in moved.items():
                    if name in boxes:  # its variables by as much as the box
                        dx, dy = x - placed[name][0], y - placed[name][1]
                        for k, (kx, ky) in list(new.items()):
                            if k.startswith(name + "."):
                                xy = position((kx + dx, ky + dy))
                                if xy is None:
                                    raise StudioError(bad_position(k, (kx + dx, ky + dy), lang))
                                new[k] = xy
                    else:
                        new[name] = (x, y)
                self.positions = new
            svg, placed = self.layout(lang, closed)
            out = {"svg": svg, "positions": placed}
            if save:
                # positions of the model's own variables as numbers, and nothing else; one
                # that no reader would take (LANG-FM-5) is left out
                payload = {
                    "positions": {
                        k: list(v)
                        for k, v in placed.items()
                        if k in self.model.elements and position(v) is not None
                    }
                }
                text = json.dumps(payload, ensure_ascii=False, indent=1)
                write_layout(Path(self.layout_file), text, lang or self.lang)
                out["saved"] = str(self.layout_file)
        return out

    # -- server -----------------------------------------------------------------------
    def start(self, port: int | None = None, open_browser: bool = True) -> Studio:
        """Serve the studio in a background thread and open it in the browser."""
        if in_browser():  # no sockets and no threads in a browser kernel
            from ..i18n import msg

            raise MoniacError(msg("browser_studio"))
        handler = _handler(self)
        tries = [port] if port is not None else [*PORTS, 0]
        last = None
        for p in tries:
            try:
                self.server = ThreadingHTTPServer(("127.0.0.1", p), handler)
                break
            except OSError as exc:  # port in use
                last = exc
        if self.server is None:
            raise last or OSError("no free port")
        self.server.daemon_threads = True
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/"
        self.thread = threading.Thread(
            target=self.server.serve_forever, name="moniac-studio", daemon=True
        )
        self.thread.start()
        if open_browser:
            webbrowser.open(self.url)
        return self

    def stop(self) -> None:
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()
            self.server = None

    def show(self, height: int = 760):
        """Show the running studio inside the notebook (local Jupyter only)."""
        from IPython.display import IFrame

        return IFrame(self.url, width="100%", height=height)

    def _repr_html_(self) -> str:
        from ..i18n import msg

        if not self.url:
            return f"<code>{html.escape(repr(self))}</code>"
        url = html.escape(self.url)
        link = f'<a href="{url}" target="_blank" rel="noopener">{url}</a>'
        return f"<p>{html.escape(msg('studio_opened', url=self.url)).replace(url, link)}</p>"

    def __repr__(self) -> str:
        return f"<Studio {self.model.name} {self.url or '(not running)'}>"


def _handler(studio: Studio):
    static = resources.files("moniac.viz").joinpath("studio_static")

    class Handler(BaseHTTPRequestHandler):
        server_version = "moniac-studio"

        def log_message(self, *args):  # keep notebooks and terminals quiet
            pass

        def _send(self, code: int, body: bytes, ctype: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", CSP)
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, obj) -> None:
            self._send(
                code,
                json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )

        def _host_ok(self) -> bool:
            # this computer by name or address, with a port that is a number or absent
            name, _, port = (self.headers.get("Host") or "").partition(":")
            return name in ("127.0.0.1", "localhost") and (
                not port or (port.isascii() and port.isdigit())
            )

        def _authorised(self) -> bool:
            # bytes, because compare_digest refuses text outside ASCII
            given = self.headers.get("X-Moniac-Token", "").encode("utf-8", "replace")
            return self._host_ok() and secrets.compare_digest(given, studio.token.encode())

        def do_GET(self):  # noqa: N802 - http.server naming
            if not self._host_ok():
                return self._send(403, b"forbidden", "text/plain")
            url = urlparse(self.path)
            path = url.path.lstrip("/") or "index.html"
            if path in STATIC:
                text = static.joinpath(path).read_text(encoding="utf-8")
                if path == "index.html":
                    text = text.replace("{{TOKEN}}", studio.token).replace("{{LANG}}", studio.lang)
                return self._send(200, text.encode("utf-8"), TYPES[Path(path).suffix])
            if path == "favicon.ico":  # the page names its icon; a browser may still ask
                return self._send(204, b"", "text/plain")
            if path == "api/state":
                if not self._authorised():
                    return self._send(403, b"forbidden", "text/plain")
                query = parse_qs(url.query)
                lang = (query.get("lang") or [None])[0]
                try:
                    return self._json(200, studio.state(lang, query.get("closed")))
                except StudioError as exc:
                    return self._json(400, {"error": str(exc)})
                except Exception as exc:  # noqa: BLE001 - report model errors to the page
                    return self._json(500, {"error": str(exc)})
            return self._send(404, b"not found", "text/plain")

        def do_POST(self):  # noqa: N802
            if not self._authorised():
                return self._send(403, b"forbidden", "text/plain")
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                return self._json(400, {"error": "bad Content-Length"})
            if length < 0:
                return self._json(400, {"error": "bad Content-Length"})
            if length > MAX_BODY:
                return self._json(413, {"error": "request too large"})
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
            except (ValueError, RecursionError):
                body = None
            if not isinstance(body, dict):
                return self._json(400, {"error": "the body must be a JSON object"})
            lang = body.get("lang") if body.get("lang") in ("en", "ko") else None
            try:
                if self.path == "/api/run":
                    got = studio.run(
                        body.get("params"),
                        body.get("exp"),
                        body.get("series"),
                        base=body.get("base") is True,
                    )
                    return self._json(200, got)
                if self.path == "/api/layout":
                    moved = studio.move(
                        body.get("positions"), bool(body.get("save")), lang, body.get("closed")
                    )
                    return self._json(200, moved)
            except (MoniacError, ValueError, TypeError) as exc:
                return self._json(400, {"error": str(exc)})
            except Exception as exc:  # noqa: BLE001
                return self._json(500, {"error": str(exc)})
            return self._send(404, b"not found", "text/plain")

    return Handler


def studio(
    model, *, port: int | None = None, open_browser: bool = True, lang: str | None = None, **kwargs
) -> Studio:
    """Start the studio for ``model`` and open it in the browser. Returns the running :class:`Studio`."""
    return Studio(model, lang=lang, **kwargs).start(port=port, open_browser=open_browser)
