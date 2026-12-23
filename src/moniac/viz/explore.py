"""Sliders for thought experiments in Jupyter.

    m = mn.load("solow_growth")
    m.explore()                                      # a slider for each constant
    m.explore(["saving_rate"], watch=["consumption", "y"])

Moving a slider re-runs the model and redraws the chosen variables. The run with
the default values stays on every panel in grey, so each change is read against
it. Models with thought experiments in their front matter also get a menu that
sets the sliders to each experiment. The widget needs ipywidgets
(``pip install "moniac[jupyter]"``); :meth:`Explorer.set`,
:meth:`Explorer.experiment` and :attr:`Explorer.figure` work without it.
"""

from __future__ import annotations

import html
import math
from typing import Any

from ..core.frames import expand_families
from ..core.symbolic import plain
from ..errors import ModelError, MoniacError
from ..i18n import label, msg, pick
from ._common import dimensionless, display_name, pyplot, time_label, with_unit
from .style import AXIS, INK, INK_SECONDARY, PALETTE, ensure_font, style_axes, sync_fonts

MAX_SLIDERS = 12
MAX_PANELS = 4
#: The most small charts that a figure shows; it says so when there are more.
MAX_CHARTS = 24
#: The sizes of number that a slider reaches: beyond them its range or its step would
#: leave the numbers that a double holds in full.
SLIDER_SMALLEST, SLIDER_LARGEST = 1e-300, 1e300


def _nice_step(span: float, steps: int) -> float:
    raw = span / max(steps, 1)
    if not math.isfinite(raw) or raw <= 0:
        return 0.01
    magnitude = 10 ** math.floor(math.log10(raw))
    for k in (1, 2, 5):
        if raw <= k * magnitude * (1 + 1e-9):
            return k * magnitude
    return 10 * magnitude


def _clean(x: float) -> float:
    return float(f"{x:.12g}")


def slider_range(value, unit=None, also=(), steps: int = 100) -> tuple[float, float, float] | None:
    """``(min, max, step)`` for a constant's slider, or None for a constant without one.

    The range runs from a tenth of the value to three times it. Shares
    (dimensionless values between 0 and 1) stop at 1, a value of zero gets 0 to 1,
    and the range widens to include ``also``, the values that thought experiments
    use. The step is a round number, about a hundredth of the range.

    A constant gets no slider when an end of its range is not finite, is larger than
    1e300 or, unless it is 0, is closer to 0 than 1e-300.
    """
    if not all(math.isfinite(x) for x in (value, *also) if isinstance(x, float)):
        return None
    if any(abs(x) > SLIDER_LARGEST for x in (value, *also)):
        return None  # asked before a whole number becomes a double
    v = float(value)
    if v == 0:
        lo, hi = 0.0, 1.0
    else:
        lo, hi = sorted((v / 10, 3 * v))
        if 0 < v <= 1 and unit is not None and dimensionless(unit):
            hi = min(hi, 1.0)
    for x in also:
        lo, hi = min(lo, float(x)), max(hi, float(x))
    if any(0 < abs(x) < SLIDER_SMALLEST or abs(x) > SLIDER_LARGEST for x in (lo, hi)):
        return None
    step = _nice_step(hi - lo, steps)
    lo = math.floor(lo / step + 1e-9) * step
    hi = math.ceil(hi / step - 1e-9) * step
    return _clean(lo), _clean(hi), _clean(step)


