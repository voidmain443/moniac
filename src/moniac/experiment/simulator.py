"""Step-by-step simulation ("management flight simulator").

A :class:`Simulator` advances a model a few steps at a time and lets you
change constants between steps — the basis for decision games, policy
experiments with people in the loop, and agents (rules, RL, LLMs) that make
decisions inside a running model. A ``for`` loop over a simulator steps
through the run, so a decision rule is ordinary Python::

    sim = model.simulator()
    for t in sim:
        if sim["inventory"] < 200:
            sim["order_rate"] = 80
    df = sim.history
"""

from __future__ import annotations

import warnings
from collections.abc import Iterator, Mapping
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd

from ..core import functions as F
from ..core.dims import shown_count
from ..core.frames import output
from ..core.integrator import ADAPTIVE, MAX_SAVED, Stepper
from ..core.model import ConstantChanges, prepare_inputs, resolve_time, result_meta
from ..core.seeding import UNSET, Unset, resolve_rng
from ..core.symbolic import as_name
from ..core.timeutil import time_function
from ..errors import ModelError, SimulationError, SimulationWarning, shown_text
from ..i18n import msg

if TYPE_CHECKING:
    from ..core.frames import TableLike
    from ..core.model import Model


class Simulator:
    """A run you advance yourself, changing constants on the way.

    ::

        sim = model.simulator()
        sim.advance(10)            # ten time units
        sim.set(tax_rate=0.3)      # a policy change at t = 10
        sim.run_to_end()           # the whole run, as a result table

    Iterating steps through the run: ``for t in sim:`` gives the current time,
    and the next turn of the loop advances one step (:meth:`steps` takes other
    intervals). ``sim["x"]`` reads a variable now and ``sim["rate"] = 0.3``
    changes a constant from now on. ``params``, the time settings, ``rng`` and
    ``data`` work as in :meth:`Model.run`; ``seed`` is the deprecated name of ``rng``.

    The simulator steps with ``euler``, ``rk2`` or ``rk4``. An adaptive ``method``
    (``rk45`` and the others) cannot pause between steps: the simulator then runs
    ``rk4`` at the model's ``dt`` and warns, because that ``dt`` may be too large for
    a fixed step.
    """

    def __init__(
        self,
        model: Model,
        params: Mapping | None = None,
        *,
        start: float | None = None,
        stop: float | None = None,
        dt: float | None = None,
        method: str | None = None,
        rng: int | np.random.Generator | None = 0,
        data: TableLike | Mapping | None = None,
        seed: int | None | Unset = UNSET,
    ):
        self.model = model
        t0, t1, step, _ = resolve_time(model, start, stop, dt, None)
        self._values, self._dynamic, self._lookups, size, _ = prepare_inputs(model, params, data)
        if size is not None:
            raise SimulationError(msg("simulator_one_run"))
        comp = model.compiled
        self.comp = comp.with_orders(comp.run_orders(self._values, self._dynamic)[0][0])
        self.ctx = F.RunContext(t0, t1, step, seed=resolve_rng(rng, seed))
        self.ctx.saveper = step
        self.method = (method or model.method or "euler").lower()
        if self.method in ADAPTIVE:  # adaptive solvers cannot pause between steps
            warnings.warn(
                msg("simulator_method", method=self.method, dt=f"{step:g}"),
                SimulationWarning,
                stacklevel=2,
            )
            self.method = "rk4"
        init, ev = self._build()
        with np.errstate(all="ignore"):
            self.stepper = Stepper(init, ev, self.ctx, len(self.comp.state_names), self.method)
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
        # a Python bool: widgets (the game's button) refuse NumPy's
        return bool(self.time >= self.ctx.t1 - self.ctx.half_dt)

    @property
    def state(self) -> dict:
        """Current value of every recorded variable."""
        return dict(zip(self.comp.columns, self._rows[-1]))

    def __getitem__(self, name: str) -> float | pd.Series:
        """Current value of the variable ``name`` (a name or a variable), constants included.

        A variable with named dimensions gives a pandas Series with a value for each
        element; ``sim["population[seoul]"]`` gives one of them.
        """
        key = as_name(name)
        row = self.state
        if key in row:
            return row[key]
        if key in self._dynamic:
            return float(self._dynamic[key](self.time))
        dims = self.comp.nodes[key].dims if self.comp.space and key in self.comp.nodes else ()
        if dims:
            columns = self.comp.space.columns(key)
            if key in self._values:
                shape = self.comp.space.shape(dims)
                flat = np.broadcast_to(self._values[key], shape).reshape(-1)
            else:
                flat = [row[c] for c in columns]
            return pd.Series(dict(zip(columns, map(float, flat))), name=key)
        if key in self._values:
            return float(self._values[key])
        self.model[key]  # an unknown name raises KeyError with the closest names
        raise KeyError(key)

    def __setitem__(self, name, value) -> None:
        """``sim["rate"] = 0.3`` is ``sim.set(rate=0.3)``."""
        self.set({name: value})

    def __iter__(self):
        """``for t in sim:`` steps through the run one ``dt`` per turn (see :meth:`steps`)."""
        return self.steps()

    def steps(self, every: float | None = None) -> Iterator[float]:
        """Iterate over the run, advancing between the turns of a ``for`` loop.

        Yields the current time first, then advances ``every`` time units (one
        ``dt`` by default) before each later turn, and stops after the stop time.
        Read and change the run inside the loop with ``sim[...]``.
        """
        while True:
            yield float(self.time)
            if self.done:
                return
            before = self.time
            if every is None:
                self.step(1)
            else:
                self.advance(every)
            if self.time <= before:
                return

    def set(self, params: Mapping | None = None, /, **kwargs) -> Simulator:
        """Change constants from the current time onwards: ``sim.set(tax_rate=0.3)``.

        A value can also be a function of time or a pandas Series, as in :meth:`Model.run`,
        and the key one element of a constant with dimensions, ``"mortality[65+]"``. The
        order of a ``SMOOTHN`` or a ``DELAYN`` cannot change on the way: it is part of the
        structure, so give it when the simulator is made (``params=``). A call sets all
        that it names or, when one of them is refused, nothing.
        """
        params = {as_name(k): v for k, v in {**dict(params or {}), **kwargs}.items()}
        for use in self.comp.expanded.orders:
            for name, value in params.items():
                if name.partition("[")[0].strip() == use.constant and not (
                    np.ndim(value) == 0 and not callable(value) and value == use.order
                ):
                    shown = shown_text(use.constant)
                    raise ModelError(msg("simulator_order", name=shown, function=use.function))
        values, dynamic = dict(self._values), dict(self._dynamic)
        changes = ConstantChanges(self.model, values)  # the model is read once
        made = []
        for name, value in params.items():
            changed = changes.change(name, value)
            e = self.model.elements.get(name)
            if changed is not None:
                # a constant with dimensions: a number or values by element, as in run()
                values[changed[0]] = changed[1]
            elif e is None or e.kind != "const":
                raise SimulationError(f"'{shown_text(name)}' is not a constant of this model")
            elif callable(value) or isinstance(value, (pd.Series, pd.DataFrame)):
                dynamic[name] = time_function(value, name)
            else:
                values[name] = float(value)
                changes.number(name, values[name])
                dynamic.pop(name, None)
            made.append({"time": self.time, "name": name, "value": value})
        # All the keys of a call or none of them: a key that is refused, or a function that
        # fails at this time, leaves the simulator as it was. The keys before it would say
        # that they are set while the run goes on without them.
        kept = self._values, self._dynamic, self.stepper.ev
        self._values, self._dynamic = values, dynamic
        try:
            _, self.stepper.ev = self._build()
            self._record(replace=True)
        except BaseException:
            self._values, self._dynamic, self.stepper.ev = kept
            raise
        self._changes.extend(made)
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

    def check_size(self) -> None:
        """Refuse a run to the stop time that would keep more values than a run saves
        (SEM-RUN-5): the simulator keeps every step."""
        rows = int(round((self.ctx.t1 - self.ctx.t0) / self.ctx.dt)) + 1
        count = rows * max(len(self.comp.columns), 1)
        if count > MAX_SAVED:
            raise SimulationError(
                msg(
                    "steps_too_many",
                    stop=f"{self.ctx.t1:g}",
                    count=shown_count(count),
                    rows=shown_count(rows),
                    columns=len(self.comp.columns),
                    limit=MAX_SAVED,
                    dt=f"{self.ctx.dt:g}",
                )
            )

    def run_to_end(self) -> pd.DataFrame:
        """Advance to the stop time and return :attr:`history`."""
        self.check_size()
        while not self.done:
            self.step(1000)
        return output(self.history)

    @property
    def history(self) -> pd.DataFrame:
        """The run so far, as a result table."""
        df = pd.DataFrame(
            self._rows,
            index=pd.Index(self._times, name="time"),
            columns=list(self.comp.columns),
        )
        df.attrs.update(result_meta(self.model, self.comp))
        df.attrs.update({"dt": self.ctx.dt, "rng": self.ctx.seed})
        return output(df)

    @property
    def changes(self) -> pd.DataFrame:
        """Log of parameter changes made during the run."""
        return output(pd.DataFrame(self._changes, columns=["time", "name", "value"]))

    def __repr__(self) -> str:
        return f"<Simulator {self.model.name!r} at t={self.time:g} of {self.ctx.t1:g}>"
