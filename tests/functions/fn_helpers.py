"""Shared helpers for the tests of built-in functions in ``tests/functions/``.

Every test checks a function against a closed form or a hand calculation: an explicit
NumPy recurrence that does what Euler integration does, step by step. ``@covers(...)``
records which built-ins a test checks; ``test_coverage.py`` fails when a public built-in
has no test.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

import numpy as np

import moniac as mn

#: The two time steps every function is checked at.
DTS = (1.0, 0.25)

#: Built-in name -> tests that check it.
COVERED: dict[str, list[str]] = {}


def covers(*names: str):
    """Record that the decorated test checks the built-ins ``names``."""

    def mark(fn):
        for name in names:
            COVERED.setdefault(name, []).append(f"{fn.__module__}.{fn.__name__}")
        return fn

    return mark


def model(text: str, *, stop: float = 10, dt: float = 1.0, start: float = 0) -> mn.Model:
    """A model from SD-Markdown text with the given time settings."""
    return mn.parse(f"{text}\n@sim start={start} stop={stop} dt={dt}")


def run(text: str, *, stop: float = 10, dt: float = 1.0, start: float = 0, **kwargs):
    """Run SD-Markdown text and return the DataFrame."""
    return model(text, stop=stop, dt=dt, start=start).run(**kwargs)


def grid(start: float, stop: float, dt: float) -> np.ndarray:
    """The times moniac saves at: ``start, start + dt, ..., stop``."""
    n = int(round((stop - start) / dt))
    return start + dt * np.arange(n + 1)


def close(actual, expected, rtol: float = 1e-12, atol: float = 1e-12) -> None:
    np.testing.assert_allclose(np.asarray(actual, dtype=float), expected, rtol=rtol, atol=atol)


def check_ensemble(
    text: str,
    param: str,
    values: Sequence[float],
    column: str,
    expected: Callable[[np.ndarray, float], np.ndarray],
    *,
    dt: float,
    stop: float = 10,
    rtol: float = 1e-12,
    atol: float = 1e-12,
) -> None:
    """Run ``text`` with ``param`` as an array: every run must match ``expected(t, value)``
    and the single run with that value."""
    m = model(text, stop=stop, dt=dt)
    ens = m.run({param: list(values)})
    assert ens.n_runs == len(values)
    frame = ens[column]
    t = frame.index.to_numpy()
    for i, value in enumerate(values):
        close(frame[i].to_numpy(), expected(t, value), rtol, atol)
        close(frame[i].to_numpy(), m.run({param: value})[column].to_numpy(), 1e-12, 1e-12)


def step_input(t: np.ndarray, dt: float, base: float, height: float, at: float) -> np.ndarray:
    """``base + STEP(height, at)`` as moniac computes it (on when ``t + dt/2 > at``)."""
    return base + np.where(t + dt / 2 > at, height, 0.0)


def smooth_chain(x: np.ndarray, tau, n: int, init: float, dt: float) -> np.ndarray:
    """Euler steps of ``n`` first-order smooths in a row, each with time ``tau / n``."""
    x = np.asarray(x, dtype=float)
    tau = np.broadcast_to(np.asarray(tau, dtype=float), x.shape)
    s = np.full(n, float(init))
    out = np.empty_like(x)
    for k in range(len(x)):
        out[k] = s[-1]
        stage = tau[k] / n
        prev = np.concatenate(([x[k]], s[:-1]))
        s = s + dt * (prev - s) / stage
    return out


def material_chain(x: np.ndarray, tau, n: int, init: float, dt: float):
    """Euler steps of an ``n``-stage material delay; returns (output, material in transit)."""
    x = np.asarray(x, dtype=float)
    tau = np.broadcast_to(np.asarray(tau, dtype=float), x.shape)
    s = np.full(n, float(init) * tau[0] / n)
    out = np.empty_like(x)
    transit = np.empty_like(x)
    for k in range(len(x)):
        stage = tau[k] / n
        o = s / stage
        out[k] = o[-1]
        transit[k] = s.sum()
        inflow = np.concatenate(([x[k]], o[:-1]))
        s = s + dt * (inflow - o)
    return out, transit
