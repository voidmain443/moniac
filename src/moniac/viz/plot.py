"""Charts for simulation results (matplotlib).

* :func:`plot` — variables over time (one axis; small multiples when units differ)
* :func:`plot_phase` — one variable against another
* :func:`plot_compare` — one variable across scenarios
* :func:`plot_ensemble` — fan chart (median and bands across runs)
* :func:`plot_fit` — simulation against observed data

:func:`plot_runs`, :func:`plot_scenarios`, :func:`plot_backcast`, :func:`plot_optimum`
and :func:`plot_eigenvalues` draw what the ``plot()`` methods of ensembles, experiment
results, backcasts, optimisations and equilibria return.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, cast

import numpy as np
import pandas as pd

from ..core.frames import family_columns, to_pandas
from ..core.symbolic import plain
from ..core.timeutil import time_values
from ..i18n import label, msg, unit_text
from ._common import dimensionless, display_name, pyplot, time_label, with_unit
from .style import (
    INK,
    INK_SECONDARY,
    MAX_LINES,
    PALETTE,
    SURFACE,
    ensure_font,
    line_look,
    style_axes,
    sync_fonts,
)

if TYPE_CHECKING:
    from matplotlib.axes import Axes

    from ..analysis.equilibrium import EquilibriumResult
    from ..analysis.optimize import BackcastResult, OptimizeResult
    from ..core.frames import TableLike
    from ..core.results import Ensemble
    from ..experiment.scenarios import ExperimentResult


def _names(df: pd.DataFrame, columns) -> list[str]:
    if columns is None:
        kinds = df.attrs.get("kinds") or {}
        stocks = [c for c in df.columns if kinds.get(c) == "stock"]
        return stocks or list(df.columns)
    wanted = [columns] if isinstance(columns, str) else list(columns)
    out: list[str] = []
    for name in wanted:  # a variable with dimensions: one line for each element
        out.extend(family_columns(df.attrs, df.columns, name) or [name])
    return out


def _end_labels(ax, xs, series: list[tuple[str, np.ndarray]]) -> None:
    """Direct labels at line ends, only when the ends sit well apart."""
    ends = [(name, float(y[-1])) for name, y in series if len(y) and np.isfinite(y[-1])]
    if len(ends) < 2 or len(ends) > 4:
        return
    lo, hi = ax.get_ylim()
    span = (hi - lo) or 1.0
    values = sorted(v for _, v in ends)
    if any(b - a < 0.06 * span for a, b in zip(values, values[1:])):
        return
    for name, v in ends:
        ax.annotate(
            name,
            xy=(xs[-1], v),
            xytext=(6, 0),
            textcoords="offset points",
            va="center",
            ha="left",
            fontsize=9,
            color=INK,
            annotation_clip=False,
        )


def _draw_lines(ax, df, names: list[str], shown: list[str]) -> list[tuple[str, np.ndarray]]:
    """One line for each of ``names``, the first :data:`MAX_LINES` of them, each with a look
    of its own. Returns the label and the values of every line."""
    xs = df.index.to_numpy(dtype=float)
    series = []
    for i, (n, shown_name) in enumerate(zip(names[:MAX_LINES], shown)):
        y = df[n].to_numpy(dtype=float)
        ax.plot(xs, y, linewidth=2, label=shown_name, **line_look(i))
        series.append((shown_name, y))
    return series


def _line_legend(ax, total: int, beside: bool) -> None:
    """The legend of ``total`` lines. More lines than colours get a legend in columns,
    ``beside`` the chart where there is room for it, and its title says how many of the
    lines are drawn when not all of them are."""
    options: dict = {}
    if total > len(PALETTE):
        options = {"fontsize": 8, "ncols": 1 if total <= 12 else 2, "handlelength": 2.8}
        if beside:
            options.update(loc="center left", bbox_to_anchor=(1.0, 0.5))
    if total > MAX_LINES:
        options.update(title=msg("lines_shown", shown=MAX_LINES, total=total), title_fontsize=9)
    ax.legend(frameon=False, labelcolor=INK, **options)


def _panels(names: list[str]) -> list[list[str]]:
    """What the small charts show: one name each, or one variable with all its elements
    each when that would be more than :data:`MAX_LINES` charts."""
    if len(names) <= MAX_LINES:
        return [[n] for n in names]
    groups: dict[str, list[str]] = {}
    for n in names:
        groups.setdefault(n.split("[", 1)[0], []).append(n)
    return list(groups.values())


def _units_of(df, names):
    units = df.attrs.get("units") or {}
    return {n: units.get(n) for n in names}


def plot(
    df: TableLike,
    columns: str | Sequence[str] | None = None,
    *,
    ax: Axes | None = None,
    title: str | None = None,
    ylabel: str | None = None,
    labels: dict | None = None,
    subplots: bool | None = None,
    reference: dict | None = None,
    figsize: tuple[float, float] | None = None,
) -> Axes | np.ndarray:
    """Line chart of ``columns`` over time.

    Variables with different units are drawn as small multiples instead of
    sharing one axis (no dual axes). ``reference`` adds dashed reference lines,
    e.g. ``{"equilibrium": 100}``. ``df`` may be pandas, polars or pyarrow. The name of
    a variable with named dimensions draws a line for each of its elements: up to 24 lines
    share an axis, told apart by colour and line style, and of more elements the first 24
    are drawn and the legend says how many there are.
    """
    df = cast(pd.DataFrame, to_pandas(df))
    columns = plain(columns)
    labels = plain(labels)
    plt = pyplot()
    names = _names(df, columns)
    shown = [display_name(df, n, labels) for n in names]
    ensure_font(title, ylabel, *shown)
    units = _units_of(df, names)
    distinct_units = {u for u in units.values() if u}
    if subplots is None:
        # the elements of one variable share an axis, however many they are
        one_family = len({n.split("[", 1)[0] for n in names}) == 1
        subplots = len(distinct_units) > 1 or (len(names) > 8 and not one_family)
    xs = df.index.to_numpy(dtype=float)
    if subplots and len(names) > 1:
        panels = _panels(names)
        label_of = dict(zip(names, shown))
        found = len(panels)
        panels = panels[:MAX_LINES]
        # a panel with a legend takes a whole row, so that the legend stands beside its lines
        wide = any(len(group) > 1 for group in panels)
        ncols = 2 if len(panels) > 1 and not wide else 1
        nrows = math.ceil(len(panels) / ncols)
        fig, axes = plt.subplots(
            nrows,
            ncols,
            figsize=figsize or (10.5 if wide else 10, (4.0 if wide else 2.8) * nrows),
            sharex=True,
            squeeze=False,
            layout="constrained",
        )
        flat = axes.ravel()
        for a, group in zip(flat, panels):
            _draw_lines(a, df, group, [label_of[n] for n in group])
            head = label_of[group[0]]
            if len(group) > 1:
                base = group[0].split("[", 1)[0]
                head = display_name(df, base, labels)
                _line_legend(a, len(group), beside=True)
            a.set_title(with_unit(head, units.get(group[0])), fontsize=10, loc="left", color=INK)
            style_axes(a)
        for a in flat[len(panels) :]:
            a.set_visible(False)
        for a in axes[-1]:
            a.set_xlabel(time_label(df))
        if found > len(panels):
            fig.supxlabel(
                msg("lines_shown", shown=len(panels), total=found), fontsize=9, color=INK_SECONDARY
            )
        if title:
            fig.suptitle(title, x=0.01, ha="left", color=INK)
        sync_fonts(axes.flat[0].figure)
        return axes
    own = ax is None
    if ax is None:
        size = (8, 4.2) if len(names) <= len(PALETTE) else (10.5, 4.8)
        fig, ax = plt.subplots(layout="constrained", figsize=figsize or size)
    series = _draw_lines(ax, df, names, shown)
    for ref_name, value in (reference or {}).items():
        ax.axhline(value, color=INK_SECONDARY, linewidth=1.5, linestyle=(0, (6, 4)), zorder=1)
        ax.annotate(
            f"{ref_name} {value:,.4g}",
            xy=(1, value),
            xycoords=("axes fraction", "data"),
            xytext=(-4, 4),
            textcoords="offset points",
            ha="right",
            fontsize=9,
            color=INK_SECONDARY,
        )
    style_axes(ax)
    ax.set_xlabel(time_label(df))
    if ylabel is None and len(names) == 1:
        ylabel = with_unit(shown[0], units.get(names[0]))
    elif ylabel is None and len(distinct_units) == 1:
        only = distinct_units.pop()
        ylabel = None if dimensionless(only) else unit_text(only)
    if ylabel:
        ax.set_ylabel(ylabel)
    if title:
        ax.set_title(title, loc="left", color=INK)
    if len(names) >= 2:
        _line_legend(ax, len(names), beside=own)
        _end_labels(ax, xs, series)
    sync_fonts(ax.figure)
    return ax


def plot_phase(
    df: TableLike,
    x: str,
    y: str,
    *,
    ax: Axes | None = None,
    title: str | None = None,
    labels: dict | None = None,
    figsize: tuple[float, float] | None = None,
) -> Axes:
    """Plot ``y`` against ``x`` (a trajectory in state space)."""
    df = cast(pd.DataFrame, to_pandas(df))
    x, y, labels = plain(x), plain(y), plain(labels)
    plt = pyplot()
    xl, yl = display_name(df, x, labels), display_name(df, y, labels)
    ensure_font(title, xl, yl)
    if ax is None:
        _, ax = plt.subplots(layout="constrained", figsize=figsize or (5.5, 5))
    xv, yv = df[x].to_numpy(dtype=float), df[y].to_numpy(dtype=float)
    ax.plot(xv, yv, color=PALETTE[0], linewidth=2, solid_capstyle="round")
    ax.plot(
        [xv[0]],
        [yv[0]],
        "o",
        markersize=8,
        color=PALETTE[1],
        markeredgecolor=SURFACE,
        markeredgewidth=2,
        label="t₀",
    )
    ax.plot(
        [xv[-1]],
        [yv[-1]],
        "o",
        markersize=8,
        color=PALETTE[0],
        markeredgecolor=SURFACE,
        markeredgewidth=2,
        label="t₁",
    )
    style_axes(ax)
    ax.grid(axis="x", color="#e7e7e7", linewidth=1)
    units = df.attrs.get("units") or {}
    ax.set_xlabel(with_unit(xl, units.get(x)))
    ax.set_ylabel(with_unit(yl, units.get(y)))
    ax.legend(frameon=False, labelcolor=INK)
    if title:
        ax.set_title(title, loc="left", color=INK)
    sync_fonts(ax.figure)
    return ax


def plot_compare(
    results: Mapping[str, TableLike],
    column: str,
    *,
    ax: Axes | None = None,
    title: str | None = None,
    ylabel: str | None = None,
    figsize: tuple[float, float] | None = None,
    legend_title: str | None = None,
) -> Axes:
    """One variable across scenarios: ``{"baseline": df1, "policy": df2}``.

    The tables may be pandas, polars or pyarrow.
    """
    column = plain(column)
    results = {name: cast(pd.DataFrame, to_pandas(df)) for name, df in results.items()}
    plt = pyplot()
    names = list(results)
    ensure_font(title, ylabel, column, *names)
    if len(names) > 8:
        raise ValueError("compare at most 8 scenarios in one chart; use small multiples for more")
    if ax is None:
        _, ax = plt.subplots(layout="constrained", figsize=figsize or (8, 4.2))
    series = []
    first = None
    for i, n in enumerate(names):
        df = results[n]
        first = first if first is not None else df
        xs = df.index.to_numpy(dtype=float)
        y = df[column].to_numpy(dtype=float)
        ax.plot(xs, y, linewidth=2, label=str(n), **line_look(i))
        series.append((str(n), y))
    style_axes(ax)
    ax.set_xlabel(time_label(first))
    shown = display_name(first, column, None)
    unit = (first.attrs.get("units") or {}).get(column)
    ax.set_ylabel(ylabel or with_unit(shown, unit))
    if title:
        ax.set_title(title, loc="left", color=INK)
    if len(names) >= 2:
        ax.legend(frameon=False, labelcolor=INK, title=legend_title, alignment="left")
        _end_labels(ax, first.index.to_numpy(dtype=float), series)
    sync_fonts(ax.figure)
    return ax


def plot_ensemble(
    ens: Ensemble,
    name: str,
    *,
    bands: Sequence[float] = (50, 90),
    ax: Axes | None = None,
    title: str | None = None,
    runs: int = 0,
    figsize: tuple[float, float] | None = None,
    color_slot: int = 0,
) -> Axes:
    """Fan chart: median line with central bands across runs (e.g. 50% and 90%).

    ``color_slot`` picks one of the eight colours of the palette, from 0 to 7.
    """
    if color_slot not in range(len(PALETTE)):
        raise ValueError(f"color_slot must be a whole number from 0 to {len(PALETTE) - 1}")
    name = plain(name)
    plt = pyplot()
    shown = (ens.meta.get("labels") or {}).get(name, name)
    ensure_font(title, shown)
    if ax is None:
        _, ax = plt.subplots(layout="constrained", figsize=figsize or (8, 4.2))
    colour = PALETTE[color_slot]
    data = ens[name].to_numpy()
    xs = ens.times
    for k in range(min(runs, ens.n_runs)):
        ax.plot(xs, data[:, k], color=colour, linewidth=0.6, alpha=0.25)
    for width, alpha in zip(sorted(bands, reverse=True), (0.10, 0.20, 0.30)):
        lo, hi = (100 - width) / 2, 100 - (100 - width) / 2
        qlo, qhi = np.nanpercentile(data, [lo, hi], axis=1)
        ax.fill_between(
            xs, qlo, qhi, color=colour, alpha=alpha, linewidth=0, label=msg("band", lo=lo, hi=hi)
        )
    ax.plot(xs, np.nanmedian(data, axis=1), color=colour, linewidth=2, label=label("median"))
    style_axes(ax)
    ax.set_xlabel(time_label(ens))
    unit = (ens.meta.get("units") or {}).get(name)
    ax.set_ylabel(with_unit(shown, unit))
    ax.set_title(title or msg("ensemble_title", name=shown, n=ens.n_runs), loc="left", color=INK)
    ax.legend(frameon=False, labelcolor=INK)
    sync_fonts(ax.figure)
    return ax


def plot_fit(
    simulated: TableLike,
    observed: TableLike,
    columns: Sequence[str] | None = None,
    *,
    title: str | None = None,
    figsize: tuple[float, float] | None = None,
) -> np.ndarray:
    """Simulated lines against observed points, one panel per variable."""
    simulated = cast(pd.DataFrame, to_pandas(simulated))
    observed = cast(pd.DataFrame, to_pandas(observed))
    columns = plain(columns)
    plt = pyplot()
    cols = (
        list(columns)
        if columns is not None
        else [c for c in observed.columns if c in simulated.columns]
    )
    ensure_font(title, *cols)
    n = len(cols)
    fig, axes = plt.subplots(
        n, 1, figsize=figsize or (8, 3.2 * n), squeeze=False, sharex=True, layout="constrained"
    )
    for a, c in zip(axes[:, 0], cols):
        a.plot(
            simulated.index.to_numpy(dtype=float),
            simulated[c].to_numpy(dtype=float),
            color=PALETTE[0],
            linewidth=2,
            label=label("simulated"),
        )
        a.plot(
            time_values(observed.index),
            observed[c].to_numpy(dtype=float),
            "o",
            markersize=5,
            color=PALETTE[1],
            markeredgecolor=SURFACE,
            markeredgewidth=1,
            label=label("observed"),
        )
        unit = (simulated.attrs.get("units") or {}).get(c)
        a.set_title(
            with_unit(display_name(simulated, c, None), unit), loc="left", fontsize=10, color=INK
        )
        style_axes(a)
        a.legend(frameon=False, labelcolor=INK)
    axes[-1, 0].set_xlabel(time_label(simulated))
    if title:
        fig.suptitle(title, x=0.01, ha="left", color=INK)
    sync_fonts(axes.flat[0].figure)
    return axes


def plot_runs(ens: Ensemble, name: str, kind: str = "auto", **kwargs) -> Axes:
    """What :meth:`moniac.Ensemble.plot` draws: one line per run, or a fan chart.

    Up to 8 runs get one line each (:func:`plot_compare`), more get a fan chart
    (:func:`plot_ensemble`); ``kind="lines"`` or ``kind="fan"`` forces the form.
    """
    if kind == "lines" or (kind == "auto" and ens.n_runs <= 8):
        runs = {lab: ens.run(i) for i, lab in enumerate(ens.run_labels())}
        varying = ens.varying()
        if len(varying) == 1:
            kwargs.setdefault(
                "legend_title", (ens.meta.get("labels") or {}).get(varying[0], varying[0])
            )
        return plot_compare(runs, name, **kwargs)
    return plot_ensemble(ens, name, **kwargs)


def plot_scenarios(result: ExperimentResult, column: str | None = None, **kwargs) -> Axes:
    """What ``ExperimentResult.plot()`` draws: one variable across the scenarios.

    The variable defaults to the first watched one and the title to the question.
    """
    column = plain(column)
    column = column or (
        result.watch[0] if result.watch else next(iter(result.results.values())).columns[0]
    )
    first = next(iter(result.results.values()))
    if column not in first.columns:  # a variable with dimensions: its first element
        column = (family_columns(first.attrs, first.columns, column) or [column])[0]
    if "title" not in kwargs and result.question:
        kwargs["title"] = result.question
    return plot_compare(result.results, column, **kwargs)


def plot_backcast(
    result: BackcastResult, columns: str | Sequence[str] | None = None, **kwargs
) -> Axes | np.ndarray:
    """What ``BackcastResult.plot()`` draws: the run with the policy, targets as diamonds."""
    cols = columns or list(dict.fromkeys(result.achieved["variable"]))
    ax = plot(result.run, cols, **kwargs)
    try:
        for r in result.achieved.itertuples(index=False):
            if hasattr(ax, "plot"):
                ax.plot(
                    [r.time],
                    [r.target],
                    marker="D",
                    markersize=8,
                    color=INK_SECONDARY,
                    markeredgecolor=SURFACE,
                    markeredgewidth=2,
                    linestyle="none",
                )
    except Exception:  # pragma: no cover - cosmetic only
        pass
    return ax


def plot_optimum(
    result: OptimizeResult, columns: str | Sequence[str] | None = None, **kwargs
) -> Axes | np.ndarray:
    """What ``OptimizeResult.plot()`` draws: the run with the best constants.

    By default it shows the variable the objective names (``"final:GDP"`` shows ``GDP``),
    or the stocks when the objective is a function.
    """
    if columns is None and ":" in result.objective:
        name = result.objective.rsplit(":", 1)[1]
        columns = name if name in result.run.columns else None
    return plot(result.run, columns, **kwargs)


def plot_eigenvalues(
    result: EquilibriumResult,
    *,
    ax: Axes | None = None,
    title: str | None = None,
    figsize: tuple[float, float] | None = None,
) -> Axes:
    """What ``EquilibriumResult.plot()`` draws: the eigenvalues in the complex plane.

    The shaded left half is where every eigenvalue of a stable equilibrium lies; points
    above or below the horizontal axis come with oscillation.
    """
    plt = pyplot()
    ev = np.asarray(result.eigenvalues, dtype=complex)
    if ax is None:
        _, ax = plt.subplots(layout="constrained", figsize=figsize or (5.5, 4.2))
    span = float(np.max(np.abs(ev))) * 1.25 if ev.size else 1.0
    span = span or 1.0
    ax.axvspan(-span, 0, color=PALETTE[0], alpha=0.07, linewidth=0)
    ax.axhline(0, color=INK_SECONDARY, linewidth=1)
    ax.axvline(0, color=INK_SECONDARY, linewidth=1)
    ax.plot(np.real(ev), np.imag(ev), "o", color=PALETTE[0], markersize=8, markeredgecolor=SURFACE)
    ax.set_xlim(-span, span)
    ax.set_ylim(-span, span)
    ax.set_xlabel(label("real_part"))
    ax.set_ylabel(label("imag_part"))
    shown = title if title is not None else result.stability
    ensure_font(shown)
    ax.set_title(shown, loc="left", color=INK)
    style_axes(ax)
    sync_fonts(ax.figure)
    return ax
