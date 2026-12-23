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
from ..errors import MoniacError, shown_text
from ..i18n import MESSAGES, SUPPORTED, get_lang, msg, pick, unit_text
from .explore import slider_range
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

MAX_POINTS = 600
MAX_BODY = 1_000_000  # bytes in one request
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
    "chart.js",
    "player.js",
    "panel.js",
    "run.js",
    "canvas.js",
)  # ES modules: the page loads main.js, which imports the rest
STATIC = ("index.html", "studio.css", *SCRIPTS)
TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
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


def _series(df, max_points: int = MAX_POINTS) -> dict:
    """A run as plain lists, thinned to at most ``max_points`` time points."""
    n = len(df.index)
    idx = np.arange(n)
    if n > max_points:
        idx = np.unique(np.linspace(0, n - 1, max_points).round().astype(int))
    times = df.index.to_numpy(dtype=float)[idx]
    values = {}
    for col in df.columns:
        arr = df[col].to_numpy(dtype=float)[idx]
        values[str(col)] = [_num(v) for v in arr]
    return {"t": [_num(t) for t in times], "v": values}


def _mapping(value, key: str) -> dict:
    """The part ``key`` of a request, which maps names to values."""
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise StudioError(f"{key} must be an object that maps names to values")
    return value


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
        self.defaults = {
            n: float(e.value)
            for n, e in model.elements.items()
            if e.kind == "const"
            and isinstance(e.value, (int, float))
            and not isinstance(e.value, bool)
        }
        tried: dict[str, list[float]] = {}
        for spec in model.experiments:
            for key in ("params", "baseline"):
                for n, v in (spec.get(key) or {}).items():
                    if n in self.defaults and isinstance(v, (int, float)):
                        tried.setdefault(n, []).append(v)
        # None: a constant without a slider
        self.ranges = {
            n: slider_range(v, model.elements[n].unit, also=tried.get(n, ()))
            for n, v in self.defaults.items()
        }
        self.baseline = self.run({})
        self.server: ThreadingHTTPServer | None = None
        self.thread: threading.Thread | None = None
        self.url: str | None = None

    # -- model ------------------------------------------------------------------------
    def run(self, params: dict) -> dict:
        clean = {}
        for name, value in _mapping(params, "params").items():
            if name not in self.defaults:
                raise StudioError(f"not a constant with a number value: {shown_text(name)}")
            try:
                v = float(value)
            except (TypeError, ValueError, OverflowError):
                v = math.nan
            if not math.isfinite(v):
                raise StudioError(f"not a finite number: {name}={shown_text(repr(value))}")
            clean[name] = v
        started = time.perf_counter()
        with self.lock:
            df = self.model.run(clean or None, **self.run_kwargs)
        out = _series(df)
        out["ms"] = round((time.perf_counter() - started) * 1000, 1)
        return out

    def layout(self, lang: str | None = None) -> tuple[str, dict]:
        with self.layout_lock:
            positions = dict(self.positions)
        lay = Layout(
            self.model,
            positions=positions,
            sparks=True,
            sliders={n for n, r in self.ranges.items() if r is not None},
            links=self.links,
            loops=self.loops,
            lang=lang or self.lang,
        )
        svg = render(
            lay, interactive=True, title=pick(self.model.meta.get("title"), lang) or self.model.name
        )
        return svg, lay.positions()

    def state(self, lang: str | None = None) -> dict:
        lang = lang if lang in ("en", "ko") else self.lang
        m = self.model
        svg, positions = self.layout(lang)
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
            if e.kind == "lookup" and e.points:
                elements[name]["points"] = [[float(x), float(y)] for x, y in e.points]
        constants = {
            n: {
                "value": v if math.isfinite(v) else None,  # JSON has no infinity
                **dict(zip(("min", "max", "step"), self.ranges[n] or (None, None, None))),
            }
            for n, v in self.defaults.items()
        }
        experiments = []
        for spec in m.experiments:
            params = {
                k: float(v)
                for k, v in (spec.get("params") or {}).items()
                if k in self.defaults and isinstance(v, (int, float))
            }
            experiments.append(
                {
                    "id": spec.get("id"),
                    "question": pick(spec.get("question"), lang) or "",
                    "params": params,
                    "watch": [w for w in (spec.get("watch") or []) if w in m.elements],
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
            "time": {
                "start": m.start,
                "stop": m.stop,
                "unit": unit_text(m.time_unit, lang) if m.time_unit else "",
            },
            "baseline": self.baseline,
            "ui": ui,
            "layout_file": str(self.layout_file),
        }

    # -- layout -----------------------------------------------------------------------
    def move(self, positions: dict, save: bool = False, lang: str | None = None) -> dict:
        """Move variables to new places. The first move fixes every variable where it is,
        so the rest of the diagram stays put while one variable moves."""
        moved = {}
        for name, value in _mapping(positions, "positions").items():
            if name not in self.model.elements:
                raise StudioError(f"no variable named {shown_text(name)}")
            xy = position(value)
            if xy is None:
                raise StudioError(bad_position(name, value, lang or self.lang))
            moved[name] = xy
        with self.layout_lock:
            if moved:
                _, placed = self.layout(lang)
                self.positions = {k: tuple(v) for k, v in placed.items()}
                self.positions.update(moved)
            svg, placed = self.layout(lang)
            out = {"svg": svg, "positions": placed}
            if save:
                # positions of the model's own variables as numbers, and nothing else; one
                # that no reader would take (LANG-FM-5) is left out
                payload = {
                    "positions": {k: list(v) for k, v in placed.items() if position(v) is not None}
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
            if path == "api/state":
                if not self._authorised():
                    return self._send(403, b"forbidden", "text/plain")
                lang = (parse_qs(url.query).get("lang") or [None])[0]
                try:
                    return self._json(200, studio.state(lang))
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
                    return self._json(200, studio.run(body.get("params")))
                if self.path == "/api/layout":
                    return self._json(
                        200, studio.move(body.get("positions"), bool(body.get("save")), lang)
                    )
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
