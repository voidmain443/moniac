"""Step-by-step simulation ("management flight simulator").

A :class:`Simulator` advances a model a few steps at a time and lets you
change constants between steps — the basis for decision games, policy
experiments with people in the loop, and agents (rules, RL, LLMs) that make
decisions inside a running model.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ..core import functions as F
from ..core.integrator import FIXED_STEP, Stepper
from ..errors import SimulationError


class Simulator:
    """A run you advance yourself, changing constants on the way.

    ::

        sim = model.simulator()
        sim.advance(10)            # ten time units
        sim.set(tax_rate=0.3)      # a policy change at t = 10
        sim.run_to_end()           # the whole run, as a result table

    ``params`` and the time settings work as in :meth:`Model.run`.
    """

    def __init__(
        self,
        model,
        params=None,
        *,
        start=None,
        stop=None,
        dt=None,
        method=None,
        seed: int | None = 0,
        data=None,
    ):
        self.model = model
        t0, t1, step, _ = model._resolve_time(start, stop, dt, None)
        self._values, self._dynamic, self._lookups, size, _ = model._inputs(params, data)
        if size is not None:
            raise SimulationError("Simulator runs one model at a time; pass scalar parameters")
        self.comp = model.compiled
        self.ctx = F.RunContext(t0, t1, step, seed=seed)
        self.ctx.saveper = step
        self.method = (method or model.method or "euler").lower()
        if self.method not in FIXED_STEP:
            self.method = "rk4"  # adaptive solvers cannot pause between steps
        init, ev = self._build()
        with np.errstate(all="ignore"):
            self.stepper = Stepper(init, ev, self.ctx, len(self.comp.stock_names), self.method)
        self._times: list[float] = []
        self._rows: list[tuple] = []
        self._changes: list[dict] = []
        self._record()

    def _build(self):
        factory = self.comp.factory(frozenset(self._dynamic))
        return factory(self._values, self._lookups, self._dynamic, self.ctx)

    def _record(self, replace: bool = False) -> None:
        with np.errstate(all="ignore"):
            k1, rec = self.stepper.evaluate()
        self._k1 = k1
        row = tuple(float(v) for v in rec)
        if replace and self._times and abs(self._times[-1] - self.time) < 1e-12:
            self._rows[-1] = row
        else:
            self._times.append(self.time)
            self._rows.append(row)

    # ------------------------------------------------------------------
    @property
    def time(self) -> float:
        """The current time."""
        return self.stepper.time

    @property
    def done(self) -> bool:
        """True once the run has reached its stop time."""
        return self.time >= self.ctx.t1 - self.ctx.half_dt

    @property
    def state(self) -> dict:
        """Current value of every recorded variable."""
        return dict(zip(self.comp.record_names, self._rows[-1]))

    def __getitem__(self, name: str) -> float:
        return self.state[name]

    def set(self, **params) -> Simulator:
        """Change constants from the current time onwards."""
        for name, value in params.items():
            e = self.model.elements.get(name)
            if e is None or e.kind != "const":
                raise SimulationError(f"'{name}' is not a constant of this model")
            if callable(value):
                self._dynamic[name] = value
            else:
                self._values[name] = float(value)
                self._dynamic.pop(name, None)
            self._changes.append({"time": self.time, "name": name, "value": value})
        init, ev = self._build()
        self.stepper.ev = ev
        self._record(replace=True)
        return self

    def step(self, n: int = 1) -> Simulator:
        """Advance ``n`` time steps (``dt`` each)."""
        for _ in range(int(n)):
            if self.done:
                break
            with np.errstate(all="ignore"):
                self.stepper.advance(self._k1)
            self._record()
        return self

    def advance(self, duration: float | None = None, until: float | None = None) -> Simulator:
        """Advance by ``duration`` time units, or until time ``until``."""
        if until is None:
            until = self.time + (duration if duration is not None else self.ctx.dt)
        n = int(round((min(until, self.ctx.t1) - self.time) / self.ctx.dt))
        return self.step(max(n, 0))

    def run_to_end(self) -> pd.DataFrame:
        """Advance to the stop time and return :attr:`history`."""
        while not self.done:
            self.step(1000)
        return self.history

    @property
    def history(self) -> pd.DataFrame:
        """The run so far, as a result table."""
        df = pd.DataFrame(
            self._rows,
            index=pd.Index(self._times, name="time"),
            columns=list(self.comp.record_names),
        )
        df.attrs.update(
            {
                "model": self.model.name,
                "time_unit": self.model.time_unit,
                "units": self.model.units,
                "kinds": {n: self.model.elements[n].kind for n in self.comp.record_names},
                "labels": {n: self.model.label(n) for n in self.comp.record_names},
                "dt": self.ctx.dt,
            }
        )
        return df

    @property
    def changes(self) -> pd.DataFrame:
        """Log of parameter changes made during the run."""
        return pd.DataFrame(self._changes, columns=["time", "name", "value"])

    def __repr__(self) -> str:
        return f"<Simulator {self.model.name!r} at t={self.time:g} of {self.ctx.t1:g}>"
