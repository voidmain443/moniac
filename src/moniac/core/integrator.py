"""Numerical integration: Euler (Vensim default), RK2 (Heun) and RK4.

Values are recorded the way Vensim records them: auxiliaries and flows at
time *t* are computed from the stocks at time *t*, then the stocks move one
step forward.
"""

from __future__ import annotations

import warnings

import numpy as np

from ..errors import SimulationError, SimulationWarning, shown_text
from ..i18n import msg

FIXED_STEP = ("euler", "rk2", "rk4")
# Adaptive solvers from scipy.integrate.solve_ivp (error-controlled step size).
ADAPTIVE = {
    "rk45": "RK45",
    "rk23": "RK23",
    "dop853": "DOP853",
    "radau": "Radau",
    "bdf": "BDF",
    "lsoda": "LSODA",
}
METHODS = FIXED_STEP + tuple(ADAPTIVE)


def _packed(values, shape) -> np.ndarray:
    """The state of a model with dimensions, which packs its values into one array itself."""
    return values


def _state(values, shape) -> np.ndarray:
    if len(shape) == 1:
        return np.array(values, dtype=float).reshape(shape)
    arr = np.empty(shape)
    for i, v in enumerate(values):
        arr[i] = v
    return arr


#: The most values that a run saves: rows times columns times the members of an
#: ensemble (SEM-RUN-5). A run that asks for more is refused before its table is made.
MAX_SAVED = 100_000_000


def check_saved(rows: int, columns: int, size: int | None, ctx) -> None:
    """Refuse a run whose table would hold more than :data:`MAX_SAVED` values."""
    count = rows * max(columns, 1) * (size or 1)
    if count > MAX_SAVED:
        raise SimulationError(
            msg(
                "run_too_large",
                rows=rows,
                columns=columns,
                members=size or 1,
                count=count,
                limit=MAX_SAVED,
                start=ctx.t0,
                stop=ctx.t1,
                dt=ctx.dt,
                saveper=ctx.saveper,
            )
        )


def save_steps(n_steps: int, every: int) -> list[int]:
    steps = list(range(0, n_steps + 1, every))
    if steps[-1] != n_steps:
        steps.append(n_steps)
    return steps


class Stepper:
    """Advance a compiled model one time step at a time.

    Used by batch runs (:func:`integrate`) and by the interactive
    :class:`~moniac.experiment.simulator.Simulator`.
    """

    def __init__(self, init, ev, ctx, n_stocks: int, method: str = "euler"):
        method = method.lower()
        if method not in FIXED_STEP:
            raise SimulationError(
                f"step-by-step simulation supports {FIXED_STEP}, not '{shown_text(method)}'"
            )
        self.ev = ev
        self.ctx = ctx
        self.method = method
        self.shape = (n_stocks,) if ctx.size is None else (n_stocks, ctx.size)
        self.n = 0
        ctx.step_index = 0
        ctx.primary = True
        try:
            first = init(np.float64(ctx.t0))
            self.as_state = _packed if isinstance(first, np.ndarray) else _state
            self.state = self.as_state(first, self.shape)
        except Exception as exc:  # pragma: no cover - re-raised with context
            raise SimulationError(f"initialisation failed: {exc}") from exc

    @property
    def time(self) -> float:
        # numpy scalar: division by zero gives inf/nan (reported later) instead of raising
        return np.float64(self.ctx.t0 + self.n * self.ctx.dt)

    def evaluate(self):
        """Rates and recorded values at the current time (first RK stage)."""
        ctx = self.ctx
        ctx.step_index = self.n
        ctx.primary = True
        return self.ev(self.time, self.state)

    def advance(self, k1=None) -> None:
        """Move the stocks one ``dt`` forward."""
        ctx, dt, t, s = self.ctx, self.ctx.dt, self.time, self.state
        as_state = self.as_state
        if k1 is None:
            k1, _ = self.evaluate()
        k1 = as_state(k1, self.shape)
        if self.method == "euler":
            new = s + dt * k1
        else:
            ctx.primary = False
            if self.method == "rk2":
                k2 = as_state(self.ev(t + dt, s + dt * k1)[0], self.shape)
                new = s + (dt / 2.0) * (k1 + k2)
            else:
                h = dt / 2.0
                k2 = as_state(self.ev(t + h, s + h * k1)[0], self.shape)
                k3 = as_state(self.ev(t + h, s + h * k2)[0], self.shape)
                k4 = as_state(self.ev(t + dt, s + dt * k3)[0], self.shape)
                new = s + (dt / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)
            ctx.primary = True
        self.state = new
        self.n += 1


#: A table that a run writes only some members of an ensemble into, with their positions.
Into = tuple[np.ndarray, np.ndarray]