class Explorer:
    """Sliders that re-run a model and draw each run against the default one.

    Create it with :meth:`moniac.Model.explore`. In Jupyter the object shows
    the sliders, a reset button, the thought experiment menu and the chart.
    """

    def __init__(self, model, params=None, watch=None, *, ranges=None, steps=100, **run_kwargs):
        params = plain(params)
        watch = plain(watch)
        self.model = model
        numbers = {
            n: e.value
            for n, e in model.elements.items()
            if e.kind == "const" and isinstance(e.value, (int, float))
        }
        tried: dict[str, list[float]] = {}
        for spec in model.experiments:
            for k, v in (spec.get("params") or {}).items():
                if k in numbers and isinstance(v, (int, float)):  # no points of a lookup
                    tried.setdefault(k, []).append(v)
        units = model.units
        given = dict(ranges or {})
        made = {
            n: slider_range(numbers[n], units.get(n), tried.get(n, ()), steps)
            for n in numbers
            if n not in given
        }
        if params is None:
            # constants that thought experiments change always get a slider
            able = [n for n in numbers if n in given or made[n] is not None]
            must = {n for n in able if n in tried}
            rest = {*[n for n in able if n not in must][: max(0, MAX_SLIDERS - len(must))]}
            names = [n for n in able if n in must or n in rest]
        else:
            names = [params] if isinstance(params, str) else list(params)
            bad = [n for n in names if n not in numbers]
            if bad:
                raise ModelError(msg("explore_not_constant", names=", ".join(bad)))
            bad = [n for n in names if n not in given and made[n] is None]
            if bad:
                raise ModelError(msg("explore_no_range", names=", ".join(bad), name=bad[0]))
        self.defaults = {n: float(numbers[n]) for n in names}
        self.ranges: dict[str, tuple[float, float, float]] = {}
        for n in names:
            if n in given:
                lo, hi, *rest = (float(x) for x in given[n])
                step = rest[0] if rest else _clean(_nice_step(hi - lo, steps))
                self.ranges[n] = (lo, hi, step)
            else:
                self.ranges[n] = made[n]
        self.run_kwargs = run_kwargs
        self.baseline = model.run(**run_kwargs)
        self.watch = self._check_watch(watch)
        self._default_watch = list(self.watch)
        #: what the next run changes; an experiment may add the points of a lookup
        self.values: dict[str, Any] = dict(self.defaults)
        self.result = self.baseline
        self.experiment_id: str | None = None
        self.question: str | None = None
        self.figure = None
        self._widget = None
        self._sliders: dict = {}
        self._menu = None
        self._question_box = None
        self._out = None
        self._syncing = False
        self.draw()

    # ------------------------------------------------------------------
    # changing the run
    # ------------------------------------------------------------------
    def set(self, **values) -> Explorer:
        """Change constants and redraw, as moving their sliders would."""
        bad = [
            k
            for k in values
            if k not in self.model.elements or self.model.elements[k].kind != "const"
        ]
        if bad:
            raise ModelError(msg("explore_not_constant", names=", ".join(bad)))
        self.values.update({k: float(v) for k, v in values.items()})
        self._sync_controls()
        return self._rerun()

    def reset(self) -> Explorer:
        """Back to the default values, the default variables and no experiment."""
        self.values = dict(self.defaults)
        self.watch = list(self._default_watch)
        self.experiment_id = None
        self.question = None
        self._sync_controls()
        return self._rerun()

    def experiment(self, id: str | None) -> Explorer:
        """Set the sliders to a thought experiment from the model file (``None`` resets)."""
        if id is None:
            return self.reset()
        spec = next((e for e in self.model.experiments if e.get("id") == id), None)
        if spec is None:
            names = ", ".join(str(e.get("id")) for e in self.model.experiments) or "-"
            raise ModelError(msg("explore_no_experiment", id=id, names=names))
        self.values = dict(self.defaults)
        for k, v in (spec.get("params") or {}).items():
            self.values[k] = float(v) if isinstance(v, (int, float)) else v
        watch = expand_families(self.baseline, spec.get("watch") or [])
        watch = [w for w in watch if w in self.baseline.columns]
        self.watch = watch or list(self._default_watch)
        self.experiment_id = id
        self.question = pick(spec.get("question"))
        self._sync_controls()
        return self._rerun()

    def _rerun(self) -> Explorer:
        self.result = self.model.run(dict(self.values), **self.run_kwargs)
        self.draw()
        self._show()
        return self

    def _check_watch(self, watch) -> list[str]:
        if watch is None:
            names = self.model.stocks[:MAX_PANELS] or list(self.baseline.columns[:1])
        else:
            names = [watch] if isinstance(watch, str) else list(watch)
        names = expand_families(self.baseline, names)
        bad = [n for n in names if n not in self.baseline.columns]
        if bad:
            raise ModelError(msg("explore_unknown_variable", names=", ".join(bad)))
        return names

    # ------------------------------------------------------------------
    # chart
    # ------------------------------------------------------------------
    def draw(self):
        """Draw the current run over the default run; returns the figure."""
        plt = pyplot()
        names = list(self.watch)[:MAX_CHARTS]
        shown = [display_name(self.result, n, None) for n in names]
        default_label, current_label = label("explore_default"), label("explore_current")
        ensure_font(*shown, default_label, current_label)
        n = len(names)
        ncols = 1 if n == 1 else 2
        nrows = math.ceil(n / ncols)
        fig, axes = plt.subplots(
            nrows,
            ncols,
            figsize=(8, 4.2) if n == 1 else (10, 3.0 * nrows),
            squeeze=False,
            sharex=True,
            layout="constrained",
        )
        units = self.result.attrs.get("units") or {}
        xb = self.baseline.index.to_numpy(dtype=float)
        xc = self.result.index.to_numpy(dtype=float)
        flat = list(axes.flat)
        for a, name, shown_name in zip(flat, names, shown):
            a.plot(
                xb,
                self.baseline[name].to_numpy(dtype=float),
                color=AXIS,
                linewidth=2,
                label=default_label,
                solid_capstyle="round",
            )
            a.plot(
                xc,
                self.result[name].to_numpy(dtype=float),
                color=PALETTE[0],
                linewidth=2,
                label=current_label,
                solid_capstyle="round",
            )
            a.set_title(with_unit(shown_name, units.get(name)), loc="left", fontsize=10, color=INK)
            style_axes(a)
        for a in flat[n:]:
            a.set_visible(False)
        # the lowest visible panel of each column carries the time axis
        for col in range(ncols):
            column = [axes[r][col] for r in range(nrows) if axes[r][col].get_visible()]
            if column:
                column[-1].tick_params(labelbottom=True)
                column[-1].set_xlabel(time_label(self.result))
        flat[0].legend(frameon=False, labelcolor=INK)
        if len(self.watch) > n:
            text = msg("lines_shown", shown=n, total=len(self.watch))
            fig.supxlabel(text, fontsize=9, color=INK_SECONDARY)
        sync_fonts(fig)
        plt.close(fig)
        self.figure = fig
        return fig

    # ------------------------------------------------------------------
    # widget
    # ------------------------------------------------------------------
    @property
    def widget(self):
        """The ipywidgets box: menu and reset button, sliders, chart."""
        if self._widget is None:
            self._widget = self._build()
        return self._widget

    def _build(self):
        try:
            import ipywidgets as W
        except ImportError as exc:  # pragma: no cover - depends on the environment
            raise ImportError(msg("explore_needs_ipywidgets")) from exc

        sliders = {}
        for n, (lo, hi, step) in self.ranges.items():
            s = W.FloatSlider(
                value=self.values.get(n, self.defaults[n]),
                min=lo,
                max=hi,
                step=step,
                description=self.model.label(n),
                continuous_update=False,
                readout_format=".4g",
                style={"description_width": "initial"},
                layout=W.Layout(width="auto"),
            )
            s.observe(self._slider_moved(n), names="value")
            sliders[n] = s
        self._sliders = sliders

        reset = W.Button(description=label("explore_reset"), layout=W.Layout(width="auto"))
        reset.on_click(lambda _button: self.reset())
        top = [reset]
        if self.model.experiments:
            options = [(label("explore_none"), None)] + [
                (f"{e.get('id')}: {pick(e.get('question')) or ''}", e.get("id"))
                for e in self.model.experiments
            ]
            self._menu = W.Dropdown(
                options=options,
                value=self.experiment_id,
                description=label("explore_experiment"),
                style={"description_width": "initial"},
                layout=W.Layout(width="70%"),
            )
            self._menu.observe(self._menu_changed, names="value")
            top = [self._menu, reset]
        self._question_box = W.HTML(self._question_html())
        grid = W.GridBox(
            list(sliders.values()),
            layout=W.Layout(grid_template_columns="repeat(2, minmax(0, 1fr))", grid_gap="2px 24px"),
        )
        self._out = W.Output()
        box = W.VBox([W.HBox(top), self._question_box, grid, self._out])
        self._show()
        return box

    def _slider_moved(self, name):
        def callback(change):
            if self._syncing:
                return
            self.values[name] = float(change["new"])
            self._answer(self._rerun)

        return callback

    def _menu_changed(self, change):
        if not self._syncing:
            self._answer(lambda: self.experiment(change["new"]))

    def _answer(self, change) -> None:
        """Do what a control asks for. A value that the model cannot run with, such as
        2.5 for the order of a delay, gives its message above the last chart."""
        try:
            change()
        except MoniacError as exc:
            self._show(str(exc))

    def _question_html(self) -> str:
        if not self.question:
            return ""
        return f"<p style='margin:4px 0'>{html.escape(self.question)}</p>"

    def _sync_controls(self) -> None:
        if not self._sliders:
            return
        self._syncing = True
        try:
            for n, s in self._sliders.items():
                s.value = self.values.get(n, self.defaults[n])
            if self._menu is not None:
                self._menu.value = self.experiment_id
            self._question_box.value = self._question_html()
        finally:
            self._syncing = False

    def _show(self, message: str | None = None) -> None:
        if self._out is None or self.figure is None:
            return
        from IPython.display import display

        with self._out:
            self._out.clear_output(wait=True)
            if message is not None:
                print(message)
            display(self.figure)

    def _ipython_display_(self):
        from IPython.display import display

        try:
            display(self.widget)
        except ImportError as exc:
            display(self.figure)
            print(exc)

    def __repr__(self) -> str:
        return f"<Explorer: {self.model.name} · {', '.join(self.ranges)}>"
