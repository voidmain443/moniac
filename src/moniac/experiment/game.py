"""Decision games: people (or programs) make a decision every period.

This is the experimental-economics side of moniac. A :class:`DecisionGame`
wraps a model, exposes a few observed variables, and asks for one decision
per period — the protocol of classic SD experiments such as Sterman (1989)
on stock management. The log is a DataFrame ready for analysis, so the same
game can be played by students, by decision rules, or by LLM agents and the
results compared.

    game = mn.DecisionGame(model, decision="manual_orders", switch="use_manual_orders",
                           observe=["inventory", "supply_line", "demand"], period=1)
    game.decide(8)              # one round
    game.play(lambda obs, t: obs["demand"])   # a rule plays the rest
    game.log                    # decisions and observations
    game.widget()               # play in Jupyter (needs ipywidgets)
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd

from ..core.frames import output
from ..core.frontmatter import read_game
from ..core.seeding import UNSET, Unset, resolve_rng
from ..errors import ModelError, SimulationError, shown_text
from ..i18n import msg
from ._facade import DecisionGameFacade
from .simulator import Simulator

if TYPE_CHECKING:
    from ..core.model import Model


class DecisionGame(DecisionGameFacade):
    """A model in which one constant is decided every ``period`` by a person or a program.

    :meth:`from_model` reads the parameters below from a model file's ``game:`` section.

    Parameters
    ----------
    decision:
        The constant that each round sets.
    observe:
        Variables shown to the player (default: the stocks).
    period, horizon:
        Time between decisions, and the stop time (default: the model's). A period is
        at least one time step of the model, and one that is no whole number of steps
        is rounded to the nearest one.
    switch:
        A constant set to 1 for the game, to turn the model's own rule off.
    score:
        A function of the history that scores the game.
    params, rng, title:
        Constants for the game, the random numbers for random functions (an int, a
        ``numpy.random.Generator`` or None, as in :meth:`Model.run`), a title.
    seed:
        Deprecated: use ``rng``.
    """

    def __init__(
        self,
        model: Model,
        decision: str,
        observe: Sequence[str] | None = None,
        *,
        period: float = 1.0,
        horizon: float | None = None,
        params: dict | None = None,
        switch: str | None = None,
        score: Callable[[pd.DataFrame], float] | None = None,
        rng: int | np.random.Generator | None = 0,
        title: str | None = None,
        seed: int | None | Unset = UNSET,
    ):
        e = model.elements.get(decision)
        if e is None or e.kind != "const":
            raise SimulationError(
                f"decision '{shown_text(decision)}' must be a constant of the model"
            )
        params = dict(params or {})
        if switch:
            params[switch] = 1.0
        self.model = model
        self.decision = decision
        self.observe = list(observe or model.stocks)
        self.period = float(period)
        self.score_fn = score
        self.title = title or model.title
        self.sim = Simulator(model, params=params, stop=horizon, rng=resolve_rng(rng, seed))
        dt = self.sim.ctx.dt
        # a round of less than one step would leave the time where it is, for ever; the
        # comparison allows for the last digits of a period that a program computed
        if not self.period * (1 + 1e-9) >= dt:
            raise ModelError(msg("game_period", period=self.period, dt=dt))
        self.sim.check_size()  # every step is kept: a horizon can ask for any number
        self.minimize = True
        self._log: list[dict] = []

    @classmethod
    def from_model(cls, model: Model, **overrides) -> DecisionGame:
        """Build the game described in the model's front matter (``game:``).

        ``game: {decision, switch, observe, period, horizon, score, minimize}``;
        ``score`` names a variable whose final value is the score.
        """
        spec = read_game(model)
        if not spec and "decision" not in overrides:
            raise SimulationError(
                f"model '{shown_text(model.name)}' has no 'game' section in its front matter"
            )
        score_var = spec.pop("score", None)
        minimize = bool(spec.pop("minimize", True))
        if score_var and "score" not in overrides:
            overrides["score"] = lambda history, v=score_var: float(history[v].iloc[-1])
        game = cls(model, **{**spec, **overrides})
        game.minimize = minimize
        return game

    @property
    def time(self) -> float:
        """The current time."""
        return self.sim.time

    @property
    def done(self) -> bool:
        """True once the game has reached its horizon."""
        return self.sim.done

    def observation(self) -> dict:
        """The observed variables now: ``{name: value}``."""
        state = self.sim.state
        return {name: state[name] for name in self.observe}

    def decide(self, value: float) -> dict:
        """Apply a decision for the next period and return the new observation."""
        if self.done:
            raise SimulationError("the game is over")
        obs = self.observation()
        self.sim.set(**{self.decision: float(value)})
        self._log.append(
            {"round": len(self._log) + 1, "time": self.time, **obs, self.decision: float(value)}
        )
        # whole steps, at least one: every round brings the end of the game nearer
        steps = min(self.period / self.sim.ctx.dt, 2.0**62)
        self.sim.step(max(int(round(steps)), 1))
        return self.observation()

    def play(
        self, policy: Callable[[dict, float], float], rounds: int | None = None
    ) -> pd.DataFrame:
        """Let ``policy(observation, time) -> decision`` play until the end (or ``rounds``)."""
        n = 0
        while not self.done and (rounds is None or n < rounds):
            self.decide(policy(self.observation(), self.time))
            n += 1
        return output(self.log)

    @property
    def log(self) -> pd.DataFrame:
        """One row per round: time, what was observed, and the decision."""
        return output(pd.DataFrame(self._log))

    @property
    def history(self) -> pd.DataFrame:
        """Full simulated trajectory (every dt)."""
        return output(self.sim.history)

    @property
    def score(self) -> float | None:
        """The score so far (None when the game has no score)."""
        return None if self.score_fn is None else float(self.score_fn(self.history))
