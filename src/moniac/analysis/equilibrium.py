"""Steady states and their stability (eigenvalues of the Jacobian)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from ..core import functions as F
from ..core.dims import as_values
from ..core.model import Model, prepare_inputs
from ..core.symbolic import plain
from ..errors import SimulationError
from ..i18n import get_lang, msg
from ._facade import EquilibriumResultFacade
from .protocol import Summary

_LABELS = {
    "stable": {"en": "stable", "ko": "안정"},
    "stable_osc": {"en": "stable, damped oscillation", "ko": "안정 (감쇠 진동)"},
    "unstable": {"en": "unstable", "ko": "불안정"},
    "unstable_osc": {"en": "unstable, growing oscillation", "ko": "불안정 (증폭 진동)"},
    "center": {"en": "neutral: sustained oscillation (center)", "ko": "중립: 지속 진동 (중심점)"},
    "marginal": {"en": "marginal (zero eigenvalue)", "ko": "경계 (고유값 0)"},
}


@dataclass
class EquilibriumResult(EquilibriumResultFacade):
    """What :func:`equilibrium` found.

    It answers the calls of every analysis result
    (:class:`~moniac.analysis.protocol.AnalysisResult`): :meth:`summary`,
    :meth:`to_frame`, :meth:`plot` and ``model``.

    Attributes
    ----------
    success, residual:
        Whether a steady state was found, and the largest net flow left there.
    stocks, values:
        Stock values at the steady state, and every variable there.
    eigenvalues, jacobian:
        The linearisation around the steady state.
    stability:
        A sentence such as ``"stable, damped oscillation"``.
    period:
        Period of the oscillation in time units, when the eigenvalues are complex.
    model:
        The model analysed; it is unchanged.
    """

    success: bool
    stocks: pd.Series
    values: pd.Series
    eigenvalues: np.ndarray
    jacobian: pd.DataFrame
    stability: str
    period: float | None
    residual: float
    model: Model | None = None

    def __repr__(self) -> str:
        period = f", {msg('period')}≈{self.period:.4g}" if self.period else ""
        state = ", ".join(f"{k}={v:.6g}" for k, v in self.stocks.items())
        head = msg("eq_found") if self.success else msg("eq_not_found")
        return f"<{head}: {state}; {self.stability}{period}>"

    def to_frame(self) -> pd.DataFrame:
        """The stocks at the steady state, one row each with its ``value``."""
        frame = self.stocks.astype(float).to_frame("value")
        frame.index.name = "name"
        return frame

    def summary(self) -> Summary:
        """Whether a steady state was found, its stability, the stocks and the eigenvalues."""
        head = msg("eq_found") if self.success else msg("eq_not_found")
        period = f", {msg('period')} ≈ {self.period:.4g}" if self.period else ""
        eigenvalues = pd.DataFrame(
            {"real": np.real(self.eigenvalues), "imag": np.imag(self.eigenvalues)}
        )
        return Summary(
            f"{head}: {self.stability}{period}",
            {"values": self.to_frame(), "eigenvalues": eigenvalues},
        )

    def _repr_html_(self) -> str:
        return self.summary()._repr_html_()


def _jacobian(f, x: np.ndarray) -> np.ndarray:
    n = len(x)
    J = np.empty((n, n))
    for j in range(n):
        h = 1e-6 * max(abs(x[j]), 1.0)
        xp, xm = x.copy(), x.copy()
        xp[j] += h
        xm[j] -= h
        J[:, j] = (f(xp) - f(xm)) / (2 * h)
    return J


def classify(eigenvalues: np.ndarray, scale: float = 1.0) -> tuple[str, float | None]:
    """Stability label and oscillation period from eigenvalues."""
    lang = get_lang()
    if len(eigenvalues) == 0:
        return _LABELS["marginal"][lang], None
    tol = 1e-7 * max(scale, 1.0)
    re_max = float(np.max(np.real(eigenvalues)))
    complex_ = [z for z in eigenvalues if abs(z.imag) > tol]
    dominant = max(complex_, key=lambda z: z.real) if complex_ else None
    period = 2 * np.pi / abs(dominant.imag) if dominant is not None else None
    osc = dominant is not None and abs(dominant.real - re_max) <= max(tol, 1e-6 * abs(re_max))
    if re_max < -tol:
        key = "stable_osc" if osc else "stable"
    elif re_max > tol:
        key = "unstable_osc" if osc else "unstable"
    else:
        key = "center" if osc else "marginal"
    return _LABELS[key][lang], period


def equilibrium(
    model: Model,
    guess: dict | None = None,
    params: dict | None = None,
    t: float | None = None,
    tol: float = 1e-10,
) -> EquilibriumResult:
    """Find stock values where every net flow is zero, then classify stability.

    ``guess`` gives starting values for some stocks (default: the initial
    values). Time-dependent inputs are evaluated at ``t`` (default: start).
    """
    guess = plain(guess)
    params = plain(params)
    from scipy.optimize import root

    comp = model.compiled
    values, dynamic, lookups, size, _ = prepare_inputs(model, params, None)
    if size is not None:
        raise SimulationError("equilibrium() needs scalar parameters")
    comp = comp.with_orders(comp.run_orders(values, dynamic)[0][0])
    ctx = F.RunContext(model.start, model.stop, model.dt)
    init, ev = comp.factory(frozenset(dynamic))(values, lookups, dynamic, ctx)
    t_eval = model.start if t is None else float(t)
    with np.errstate(all="ignore"):
        x0 = np.array(init(model.start), dtype=float)
    state = comp.state_names
    for name, v in (guess or {}).items():
        if name in state:
            x0[state.index(name)] = float(v)
            continue
        # a stock with dimensions: one number for all its elements, or values by element
        dims = comp.nodes[name].dims if comp.space and name in comp.nodes else ()
        if not dims or name not in comp.stock_names:
            raise SimulationError(msg("equilibrium_guess", name=name, stocks=", ".join(state)))
        columns = comp.space.columns(name)
        start = state.index(columns[0])
        space = [model.dims[d] for d in dims]
        base = x0[start : start + len(columns)].reshape(comp.space.shape(dims))
        x0[start : start + len(columns)] = np.broadcast_to(
            as_values(v, space, name, base=base), base.shape
        ).reshape(-1)

    def f(x):
        with np.errstate(all="ignore"):
            return np.array(ev(t_eval, x)[0], dtype=float)

    sol = root(f, x0, method="hybr", tol=tol)
    x = sol.x
    resid = float(np.max(np.abs(f(x)))) if len(x) else 0.0
    success = bool(sol.success or resid < 1e-8 * (1 + float(np.max(np.abs(x))) if len(x) else 1))
    J = _jacobian(f, x)
    eig = np.linalg.eigvals(J) if len(x) else np.array([])
    stability, period = classify(eig, scale=float(np.max(np.abs(J))) if J.size else 1.0)
    labels = []
    user = []
    for s in comp.stock_names:
        node = comp.nodes[s]
        columns = comp.space.columns(s) if comp.space else [s]
        user += [node.user] * len(columns)
        labels += columns if node.user else [f"{node.owner}·{c.strip('_')}" for c in columns]
    with np.errstate(all="ignore"):  # an infinity is a value here, as in a run
        _, rec = ev(t_eval, x)
    return EquilibriumResult(
        model=model,
        success=success,
        stocks=pd.Series(
            {s: x[i] for i, s in enumerate(state) if user[i]},
            name="equilibrium",
        ),
        values=pd.Series(dict(zip(comp.columns, map(float, rec))), name="equilibrium"),
        eigenvalues=eig,
        jacobian=pd.DataFrame(J, index=labels, columns=labels),
        stability=stability,
        period=period,
        residual=resid,
    )