def _save(row: np.ndarray, rec, into: Into | None) -> None:
    """Write the values ``rec`` of one saved time into ``row`` of a table."""
    if into is not None:
        members = into[1]
        for i, v in enumerate(rec):
            row[i, members] = v[members] if np.ndim(v) else v
    elif row.ndim == 1 or isinstance(rec, np.ndarray):
        row[:] = rec
    else:
        for i, v in enumerate(rec):
            row[i] = v


def integrate(
    init, ev, ctx, n_stocks: int, n_rec: int, method: str = "euler", into: Into | None = None
):
    """Run from ``ctx.t0`` to ``ctx.t1``; return ``(times, values)``.

    ``values`` has shape ``(n_saved, n_rec)`` for a single run and
    ``(n_saved, n_rec, size)`` for an ensemble. ``into`` gives the table of an earlier
    run of the ensemble and the positions of the members to write there, and no table
    is made.
    """
    dt = ctx.dt
    n_steps = int(round((ctx.t1 - ctx.t0) / dt))
    every = max(1, int(round(ctx.saveper / dt)))
    size = ctx.size
    # the saved steps are counted, never listed: a run may have any number of steps
    regular = n_steps // every + 1
    n_rows = regular + (1 if n_steps % every else 0)  # the last step is always saved
    check_saved(n_rows, n_rec, size, ctx)
    if into is not None:
        out = into[0]
    else:
        out = np.empty((n_rows, n_rec) if size is None else (n_rows, n_rec, size))
    pos, next_save = 0, 0
    with np.errstate(all="ignore"):
        stepper = Stepper(init, ev, ctx, n_stocks, method)
        for n in range(n_steps + 1):
            try:
                k1, rec = stepper.evaluate()
            except Exception as exc:
                raise SimulationError(f"t={stepper.time:g}: {exc}") from exc
            if n == next_save:
                _save(out[pos], rec, into)
                pos += 1
                next_save = pos * every if pos < regular else (n_steps if pos < n_rows else -1)
            if n == n_steps:
                break
            try:
                stepper.advance(k1)
            except Exception as exc:
                raise SimulationError(f"t={stepper.time:g}: {exc}") from exc
    steps = np.arange(regular, dtype=float) * every
    if n_rows > regular:
        steps = np.append(steps, float(n_steps))
    times = ctx.t0 + dt * steps
    return times, out


def integrate_adaptive(
    init,
    ev,
    ctx,
    n_stocks: int,
    n_rec: int,
    method: str = "rk45",
    rtol: float = 1e-6,
    atol: float = 1e-9,
    into: Into | None = None,
):
    """Run with an error-controlled solver from :func:`scipy.integrate.solve_ivp`.

    Results are reported every ``ctx.saveper`` time units (and at ``ctx.t1``).
    The caller must make sure the model has no step-based functions (random
    numbers, ``DELAY_FIXED``, ``TIME_STEP``). ``into`` is that of :func:`integrate`.
    """
    size = ctx.size
    shape = (n_stocks,) if size is None else (n_stocks, size)
    ctx.step_index = 0
    ctx.primary = True
    span = ctx.t1 - ctx.t0
    n_save = int(np.floor(span / ctx.saveper + 1e-9))
    check_saved(n_save + 2, n_rec, size, ctx)
    # after the check: a run that is refused needs no solver, and the first import of
    # scipy in a process takes seconds
    from scipy.integrate import solve_ivp

    t_eval = ctx.t0 + ctx.saveper * np.arange(n_save + 1)
    if ctx.t1 - t_eval[-1] > 1e-9 * max(1.0, abs(span)):
        t_eval = np.append(t_eval, ctx.t1)
    t_eval[-1] = min(t_eval[-1], ctx.t1)
    with np.errstate(all="ignore"):
        try:
            first = init(np.float64(ctx.t0))
            as_state = _packed if isinstance(first, np.ndarray) else _state
            y0 = as_state(first, shape).ravel()
        except Exception as exc:  # pragma: no cover - re-raised with context
            raise SimulationError(f"initialisation failed: {exc}") from exc

        def fun(t, y):
            k, _ = ev(np.float64(t), y.reshape(shape))
            return as_state(k, shape).ravel()

        try:
            sol = solve_ivp(
                fun,
                (ctx.t0, ctx.t1),
                y0,
                method=ADAPTIVE[method],
                t_eval=t_eval,
                rtol=rtol,
                atol=atol,
            )
        except Exception as exc:
            raise SimulationError(f"{method}: {exc}") from exc
        if into is not None:
            out = into[0]
            out[:, :, into[1]] = np.nan
        else:
            shape_out = (len(t_eval), n_rec) if size is None else (len(t_eval), n_rec, size)
            out = np.full(shape_out, np.nan)
        for i, t in enumerate(sol.t):
            _, rec = ev(np.float64(t), sol.y[:, i].reshape(shape))
            _save(out[i], rec, into)
    if not sol.success:
        warnings.warn(
            f"{method} stopped at t={sol.t[-1] if len(sol.t) else ctx.t0:g}: {sol.message}",
            SimulationWarning,
            stacklevel=3,
        )
    return t_eval, out
